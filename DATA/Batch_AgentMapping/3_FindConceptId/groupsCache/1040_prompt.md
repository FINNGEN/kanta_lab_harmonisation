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
Here is group 1040.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40763091 | Bacteria identified in Peritoneal dialysis fluid by Culture | LOINC | TRUE |  | 1.000 | 6,480 |
| 40765161 | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 59,790 |
| 706170 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 4,132,310 |
| 3037818 | Astrovirus Ag [Presence] in Stool | LOINC | TRUE |  | 1.000 | 2,560 |
| 40758035 | Norovirus genogroup I RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,430 |
| 40758036 | Norovirus genogroup II RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,430 |
| 37019702 | Norovirus genogroup I+II RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.985 | 0 |
| 37020635 | Influenza virus A RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 10,705,630 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.972 | 3,649,880 |
| 21493479 | Norovirus genogroup I+II RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.971 | 69,620 |
| 3044938 | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.970 | 704,380 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 16,821,960 |
| 36203321 | Influenza virus A RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 191,140 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.964 | 3,940 |
| 649402 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.962 | 0 |
| 3038546 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 714,730 |
| 36305662 | Influenza virus A RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 3965803 | Influenza virus A+B RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.956 | 2,410 |
| 1091443 | Influenza virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 3966116 | Influenza virus A H1 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 1988089 | Influenza virus A N1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 40765199 | Influenza virus A+B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 54,600 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 1,380 |
| 36305655 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 19,790 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 2,160 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 46235167 | Norovirus genogroup I and II RNA [Identifier] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.947 | 43,150 |
| 1616677 | Norovirus genogroup I RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 1616915 | Norovirus genogroup II RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.944 | 52,460 |
| 647158 | Influenza virus A RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.944 | 0 |
| 645449 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.944 | 0 |
| 36204249 | Human bocavirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.940 | 127,870 |
| 3008909 | Norovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.939 | 87,530 |
| 21492666 | Norovirus genogroup I+II orf1-orf2 junction region [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.937 | 7,540 |
| 1469496 | Human bocavirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 1259587 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1092055 | Human bocavirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 3036781 | Astrovirus Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.936 | 0 |
| 1175308 | Norovirus genogroup II RNA [Presence] in Vomitus by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1176399 | Norovirus genogroup I RNA [Presence] in Vomitus by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 1175982 | Bacteria identified in Peritoneal dialysis fluid by Aerobe culture | LOINC | TRUE |  | 0.934 | 0 |
| 36303776 | Human bocavirus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36304464 | Human coronavirus OC43 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 343,340 |
| 3031852 | SARS coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 109,410 |
| 1092421 | Human coronavirus OC43 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.928 | 0 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.928 | 17,080 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 13,580 |
| 586526 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.926 | 134,970 |
| 1175346 | Bacteria identified in Peritoneal dialysis fluid by Anaerobe culture | LOINC | TRUE |  | 0.925 | 0 |
| 3052592 | Norovirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.924 | 7,250 |
| 3966673 | Human coronavirus OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 3025037 | Bacteria identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.923 | 154,390 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.920 | 0 |
| 36305767 | Norovirus genogroups I and II RNA panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 706175 | SARS-CoV-2 (COVID-19) N gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 10,470 |
| 706173 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 0 |
| 723472 | SARS-related coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 1091933 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 36304961 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.912 | 2,720 |
| 1091185 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 36660364 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.911 | 3,100 |
| 37021321 | Human bocavirus 1+2+3 DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 21493148 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.906 | 110,260 |
| 706160 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 220,570 |
| 706161 | SARS-CoV-2 (COVID-19) N gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 11,070 |
| 757677 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.896 | 6,690 |
| 36304729 | Human coronavirus OC43 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 706158 | SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 40,630 |
| 3024362 | Bacteria identified in Dialysis fluid by Culture | LOINC | TRUE |  | 0.890 | 0 |
| 3966513 | Influenza virus A and Influenza virus B and SARS coronavirus 2 RNA panel - Nose by NAA with non-probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 36661375 | Influenza virus A and B and SARS-CoV-2 (COVID-19) identified in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 36032352 | SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 3043975 | Human coronavirus OC43 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.877 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.877 | 0 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.876 | 0 |
| 1092075 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 3000943 | Bacteria # 2 identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.870 | 0 |
| 1091408 | Human coronavirus OC43 RNA [Presence] in Specimen | LOINC | TRUE |  | 0.869 | 0 |
| 3016528 | Bacteria # 4 identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.867 | 0 |
| 3015162 | Norovirus [Presence] in Stool by Electron microscopy | LOINC | TRUE |  | 0.865 | 0 |
| 3014608 | Astrovirus [Presence] in Stool by Electron microscopy | LOINC | TRUE |  | 0.862 | 0 |
| 3021618 | Bacteria # 5 identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.860 | 0 |
| 36305689 | Fungus identified in Peritoneal dialysis fluid by Culture | LOINC | TRUE |  | 0.860 | 1,430 |
| 3010799 | Bacteria # 3 identified in Peritoneal fluid by Culture | LOINC | TRUE |  | 0.860 | 0 |
| 42529122 | Norovirus Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.851 | 0 |
| 3042198 | Norovirus genogroup I Ag [Presence] in Stool | LOINC | TRUE |  | 0.847 | 0 |
| 37020445 | Astrovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.840 | 10,360 |
| 1259564 | Norovirus genogroup II Ag [Presence] in Stool | LOINC | TRUE |  | 0.838 | 0 |
| 36661369 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.836 | 0 |
| 1259627 | Norovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.832 | 0 |
| 40759873 | sp100 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.831 | 0 |
| 723465 | SARS-CoV-2 (COVID-19) S gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.828 | 0 |
| 3020393 | Adenovirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.827 | 13,390 |
| 3008284 | Rotavirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.825 | 42,410 |
| 3965594 | SARS-CoV-2 Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.823 | 0 |
| 3044265 | Human coronavirus OC43 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.820 | 0 |
| 40759863 | PL-7 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.811 | 8,540 |
| 4046132 | Astrovirus detection | SNOMED | TRUE |  | 0.802 | 0 |
| 3043238 | Trisomy 21 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.801 | 253,240 |
| 40759872 | PML Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.800 | 0 |
| 1092110 | Astrovirus subtypes 1-8 RNA [Presence] in Stool | LOINC | TRUE |  | 0.798 | 0 |
| 3021215 | N Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.797 | 2,210 |
| 3003306 | Rotavirus Ag [Presence] in Stool by Agglutination | LOINC | TRUE |  | 0.795 | 0 |
| 40759864 | PL-12 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.794 | 8,540 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.793 | 0 |
| 40766171 | PCA-Tr Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.793 | 1,320 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.789 | 0 |
| 40759862 | Mi-2 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.786 | 0 |
| 3039547 | Neutrophil Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.785 | 0 |
| 40759851 | Ribosomal P Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.785 | 0 |
| 3966430 | Hro Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.784 | 0 |
| 3050937 | sp100 Ab [Presence] in Serum | LOINC | TRUE |  | 0.780 | 0 |
| 40759835 | Nuclear pore protein gp210 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.779 | 0 |
| 40768031 | Sc1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.779 | 0 |
| 3005256 | PM-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.777 | 1,610 |
| 3016598 | A1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.775 | 0 |
| 648992 | SAE-1 Ab [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.775 | 0 |
| 3001307 | Neutrophil Ab [Presence] in Serum | LOINC | TRUE |  | 0.772 | 7,470 |
| 40762159 | sp100 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.768 | 0 |
| 46235246 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.760 | 1,960 |
| 46235244 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.754 | 0 |
| 3032190 | Trisomy 21 risk cutoff in Fetus | LOINC | TRUE |  | 0.753 | 38,260 |
| 3049207 | Fetal Trisomy 21 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.752 | 248,480 |
| 3049860 | Trisomy 21+Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.750 | 0 |
| 3050401 | Trisomy 21 risk based on maternal age+Pregnancy associated plasma protein A+Choriogonadotropin+Nuchal translucency [Likelihood] in Fetus | LOINC | TRUE |  | 0.730 | 0 |
| 46235240 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.709 | 1,920 |
| 46235238 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.707 | 0 |
| 3047352 | Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.703 | 257,130 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1764 | -bocavirus,nho |  |  | 101 | 75 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection |
| 1765 | -covidjt |  |  | 396 | 390 | 100% | name | 100 |  |  | N[41] |  |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 1766 | -koronavirusoc34,nho |  |  | 101 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection |
| 1767 | -ncovnhj |  |  | 168 | 164 | 100% | name | 100 |  |  | N[148] |  |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 1768 | -nor90(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | NOR-90 Ab [Presence] in Serum by Immunoblot |
| 1769 | -pocabrc,-cv19nho |  |  | 400 | 313 | 100% | name | 100 |  |  | N[193] |  |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1770 | -pocabrc,-infanho |  |  | 111 | 95 | 100% | name | 100 |  |  | N[54] |  |  |  |  |  | Influenza virus A RNA [Presence] in Respiratory specimen by NAA with probe detection |
| 1771 | astrivirus |  |  | 398 | 346 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | Astrovirus Ag [Presence] in Stool |
| 1772 | covid-19aghoi |  |  | 476 | 335 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory specimen |
| 1773 | f-norogi |  |  | 261 | 219 | 100% | name | 100 |  |  | N[37] |  |  |  | Feces |  | Norovirus genogroup I RNA [Presence] in Stool by NAA with probe detection |
| 1774 | f-norogii |  |  | 261 | 219 | 100% | name | 100 |  |  | N[24];A[27] | NEG 86% |  |  | Feces |  | Norovirus genogroup II RNA [Presence] in Stool by NAA with probe detection |
| 1775 | koronavirus,antigeenioc43(eicovid) |  |  | 121 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Coronavirus OC43 Ag [Presence] in Respiratory specimen |
| 1776 | koronavirusoc43,antigeeni |  |  | 261 | 225 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Coronavirus OC43 Ag [Presence] in Respiratory specimen |
| 1777 | nor90 |  |  | 466 | 436 | 100% | name | 100 |  |  |  | NEG 96% |  |  |  |  | NOR-90 Ab [Presence] in Serum |
| 1778 | norogi |  |  | 139 | 113 | 100% | name | 100 |  |  |  |  |  |  |  |  | Norovirus genogroup I RNA [Presence] in Stool by NAA with probe detection |
| 1779 | norogii |  |  | 139 | 113 | 100% | name | 100 |  |  |  | NEG 85% |  |  |  |  | Norovirus genogroup II RNA [Presence] in Stool by NAA with probe detection |
| 1780 | norovirus |  |  | 390 | 333 | 100% | name | 100 |  |  | A[21] | POS 6%, NEG 90% |  |  |  |  | Norovirus [Presence] in Stool |
| 1781 | pd-bavikäs |  |  | 196 | 67 | 100% | name | 100 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Bacteria identified in Peritoneal dialysis fluid by Culture |
| 1782 | pika-covid-19ag |  |  | 294 | 178 | 100% | name | 100 |  |  |  | POS 2%, NEG 91% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory specimen by Rapid immunoassay |
| 1783 | pocabrc |  |  | 158 | 106 | 100% | name | 100 |  |  |  |  |  |  |  |  | Influenza virus A and B and SARS-CoV-2 and Respiratory syncytial virus RNA panel - Respiratory specimen by NAA with probe detection |
| 1784 | pt-downiri |  |  | 481 | 455 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Trisomy 21 risk in Patient |
| 1785 | pt-downris |  |  | 481 | 455 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Trisomy 21 risk in Patient |

