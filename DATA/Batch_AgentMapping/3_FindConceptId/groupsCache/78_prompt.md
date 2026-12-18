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
Here is group 78.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3035162 | Adenovirus Ag [Presence] in Nasopharynx | LOINC | TRUE |  | 1.000 | 0 |
| 3003330 | Adenovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 0 |
| 3020393 | Adenovirus Ag [Presence] in Stool | LOINC | TRUE |  | 1.000 | 13,390 |
| 3037551 | Cancer Ag 125 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 1.000 | 1,562,240 |
| 3006588 | Cancer Ag 15-3 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 1.000 | 422,700 |
| 3022914 | Cancer Ag 19-9 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 1.000 | 1,531,330 |
| 3009804 | Carcinoembryonic Ag [Mass/volume] in Pleural fluid | LOINC | TRUE | ug/L | 1.000 | 33,930 |
| 3003785 | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,311,620 |
| 1091714 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3002523 | Influenza virus A Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 48,790 |
| 3003551 | Influenza virus A Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 7,240 |
| 3000251 | Influenza virus B Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 24,580 |
| 3003740 | Influenza virus B Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 165,960 |
| 3003479 | Legionella pneumophila Ag [Presence] in Urine | LOINC | TRUE |  | 1.000 | 44,050 |
| 3010464 | Parainfluenza virus 1 Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 113,860 |
| 3021578 | Parainfluenza virus 2 Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 113,860 |
| 3005880 | Parainfluenza virus 3 Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 113,860 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 15,420 |
| 3008284 | Rotavirus Ag [Presence] in Stool | LOINC | TRUE |  | 1.000 | 42,410 |
| 3005411 | Squamous cell carcinoma Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 62,000 |
| 3011363 | Streptococcus pneumoniae Ag [Presence] in Urine | LOINC | TRUE |  | 1.000 | 153,240 |
| 3016360 | Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 1.000 | 7,868,940 |
| 3007246 | Varicella zoster virus Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 0 |
| 3046861 | Legionella sp Ag [Presence] in Urine | LOINC | TRUE |  | 0.967 | 125,130 |
| 40760007 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.967 | 6,811,540 |
| 3022193 | Influenza virus A+B Ag [Presence] in Throat | LOINC | TRUE |  | 0.965 | 0 |
| 40757371 | Influenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.965 | 0 |
| 42529200 | Cancer Ag 15-3 [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U] | 0.964 | 67,130 |
| 42529199 | Cancer Ag 125 [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U] | 0.963 | 177,910 |
| 3036072 | Legionella pneumophila 1 Ag [Presence] in Urine | LOINC | TRUE |  | 0.962 | 22,580 |
| 3024891 | Influenza virus A+B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.955 | 1,801,930 |
| 3011688 | Influenza virus B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.955 | 34,030 |
| 42529201 | Cancer Ag 19-9 [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U] | 0.953 | 415,740 |
| 3018479 | Urobilinogen [Presence] in Stool | LOINC | TRUE |  | 0.952 | 0 |
| 3003306 | Rotavirus Ag [Presence] in Stool by Agglutination | LOINC | TRUE |  | 0.952 | 0 |
| 3000425 | Parainfluenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.951 | 0 |
| 3019247 | Parainfluenza virus 1 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.951 | 1,100 |
| 3008536 | Aspergillus sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 0 |
| 3013704 | Influenza virus B Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.949 | 591,390 |
| 3002368 | Cancer Ag 125 [Units/volume] in Serum or Plasma by Dilution | LOINC | TRUE | [arb'U] | 0.949 | 0 |
| 3043038 | Influenza virus B Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.948 | 0 |
| 3010845 | Influenza virus B Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.948 | 2,020 |
| 3009449 | Parainfluenza virus 3 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.947 | 0 |
| 3002623 | Legionella pneumophila Ag [Presence] in Urine by Latex agglutination | LOINC | TRUE |  | 0.947 | 0 |
| 3024400 | Influenza virus A Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.946 | 749,210 |
| 3033888 | Pepsinogen I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.946 | 22,490 |
| 3027146 | Parainfluenza virus 1+2+3 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.946 | 0 |
| 3024940 | Influenza virus B Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.945 | 12,680 |
| 3021006 | Varicella zoster virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.945 | 21,530 |
| 645470 | Cancer Ag 125 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.945 | 0 |
| 42529202 | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.945 | 516,400 |
| 3028459 | Influenza virus A Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.944 | 19,620 |
| 3021514 | Adenovirus Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.944 | 1,360 |
| 3021320 | Legionella pneumophila Ag [Presence] in Urine by Immunoassay | LOINC | TRUE |  | 0.943 | 87,590 |
| 3020426 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.942 | 59,180 |
| 3028162 | Influenza virus A Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.942 | 0 |
| 3026121 | Parainfluenza virus 2 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.941 | 0 |
| 3014762 | Squamous cell carcinoma Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.941 | 0 |
| 3026784 | Influenza virus A Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.940 | 14,930 |
| 645908 | Cancer Ag 15-3 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.940 | 0 |
| 3003733 | Legionella pneumophila Ag [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3027089 | Cancer Ag 15-3 [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 38,870 |
| 3009488 | Squamous cell carcinoma Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.938 | 0 |
| 3038258 | Carcinoembryonic Ag [Mass/volume] in Pericardial fluid | LOINC | TRUE | ug/L | 0.936 | 0 |
| 3005444 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.936 | 459,470 |
| 3014352 | Rotavirus Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.936 | 29,700 |
| 3011647 | Adenovirus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.936 | 0 |
| 3042038 | Carcinoembryonic Ag [Mass/volume] in Peritoneal fluid | LOINC | TRUE | ug/L | 0.934 | 6,280 |
| 3033152 | Legionella pneumophila 1 Ag [Presence] in Urine by Immunoassay | LOINC | TRUE |  | 0.933 | 16,770 |
| 3013735 | Carcinoembryonic Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.933 | 88,120 |
| 3012107 | Adenovirus Ag [Presence] in Stool by Immunofluorescence | LOINC | TRUE |  | 0.933 | 0 |
| 3001533 | Legionella pneumophila Ag [Presence] in Urine by Immunofluorescence | LOINC | TRUE |  | 0.932 | 0 |
| 3047276 | Influenza virus A Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.931 | 0 |
| 21491012 | Adenovirus Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.930 | 0 |
| 3024183 | Urobilinogen [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.930 | 12,470 |
| 3045831 | Influenza virus B Ag [Presence] in Nasopharynx | LOINC | TRUE |  | 0.929 | 572,120 |
| 3011325 | HIV 1+2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.928 | 6,461,530 |
| 3002384 | Cancer Ag 125 [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 144,830 |
| 648118 | Squamous cell carcinoma Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.927 | 0 |
| 3026979 | Carcinoembryonic Ag [Moles/volume] in Pleural fluid | LOINC | TRUE | umol/L | 0.927 | 0 |
| 3047101 | Adenovirus Ab [Presence] in Specimen | LOINC | TRUE |  | 0.927 | 4,190 |
| 43054917 | Rotavirus Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.927 | 0 |
| 3023210 | Influenza virus A+B+C Ag [Presence] in Throat | LOINC | TRUE |  | 0.925 | 0 |
| 3013364 | Pepsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.924 | 14,780 |
| 3020472 | Cancer Ag 19-9 [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 39,160 |
| 3044141 | Influenza virus A Ag [Presence] in Nasopharynx | LOINC | TRUE |  | 0.924 | 403,980 |
| 3044357 | Adenovirus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.924 | 0 |
| 3017396 | Urobilin [Presence] in Urine | LOINC | TRUE |  | 0.923 | 0 |
| 3026753 | Influenza virus A+B Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.923 | 0 |
| 3036587 | Legionella pneumophila Ag [Presence] in Sputum | LOINC | TRUE |  | 0.922 | 0 |
| 647002 | Cancer Ag 19-9 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.922 | 0 |
| 3016845 | Adenovirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.921 | 325,780 |
| 3011852 | Influenza virus A+B Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.921 | 0 |
| 40763479 | Parainfluenza virus 4 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.921 | 0 |
| 3043318 | Adenovirus Ag [Presence] in Nose | LOINC | TRUE |  | 0.921 | 0 |
| 3005534 | Adenovirus Ag [Presence] in Throat | LOINC | TRUE |  | 0.920 | 0 |
| 3035962 | HIV 1+2 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.918 | 1,444,800 |
| 36304958 | Adenovirus Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.918 | 0 |
| 3042756 | Influenza virus B Ag [Presence] in Bronchial specimen by Immunofluorescence | LOINC | TRUE |  | 0.918 | 0 |
| 3020161 | Adenovirus Ag [Presence] in Conjunctival specimen | LOINC | TRUE |  | 0.918 | 0 |
| 3033106 | HIV 1 p24 Ab [Presence] in Serum | LOINC | TRUE |  | 0.917 | 0 |
| 3051094 | Squamous cell carcinoma Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.916 | 0 |
| 3010064 | Influenza virus A+B Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.915 | 18,110 |
| 3027665 | Carcinoembryonic Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.915 | 0 |
| 3046663 | Adenovirus Ag [Presence] in Genital specimen | LOINC | TRUE |  | 0.915 | 0 |
| 3009274 | Carcinoembryonic Ag [Units/volume] in Pleural fluid | LOINC | TRUE | [iU]/L | 0.914 | 0 |
| 3045856 | Influenza virus B Ag [Presence] in Nose | LOINC | TRUE |  | 0.913 | 79,990 |
| 46236341 | Streptococcus pneumoniae Ag [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.913 | 4,040 |
| 46236374 | Legionella pneumophila 1 Ag [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.912 | 16,320 |
| 3023093 | Urobilinogen [Presence] in Body fluid | LOINC | TRUE |  | 0.912 | 0 |
| 40757372 | Influenza virus B Ag [Presence] in Isolate | LOINC | TRUE |  | 0.912 | 0 |
| 648393 | HIV 1+2 Ab+HIV1 p24 Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.912 | 0 |
| 3043891 | Influenza virus A Ag [Presence] in Nose | LOINC | TRUE |  | 0.911 | 55,960 |
| 36305893 | Parainfluenza virus 3 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.911 | 0 |
| 36304216 | Parainfluenza virus 1 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.910 | 0 |
| 3002031 | Adenovirus 40+41 Ag [Presence] in Stool | LOINC | TRUE |  | 0.910 | 75,500 |
| 3008348 | Varicella zoster virus Ag [Presence] in Skin | LOINC | TRUE |  | 0.910 | 0 |
| 645157 | Carcinoembryonic Ag [Measurement] in Pleural fluid | LOINC | FALSE |  | 0.909 | 0 |
| 3012646 | Influenza virus A+B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.909 | 3,750 |
| 1091372 | Adenovirus DNA [Presence] in Specimen | LOINC | TRUE |  | 0.909 | 0 |
| 3022426 | Pepsinogen II [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.909 | 22,490 |
| 3007835 | Cancer Ag 125 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 19,940 |
| 3040890 | HIV 1 p24 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.909 | 1,020 |
| 3042897 | Aspergillus sp IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.909 | 0 |
| 36304759 | Respiratory syncytial virus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.908 | 0 |
| 3004484 | Streptococcus pneumoniae Ag [Presence] in Sputum | LOINC | TRUE |  | 0.908 | 0 |
| 3023444 | Influenza virus A+B+C Ag [Presence] in Specimen | LOINC | TRUE |  | 0.907 | 0 |
| 3013444 | Carcinoembryonic Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 37,600 |
| 3007625 | Streptococcus pneumoniae Ag [Presence] in Specimen | LOINC | TRUE |  | 0.907 | 7,690 |
| 1092044 | Influenza virus A RNA [Presence] in Specimen | LOINC | TRUE |  | 0.907 | 0 |
| 3042952 | Aspergillus sp IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.906 | 0 |
| 3009629 | Parainfluenza virus 1 Ag [Presence] in Throat | LOINC | TRUE |  | 0.906 | 0 |
| 3053246 | HIV 1+O+2 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.905 | 1,447,250 |
| 36304243 | Parainfluenza virus 2 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.904 | 0 |
| 3000337 | Cancer Ag 15-3 [Units/volume] in Pleural fluid | LOINC | TRUE | [arb'U]/L | 0.903 | 0 |
| 3002962 | Parainfluenza virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.903 | 1,360 |
| 3034979 | HIV 1+2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.902 | 0 |
| 1616377 | Carcinoembryonic Ag [Mass/volume] in Aspirate | LOINC | TRUE | ug/L | 0.902 | 0 |
| 3040380 | Adenovirus+Rotavirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.901 | 0 |
| 3022602 | Parainfluenza virus 3 Ag [Presence] in Throat | LOINC | TRUE |  | 0.901 | 0 |
| 1989343 | Cancer Ag 242 [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 0 |
| 3020647 | HIV 1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.901 | 110,020 |
| 648260 | Influenza virus B Ag [Measurement] in Throat | LOINC | FALSE |  | 0.900 | 0 |
| 3045871 | Aspergillus sp IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.899 | 0 |
| 36303582 | Influenza virus B Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.899 | 0 |
| 3016196 | Parainfluenza virus 2 Ag [Presence] in Throat | LOINC | TRUE |  | 0.898 | 0 |
| 3004440 | Adenovirus Ag [Presence] in Urine | LOINC | TRUE |  | 0.898 | 0 |
| 40770412 | Parainfluenza virus 3 Ag [Presence] in Isolate by Immunofluorescence | LOINC | TRUE |  | 0.898 | 0 |
| 3021508 | Respiratory syncytial virus Ag [Presence] in Throat | LOINC | TRUE |  | 0.898 | 0 |
| 647668 | Carcinoembryonic Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.897 | 0 |
| 1616400 | Cancer Ag 15-3 [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[arb'U]/L | 0.897 | 0 |
| 3031327 | Cancer Ag 15-3 [Units/volume] in Peritoneal fluid | LOINC | TRUE | [arb'U]/L | 0.897 | 0 |
| 3046856 | Respiratory syncytial virus Ag [Presence] in Nose | LOINC | TRUE |  | 0.895 | 13,490 |
| 3044042 | Cancer Ag 50 [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.895 | 0 |
| 3043163 | Aspergillus glaucus Ab [Presence] in Serum | LOINC | TRUE |  | 0.895 | 0 |
| 3036278 | Aspergillus fumigatus Ab [Presence] in Serum | LOINC | TRUE |  | 0.895 | 13,870 |
| 3025610 | Aspergillus clavatus Ab [Presence] in Serum | LOINC | TRUE |  | 0.894 | 0 |
| 3027160 | Cancer Ag 125 [Units/volume] in Pleural fluid | LOINC | TRUE | [arb'U]/L | 0.893 | 0 |
| 648021 | Adenovirus Ag [Measurement] in Stool | LOINC | FALSE |  | 0.893 | 0 |
| 40770411 | Parainfluenza virus 2 Ag [Presence] in Isolate by Immunofluorescence | LOINC | TRUE |  | 0.890 | 0 |
| 3001090 | Cancer Ag 549 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.889 | 0 |
| 40762313 | Squamous cell carcinoma Ag [Mass/volume] in Pleural fluid | LOINC | TRUE | ug/L | 0.887 | 0 |
| 3023729 | Carcinoembryonic Ag [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ug/L | 0.887 | 0 |
| 3020782 | Varicella zoster virus Ag [Presence] in Skin by Immunofluorescence | LOINC | TRUE |  | 0.886 | 0 |
| 3007023 | Streptococcus pneumoniae Ag [Presence] in Serum | LOINC | TRUE |  | 0.886 | 17,890 |
| 647182 | Rotavirus Ag [Presence] in Specimen by Immunoassay | LOINC | FALSE |  | 0.885 | 0 |
| 40771500 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.885 | 1,320 |
| 3023609 | Respiratory syncytial virus Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.884 | 0 |
| 3009878 | Urobilin [Presence] in Stool | LOINC | TRUE |  | 0.883 | 0 |
| 3032226 | Cancer Ag 19-9 [Units/volume] in Peritoneal fluid | LOINC | TRUE | [arb'U]/L | 0.883 | 0 |
| 3004655 | Varicella zoster virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.882 | 131,930 |
| 3032467 | Bilirubin+Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.882 | 6,010 |
| 3046463 | Aspergillus versicolor Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 0 |
| 40770414 | Varicella zoster virus Ag [Presence] in Isolate by Immunofluorescence | LOINC | TRUE |  | 0.881 | 0 |
| 43534059 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Rapid immunoassay | LOINC | TRUE |  | 0.881 | 1,340 |
| 3006742 | Cancer Ag 15-3 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 9,160 |
| 3013744 | Bovine respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.880 | 0 |
| 3024552 | Cancer Ag 19-9 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.879 | 90,820 |
| 648236 | Rotavirus Ag [Measurement] in Stool | LOINC | FALSE |  | 0.878 | 0 |
| 3031930 | Cancer Ag 15-3 [Units/volume] in Pericardial fluid | LOINC | TRUE | [arb'U]/L | 0.877 | 0 |
| 645828 | Adenovirus Ag [Measurement] in Nasopharynx | LOINC | FALSE |  | 0.876 | 0 |
| 3002261 | Adenovirus 40+41 Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.875 | 2,410 |
| 3037426 | Urobilinogen [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.875 | 8,153,690 |
| 36204311 | Varicella zoster virus Ag [Presence] in Tissue by Immunofluorescence | LOINC | TRUE |  | 0.875 | 0 |
| 3044756 | Aspergillus fumigatus O Ab [Presence] in Serum | LOINC | TRUE |  | 0.874 | 0 |
| 37020762 | Varicella zoster virus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.874 | 0 |
| 3025483 | Cancer Ag 19-9 [Units/volume] in Pleural fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 0 |
| 40770918 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.873 | 6,870 |
| 3026273 | Aspergillus terreus Ab [Presence] in Serum | LOINC | TRUE |  | 0.871 | 0 |
| 3046184 | Adenovirus Ag [Presence] in Nose by Immunofluorescence | LOINC | TRUE |  | 0.871 | 0 |
| 3000531 | Carcinoembryonic Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.871 | 0 |
| 3038198 | Pepsinogen [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.870 | 0 |
| 3008787 | Adenovirus Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.869 | 0 |
| 3015977 | Adenovirus Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.868 | 0 |
| 37208754 | Fibrinogen mass concentration in plasma | SNOMED | TRUE |  | 0.868 | 0 |
| 1617235 | Cancer Ag 19-9 [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 0 |
| 3016065 | Varicella zoster virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.865 | 6,460 |
| 3036035 | von Willebrand factor (vWf) Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.864 | 49,160 |
| 36305885 | Varicella zoster virus Ag [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.863 | 0 |
| 40762316 | Squamous cell carcinoma Ag [Mass/volume] in Peritoneal fluid | LOINC | TRUE | ug/L | 0.862 | 0 |
| 3034423 | Pepsinogen I [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.862 | 0 |
| 37392231 | von Willebrand factor activity | SNOMED | TRUE |  | 0.861 | 0 |
| 44816701 | von Willebrand factor (vWf).activity actual/normal in Control Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.855 | 0 |
| 44816700 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay --immediately after 1:1 addition of normal plasma | LOINC | TRUE | % | 0.854 | 0 |
| 3015080 | Rotavirus [Presence] in Stool by Electron microscopy | LOINC | TRUE |  | 0.853 | 0 |
| 3009134 | Squamous cell carcinoma Ag [Units/volume] in Pleural fluid | LOINC | TRUE | [arb'U]/L | 0.853 | 0 |
| 3009873 | Streptococcus pneumoniae Ag [Presence] in Specimen by Latex agglutination | LOINC | TRUE |  | 0.852 | 4,590 |
| 3020629 | Protein S Free Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.851 | 41,160 |
| 1092017 | Rotavirus A RNA [Presence] in Specimen | LOINC | TRUE |  | 0.850 | 0 |
| 3037818 | Astrovirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.850 | 2,560 |
| 3028484 | HLA-B27 related Ag [Presence] | LOINC | TRUE |  | 0.849 | 5,120 |
| 40765224 | Urobilinogen [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.847 | 3,678,370 |
| 3037758 | Squamous cell carcinoma Ag [Moles/volume] in Pleural fluid | LOINC | TRUE | umol/L | 0.847 | 0 |
| 21492987 | Influenza virus A and B Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.845 | 1,550 |
| 1616312 | Fibrinogen [Mass/volume] in Blood by calculation | LOINC | TRUE | mg/L | 0.843 | 3,430,800 |
| 3033060 | Aspergillus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.843 | 11,700 |
| 3014286 | Streptococcus pneumoniae Ag [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.842 | 5,680 |
| 1259807 | Pepsinogen I/Pepsinogen II [Mass Ratio] in Serum | LOINC | TRUE | % | 0.841 | 0 |
| 646316 | Squamous cell carcinoma Ag [Measurement] in Pleural fluid | LOINC | FALSE |  | 0.841 | 0 |
| 3021349 | Rotavirus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.839 | 0 |
| 3027408 | Cryofibrinogen [Mass/volume] in Blood | LOINC | TRUE |  | 0.833 | 2,690 |
| 3052592 | Norovirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.832 | 7,250 |
| 649125 | Urobilinogen [Measurement] in Urine | LOINC | FALSE |  | 0.830 | 0 |
| 3004313 | Fibronectin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.830 | 0 |
| 3012734 | Streptococcus pneumoniae Ag [Presence] in Sputum by Immunofluorescence | LOINC | TRUE |  | 0.829 | 0 |
| 44816685 | Influenza virus B Victoria and Yamagata lineage RNA panel - Specimen | LOINC | TRUE |  | 0.829 | 0 |
| 43533710 | Streptococcus pneumoniae Ag [Presence] in Isolate by Latex agglutination | LOINC | TRUE |  | 0.827 | 0 |
| 1246792 | Detection of Streptococcus pneumoniae antigen in urine | SNOMED | TRUE |  | 0.826 | 0 |
| 3051404 | Aspergillus sp Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.821 | 0 |
| 3008898 | HLA-B27 [Presence] | LOINC | TRUE |  | 0.820 | 218,980 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.819 | 7,649,810 |
| 3036669 | Protein S actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.815 | 118,250 |
| 1469953 | von Willebrand factor activity.ristocetin cofactor (GPIbR) actual/normal in Platelet poor plasma by Turbidimetry | LOINC | TRUE | % | 0.814 | 0 |
| 37173020 | von Willebrand factor antigen arbitrary concentration in plasma | SNOMED | TRUE |  | 0.812 | 0 |
| 3024255 | Cryptococcus sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.812 | 5,510 |
| 37174131 | von Willebrand factor collagen binding activity arbitrary concentration in plasma | SNOMED | TRUE |  | 0.810 | 0 |
| 1176455 | Aspergillus sp DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.810 | 0 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.810 | 358,790 |
| 3031847 | von Willebrand factor (vWf) Ag [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.809 | 3,910 |
| 3037201 | Protein S Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.808 | 48,140 |
| 37394397 | von Willebrand factor level | SNOMED | TRUE |  | 0.806 | 1,660 |
| 3966054 | Aspergillus fumigatus [Presence] in Isolate | LOINC | TRUE |  | 0.805 | 0 |
| 43534000 | von Willebrand factor (vWf).activity [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.804 | 6,840 |
| 3045609 | Influenza virus A+B Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.803 | 0 |
| 3009482 | Gastrin [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.803 | 0 |
| 3023763 | Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.802 | 0 |
| 1091614 | Aspergillus clavatus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.801 | 0 |
| 40765215 | Aspergillus fumigatus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.800 | 0 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.797 | 14,530 |
| 3052964 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation.derived | LOINC | TRUE | g/L | 0.797 | 243,480 |
| 3037202 | Fibrin+Fibrinogen fragments [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.796 | 66,690 |
| 3013325 | Aspergillus fumigatus Ag [Presence] in Tissue by Immunofluorescence | LOINC | TRUE |  | 0.796 | 0 |
| 4252203 | von Willebrand factor antigen level | SNOMED | TRUE |  | 0.796 | 308,550 |
| 37020181 | Influenza virus types A and B panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.795 | 0 |
| 3010568 | Globulin [Mass/volume] in Plasma | LOINC | TRUE | g/L | 0.794 | 5,787,200 |
| 3037533 | von Willebrand factor (vWf) ristocetin cofactor actual/normal in Platelet poor plasma by Platelet aggregation | LOINC | TRUE | % | 0.793 | 45,690 |
| 37174018 | von Willebrand factor arbitrary concentration in plasma | SNOMED | TRUE |  | 0.793 | 0 |
| 37171531 | Free protein S/total protein S ratio in plasma | SNOMED | TRUE |  | 0.792 | 0 |
| 3000275 | Trypsinogen I Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.790 | 0 |
| 3035364 | C peptide [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ug/L | 0.789 | 15,970 |
| 3019599 | Protein S actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.787 | 19,870 |
| 3008944 | Bovine diarrhea virus Ag [Presence] in Stool | LOINC | TRUE |  | 0.786 | 0 |
| 4191853 | Allergy screening test | SNOMED | TRUE |  | 0.783 | 20,870 |
| 37173307 | Protein S, free arbitrary concentration in plasma | SNOMED | TRUE |  | 0.782 | 0 |
| 40758310 | Human epididymis protein 4 [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.780 | 52,560 |
| 37393866 | Plasma free:total protein S ratio | SNOMED | TRUE |  | 0.776 | 0 |
| 37174108 | Fibrinogen mass concentration in plasma by Clauss technique | SNOMED | TRUE |  | 0.775 | 0 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.774 | 58,160 |
| 3041250 | Core respiratory allergens panel - Serum | LOINC | TRUE |  | 0.771 | 0 |
| 4064983 | Allergy skin test positive | SNOMED | TRUE |  | 0.771 | 0 |
| 3033347 | HLA-B27 [Presence] by Flow cytometry (FC) | LOINC | TRUE |  | 0.770 | 94,310 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.770 | 31,430 |
| 4274809 | Protein S, free assay | SNOMED | TRUE |  | 0.767 | 999,150 |
| 3037564 | HLA-B67 [Presence] | LOINC | TRUE |  | 0.766 | 0 |
| 44791052 | Allergy testing | SNOMED | TRUE |  | 0.764 | 193,020 |
| 40766216 | Nut allergen panel - Serum | LOINC | TRUE |  | 0.759 | 0 |
| 3025553 | HLA-B37 [Presence] | LOINC | TRUE |  | 0.758 | 0 |
| 36031523 | Indoor respiratory allergen IgE panel - Serum | LOINC | TRUE |  | 0.758 | 0 |
| 3003887 | HLA-B17 [Presence] | LOINC | TRUE |  | 0.757 | 0 |
| 37161900 | Protein S arbitrary concentration in plasma | SNOMED | TRUE |  | 0.756 | 0 |
| 3006389 | HLA-B47 [Presence] | LOINC | TRUE |  | 0.755 | 0 |
| 3002022 | Protein C Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.755 | 40,750 |
| 3025210 | HLA-B21 [Presence] | LOINC | TRUE |  | 0.746 | 0 |
| 3004983 | HLA-B22 [Presence] | LOINC | TRUE |  | 0.743 | 0 |
| 3012051 | HLA-B7 [Presence] | LOINC | TRUE |  | 0.743 | 4,870 |
| 3045759 | Histamine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.737 | 0 |
| 36659625 | Delayed hypersensitivity anergy intradermal panel | LOINC | TRUE |  | 0.737 | 0 |
| 21491058 | 4-Hydroxyvalerate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.736 | 0 |
| 3006336 | Allergens tested for in Serum | LOINC | TRUE |  | 0.735 | 10,400 |
| 36031680 | Human epididymis protein 4 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.734 | 0 |
| 3050426 | Respiratory allergen panel, US - Southern Florida - Serum | LOINC | TRUE |  | 0.732 | 0 |
| 42868681 | Estrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.729 | 0 |
| 3043105 | HER2 [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.726 | 1,050 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.713 | 1,050,440 |
| 3007437 | Mercury [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.711 | 0 |
| 3005082 | Progesterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.710 | 47,990 |
| 21491408 | 5-Hydroxymethyluracil [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.710 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3594 | -adenag |  |  | 1990 | 1678 | 100% | name | 100 |  |  | N[66] | POS 1%, NEG 93% | -Adenovirus, antigeeni |  |  |  | Adenovirus Ag [Presence] in Specimen |
| 3595 | -aspeag |  |  | 2490 | 1519 | 98% | name | 100 |  |  | N[555];A[18] | POS 2%, NEG 35%, BELOW 48% | -Aspergillus, antigeenin osoitus |  |  |  | Aspergillus sp Ag [Presence] in Specimen |
| 3596 | -infaag |  |  | 12118 | 10799 | 100% | name | 100 |  |  | N[58];A[219] | POS 16%, NEG 82% | -Influenssa A -virus, antigeeni |  |  |  | Influenza virus A Ag [Presence] in Specimen |
| 3597 | -infabag |  |  | 16150 | 14119 | 100% | name | 100 |  |  | N[200];A[14] | POS <1%, NEG 3% | -Influenssa A ja B -virus, antigeeni |  |  |  | Influenza virus A and B Ag panel - Specimen |
| 3598 | -infbag |  |  | 12106 | 10792 | 100% | name | 100 |  |  | N[64];A[14] | POS 5%, NEG 93% | -Influenssa B -virus, antigeeni |  |  |  | Influenza virus B Ag [Presence] in Specimen |
| 3599 | -pin1ag |  |  | 1185 | 1031 | 100% | name | 100 |  |  |  | NEG 92% | -Parainfluenssa 1 -virus, antigeeni |  |  |  | Parainfluenza virus 1 Ag [Presence] in Specimen |
| 3600 | -pin2ag |  |  | 1186 | 1033 | 100% | name | 100 |  |  |  | NEG 92% | -Parainfluenssa 2 -virus, antigeeni |  |  |  | Parainfluenza virus 2 Ag [Presence] in Specimen |
| 3601 | -pin3ag |  |  | 1186 | 1032 | 100% | name | 100 |  |  | A[6] | POS <1%, NEG 92% | -Parainfluenssa 3 -virus, antigeeni |  |  |  | Parainfluenza virus 3 Ag [Presence] in Specimen |
| 3602 | -rsvag |  |  | 2706 | 2373 | 100% | name | 100 |  |  | N[56];A[10] | POS 2%, NEG 93% | -RS virus, antigeeni |  |  |  | Respiratory syncytial virus Ag [Presence] in Specimen |
| 3603 | -vzvag |  |  | 1423 | 947 | 100% | name | 100 |  |  | N[11];A[50] | POS 8%, NEG 84% | -Vesirokkovirus, antigeeni |  |  |  | Varicella zoster virus Ag [Presence] in Specimen |
| 3604 | b-finngen |  |  | 736 | 733 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 3605 | ca12-5antigeeni | u/ml | u/ml | 560 | 296 | 98% | name+unit+values | 0 | [6.5, 9, 11, 12.2, 15.2, 19.9, 26, 36.9, 118.2] | AF[0,35] | N[26];A[56];H[61] |  |  |  |  |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 3606 | ca19-9antigeeni | u/ml | u/ml | 509 | 298 | 88% | name+unit+values | 0 | [6, 8, 11, 15.7, 24, 39, 84, 216, 1140] |  | A[139];H[94] |  |  |  |  |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 3607 | f-adenag |  |  | 894 | 643 | 100% | name | 100 |  |  | N[161];A[9] | POS 2%, NEG 85% | F -Adenovirus, antigeeni |  | Feces |  | Adenovirus Ag [Presence] in Stool |
| 3608 | f-rotaag |  |  | 915 | 669 | 100% | name | 100 |  |  | N[170];A[11] | POS 3%, NEG 83% | F -Rotavirus, antigeeni |  | Feces |  | Rotavirus Ag [Presence] in Stool |
| 3609 | f-virag |  |  | 517 | 322 | 100% | name | 100 |  |  | N[144] |  |  | -Virus, antigeeni | Feces |  | Virus Ag [Presence] in Stool |
| 3610 | fs-pepsin1 | ug/l | ug/l | 628 | 609 | 86% | name+unit+values | 0 | [43.1, 52.2, 60, 67.3, 75.5, 84.9, 95.4, 112, 134.7] | AF[30,160] AM[30,160] | N[191];A[19];L[19];H[20] |  | fS-Pepsinogeeni I |  | Fasting serum |  | Pepsinogen I [Mass/volume] in Serum or Plasma --fasting |
| 3611 | karsinoembryonaalinenantigeeni | ug/l | ug/l | 730 | 385 | 70% | name+unit+values | 0 | [2, 2.3, 2.6, 3, 3.4, 4.2, 5.4, 8.7, 34.7] |  | N[7];A[258] |  |  |  |  |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 3612 | ly-hlab27 |  |  | 19452 | 18139 | 100% | name | 100 |  |  | N[3770];A[660] | POS 21%, NEG 76% | Ly-Kudosantigeeni B27 |  | Lymphocyte |  | HLA-B27 Ag [Presence] in Lymphocytes |
| 3613 | ly-kudosantigeenib27 |  |  | 528 | 520 | 100% | name | 100 |  |  | N[88];A[19] | NEG 77% |  |  | Lymphocyte |  | HLA-B27 Ag [Presence] in Lymphocytes |
| 3614 | p-ca12-5 | u/ml | u/ml | 30971 | 10013 | 98% | name+unit+values | 0.02 | [8, 11, 13, 17, 22, 31, 52, 110, 319] | AF[0,35] AM[0,35] MF[0,35] | N[1619];A[9982];H[1376];HH[186] |  | P -CA 12-5 antigeeni |  | Plasma |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 3615 | p-ca12-5 |  |  | 614 | 429 | 2% | name+values | 40.72 | [7, 9, 10, 12, 13, 16, 20, 30, 52] | AF[,35] | N[33];A[60] | ABOVE 1%, BELOW 27% | P -CA 12-5 antigeeni |  | Plasma |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 3616 | p-ca12-5antigeeni | u/ml | u/ml | 953 | 403 | 99% | name+unit+values | 0 | [7.7, 9.2, 10.7, 13.1, 16, 21.3, 33, 54, 109] | AF[0,35] | N[562];A[266] |  |  |  | Plasma |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 3617 | p-ca15-3 | u/ml | u/ml | 17779 | 4082 | 99% | name+unit+values | 0.01 | [10, 13, 17, 20, 24.7, 30, 39, 63, 168] | AF[0,26] AM[0,25] | N[824];A[7756];H[546] |  | P -CA 15-3 antigeeni |  | Plasma |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 3618 | p-ca15-3antigeeni | u/ml | u/ml | 648 | 194 | 100% | name+unit+values | 0 | [10.6, 14.7, 19.1, 22.4, 27.1, 34.5, 48.6, 99.6, 297] |  | N[265];A[348] |  |  |  | Plasma |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 3619 | p-ca19-9 | u/ml | u/ml | 29661 | 8435 | 92% | name+unit+values | 1.17 | [5, 7, 9, 12, 18, 27, 46, 109, 488] | AF[0,27] AM[0,27] | N[2429];A[9353];H[2126];HH[27] |  | P -CA 19-9 antigeeni |  | Plasma |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 3620 | p-ca19-9 |  |  | 2472 | 1132 | 8% | name+values | 94.13 | [4, 7, 9, 11, 15, 20, 27, 39, 108] | AF[0,27] AM[0,27] | N[328];A[244] | ABOVE 8%, BELOW 82% | P -CA 19-9 antigeeni |  | Plasma |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 3621 | p-ca19-9antigeeni | u/ml | u/ml | 958 | 435 | 89% | name+unit+values | 0 | [5.5, 7.4, 10.4, 14.5, 22.5, 46.1, 112, 313, 1148] |  | N[458];A[444] |  |  |  | Plasma |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 3622 | p-cea | ug/l | ug/l | 57328 | 13972 | 84% | name+unit+values | 2.65 | [1.6, 2, 2.4, 2.8, 3.4, 4.2, 5.7, 9.3, 30.7] | AF[0,4.7] AM[0,4.7] | N[5605];A[18357];H[2288] |  | P -Karsinoembryonaalinen antigeeni |  | Plasma |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 3623 | p-cea |  |  | 10954 | 4044 | 16% | name | 100 |  | AF[0,4.7] AM[0,4.7] | N[1403] | BELOW 97% | P -Karsinoembryonaalinen antigeeni |  | Plasma |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 3624 | p-fibr | g/l | g/l | 42173 | 15172 | 98% | name+unit+values | 0.04 | [1.7, 2.2, 2.5, 2.8, 3.2, 3.5, 4, 4.5, 5.5] | AF[2,4] AM[2,4] MF[2,4] MM[2,4] | N[10707];A[9880];L[2659];LL[171];H[6023] |  | P -Fibrinogeeni |  | Plasma |  | Fibrinogen [Mass/volume] in Plasma |
| 3625 | p-fibr |  |  | 747 | 398 | 2% | name | 100 |  | AF[2,4] AM[2,4] MF[2,4] MM[1.7,4] | N[59];A[337];L[14];LL[9];H[32] | ABOVE 7%, BELOW 25% | P -Fibrinogeeni |  | Plasma |  | Fibrinogen [Mass/volume] in Plasma |
| 3626 | p-he4 | pmol/l | pmol/l | 2658 | 1988 | 100% | name+unit+values | 0.11 | [39, 43, 47, 51, 56, 63, 73, 93, 146] | AF[0,90] | N[184];A[201];H[94] |  | P -Epididymaalinen antigeeni 4 (HE4) |  | Plasma |  | HE4 [Moles/volume] in Serum or Plasma |
| 3627 | p-ps-agv | % | % | 6028 | 5354 | 93% | name+unit+values | 0 | [65, 77, 84, 90, 96, 102, 109, 118, 131] | AF[56,130] AM[66,150] MF[50,137] MM[66,150] | N[2265];A[374];L[161];H[176] |  | P -Proteiini S, antigeeni, vapaa |  | Plasma |  | Protein S.free Ag actual/normal in Plasma |
| 3628 | p-vwf-ag | % | % | 3542 | 1785 | 95% | name+unit+values | 0.03 | [48, 69, 91, 108, 131, 155, 190, 221, 249] | AF[50,190] AM[50,190] | N[913];A[712];L[168];H[553] |  | P -von Willebrand-tekijä, antigeeni |  | Plasma | Antigen | von Willebrand factor Ag actual/normal in Plasma |
| 3629 | p-vwf-akt | % | % | 4679 | 2463 | 93% | name+unit+values | 0.06 | [39, 62, 79.1, 94, 110, 127, 153, 186, 244] | AF[50,190] AM[50,190] | N[1118];A[773];L[238];H[434] |  | P -von Willebrand -tekijä, aktiivisuus (GPIb sitoutuminen) |  | Plasma |  | von Willebrand factor activity actual/normal in Plasma |
| 3630 | pf-cea | ug/l | ug/l | 816 | 682 | 52% | name+unit+values | 4.66 | [0.7, 1.1, 1.3, 1.5, 2, 2.5, 4.5, 25, 280] |  | N[43] |  | Pf-Karsinoembryonaalinen antigeeni |  | Pleural fluid |  | Carcinoembryonic Ag [Mass/volume] in Pleural fluid |
| 3631 | pf-cea |  |  | 749 | 594 | 48% | name | 97.06 |  |  | N[43] | BELOW 88% | Pf-Karsinoembryonaalinen antigeeni |  | Pleural fluid |  | Carcinoembryonic Ag [Mass/volume] in Pleural fluid |
| 3632 | ps-adenag |  |  | 2111 | 1943 | 100% | name | 100 |  |  |  | POS 1%, NEG 99% | Ps-Adenovirus, antigeeni (NPS-näyte) |  | Pharyngeal secretion |  | Adenovirus Ag [Presence] in Nasopharynx |
| 3633 | ps-infaag |  |  | 11884 | 9057 | 100% | name | 100 |  |  | N[1067];A[255] | POS 6%, NEG 89% |  | -Influenssa A -virus, antigeeni | Pharyngeal secretion |  | Influenza virus A Ag [Presence] in Throat |
| 3634 | ps-infbag |  |  | 11880 | 9055 | 100% | name | 100 |  |  | N[1080];A[115] | POS 3%, NEG 93% |  | -Influenssa B -virus, antigeeni | Pharyngeal secretion |  | Influenza virus B Ag [Presence] in Throat |
| 3635 | pt-iho-r3 |  |  | 1245 | 1145 | 100% | name | 100 |  |  | N[245] |  | Pt-Ihokoe 3, laaja, 6-20 antigeenia |  | Patient |  | Allergy skin test panel |
| 3636 | s-aspeag |  |  | 1992 | 955 | 97% | name | 100 |  |  | N[414] | POS 1%, NEG 50%, BELOW 46% | S -Aspergillus, antigeeni |  | Serum |  | Aspergillus sp Ag [Presence] in Serum |
| 3637 | s-ca12-5 | u/ml | u/ml | 45637 | 13527 | 95% | name+unit+values | 0 | [7, 9.8, 12, 15, 19, 26, 41, 83, 238] | AF[,35] AM[,35] MF[,35] MM[,35] | N[13344];A[7853];H[7244] |  | S -CA 12-5 antigeeni |  | Serum |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 3638 | s-ca12-5 |  |  | 2289 | 1070 | 5% | name+values | 83.36 | [8, 10, 12, 14, 17, 21, 30, 61, 100] | AF[,35] | N[1066];A[262];H[35] | ABOVE 1%, BELOW 55% | S -CA 12-5 antigeeni |  | Serum |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 3639 | s-ca12-5antigeeni | u/ml | u/ml | 570 | 224 | 96% | name+unit+values | 0 | [7, 9, 11, 14, 19, 27, 52, 95, 281] |  | A[205] |  |  |  | Serum |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 3640 | s-ca15-3 | u/ml | u/ml | 24432 | 6347 | 97% | name+unit+values | 0 | [8, 11, 13, 16, 19, 23, 31, 51, 132] | AF[,35] AM[,35] | N[6885];A[4259];H[2441] |  | S -CA 15-3 antigeeni |  | Serum |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 3641 | s-ca15-3 |  |  | 850 | 507 | 3% | name | 92.47 |  | AF[,35] | N[269];A[82];H[34] | ABOVE 7%, BELOW 67% | S -CA 15-3 antigeeni |  | Serum |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 3642 | s-ca15-3antigeeni | u/ml | u/ml | 998 | 419 | 96% | name+unit+values | 0 | [7, 8, 10, 12, 14, 16, 20, 25, 45] |  | A[135] |  |  |  | Serum |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 3643 | s-ca19-9 | u/ml | u/ml | 47105 | 13156 | 85% | name+unit+values | 0 | [4, 6, 8, 10, 14, 20, 30, 60, 335] | AF[,26] AM[,26] MF[,26] MM[,26] | N[14723];A[7842];H[5991] |  | S -CA 19-9 antigeeni |  | Serum |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 3644 | s-ca19-9 |  |  | 8440 | 3819 | 15% | name+values | 96.03 | [3, 4, 5, 7, 9, 13, 18, 27, 53] | AF[,26] AM[,26] MF[,26] MM[,26] | N[3076];A[242];H[74] | ABOVE 2%, BELOW 89% | S -CA 19-9 antigeeni |  | Serum |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 3645 | s-ca19-9antigeeni | u/ml | u/ml | 853 | 324 | 86% | name+unit+values | 0 | [5, 8, 11, 15, 21, 31, 50, 121, 571] |  | A[302] |  |  |  | Serum |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 3646 | s-cea | ug/l | ug/l | 95573 | 24900 | 79% | name+unit+values | 0 | [1.1, 1.4, 1.7, 2, 2.4, 3, 4, 6.2, 16.7] | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[24265];A[18305];H[8101];HH[21] |  | S -Karsinoembryonaalinen antigeeni |  | Serum |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 3647 | s-cea |  |  | 25748 | 9456 | 21% | name | 100 |  | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[13499];A[200] | ABOVE <1%, BELOW 96% | S -Karsinoembryonaalinen antigeeni |  | Serum |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 3648 | s-he4 | pmol/l | pmol/l | 11330 | 8065 | 96% | name+unit+values | 0 | [32, 37, 42, 47, 53, 61, 73, 98, 180] | AF[,90] | N[1349];A[1193];H[586] |  | S -Epididymaalinen antigeeni 4 (HE4) |  | Serum |  | HE4 [Moles/volume] in Serum or Plasma |
| 3649 | s-humanimmunodeficiencyvirus,antigeenijavast |  |  | 1823 | 1396 | 100% | name | 100 |  |  |  | NEG 87% |  |  | Serum |  | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma |
| 3650 | s-karsinoembryonaalinenantigeeni | ug/l | ug/l | 1634 | 647 | 72% | name+unit+values | 0 | [1.2, 1.4, 1.7, 2, 2.4, 2.9, 3.7, 6.3, 15.9] | AF[0,5] AM[0,5] | N[88];A[377];H[12] |  |  |  | Serum |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 3651 | s-karsinoembryonaalinenantigeeni |  |  | 624 | 335 | 28% | name | 100 |  | AF[0,5] AM[0,5] | N[16] | BELOW 18% |  |  | Serum |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 3652 | s-scc-ag | ug/l | ug/l | 1002 | 514 | 67% | name+unit+values | 0 | [0.9, 1, 1.2, 1.4, 1.6, 2, 2.5, 3.6, 6.4] |  | N[242];A[239];H[36] |  | S -Squamous cell carsinoma, antigeeni |  | Serum | Antigen | Squamous cell carcinoma Ag [Mass/volume] in Serum or Plasma |
| 3653 | u-lepnag |  |  | 4403 | 3877 | 100% | name | 100 |  |  | N[754];A[21] | POS <1%, NEG 91% | U -Legionella pneumophila, antigeeni |  | Urine |  | Legionella pneumophila Ag [Presence] in Urine |
| 3654 | u-pneumokokki,antigeeninosoitus |  |  | 755 | 609 | 100% | name | 100 |  |  | A[48] | POS 6%, NEG 92% |  |  | Urine |  | Streptococcus pneumoniae Ag [Presence] in Urine |
| 3655 | u-ubg-o |  |  | 716 | 234 | 100% | name | 100 |  |  | N[110] | POS 4%, NEG 56% | U -Urobilinogeeni (kval) |  | Urine | Qualitative test (also semi-quantitative) | Urobilinogen [Presence] in Urine |

