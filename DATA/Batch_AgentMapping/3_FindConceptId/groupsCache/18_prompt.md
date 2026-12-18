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
Here is group 18.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010503 | CD19 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 208,520 |
| 3016228 | CD19 cells/cells in Blood | LOINC | TRUE | % | 1.000 | 204,270 |
| 3011412 | CD3 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 521,710 |
| 3022533 | CD3 cells/cells in Blood | LOINC | TRUE | % | 1.000 | 793,800 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 2,410 |
| 3015455 | CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.998 | 206,110 |
| 3020358 | CD16+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.992 | 206,390 |
| 3012302 | CD16C+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.982 | 1,380 |
| 3009722 | CD16C+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.982 | 0 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.971 | 17,080 |
| 1175426 | CD3 cells/Lymphocytes in Blood | LOINC | TRUE | % | 0.956 | 0 |
| 3047173 | CD3+TCR cells/cells in Blood | LOINC | TRUE | % | 0.948 | 0 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.940 | 3,649,880 |
| 3032842 | CD3+CD16+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 13,460 |
| 36303864 | CD3+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.935 | 0 |
| 40760026 | CD3+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.929 | 0 |
| 36305673 | CD3-CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.927 | 0 |
| 3003048 | CD16+CD56+ cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.925 | 0 |
| 36306113 | CD3-CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.925 | 0 |
| 3026757 | CD56 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.923 | 29,340 |
| 3035120 | CD16 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.923 | 7,450 |
| 1761654 | CD3 cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.922 | 0 |
| 36304682 | CD19+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.922 | 0 |
| 36304345 | CD19+21- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.920 | 0 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.919 | 52,460 |
| 3010201 | CD16 cells/cells in Blood | LOINC | TRUE | % | 0.919 | 10,010 |
| 3005460 | CD56 cells/cells in Blood | LOINC | TRUE | % | 0.918 | 73,510 |
| 3032382 | CD3+TCR alpha beta+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.918 | 24,740 |
| 1092118 | CD19 cells/Lymphocytes in Blood | LOINC | TRUE | % | 0.917 | 0 |
| 3031121 | CD3+CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.917 | 13,480 |
| 3028595 | CD16-CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.916 | 0 |
| 3010533 | CD16+CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.916 | 0 |
| 3008741 | CD16+CD56+ cells/cells in Body fluid | LOINC | TRUE | % | 0.916 | 0 |
| 3025271 | CD3-CD16+CD56+ (Natural killer) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.914 | 105,780 |
| 3019082 | CD3+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.913 | 0 |
| 40762240 | CD19+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.913 | 0 |
| 40763489 | CD19+CD103+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.912 | 0 |
| 40762236 | CD19+CD38+ cells/cells in Blood | LOINC | TRUE | % | 0.912 | 0 |
| 3028167 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.911 | 1,335,590 |
| 3032371 | CD3+TCR alpha beta+ cells/cells in Blood | LOINC | TRUE | % | 0.910 | 0 |
| 3010993 | CD3 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.910 | 5,610 |
| 36303696 | CD19+CD27+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 3014144 | CD3+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.908 | 14,330 |
| 40757349 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.908 | 1,059,540 |
| 3019424 | CD4+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 3000599 | CD19+CD23+ cells/cells in Blood | LOINC | TRUE | % | 0.907 | 0 |
| 3025815 | CD19 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.907 | 187,610 |
| 3040665 | CD19+CD103+ cells/cells in Blood | LOINC | TRUE | % | 0.907 | 0 |
| 3039219 | CD3-CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.906 | 1,330 |
| 3034793 | CD19 cells [#/volume] in Bone marrow | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 3965484 | CD3 cells [#/volume] in Blood from Donor | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 3013936 | CD3+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.905 | 14,500 |
| 3013368 | CD19 cells/cells in Body fluid | LOINC | TRUE | % | 0.904 | 6,220 |
| 3003136 | CD3+DR+ cells/cells in Blood | LOINC | TRUE | % | 0.903 | 0 |
| 3010226 | CD19+Kappa+ cells/cells in Blood | LOINC | TRUE | % | 0.902 | 7,310 |
| 3029929 | CD19+CD43+ cells/cells in Blood | LOINC | TRUE | % | 0.901 | 0 |
| 36305810 | CD19+CD27+IgD+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 3011065 | CD19+Lambda+ cells/cells in Blood | LOINC | TRUE | % | 0.900 | 7,240 |
| 36303232 | CD19+CD38+IgM- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.899 | 0 |
| 3026471 | CD8+CD11b+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.896 | 0 |
| 3018500 | CD3-CD16+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.894 | 0 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.892 | 0 |
| 3013191 | CD2 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.890 | 15,270 |
| 3000713 | CD3+IL2R1+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.888 | 0 |
| 3035854 | CD4+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.882 | 2,340 |
| 3035479 | CD8+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.882 | 0 |
| 3017295 | CD8+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.880 | 9,240 |
| 3034801 | CD8+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.879 | 15,560 |
| 3036482 | CD8+CD11b+ cells/cells in Blood | LOINC | TRUE | % | 0.879 | 0 |
| 40763883 | CD8-CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.878 | 29,500 |
| 3014037 | CD3+CD4+ (T4 helper) cells/cells in Blood | LOINC | TRUE | % | 0.878 | 1,379,560 |
| 3006178 | CD8+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 0 |
| 3002234 | CD8+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 3,720 |
| 3016761 | CD8+CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 2,960 |
| 3026022 | CD4+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 0 |
| 3035506 | CD8+CD95+ cells/cells in Blood | LOINC | TRUE | % | 0.869 | 0 |
| 3026340 | CD5+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.869 | 0 |
| 3007300 | CD1 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 3035607 | CD8+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.868 | 0 |
| 3003410 | CD8+CD28+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 3037816 | CD4+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.866 | 33,660 |
| 3035964 | CD8+CD38+ cells/cells in Blood | LOINC | TRUE | % | 0.866 | 9,310 |
| 3034458 | CD4+CD45RA+ cells/CD8 Cells [# Ratio] in Blood | LOINC | TRUE |  | 0.866 | 0 |
| 3045776 | CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.864 | 1,500 |
| 40763882 | CD8-CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.862 | 29,450 |
| 40762014 | CD4+CD45RO+ cells/CD3+CD4+ (T4 helper) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.861 | 0 |
| 3035441 | CD4+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.859 | 0 |
| 3001728 | CD8+CD25+ cells/cells in Blood | LOINC | TRUE | % | 0.859 | 0 |
| 37174054 | CD4/CD8 ratio in blood | SNOMED | TRUE |  | 0.858 | 0 |
| 3035314 | CD8+CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.854 | 3,060 |
| 3035166 | CD4+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 36031453 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.852 | 0 |
| 36203592 | CD3+CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.850 | 0 |
| 40763512 | CD4+ CD26- Cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 3025183 | CD4+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.848 | 6,570 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.844 | 0 |
| 3036131 | CD4+CD95+ cells/cells in Blood | LOINC | TRUE | % | 0.843 | 0 |
| 37021413 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood by Rapid immunoassay | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 1761320 | CD3+CD4+ (T4 helper) cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.835 | 0 |
| 3014859 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Body fluid | LOINC | TRUE |  | 0.835 | 0 |
| 36033645 | SARS-CoV-2 (COVID-19) M gene [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.835 | 0 |
| 3965594 | SARS-CoV-2 Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.830 | 0 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.830 | 16,821,960 |
| 21494815 | CD4 cells/Lymphocytes in Specimen | LOINC | TRUE | % | 0.829 | 10,020 |
| 3041326 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Tissue | LOINC | TRUE |  | 0.829 | 0 |
| 3034660 | CD4+CD45RO+ cells/cells in Blood | LOINC | TRUE | % | 0.828 | 4,280 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.824 | 0 |
| 3000810 | CD4+CD25+ cells/cells in Blood | LOINC | TRUE | % | 0.823 | 0 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.818 | 0 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.818 | 127,870 |
| 3020073 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Specimen | LOINC | TRUE |  | 0.814 | 71,700 |
| 3043219 | CD3 cells/CD4 cells [# Ratio] in Specimen | LOINC | TRUE |  | 0.800 | 0 |
| 3015209 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Bone marrow | LOINC | TRUE | % | 0.796 | 0 |
| 4004235 | Carbohydrate deficient transferrin measurement | SNOMED | TRUE |  | 0.747 | 16,300 |
| 3040026 | Transferrin.carbohydrate deficient panel - Serum or Plasma | LOINC | TRUE |  | 0.744 | 0 |
| 1175924 | Transferrin.carbohydrate deficient and Apolipoprotein C-III panel - Serum or Plasma | LOINC | TRUE |  | 0.736 | 0 |
| 37020917 | Transferrin.carbohydrate deficient.disialo/Transferrin.total standardized per IFCC-RMP for CDT in Serum or Plasma | LOINC | TRUE | % | 0.736 | 0 |
| 3052708 | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.729 | 5,860 |
| 3003031 | Transferrin.carbohydrate deficient.disialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.727 | 10,830 |
| 3034154 | Transferrin.carbohydrate deficient.trisialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.721 | 0 |
| 3034238 | Transferrin.carbohydrate deficient.disialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.721 | 5,460 |
| 3005268 | Transferrin.carbohydrate deficient [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.715 | 17,440 |
| 3038215 | Transferrin.carbohydrate deficient.tetrasialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.714 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 713 | -cv19agj |  |  | 1370 | 1294 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen |
| 714 | -cv19pika |  |  | 8361 | 5431 | 100% | name | 100 |  |  | A[816] | POS 8%, NEG 52% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay |
| 715 | -cv19vt |  |  | 3458 | 2723 | 100% | name | 100 |  |  | A[166] | POS 5%, NEG 94% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay |
| 716 | b-b-cd19 | e6/l | e6/l | 931 | 587 | 20% | name+unit+values | 0 | [11, 31, 55, 88, 120, 154, 201, 263, 394] | AF[80,616] AM[80,616] MM[80,616] | A[398] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 717 | b-b-cd19 | e9/l | e9/l | 3236 | 1402 | 68% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.06, 0.12, 0.2, 0.3, 0.47] |  | N[722];A[743];L[539];H[23] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 718 | b-b-cd19 |  |  | 572 | 312 | 12% | name | 89.51 |  | AF[80,616] AM[80,616] | N[8];A[377] | BELOW 52% |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 719 | b-cd16/56 | e9/l | e9/l | 2606 | 1297 | 96% | name+unit+values | 0.65 | [0.06, 0.09, 0.12, 0.15, 0.18, 0.22, 0.26, 0.33, 0.44] | AF[0.07,0.56] AM[0.07,0.56] MM[0.07,0.56] | A[455] |  |  |  | Blood |  | CD16+CD56 cells [#/volume] in Blood |
| 720 | b-cd19 | e6/l | e6/l | 3907 | 1263 | 55% | name+unit+values | 0 | [0, 2, 17, 43, 73, 112, 164, 233, 363] | AF[90,660] AM[90,660] | A[2228] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 721 | b-cd19 | e9/l | e9/l | 3034 | 1466 | 43% | name+unit+values | 0.56 | [0, 0, 0.01, 0.03, 0.06, 0.09, 0.14, 0.2, 0.31] | AF[0.09,0.51] AM[0.09,0.51] MF[0.09,0.51] MM[0.09,0.51] | N[87];A[1733];L[52] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 722 | b-cd3 | e6/l | e6/l | 3908 | 1264 | 55% | name+unit+values | 0.03 | [325, 521, 700, 895, 1104, 1348, 1599, 1885, 2337] | AF[690,2540] AM[690,2540] | A[1500] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 723 | b-cd3 | e9/l | e9/l | 3032 | 1465 | 42% | name+unit+values | 0.56 | [0.33, 0.46, 0.58, 0.7, 0.85, 1.04, 1.29, 1.56, 1.96] | AF[0.86,2.25] AM[0.86,2.25] MF[0.86,2.25] MM[0.86,2.25] | N[65];A[1617];L[47] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 724 | b-cd4 | e6/l | e6/l | 3909 | 1264 | 55% | name+unit+values | 0 | [134, 214, 283, 383, 505, 648, 821, 1042, 1332] | AF[410,1590] AM[410,1590] | A[1909] |  |  |  | Blood |  | CD4 cells [#/volume] in Blood |
| 725 | b-cd4 | e9/l | e9/l | 3034 | 1466 | 43% | name+unit+values | 0.56 | [0.15, 0.2, 0.26, 0.33, 0.41, 0.51, 0.63, 0.81, 1.08] | AF[0.52,1.47] AM[0.52,1.47] MF[0.52,1.47] MM[0.52,1.47] | N[57];A[1806];L[52] |  |  |  | Blood |  | CD4 cells [#/volume] in Blood |
| 726 | b-cd8 | e6/l | e6/l | 3908 | 1264 | 55% | name+unit+values | 0 | [118, 200, 277, 352, 433, 544, 672, 850, 1213] | AF[190,1140] AM[190,1140] | A[1139] |  |  |  | Blood |  | CD8 cells [#/volume] in Blood |
| 727 | b-cd8 | e9/l | e9/l | 3034 | 1466 | 43% | name+unit+values | 0.56 | [0.11, 0.16, 0.23, 0.29, 0.36, 0.46, 0.57, 0.73, 1.01] | AF[0.21,0.92] AM[0.21,0.92] MF[0.21,0.92] MM[0.21,0.92] | N[126];A[1050];L[16];H[7] |  |  |  | Blood |  | CD8 cells [#/volume] in Blood |
| 728 | b-t-cd3 | e6/l | e6/l | 1195 | 616 | 28% | name+unit+values | 0 | [368, 548, 733, 932, 1096, 1271, 1486, 1753, 2255] | AF[742,2750] AM[742,2750] MM[742,2750] | A[422] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 729 | b-t-cd3 | e9/l | e9/l | 2800 | 1226 | 65% | name+unit+values | 0.07 | [0.43, 0.68, 0.87, 1.06, 1.26, 1.47, 1.71, 2.04, 2.61] | AF[0.7,2.1] | N[750];A[377];L[122];H[63] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 730 | cd4 | % | % | 1036 | 473 | 34% | name+unit+values | 0 | [17, 21, 25, 31, 38, 44, 49, 54, 61] |  |  |  |  |  |  |  | CD4 cells/100 cells in Blood |
| 731 | cd4 | %/lymf | %/lymf | 1920 | 761 | 62% | name+unit+values | 0 | [14, 19, 25, 30, 35, 41, 46, 51, 58] |  | A[136] |  |  |  |  |  | CD4 cells/100 cells in Blood |
| 732 | gt-cdt-ind |  |  | 8713 | 4738 | 100% | name+values | 5.35 | [2.7, 3, 3.3, 3.5, 3.8, 4, 4.3, 4.7, 5.3] | AF[,3.5] AM[,4] | N[63];A[3195];H[682] |  |  |  |  | Index | Gamma glutamyl transferase and Carbohydrate deficient transferrin index in Serum or Plasma |
| 733 | ly-b-cd19 | % | % | 1523 | 756 | 60% | name+unit+values | 0 | [0, 0, 1, 3, 6, 8, 10, 13, 19] | AF[5,22] AM[5,22] MM[5,22] | A[799];L[23] |  |  |  | Lymphocyte |  | CD19 cells/100 cells in Blood |
| 734 | ly-b-cd19 |  |  | 1000 | 508 | 40% | name | 99.3 |  | AF[5,22] AM[5,22] | N[190];A[399] | BELOW 34% |  |  | Lymphocyte |  | CD19 cells/100 cells in Blood |
| 735 | ly-cd16/56 | % | % | 3462 | 1700 | 97% | name+unit+values | 0.49 | [5, 8, 10, 12, 15, 18, 22, 26, 33] | AF[4,27] AM[4,27] MM[4,27] | A[788] |  |  |  | Lymphocyte |  | CD16+CD56 cells/100 cells in Blood |
| 736 | ly-cd19 | % | % | 3462 | 1701 | 97% | name+unit+values | 0.49 | [0, 0, 1, 3, 6, 8, 11, 14, 20] | AF[6,25] AM[6,25] MM[6,25] | A[1929] |  |  |  | Lymphocyte |  | CD19 cells/100 cells in Blood |
| 737 | ly-cd19-b | % | % | 2656 | 1269 | 99% | name+unit+values | 0 | [0, 0, 1, 4, 7, 10, 13, 17, 25] |  | N[714];A[220];L[504];H[36] |  |  |  | Lymphocyte |  | CD19 cells/100 cells in Blood |
| 738 | ly-cd3 | % | % | 3890 | 1869 | 97% | name+unit+values | 0.44 | [52, 61, 67, 71, 75, 79, 82, 85, 90] | AF[58,84] AM[58,84] MF[58,84] MM[58,84] | N[102];A[1441];L[16];H[26] |  |  |  | Lymphocyte |  | CD3 cells/100 cells in Blood |
| 739 | ly-cd4 | % | % | 3890 | 1869 | 97% | name+unit+values | 0.44 | [16, 23, 28, 33, 37, 42, 47, 52, 59] | AF[34,65] AM[34,65] MF[34,65] MM[34,65] | N[101];A[1700];L[29] |  |  |  | Lymphocyte |  | CD4 cells/100 cells in Blood |
| 740 | ly-cd4-t | % | % | 4823 | 2126 | 97% | name+unit+values | 0.06 | [15.2, 21.9, 27.3, 31.5, 35.6, 39.3, 43.4, 48.4, 54.8] | AF[33,58] AM[33,58] | N[1251];A[1106];L[742];H[150] |  |  |  | Lymphocyte |  | CD4 cells/100 cells in Blood |
| 741 | ly-cd8 | % | % | 3889 | 1869 | 97% | name+unit+values | 0.44 | [14, 19, 23, 26, 30, 35, 40, 47, 56] | AF[13,38] AM[13,38] MF[13,38] MM[13,38] | N[117];A[1436];H[30] |  |  |  | Lymphocyte |  | CD8 cells/100 cells in Blood |
| 742 | ly-t-cd3 | % | % | 4056 | 1868 | 94% | name+unit+values | 0 | [56, 65, 70, 74, 78, 81, 84, 88, 92] | AF[56,86] AM[56,86] MM[56,86] | N[746];A[804];L[36];H[149] |  |  |  | Lymphocyte |  | CD3 cells/100 cells in Blood |
| 743 | ly-t-cd4. | % | % | 1461 | 513 | 98% | name+unit+values | 0 | [19, 26, 33, 37, 41, 46, 51, 56, 63] | AF[28,57] AM[28,57] | A[537];L[42];H[8] |  |  |  | Lymphocyte |  | CD4 cells/100 cells in Blood |
| 744 | ly-t-cd4/8 | ratio | ratio | 1838 | 797 | 89% | name+unit+values | 0 | [0.5, 0.8, 1.1, 1.3, 1.5, 1.8, 2.1, 2.6, 3.6] | AF[0.6,2.8] AM[0.6,2.8] MM[0.6,2.8] | A[518];L[13] |  |  |  | Lymphocyte |  | CD4 cells/CD8 cells [# Ratio] in Blood |
| 745 | ly-tcd4/8. |  |  | 2287 | 1113 | 100% | name+values | 0.79 | [0.5, 0.7, 0.9, 1.2, 1.4, 1.6, 1.9, 2.4, 3.2] |  | N[751];A[328];L[123];H[58] |  |  |  | Lymphocyte |  | CD4 cells/CD8 cells [# Ratio] in Blood |
| 746 | ly-tt-cd8 | % | % | 1219 | 630 | 100% | name+unit+values | 0 | [13, 18, 21, 24, 28, 31, 36, 43, 53] |  | A[218] |  |  |  | Lymphocyte |  | CD8 cells/100 cells in Blood |
| 747 | s-gt-cdt |  |  | 2806 | 1288 | 100% | name+values | 3.31 | [2.6, 2.9, 3, 3.2, 3.4, 3.7, 4, 4.3, 4.8] |  | A[649] |  |  |  | Serum |  | Gamma glutamyl transferase and Carbohydrate deficient transferrin index in Serum or Plasma |

