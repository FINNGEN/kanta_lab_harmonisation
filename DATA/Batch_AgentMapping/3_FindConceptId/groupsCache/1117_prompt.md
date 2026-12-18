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
Here is group 1117.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006588 | Cancer Ag 15-3 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 1.000 | 422,700 |
| 3022914 | Cancer Ag 19-9 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 1.000 | 1,531,330 |
| 3003785 | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,311,620 |
| 3005411 | Squamous cell carcinoma Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 62,000 |
| 3016360 | Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 1.000 | 7,868,940 |
| 3036761 | Dengue virus Ag [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3004762 | Giardia lamblia Ag [Presence] in Stool | LOINC | TRUE |  | 1.000 | 75,500 |
| 3026601 | HIV 1 p24 Ag [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 46,850 |
| 40758310 | Human epididymis protein 4 [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 52,560 |
| 3046861 | Legionella sp Ag [Presence] in Urine | LOINC | TRUE |  | 1.000 | 125,130 |
| 3002395 | Porphobilinogen [Moles/volume] in Urine | LOINC | TRUE | umol/L | 1.000 | 4,200 |
| 3034719 | Porphobilinogen [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3021508 | Respiratory syncytial virus Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 0 |
| 3019284 | Hepatitis B virus surface Ag [Presence] in Serum | LOINC | TRUE |  | 0.970 | 13,563,770 |
| 3003479 | Legionella pneumophila Ag [Presence] in Urine | LOINC | TRUE |  | 0.967 | 44,050 |
| 3010464 | Parainfluenza virus 1 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.964 | 113,860 |
| 42529200 | Cancer Ag 15-3 [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U] | 0.964 | 67,130 |
| 3005880 | Parainfluenza virus 3 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.963 | 113,860 |
| 3021578 | Parainfluenza virus 2 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.962 | 113,860 |
| 3003740 | Influenza virus B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.960 | 165,960 |
| 3023763 | Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 0 |
| 3002523 | Influenza virus A Ag [Presence] in Specimen | LOINC | TRUE |  | 0.956 | 48,790 |
| 3003221 | Pneumocystis jirovecii Ag [Presence] in Specimen | LOINC | TRUE |  | 0.953 | 0 |
| 42529201 | Cancer Ag 19-9 [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U] | 0.953 | 415,740 |
| 3042525 | HIV 1 p24 Ag [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 0 |
| 3018479 | Urobilinogen [Presence] in Stool | LOINC | TRUE |  | 0.952 | 0 |
| 3022655 | HIV 1 p24 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 0 |
| 3023392 | Dengue virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.951 | 0 |
| 3007679 | HIV 1 Ag [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 0 |
| 3019510 | Hepatitis B virus surface Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.947 | 5,099,370 |
| 36031680 | Human epididymis protein 4 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.947 | 0 |
| 3014008 | Giardia sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.947 | 64,840 |
| 3033888 | Pepsinogen I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.946 | 22,490 |
| 42529202 | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.945 | 516,400 |
| 3022426 | Pepsinogen II [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.944 | 22,490 |
| 3006264 | Giardia lamblia Ag [Presence] in Specimen | LOINC | TRUE |  | 0.943 | 0 |
| 3044592 | Porphobilinogen [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.943 | 0 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.942 | 15,420 |
| 3003330 | Adenovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.942 | 0 |
| 3009677 | Dengue virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.941 | 2,130 |
| 3014762 | Squamous cell carcinoma Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.941 | 0 |
| 3036072 | Legionella pneumophila 1 Ag [Presence] in Urine | LOINC | TRUE |  | 0.941 | 22,580 |
| 3023609 | Respiratory syncytial virus Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.940 | 0 |
| 3010385 | Legionella sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.940 | 6,800 |
| 645908 | Cancer Ag 15-3 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.940 | 0 |
| 3027089 | Cancer Ag 15-3 [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 38,870 |
| 3009488 | Squamous cell carcinoma Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.938 | 0 |
| 3002930 | Dengue virus Ag [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.937 | 0 |
| 3019907 | Respiratory syncytial virus Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.935 | 0 |
| 3008140 | Giardia lamblia Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.932 | 326,060 |
| 3024183 | Urobilinogen [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.930 | 12,470 |
| 3009672 | Porphobilinogen [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.929 | 0 |
| 648118 | Squamous cell carcinoma Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.927 | 0 |
| 3017797 | Hepatitis B virus surface Ab [Presence] in Serum | LOINC | TRUE |  | 0.925 | 2,521,900 |
| 3008769 | Porphobilinogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 0 |
| 3013364 | Pepsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.924 | 14,780 |
| 3020472 | Cancer Ag 19-9 [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 39,160 |
| 3002623 | Legionella pneumophila Ag [Presence] in Urine by Latex agglutination | LOINC | TRUE |  | 0.924 | 0 |
| 3011688 | Influenza virus B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.924 | 34,030 |
| 3017396 | Urobilin [Presence] in Urine | LOINC | TRUE |  | 0.923 | 0 |
| 647002 | Cancer Ag 19-9 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.922 | 0 |
| 3000425 | Parainfluenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.922 | 0 |
| 3051215 | Legionella sp Ag [Presence] in Urine by Immunofluorescence | LOINC | TRUE |  | 0.921 | 0 |
| 3043038 | Influenza virus B Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.920 | 0 |
| 3019247 | Parainfluenza virus 1 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.920 | 1,100 |
| 40757371 | Influenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.919 | 0 |
| 646633 | Respiratory syncytial virus Ag [Measurement] in Throat | LOINC | FALSE |  | 0.919 | 0 |
| 3000304 | Giardia lamblia Ag [Presence] in Stool by Immunofluorescence | LOINC | TRUE |  | 0.919 | 8,670 |
| 3021320 | Legionella pneumophila Ag [Presence] in Urine by Immunoassay | LOINC | TRUE |  | 0.919 | 87,590 |
| 3013735 | Carcinoembryonic Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.918 | 88,120 |
| 3046856 | Respiratory syncytial virus Ag [Presence] in Nose | LOINC | TRUE |  | 0.917 | 13,490 |
| 3024891 | Influenza virus A+B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.917 | 1,801,930 |
| 3051094 | Squamous cell carcinoma Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.916 | 0 |
| 37020366 | Giardia lamblia Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.916 | 0 |
| 3027665 | Carcinoembryonic Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.915 | 0 |
| 3033152 | Legionella pneumophila 1 Ag [Presence] in Urine by Immunoassay | LOINC | TRUE |  | 0.915 | 16,770 |
| 3027146 | Parainfluenza virus 1+2+3 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.914 | 0 |
| 3017750 | Porphobilinogen [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.914 | 2,060 |
| 3003733 | Legionella pneumophila Ag [Presence] in Specimen | LOINC | TRUE |  | 0.914 | 0 |
| 3023510 | Pneumocystis jirovecii Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.914 | 0 |
| 3027721 | Dengue virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.913 | 0 |
| 3013704 | Influenza virus B Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.912 | 591,390 |
| 3023093 | Urobilinogen [Presence] in Body fluid | LOINC | TRUE |  | 0.912 | 0 |
| 3022717 | Dengue virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.911 | 0 |
| 3028459 | Influenza virus A Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.910 | 19,620 |
| 3026121 | Parainfluenza virus 2 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.910 | 0 |
| 3021925 | Trypsin+Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.910 | 0 |
| 3009449 | Parainfluenza virus 3 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.909 | 0 |
| 40768325 | Hepatitis B virus surface Ag [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.908 | 36,640 |
| 3013444 | Carcinoembryonic Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 37,600 |
| 3031067 | HIV 1 p24 Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.907 | 0 |
| 3024400 | Influenza virus A Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.905 | 749,210 |
| 3047276 | Influenza virus A Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.905 | 0 |
| 36660550 | Hepatitis B virus surface Ag [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.904 | 0 |
| 3002815 | Trypsinogen [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.904 | 0 |
| 3000337 | Cancer Ag 15-3 [Units/volume] in Pleural fluid | LOINC | TRUE | [arb'U]/L | 0.903 | 0 |
| 3001533 | Legionella pneumophila Ag [Presence] in Urine by Immunofluorescence | LOINC | TRUE |  | 0.902 | 0 |
| 3020207 | Porphobilinogen [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.902 | 0 |
| 3004319 | Pneumocystis jirovecii Ag [Presence] in Urine | LOINC | TRUE |  | 0.901 | 0 |
| 3007979 | Giardia lamblia 65 Ag [Presence] in Stool | LOINC | TRUE |  | 0.900 | 0 |
| 3002233 | Pneumocystis jirovecii Ag [Presence] in Serum | LOINC | TRUE |  | 0.898 | 0 |
| 3047101 | Adenovirus Ab [Presence] in Specimen | LOINC | TRUE |  | 0.898 | 4,190 |
| 647668 | Carcinoembryonic Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.897 | 0 |
| 1616400 | Cancer Ag 15-3 [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[arb'U]/L | 0.897 | 0 |
| 3031327 | Cancer Ag 15-3 [Units/volume] in Peritoneal fluid | LOINC | TRUE | [arb'U]/L | 0.897 | 0 |
| 3023403 | Dengue virus Ab [Presence] in Specimen | LOINC | TRUE |  | 0.895 | 0 |
| 3000275 | Trypsinogen I Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.895 | 0 |
| 3011647 | Adenovirus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.894 | 0 |
| 649586 | Hepatitis B virus surface Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.893 | 0 |
| 3042397 | Hepatitis B virus surface Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.893 | 24,450 |
| 3006453 | Hepatitis B virus surface Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 1,970,780 |
| 3046663 | Adenovirus Ag [Presence] in Genital specimen | LOINC | TRUE |  | 0.893 | 0 |
| 46234931 | Hepatitis B virus surface Ag [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.893 | 0 |
| 3009804 | Carcinoembryonic Ag [Mass/volume] in Pleural fluid | LOINC | TRUE | ug/L | 0.893 | 33,930 |
| 40763479 | Parainfluenza virus 4 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.892 | 0 |
| 3020426 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.892 | 59,180 |
| 3018343 | Dengue virus 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.892 | 0 |
| 3022369 | Pneumocystis jirovecii Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.891 | 218,790 |
| 37208994 | Hepatitis B virus surface antigen presence in serum | SNOMED | TRUE |  | 0.891 | 0 |
| 3002361 | Dengue virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.891 | 0 |
| 3042756 | Influenza virus B Ag [Presence] in Bronchial specimen by Immunofluorescence | LOINC | TRUE |  | 0.890 | 0 |
| 3022485 | Pneumocystis jirovecii Ag [Presence] in Blood | LOINC | TRUE |  | 0.890 | 0 |
| 3017494 | Dengue virus 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.889 | 0 |
| 40762313 | Squamous cell carcinoma Ag [Mass/volume] in Pleural fluid | LOINC | TRUE | ug/L | 0.887 | 0 |
| 3051042 | Giardia lamblia+Cryptosporidium parvum Ag [Presence] in Stool | LOINC | TRUE |  | 0.887 | 0 |
| 36304216 | Parainfluenza virus 1 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.886 | 0 |
| 3020161 | Adenovirus Ag [Presence] in Conjunctival specimen | LOINC | TRUE |  | 0.886 | 0 |
| 3052347 | Giardia lamblia+Cryptosporidium sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.885 | 0 |
| 36305893 | Parainfluenza virus 3 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.885 | 0 |
| 40757372 | Influenza virus B Ag [Presence] in Isolate | LOINC | TRUE |  | 0.884 | 0 |
| 36304243 | Parainfluenza virus 2 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.883 | 0 |
| 3015211 | Giardia lamblia Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.883 | 0 |
| 3009878 | Urobilin [Presence] in Stool | LOINC | TRUE |  | 0.883 | 0 |
| 21492989 | Influenza virus B Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.883 | 84,980 |
| 3032226 | Cancer Ag 19-9 [Units/volume] in Peritoneal fluid | LOINC | TRUE | [arb'U]/L | 0.883 | 0 |
| 3004440 | Adenovirus Ag [Presence] in Urine | LOINC | TRUE |  | 0.883 | 0 |
| 645629 | Porphobilinogen [Measurement] in Urine | LOINC | FALSE |  | 0.882 | 0 |
| 3032467 | Bilirubin+Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.882 | 6,010 |
| 3028734 | HIV 1 p24 Ag [Presence] in Serum | LOINC | TRUE |  | 0.881 | 648,660 |
| 1616377 | Carcinoembryonic Ag [Mass/volume] in Aspirate | LOINC | TRUE | ug/L | 0.881 | 0 |
| 3009629 | Parainfluenza virus 1 Ag [Presence] in Throat | LOINC | TRUE |  | 0.881 | 0 |
| 3005444 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.881 | 459,470 |
| 3006742 | Cancer Ag 15-3 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 9,160 |
| 3024552 | Cancer Ag 19-9 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.879 | 90,820 |
| 36203839 | Methicillin resistance mecA+mecC genes [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 3030073 | Trypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.878 | 3,520 |
| 3042038 | Carcinoembryonic Ag [Mass/volume] in Peritoneal fluid | LOINC | TRUE | ug/L | 0.878 | 6,280 |
| 3012646 | Influenza virus A+B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.877 | 3,750 |
| 3022602 | Parainfluenza virus 3 Ag [Presence] in Throat | LOINC | TRUE |  | 0.877 | 0 |
| 40761994 | HIV 1+2 Ab+HIV1 p24 Ag [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.877 | 62,810 |
| 3031930 | Cancer Ag 15-3 [Units/volume] in Pericardial fluid | LOINC | TRUE | [arb'U]/L | 0.877 | 0 |
| 3010064 | Influenza virus A+B Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.876 | 18,110 |
| 645991 | Trypsinogen [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.876 | 0 |
| 3016196 | Parainfluenza virus 2 Ag [Presence] in Throat | LOINC | TRUE |  | 0.876 | 0 |
| 3002962 | Parainfluenza virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.876 | 1,360 |
| 3037426 | Urobilinogen [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.875 | 8,153,690 |
| 3042763 | Influenza virus A Ag [Presence] in Bronchial specimen by Immunofluorescence | LOINC | TRUE |  | 0.874 | 0 |
| 3010021 | HIV 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 0 |
| 3025483 | Cancer Ag 19-9 [Units/volume] in Pleural fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 0 |
| 3045609 | Influenza virus A+B Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.873 | 0 |
| 3016845 | Adenovirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.873 | 325,780 |
| 36303582 | Influenza virus B Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.873 | 0 |
| 3015021 | Porphobilinogen [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.873 | 0 |
| 1091372 | Adenovirus DNA [Presence] in Specimen | LOINC | TRUE |  | 0.871 | 0 |
| 3000531 | Carcinoembryonic Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.871 | 0 |
| 37169005 | Porphobilinogen molar concentration in urine | SNOMED | TRUE |  | 0.870 | 0 |
| 3038198 | Pepsinogen [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.870 | 0 |
| 37208754 | Fibrinogen mass concentration in plasma | SNOMED | TRUE |  | 0.868 | 0 |
| 1617235 | Cancer Ag 19-9 [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 0 |
| 43534059 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Rapid immunoassay | LOINC | TRUE |  | 0.867 | 1,340 |
| 3025528 | Legionella longbeachae 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 0 |
| 40771500 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.866 | 1,320 |
| 40770412 | Parainfluenza virus 3 Ag [Presence] in Isolate by Immunofluorescence | LOINC | TRUE |  | 0.865 | 0 |
| 3024874 | Legionella longbeachae 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.865 | 0 |
| 648025 | Respiratory syncytial virus Ag [Presence] in Nose by Rapid immunoassay | LOINC | FALSE |  | 0.864 | 0 |
| 3027791 | Respiratory syncytial virus Ag [Presence] in Nose by Immunofluorescence | LOINC | TRUE |  | 0.864 | 1,040 |
| 37021271 | Adenovirus Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.863 | 0 |
| 40762316 | Squamous cell carcinoma Ag [Mass/volume] in Peritoneal fluid | LOINC | TRUE | ug/L | 0.862 | 0 |
| 3034423 | Pepsinogen I [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.862 | 0 |
| 46236092 | Parainfluenza virus 2 Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.862 | 0 |
| 36304759 | Respiratory syncytial virus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.861 | 0 |
| 3020647 | HIV 1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.858 | 110,020 |
| 3020393 | Adenovirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.856 | 13,390 |
| 4077657 | Porphobilinogen in urine - finding | SNOMED | TRUE |  | 0.855 | 0 |
| 3009134 | Squamous cell carcinoma Ag [Units/volume] in Pleural fluid | LOINC | TRUE | [arb'U]/L | 0.853 | 0 |
| 3020171 | HIV 1+2 Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.853 | 66,000 |
| 3023245 | Trypsinogen [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.849 | 0 |
| 40765224 | Urobilinogen [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.847 | 3,678,370 |
| 3037758 | Squamous cell carcinoma Ag [Moles/volume] in Pleural fluid | LOINC | TRUE | umol/L | 0.847 | 0 |
| 3024028 | Trypsin [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.847 | 0 |
| 1259807 | Pepsinogen I/Pepsinogen II [Mass Ratio] in Serum | LOINC | TRUE | % | 0.844 | 0 |
| 1616312 | Fibrinogen [Mass/volume] in Blood by calculation | LOINC | TRUE | mg/L | 0.843 | 3,430,800 |
| 3016536 | HLA Ag present [Identifier] | LOINC | TRUE |  | 0.842 | 2,050 |
| 3013744 | Bovine respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.841 | 0 |
| 646316 | Squamous cell carcinoma Ag [Measurement] in Pleural fluid | LOINC | FALSE |  | 0.841 | 0 |
| 37169875 | Porphobilinogen molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.836 | 0 |
| 3027408 | Cryofibrinogen [Mass/volume] in Blood | LOINC | TRUE |  | 0.833 | 2,690 |
| 649125 | Urobilinogen [Measurement] in Urine | LOINC | FALSE |  | 0.830 | 0 |
| 3004313 | Fibronectin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.830 | 0 |
| 42868508 | Klebsiella oxytoca DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.829 | 17,460 |
| 42868507 | Staphylococcus haemolyticus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.820 | 0 |
| 1092046 | Carbapenem resistance bla OXA-48-like gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.820 | 0 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.819 | 7,649,810 |
| 3050167 | Methicillin resistance mecA gene [Presence] by Molecular method | LOINC | TRUE |  | 0.818 | 15,810 |
| 36203347 | Carbapenem resistance blaOXA-48 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.816 | 11,260 |
| 43534061 | Staphylococcus aureus methicillin resistance SCCmec [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.814 | 51,210 |
| 40757376 | Respiratory virus Ag [Identifier] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.813 | 0 |
| 3050432 | Vancomycin resistance vanA gene [Presence] by Molecular method | LOINC | TRUE |  | 0.810 | 2,350 |
| 36203627 | Carbapenem resistance bla OXA-48-like gene [Presence] by Molecular method | LOINC | TRUE |  | 0.808 | 6,570 |
| 40765022 | Vancomycin resistance vanA + vanB genes [Presence] by Molecular method | LOINC | TRUE |  | 0.808 | 24,230 |
| 37020591 | Staphylococcus aureus DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.806 | 1,280 |
| 46235542 | Methicillin susceptible Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.806 | 63,560 |
| 42868509 | Bacteroides fragilis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.806 | 0 |
| 1001537 | Acinetobacter baumannii DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.805 | 1,950 |
| 43055052 | Vancomycin resistance vanB gene [Presence] by Molecular method | LOINC | TRUE |  | 0.805 | 1,260 |
| 645125 | PCNA extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | FALSE |  | 0.805 | 0 |
| 36203840 | Methicillin resistance mecC gene [Presence] by Molecular method | LOINC | TRUE |  | 0.804 | 18,120 |
| 42868504 | Streptococcus sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.804 | 17,280 |
| 1091583 | Methicillin resistance mecC gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.803 | 0 |
| 42868505 | Staphylococcus sp.coagulase negative DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.803 | 0 |
| 3009482 | Gastrin [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.803 | 0 |
| 36203573 | Acinetobacter baumannii DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.802 | 6,800 |
| 36203847 | Colistin resistance mcr-1 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.797 | 5,810 |
| 1001702 | Klebsiella oxytoca DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.797 | 2,500 |
| 3052964 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation.derived | LOINC | TRUE | g/L | 0.797 | 243,480 |
| 1092054 | Bacterial carbapenem resistance blaOXA-24+blaOXA-40 gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.797 | 0 |
| 3037202 | Fibrin+Fibrinogen fragments [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.796 | 66,690 |
| 37021132 | Enterococcus faecium DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.796 | 1,690 |
| 1617373 | Carbapenem resistance blaOXA-143 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.796 | 0 |
| 36203626 | Carbapenem resistance blaOXA-24-like gene [Presence] by Molecular method | LOINC | TRUE |  | 0.795 | 0 |
| 4020557 | Pepsinogen II measurement | SNOMED | TRUE |  | 0.795 | 0 |
| 3010568 | Globulin [Mass/volume] in Plasma | LOINC | TRUE | g/L | 0.794 | 5,787,200 |
| 1091993 | Cephalosporin resistance blaCTX-M gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.794 | 0 |
| 21492988 | Influenza virus A Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.794 | 42,890 |
| 1091797 | Vancomycin resistance vanB gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.792 | 0 |
| 37019777 | Enterococcus faecalis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.792 | 1,690 |
| 3035364 | C peptide [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ug/L | 0.791 | 15,970 |
| 1091139 | Vancomycin resistance vanA gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.790 | 0 |
| 36031423 | Enterococcus faecium DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.790 | 5,810 |
| 36304378 | Cephalosporin resistance blaCTX-M gene [Presence] by Molecular method | LOINC | TRUE |  | 0.785 | 6,570 |
| 37019902 | Enterococcus sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.784 | 0 |
| 1001994 | Colistin resistance mcr-2 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.784 | 0 |
| 4191853 | Allergy screening test | SNOMED | TRUE |  | 0.783 | 20,870 |
| 3021587 | Nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.783 | 471,230 |
| 3034672 | Mycoplasma hominis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.778 | 34,810 |
| 3031463 | HLA Ab [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.777 | 30,600 |
| 3042515 | Neisseria meningitidis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.775 | 6,820 |
| 37174108 | Fibrinogen mass concentration in plasma by Clauss technique | SNOMED | TRUE |  | 0.775 | 0 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.774 | 58,160 |
| 3034006 | Tropheryma whipplei DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.772 | 0 |
| 1617568 | Beta-lactam resistance ESBL blaCTX-M-15 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.771 | 0 |
| 3010808 | HLA Ag absent [Identifier] | LOINC | TRUE |  | 0.771 | 0 |
| 3041250 | Core respiratory allergens panel - Serum | LOINC | TRUE |  | 0.771 | 0 |
| 4064983 | Allergy skin test positive | SNOMED | TRUE |  | 0.771 | 0 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.770 | 31,430 |
| 1616689 | Colistin resistance mcr-3+mcr-4+mcr-5 genes [Presence] by Molecular method | LOINC | TRUE |  | 0.769 | 0 |
| 3045465 | Mycoplasma fermentans DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.767 | 0 |
| 1001636 | Escherichia coli DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.767 | 0 |
| 649362 | Genetic determinants of antimicrobial resistance [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.766 | 0 |
| 1002284 | Klebsiella pneumoniae DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.765 | 3,840 |
| 1175809 | Borrelia burgdorferi bba64 gene [Presence] in Blood by NAA with non-probe detection | LOINC | TRUE |  | 0.764 | 0 |
| 44791052 | Allergy testing | SNOMED | TRUE |  | 0.764 | 193,020 |
| 21492987 | Influenza virus A and B Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.763 | 1,550 |
| 3033281 | Carbapenem resistance blaKPC gene [Presence] by Molecular method | LOINC | TRUE |  | 0.762 | 25,160 |
| 1092149 | Bacterial Carbapenem resistance blaKPC-18 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.762 | 0 |
| 1092299 | Bacterial Carbapenem resistance blaKPC-2 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.761 | 0 |
| 36305353 | Listeria monocytogenes DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.761 | 0 |
| 1092002 | Bacterial Carbapenem resistance blaKPC-3 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.759 | 0 |
| 40766216 | Nut allergen panel - Serum | LOINC | TRUE |  | 0.759 | 0 |
| 36031523 | Indoor respiratory allergen IgE panel - Serum | LOINC | TRUE |  | 0.758 | 0 |
| 1092362 | Bacterial beta-lactam resistance blaKPC gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.757 | 0 |
| 36204423 | Klebsiella pneumoniae DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.755 | 8,060 |
| 3018489 | Nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.755 | 82,660 |
| 36305100 | Babesia microti 18S rRNA gene [Presence] in Blood by NAA with non-probe detection | LOINC | TRUE |  | 0.754 | 0 |
| 42868514 | Candida krusei DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.753 | 19,070 |
| 42868515 | Candida glabrata DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.753 | 17,500 |
| 1617501 | Tropheryma whipplei DNA [Presence] in Blood by NAA with non-probe detection | LOINC | TRUE |  | 0.752 | 0 |
| 3027375 | Babesia microti DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.752 | 22,360 |
| 42868511 | Candida albicans DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.751 | 17,510 |
| 36660701 | Reaction wheal [Diameter] --1 day post dose control intradermal | LOINC | TRUE | mm | 0.751 | 0 |
| 645806 | PCNA extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.751 | 0 |
| 36031318 | Borrelia sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.749 | 1,410 |
| 3027638 | Nuclear Ab [Units/volume] in Peritoneal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.749 | 0 |
| 3000099 | Nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.748 | 148,110 |
| 3008460 | Bovine leukemia virus RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.747 | 0 |
| 36305142 | Babesia sp 18S rRNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.747 | 0 |
| 649009 | Nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.743 | 0 |
| 36660603 | Reaction wheal [Diameter] --2 day post dose control intradermal | LOINC | TRUE | mm | 0.741 | 0 |
| 3013769 | Border disease virus RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.739 | 0 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.739 | 0 |
| 3034614 | HLA Ag [Interpretation] | LOINC | TRUE |  | 0.738 | 7,800 |
| 36659625 | Delayed hypersensitivity anergy intradermal panel | LOINC | TRUE |  | 0.737 | 0 |
| 3015171 | Extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.736 | 12,570 |
| 3019481 | Coccidioides reaction wheal [Diameter] | LOINC | TRUE | mm | 0.736 | 0 |
| 3006336 | Allergens tested for in Serum | LOINC | TRUE |  | 0.735 | 10,400 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.733 | 0 |
| 3025995 | Nuclear Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.732 | 0 |
| 3013416 | Nuclear Ab [Units/volume] in Pleural fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.732 | 0 |
| 3050426 | Respiratory allergen panel, US - Southern Florida - Serum | LOINC | TRUE |  | 0.732 | 0 |
| 3007211 | Activated protein C resistance [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.731 | 9,720 |
| 37020629 | N Ag inferred phenotype [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.729 | 0 |
| 3031108 | Parainfluenza virus Ag panel - Specimen by Immunofluorescence | LOINC | TRUE |  | 0.727 | 0 |
| 36304167 | Respiratory pathogens panel - Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.723 | 0 |
| 647875 | Respiratory pathogens DNA and RNA panel - Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.722 | 0 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.722 | 0 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.718 | 0 |
| 3038284 | Candida albicans reaction wheal [Diameter] --1 day post Candida albicans intradermal | LOINC | TRUE | mm | 0.715 | 0 |
| 3024770 | Candida albicans reaction wheal [Diameter] --1 day post 50 ug Candida albicans intradermal | LOINC | TRUE | mm | 0.707 | 4,400 |
| 3027923 | C peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.706 | 25,620 |
| 3029400 | C peptide [Moles/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | nmol/L | 0.704 | 0 |
| 3007675 | Apolipoprotein E [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.702 | 0 |
| 40758355 | Pancreatic polypeptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.702 | 0 |
| 3025997 | Coccidioides reaction wheal [Diameter] --2 days post 0.1 mL coccidioidin intradermal | LOINC | TRUE | mm | 0.702 | 0 |
| 3044233 | Trichophyton reaction wheal [Diameter] --1 day post dose trichophyton intradermal | LOINC | TRUE | mm | 0.701 | 0 |
| 3031230 | HLA-DR Ag [Type] in Tissue | LOINC | TRUE |  | 0.700 | 0 |
| 1617137 | HLA-A and B and C (class I) and HLA-DP and DQ and DR (class II) Ab [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.700 | 0 |
| 3042187 | Mumps reaction wheal [Diameter] --1 day post dose mumps intradermal | LOINC | TRUE | mm | 0.699 | 0 |
| 3024868 | Candida albicans reaction wheal [Diameter] --2 days post 0.1 mL Candida albicans intradermal | LOINC | TRUE | mm | 0.698 | 0 |
| 36660303 | Tetanus reaction wheal [Diameter] --1 day post tetanus toxoid intradermal | LOINC | TRUE | mm | 0.698 | 0 |
| 3020806 | Estrogen binding protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.695 | 0 |
| 40758664 | ePHEDrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.693 | 0 |
| 43055059 | 4-Hydroxyphenylpyruvate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.691 | 0 |
| 3035516 | HLA Ab [Presence] | LOINC | TRUE |  | 0.691 | 3,710 |
| 3032660 | Eicosapentaenoate (C20:5w3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.690 | 4,070 |
| 46236307 | HLA-A IgG Ab [Identifier] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.686 | 0 |
| 46236308 | HLA-B IgG Ab [Identifier] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.684 | 0 |
| 3024471 | HLA-A [Type] | LOINC | TRUE |  | 0.678 | 34,740 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5311 | -pnjiag |  |  | 188 | 169 | 100% | name | 100 |  |  |  |  | -Pneumocystis jirovecii, antigeeni |  |  |  | Pneumocystis jirovecii Ag [Presence] in Unspecified specimen |
| 5312 | adenovirus,antigeeni |  |  | 265 | 229 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Adenovirus Ag [Presence] in Unspecified specimen |
| 5313 | b-ctx-m-geeni |  |  | 376 | 313 | 100% | name | 100 |  |  | N[8];A[12] | NEG 96% |  |  | Blood |  | blaCTX-M gene [Presence] in Blood by NAA with probe detection |
| 5314 | b-imp,karbapenemaasigeeni |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | blaIMP gene [Presence] in Blood by NAA with probe detection |
| 5315 | b-kpc,karbapenemaasigeeni |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | blaKPC gene [Presence] in Blood by NAA with probe detection |
| 5316 | b-mcr-1-geeni |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | mcr-1 gene [Presence] in Blood by NAA with probe detection |
| 5317 | b-meca/c-geeni |  |  | 368 | 309 | 100% | name | 100 |  |  | A[9] | NEG 97% |  |  | Blood |  | mecA+mecC gene [Presence] in Blood by NAA with probe detection |
| 5318 | b-ndm,karbapenemaasigeeni |  |  | 370 | 310 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | blaNDM gene [Presence] in Blood by NAA with probe detection |
| 5319 | b-oxa-48,karbapenemaasigeeni |  |  | 370 | 311 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | blaOXA-48 gene [Presence] in Blood by NAA with probe detection |
| 5320 | b-vana/b-geeni |  |  | 369 | 310 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | vanA+vanB gene [Presence] in Blood by NAA with probe detection |
| 5321 | b-vim,karbapenemaasigeeni |  |  | 370 | 311 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | blaVIM gene [Presence] in Blood by NAA with probe detection |
| 5322 | ca15-3antigeeni | u/ml | u/ml | 201 | 117 | 100% | name+unit+values | 0 | [11, 15, 22, 24, 29, 33, 43, 122, 345] |  | A[105];H[11] |  |  |  |  |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 5323 | f-giarag |  |  | 220 | 179 | 100% | name | 100 |  |  | N[8] | POS 4%, NEG 90% | F -Giardia, antigeeni |  | Feces |  | Giardia lamblia Ag [Presence] in Stool |
| 5324 | fp-pepsin1 | ug/l | ug/l | 130 | 128 | 94% | name+unit+values | 0 | [39.9, 45.6, 51.8, 57.8, 65.7, 72.3, 77.5, 87.5, 113.4] |  | N[101] |  |  | Pepsinogeeni I | Fasting plasma |  | Pepsinogen I [Mass/volume] in Serum or Plasma --fasting |
| 5325 | fs-pepsin1 | ug/l | ug/l | 628 | 609 | 86% | name+unit+values | 0 | [43.1, 52.2, 60, 67.3, 75.5, 84.9, 95.4, 112, 134.7] | AF[30,160] AM[30,160] | N[191];A[19];L[19];H[20] |  | fS-Pepsinogeeni I |  | Fasting serum |  | Pepsinogen I [Mass/volume] in Serum or Plasma --fasting |
| 5326 | fs-pepsin1 |  |  | 103 | 96 | 14% | name | 77.67 |  |  | A[48];L[13];H[12] | ABOVE 59%, BELOW 12% | fS-Pepsinogeeni I |  | Fasting serum |  | Pepsinogen I [Mass/volume] in Serum or Plasma --fasting |
| 5327 | fs-pepsin2 | ug/l | ug/l | 329 | 323 | 100% | name+unit+values | 0 | [5.5, 6.7, 7.7, 8.5, 9.4, 10.3, 11.5, 13.9, 18.3] | AF[3,15] AM[3,15] | N[99];H[50] |  | fS-Pepsinogeeni II |  | Fasting serum |  | Pepsinogen II [Mass/volume] in Serum or Plasma --fasting |
| 5328 | hepatitisbvirus,s-antigeeni |  |  | 257 | 224 | 100% | name | 100 |  |  | N[80] | NEG 100% |  |  |  |  | Hepatitis B virus surface Ag [Presence] in Serum or Plasma |
| 5329 | influenssaavirus,antigeeni |  |  | 292 | 254 | 100% | name | 100 |  |  | N[30];A[6] | POS 3%, NEG 92% |  |  |  |  | Influenza virus A Ag [Presence] in Unspecified specimen |
| 5330 | influenssabvirus,antigeeni |  |  | 282 | 244 | 100% | name | 100 |  |  | N[20] | NEG 95% |  |  |  |  | Influenza virus B Ag [Presence] in Unspecified specimen |
| 5331 | karsinoembryonaalinenantigeeni | ug/l | ug/l | 730 | 385 | 70% | name+unit+values | 0 | [2, 2.3, 2.6, 3, 3.4, 4.2, 5.4, 8.7, 34.7] |  | N[7];A[258] |  |  |  |  |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 5332 | karsinoembryonaalinenantigeeni |  |  | 312 | 196 | 30% | name | 100 |  |  | N[28] | BELOW 86% |  |  |  |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 5333 | ly-hla |  |  | 137 | 112 | 100% | name | 100 |  |  | N[9] |  | Ly-Kudosantigeeni |  | Lymphocyte |  | HLA Ag [Identifier] in Lymphocytes |
| 5334 | p-ca15-3 | u/ml | u/ml | 17779 | 4082 | 99% | name+unit+values | 0.01 | [10, 13, 17, 20, 24.7, 30, 39, 63, 168] | AF[0,26] AM[0,25] | N[824];A[7756];H[546] |  | P -CA 15-3 antigeeni |  | Plasma |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 5335 | p-ca15-3 |  |  | 148 | 103 | 1% | name | 44.59 |  | AF[0,26] | A[65] | ABOVE 16% | P -CA 15-3 antigeeni |  | Plasma |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 5336 | p-ca19-9antigeeni | u/ml | u/ml | 958 | 435 | 89% | name+unit+values | 0 | [5.5, 7.4, 10.4, 14.5, 22.5, 46.1, 112, 313, 1148] |  | N[458];A[444] |  |  |  | Plasma |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 5337 | p-ca19-9antigeeni |  |  | 117 | 57 | 11% | name | 100 |  |  | N[91] | BELOW 89% |  |  | Plasma |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 5338 | p-fibrinogeeni | g/l | g/l | 186 | 140 | 95% | name+unit+values | 0 | [2.2, 2.8, 3.3, 3.7, 3.9, 4.3, 4.5, 5.2, 6.1] |  | A[99] |  |  |  | Plasma |  | Fibrinogen [Mass/volume] in Plasma |
| 5339 | parainfluenssavirus1,antigeeni |  |  | 262 | 225 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Parainfluenza virus 1 Ag [Presence] in Unspecified specimen |
| 5340 | parainfluenssavirus2,antigeeni |  |  | 261 | 225 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Parainfluenza virus 2 Ag [Presence] in Unspecified specimen |
| 5341 | parainfluenssavirus3,antigeeni |  |  | 261 | 225 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Parainfluenza virus 3 Ag [Presence] in Unspecified specimen |
| 5342 | ps-rsvag |  |  | 270 | 186 | 100% | name | 100 |  |  | N[13] | POS 14%, NEG 83% |  | -RS virus, antigeeni | Pharyngeal secretion |  | Respiratory syncytial virus Ag [Presence] in Throat |
| 5343 | pt-iho-r1 | mm | mm | 115 | 38 | 40% | name+unit | 0 |  |  |  |  | Pt-Ihokoe 1, suppea, 1-5 antigeenia |  | Patient |  | Allergen skin test wheal diameter [Length] |
| 5344 | pt-iho-r1 |  |  | 173 | 164 | 60% | name | 100 |  |  | N[92] |  | Pt-Ihokoe 1, suppea, 1-5 antigeenia |  | Patient |  | Allergy skin test panel |
| 5345 | respiratoristenvirustenantigeeni |  |  | 341 | 225 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory virus Ag panel - Unspecified specimen |
| 5346 | respiratorysyncytialvirus(rsv),antigeeni |  |  | 262 | 225 | 100% | name | 100 |  |  |  | NEG 94% |  |  |  |  | Respiratory syncytial virus Ag [Presence] in Unspecified specimen |
| 5347 | rvirag-o |  |  | 340 | 215 | 100% | name | 100 |  |  | A[42] |  |  |  |  | Qualitative test (also semi-quantitative) | Respiratory virus Ag [Presence] in Unspecified specimen |
| 5348 | s-ca19-9antigeeni | u/ml | u/ml | 853 | 324 | 86% | name+unit+values | 0 | [5, 8, 11, 15, 21, 31, 50, 121, 571] |  | A[302] |  |  |  | Serum |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 5349 | s-ca19-9antigeeni |  |  | 144 | 101 | 14% | name | 100 |  |  |  | BELOW 20% |  |  | Serum |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 5350 | s-dengag |  |  | 246 | 232 | 100% | name | 100 |  |  | N[22] | NEG 92% | S -Denguevirus, antigeeni |  | Serum |  | Dengue virus Ag [Presence] in Serum |
| 5351 | s-he4 | pmol/l | pmol/l | 11330 | 8065 | 96% | name+unit+values | 0 | [32, 37, 42, 47, 53, 61, 73, 98, 180] | AF[,90] | N[1349];A[1193];H[586] |  | S -Epididymaalinen antigeeni 4 (HE4) |  | Serum |  | Human epididymis protein 4 [Moles/volume] in Serum or Plasma |
| 5352 | s-he4 |  |  | 430 | 387 | 4% | name+values | 44.42 | [29, 32, 35, 40, 43, 46, 51, 61, 81] | AF[0,70] | N[6];A[21] | ABOVE 11%, BELOW 8% | S -Epididymaalinen antigeeni 4 (HE4) |  | Serum |  | Human epididymis protein 4 [Moles/volume] in Serum or Plasma |
| 5353 | s-he4,ihmisenepididymaalinenantigeeni4 | pmol/l | pmol/l | 265 | 165 | 100% | name+unit+values | 0 | [42, 48, 55, 61, 71, 81, 104, 133, 291] |  | A[100] |  |  |  | Serum |  | Human epididymis protein 4 [Moles/volume] in Serum or Plasma |
| 5354 | s-hepatitisb-virus,s-antigeeni |  |  | 317 | 272 | 100% | name | 100 |  |  | N[19] |  |  |  | Serum |  | Hepatitis B virus surface Ag [Presence] in Serum or Plasma |
| 5355 | s-hivag |  |  | 188 | 183 | 100% | name+values | 12.23 | [0.174, 0.182, 0.188, 0.193, 0.197, 0.201, 0.207, 0.21, 0.221] |  |  |  | S -HI-virus, antigeeni |  | Serum |  | HIV 1 p24 Ag [Units/volume] in Serum |
| 5356 | s-ihmisenepididymaalinenantigeeni4 | pmol/l | pmol/l | 340 | 220 | 100% | name+unit+values | 0 | [41, 46, 50, 54, 58, 66, 83, 116, 205] |  | N[146];A[65];H[21] |  |  |  | Serum |  | Human epididymis protein 4 [Moles/volume] in Serum or Plasma |
| 5357 | s-pcnaab |  |  | 305 | 292 | 78% | name | 97.38 |  | AF[0,7] AM[,7] | N[48] | BELOW 97% | S -Jakautuvien solujen tuma-antigeeni, |  | Serum |  | Proliferating cell nuclear Ab [Units/volume] in Serum |
| 5358 | s-scc-ag | ug/l | ug/l | 1002 | 514 | 67% | name+unit+values | 0 | [0.9, 1, 1.2, 1.4, 1.6, 2, 2.5, 3.6, 6.4] |  | N[242];A[239];H[36] |  | S -Squamous cell carsinoma, antigeeni |  | Serum | Antigen | Squamous cell carcinoma Ag [Mass/volume] in Serum or Plasma |
| 5359 | s-scc-ag |  |  | 497 | 350 | 33% | name | 95.98 |  |  | N[51];A[14] | BELOW 90% | S -Squamous cell carsinoma, antigeeni |  | Serum | Antigen | Squamous cell carcinoma Ag [Mass/volume] in Serum or Plasma |
| 5360 | s-trypg2 | ug/l | ug/l | 459 | 104 | 94% | name+unit+values | 0 | [12.7, 30, 52.1, 74.6, 99.7, 136, 179.2, 296.2, 544.5] |  | A[364];H[39] |  | S -Trypsinogeeni 2 |  | Serum |  | Trypsinogen 2 [Mass/volume] in Serum or Plasma |
| 5361 | u-legiag |  |  | 311 | 292 | 100% | name | 100 |  |  |  | NEG 10% | U -Legionella, antigeeni |  | Urine |  | Legionella sp Ag [Presence] in Urine |
| 5362 | u-legionella,antigeeni |  |  | 143 | 105 | 100% | name | 100 |  |  |  | NEG 70% |  |  | Urine |  | Legionella sp Ag [Presence] in Urine |
| 5363 | u-leloag |  |  | 354 | 337 | 100% | name | 100 |  |  |  | NEG 98% | U -Legionella longbeachae, antigeeni |  | Urine |  | Legionella longbeachae Ag [Presence] in Urine |
| 5364 | u-pbg | umol/l | umol/l | 252 | 214 | 85% | name+unit+values | 1.59 | [1, 2, 2, 3, 4, 4, 5, 6, 9] | AF[0,9] | N[29];A[17] |  | U -Porfobilinogeeni |  | Urine |  | Porphobilinogen [Moles/volume] in Urine |
| 5365 | u-pbg-o |  |  | 227 | 194 | 100% | name | 100 |  |  | N[67] | NEG 90% | U -Porfobilinogeeni (kval) |  | Urine | Qualitative test (also semi-quantitative) | Porphobilinogen [Presence] in Urine |
| 5366 | u-ubg |  |  | 441 | 198 | 100% | name | 100 |  |  |  | POS 3%, NEG 97% |  | Urobilinogeeni | Urine |  | Urobilinogen [Presence] in Urine |

