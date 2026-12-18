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
Here is group 19.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 24,831,800 |
| 3015235 | Bicarbonate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 953,280 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 1,240,060 |
| 1616794 | Bicarbonate [Moles/volume] in Central venous blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3025817 | Bicarbonate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 1.000 | 275,350 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 1.000 | 6,953,000 |
| 3028300 | Cannabinoids [Presence] in Urine | LOINC | TRUE |  | 1.000 | 647,870 |
| 3019145 | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 53,260 |
| 3011372 | Choriogonadotropin.beta subunit free [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 0 |
| 40758897 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 1.000 | 19,000 |
| 40758898 | Direct antiglobulin test.IgM specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 1.000 | 0 |
| 40758896 | Direct antiglobulin test.IgA specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 1.000 | 2,180 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3024731 | MCV [Entitic mean volume] in Red Blood Cells | LOINC | TRUE | fL | 1.000 | 360,858,490 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 0.979 | 394,980,000 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.976 | 0 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 2,160 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.972 | 164,060 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.970 | 1,380 |
| 3011465 | Choriogonadotropin.beta subunit free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.965 | 17,610 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 3,940 |
| 40758895 | Direct antiglobulin test.complement C3d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.957 | 2,280 |
| 3019497 | Choriogonadotropin.beta subunit free [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.956 | 2,860 |
| 40758990 | Choriogonadotropin.beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.952 | 150,100 |
| 40758989 | Choriogonadotropin.beta subunit [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.952 | 12,870 |
| 40759592 | Direct antiglobulin test.complement C3c specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.947 | 0 |
| 1617100 | Bicarbonate [Moles/volume] standard in Central venous blood | LOINC | TRUE | mmol/L | 0.942 | 0 |
| 40757541 | Direct antiglobulin test.complement C3 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.942 | 18,900 |
| 40762049 | Direct antiglobulin test.complement C3b+C4d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.941 | 6,500 |
| 3006538 | Bicarbonate [Moles/volume] standard in Mixed venous blood | LOINC | TRUE | mmol/L | 0.940 | 0 |
| 647911 | Choriogonadotropin.beta subunit free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.939 | 0 |
| 3007628 | Bicarbonate [Moles/volume] standard in Venous blood | LOINC | TRUE | mmol/L | 0.938 | 1,034,110 |
| 3014218 | Bicarbonate [Moles/volume] standard in Arterial blood | LOINC | TRUE | mmol/L | 0.937 | 3,062,860 |
| 3004490 | Bicarbonate [Moles/volume] standard in Capillary blood | LOINC | TRUE | mmol/L | 0.936 | 0 |
| 3003338 | MCHC [Entitic Mass/volume] in Red Blood Cells | LOINC | TRUE | g/L | 0.936 | 412,003,450 |
| 3021888 | Direct antiglobulin test.IgG specific reagent [Interpretation] on Red Blood Cells | LOINC | TRUE |  | 0.935 | 87,420 |
| 40758988 | Choriogonadotropin.beta subunit free [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.934 | 0 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.931 | 0 |
| 3041449 | Collagen crosslinked C-telopeptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.931 | 321,910 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.931 | 2,422,920 |
| 3040985 | Direct antiglobulin test.IgG specific reagent [presence] on Cord red blood cells | LOINC | TRUE |  | 0.926 | 62,350 |
| 1175791 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells --after transfusion reaction | LOINC | TRUE |  | 0.926 | 0 |
| 647628 | Cannabinoids synthetic [Presence] in Urine | LOINC | FALSE |  | 0.926 | 0 |
| 3010164 | Choriogonadotropin.beta subunit [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.925 | 60,790 |
| 3038136 | Choriogonadotropin.beta subunit [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.922 | 602,210 |
| 40757540 | Direct antiglobulin test.complement C3+C4 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.922 | 0 |
| 46234771 | C reactive protein [Moles/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | nmol/L | 0.921 | 1,340 |
| 3011996 | Choriogonadotropin.beta subunit [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.918 | 604,090 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.917 | 0 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 19,578,100 |
| 3006932 | Cannabinoids [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.905 | 20,704,000 |
| 3006576 | Bicarbonate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.904 | 9,677,810 |
| 36661375 | Influenza virus A and B and SARS-CoV-2 (COVID-19) identified in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 1002102 | Choriogonadotropin.intact+Beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.903 | 0 |
| 645803 | Choriogonadotropin.beta subunit [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 706169 | SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 224,890 |
| 36032352 | SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 3040526 | Collagen crosslinked C-telopeptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.897 | 0 |
| 3010475 | Direct antiglobulin test.complement specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.897 | 21,140 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.896 | 0 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.896 | 9,094,230 |
| 3018650 | Bicarbonate [Moles/volume] in Venous cord blood | LOINC | TRUE | mmol/L | 0.895 | 105,290 |
| 3022907 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.894 | 88,920 |
| 3014310 | Cannabinoids [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.894 | 576,000 |
| 3017809 | Bicarbonate [Moles/volume] in Arterial cord blood | LOINC | TRUE | mmol/L | 0.892 | 584,490 |
| 3042983 | Choriogonadotropin.beta subunit free [Multiple of the median] in Amniotic fluid | LOINC | TRUE | 1 | 0.890 | 0 |
| 706158 | SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.890 | 40,630 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.889 | 13,580 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.889 | 0 |
| 3023599 | MCV [Entitic mean volume] in Red Blood Cells by Automated count | LOINC | TRUE | fL | 0.889 | 221,833,740 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 646979 | Cannabinoids [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 3035941 | MCH [Entitic mass] | LOINC | TRUE | pg | 0.886 | 347,881,280 |
| 3029581 | Direct antiglobulin test.unspecified reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.885 | 928,130 |
| 3030979 | ABCB4 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.884 | 0 |
| 3028064 | Tetrahydrocannabinol [Presence] in Urine | LOINC | TRUE |  | 0.882 | 1,599,510 |
| 44786662 | ABCB1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.882 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 42868453 | Bicarbonate [Moles/volume] standard in Plasma | LOINC | TRUE | mmol/L | 0.876 | 0 |
| 3037955 | Cannabinoids [Presence] in Blood | LOINC | TRUE |  | 0.875 | 4,140 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.874 | 3,170,000 |
| 3004376 | Choriogonadotropin [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.872 | 23,990 |
| 3040390 | ABCC8 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.870 | 3,950 |
| 40762530 | MCHC [Entitic Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 3027772 | Cannabinoids [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 55,780 |
| 3011149 | Choriogonadotropin.beta subunit [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 560,590 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.868 | 16,821,960 |
| 43533388 | Cannabinoids [Presence] in Urine by Screen method >50 ng/mL | LOINC | TRUE |  | 0.867 | 371,900 |
| 3043871 | Choriogonadotropin.intact [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.867 | 0 |
| 3049183 | Collagen crosslinked C-telopeptide [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.867 | 0 |
| 42868626 | Cannabinoids [Presence] in Urine by Screen method >20 ng/mL | LOINC | TRUE |  | 0.865 | 35,110 |
| 586526 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.865 | 134,970 |
| 36661377 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by Sequencing | LOINC | TRUE |  | 0.864 | 101,230 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.864 | 0 |
| 3003810 | PM-SCL extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.862 | 2,040 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3046071 | Choriogonadotropin.intact+Beta subunit [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.861 | 977,420 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.861 | 64,470 |
| 40761054 | Collagen crosslinked C-telopeptide [Mass/volume] in 24 hour Urine | LOINC | TRUE | ng/L | 0.860 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.858 | 544,310 |
| 3008440 | Collagen crosslinked N-telopeptide [Moles/volume] in Serum | LOINC | TRUE | umol/L | 0.857 | 35,490 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.854 | 0 |
| 3033385 | SARS coronavirus [Presence] in Specimen | LOINC | TRUE |  | 0.854 | 15,930 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.853 | 127,870 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.852 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.852 | 232,970 |
| 36031213 | SARS-CoV-2 (COVID-19) S gene [Presence] in Respiratory system specimen by Sequencing | LOINC | TRUE |  | 0.850 | 0 |
| 723476 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.850 | 321,360 |
| 3041008 | Bicarbonate [Moles/volume] standard in Arterial cord blood | LOINC | TRUE | mmol/L | 0.850 | 0 |
| 3037749 | Bicarbonate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.849 | 41,200 |
| 3040637 | Bicarbonate [Moles/volume] standard in Venous cord blood | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 1761323 | Chloride [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 21491192 | ABCD1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.848 | 0 |
| 44816885 | Collagen crosslinked C-telopeptide [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 0.848 | 0 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.847 | 0 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.847 | 17,080 |
| 3041392 | Hydrogen ion [Moles/volume] in Mixed venous blood | LOINC | TRUE | nmol/L | 0.846 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.846 | 487,640 |
| 3039628 | Collagen crosslinked C-telopeptide [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.845 | 0 |
| 1259870 | ABCG2 gene.p.Q141K [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.843 | 0 |
| 715272 | SARS-CoV-2 (COVID-19) N gene [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.842 | 38,660 |
| 43055558 | PM-SCL-75 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.842 | 0 |
| 3034254 | C reactive protein [Quintile] in Serum or Plasma by High sensitivity method | LOINC | TRUE |  | 0.840 | 5,440 |
| 723465 | SARS-CoV-2 (COVID-19) S gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.840 | 0 |
| 40762274 | C reactive protein [Mass/volume] in Cerebral spinal fluid by High sensitivity method | LOINC | TRUE | mg/L | 0.837 | 0 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.836 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.835 | 0 |
| 40759840 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.834 | 0 |
| 1092194 | Hemoglobin [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.834 | 0 |
| 3044942 | Collagen crosslinked N-telopeptide [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.834 | 4,680 |
| 3035173 | Hydrogen ion [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 3051341 | MCH [Entitic mass] in Cord blood | LOINC | TRUE | pg | 0.831 | 11,720 |
| 3016293 | Bicarbonate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.831 | 32,866,510 |
| 3041679 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.831 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.829 | 534,400 |
| 3009744 | MCHC [Entitic Mass/volume] in Red Blood Cells by Automated count | LOINC | TRUE | g/L | 0.829 | 210,549,670 |
| 3001745 | CBS gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.828 | 3,440 |
| 43534055 | UGT2B15 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.827 | 0 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.827 | 8,090 |
| 3043932 | GPC3 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.826 | 0 |
| 3051314 | MCHC [Entitic Mass/volume] in Red Blood Cells from Cord blood | LOINC | TRUE | g/L | 0.825 | 1,350 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.823 | 109,190 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3041019 | GBA gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.822 | 3,480 |
| 3965594 | SARS-CoV-2 Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.821 | 0 |
| 1988594 | MET gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.821 | 0 |
| 646465 | Collagen crosslinked C-telopeptide [Measurement] in Urine | LOINC | FALSE |  | 0.819 | 0 |
| 757677 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.818 | 6,690 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 3012030 | MCH [Entitic mass] by Automated count | LOINC | TRUE | pg | 0.814 | 223,843,360 |
| 42529059 | PM-SCL-100 IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.810 | 0 |
| 40762531 | MCH [Entitic substance] | LOINC | TRUE | fmol | 0.810 | 71,840 |
| 21494114 | PM-SCL-100 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.810 | 1,950 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.809 | 0 |
| 37172253 | Collagen N-telopeptide fragments mass concentration in serum | SNOMED | TRUE |  | 0.807 | 0 |
| 21494115 | PM-SCL-75 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.806 | 0 |
| 646665 | PM-SCL extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.803 | 0 |
| 37170326 | Bicarbonate molar concentration in arterial blood | SNOMED | TRUE |  | 0.800 | 0 |
| 36033656 | SARS-CoV-2 (COVID-19) RNA [Presence] in Oropharyngeal wash by NAA with probe detection | LOINC | TRUE |  | 0.800 | 0 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.800 | 27,120 |
| 757678 | SARS-CoV-2 (COVID-19) N gene [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.797 | 0 |
| 3965194 | SARS-CoV-2 (COVID-19) RNA [Presence] in Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.791 | 0 |
| 3051950 | MCV [Entitic mean volume] in Cord blood | LOINC | TRUE | fL | 0.790 | 5,060 |
| 3049858 | Reticulocyte mean volume [Entitic volume] in Reticulocytes | LOINC | TRUE | fL | 0.788 | 17,080 |
| 3039385 | Mean sphered cell volume [Entitic volume] in Red Blood Cells | LOINC | TRUE | fL | 0.788 | 0 |
| 37169101 | Erythrocytes MCV (mean corpuscular volume) in blood | SNOMED | TRUE |  | 0.779 | 0 |
| 40765004 | MCH [Entitic mass] in Fetus by Automated count | LOINC | TRUE | pg | 0.776 | 0 |
| 36032319 | Chromium and cobalt panel [Mass/volume] - Synovial fluid | LOINC | TRUE |  | 0.775 | 0 |
| 3018148 | Heavy metals panel - Blood | LOINC | TRUE |  | 0.773 | 1,430 |
| 37393851 | MCV - Mean corpuscular volume | SNOMED | TRUE |  | 0.768 | 10,899,750 |
| 40765003 | MCV [Entitic mean volume] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | fL | 0.766 | 4,570 |
| 37393850 | MCHC - Mean corpuscular haemoglobin concentration | SNOMED | TRUE |  | 0.763 | 0 |
| 40765007 | MCHC [Entitic Mass/volume] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | g/L | 0.760 | 0 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.756 | 409,190 |
| 40483572 | Measurement of bicarbonate in venous blood specimen | SNOMED | TRUE |  | 0.735 | 0 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.735 | 0 |
| 4315792 | pH measurement, venous | SNOMED | TRUE |  | 0.723 | 959,590 |
| 3040291 | Chromium panel - Urine | LOINC | TRUE |  | 0.723 | 0 |
| 40492414 | Measurement of blood gases in mixed venous blood specimen | SNOMED | TRUE |  | 0.708 | 225,280 |
| 3030238 | pH of Mixed venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.698 | 84,960 |
| 36659886 | Heavy metals panel - Nail | LOINC | TRUE |  | 0.696 | 0 |
| 46284142 | Whole blood chromium concentration measurement | SNOMED | TRUE |  | 0.688 | 0 |
| 3005962 | Chromium [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.686 | 0 |
| 3025577 | Chromium [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.684 | 8,720 |
| 46284143 | Whole blood cobalt concentration measurement | SNOMED | TRUE |  | 0.684 | 0 |
| 40480934 | Measurement of cobalt in blood specimen | SNOMED | TRUE |  | 0.681 | 0 |
| 3017324 | Toxicology panel - Blood | LOINC | TRUE |  | 0.678 | 4,180 |
| 3032651 | Heavy metals panel - Hair | LOINC | TRUE |  | 0.661 | 0 |
| 3004752 | Heavy metals panel - Urine | LOINC | TRUE |  | 0.649 | 0 |
| 37399732 | Whole blood titanium concentration | SNOMED | TRUE |  | 0.641 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 748 | -abcg2 |  |  | 3128 | 3023 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | ABCG2 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method |
| 749 | -hcgbsuh |  |  | 2317 | 410 | 87% | name | 100 |  |  | N[841] |  |  |  |  |  | Choriogonadotropin.beta subunit/Choriogonadotropin [Ratio] in Serum or Plasma |
| 750 | -inabcv19 |  |  | 803 | 592 | 100% | name | 100 |  |  |  |  |  |  |  |  | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory specimen by NAA with probe detection |
| 751 | -paksucv19 |  |  | 675 | 582 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) [Presence] in Respiratory specimen |
| 752 | -poccv19 |  |  | 10089 | 7106 | 100% | name | 100 |  |  | N[6323];A[200] | POS 2%, NEG 97% |  |  |  |  | SARS-CoV-2 (COVID-19) [Presence] in Respiratory specimen |
| 753 | -rajcv19 |  |  | 1207 | 846 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | SARS-CoV-2 (COVID-19) [Presence] in Respiratory specimen |
| 754 | ab-ahco3 | mmol/l | mmol/l | 102790 | 19657 | 91% | name+unit+values | 0 | [20, 22, 23.2, 24.2, 25, 26, 27.2, 29, 31.9] | AF[21,28] AM[21,28] MF[21,28] MM[21,28] | A[26374] |  |  |  | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 755 | ab-ahco3 |  |  | 9743 | 2320 | 9% | name | 99.83 |  | AF[22,26] AM[22,26] | A[5438] |  |  |  | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 756 | ab-hco3-st | mmol/l | mmol/l | 287123 | 25032 | 100% | name+unit+values | 0 | [20.6, 22, 23, 24, 25, 25, 26, 27, 29] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | N[132881];A[9404];L[49790];H[86779] |  |  |  | Arterial blood | Stability | Standard bicarbonate [Moles/volume] in Arterial blood |
| 757 | ab-shco3 | mmol/l | mmol/l | 51290 | 11084 | 99% | name+unit+values | 0 | [21.5, 23, 24, 24.8, 25.4, 26.1, 26.9, 27.9, 29.6] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | A[20974];L[1513];H[4798] |  |  |  | Arterial blood |  | Standard bicarbonate [Moles/volume] in Arterial blood |
| 758 | ap-hco3st | mmol/l | mmol/l | 750 | 327 | 100% | name+unit+values | 0 | [20, 22, 23, 24, 25, 25, 26, 27, 28] |  | A[333] |  |  |  |  |  | Standard bicarbonate [Moles/volume] in Arterial plasma |
| 759 | b-crco |  |  | 3713 | 1767 | 100% | name | 100 |  |  | N[764] |  |  |  | Blood |  | Chromium and Cobalt panel - Blood |
| 760 | b-crcoti |  |  | 1360 | 604 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Chromium and Cobalt and Titanium panel - Blood |
| 761 | b-hkrp | % | % | 1281 | 200 | 99% | name+unit+values | 0 | [35.4, 37.8, 39.4, 40.5, 41.5, 42.6, 43.7, 45, 46.8] | AF[35,46] AM[39,50] | N[1004];L[206] |  |  |  | Blood |  | Hematocrit [Volume Fraction] in Blood |
| 762 | b-qr-crp | mg/l | mg/l | 1925 | 790 | 51% | name+unit+values | 0 | [7, 10, 13, 17, 23, 33, 46, 64, 90] |  | H[29] |  |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 763 | b-qr-crp |  |  | 1846 | 816 | 49% | name+values | 78.87 | [9, 11, 13, 17, 24, 32, 45, 64, 90] |  |  | ABOVE <1%, BELOW 77% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 764 | cb-ahco3 | mmol/l | mmol/l | 17652 | 6079 | 94% | name+unit+values | 0 | [19.1, 21.1, 22.7, 24, 25, 26.2, 27.5, 29.2, 32.2] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | A[7706];L[981];H[1249] |  |  |  | Capillary blood |  | Bicarbonate [Moles/volume] in Capillary blood |
| 765 | cb-ahco3 |  |  | 1082 | 776 | 6% | name+values | 79.39 | [19.3, 22, 23.8, 25.1, 26, 27, 28.2, 29.8, 32.8] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | N[57];A[168];L[29];H[56] |  |  |  | Capillary blood |  | Bicarbonate [Moles/volume] in Capillary blood |
| 766 | cb-hco3-st | mmol/l | mmol/l | 72302 | 16520 | 99% | name+unit+values | 0 | [21, 22.4, 23.3, 24, 25, 25.7, 26.5, 27.7, 29.7] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | N[3424];A[33734];L[687];H[1685] |  |  |  | Capillary blood | Stability | Standard bicarbonate [Moles/volume] in Capillary blood |
| 767 | cb-shco3 | mmol/l | mmol/l | 2960 | 823 | 99% | name+unit+values | 0 | [20, 22, 23, 24, 25, 26, 27, 28.2, 31] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | A[1713];L[12];H[62] |  |  |  | Capillary blood |  | Standard bicarbonate [Moles/volume] in Capillary blood |
| 768 | cp-crp | mg/l | mg/l | 2412 | 889 | 75% | name+unit+values | 0 | [6, 9.4, 14, 19, 27, 38, 52, 72, 108] | AF[0,10] AM[0,10] | N[540];A[1872] |  |  | C-reaktiivinen proteiini |  |  | C reactive protein [Mass/volume] in Capillary plasma |
| 769 | cp-crp |  |  | 820 | 543 | 25% | name | 100 |  | AF[0,10] AM[0,10] | N[773];A[47] | ABOVE 5%, BELOW 90% |  | C-reaktiivinen proteiini |  |  | C reactive protein [Mass/volume] in Capillary plasma |
| 770 | cp-crp-hy | mg/l | mg/l | 12184 | 4233 | 76% | name+unit+values | 0 | [3.4, 6, 9, 13, 18, 26, 38, 58, 92] | AF[,5] AM[,5] MF[,5] MM[,10] | A[8842] |  |  |  |  |  | C reactive protein [Mass/volume] in Capillary plasma |
| 771 | cp-crp-hy |  |  | 3870 | 2266 | 24% | name | 100 |  | AF[,5] AM[,5] MF[,10] MM[,5] |  | ABOVE 4%, BELOW 94% |  |  |  |  | C reactive protein [Mass/volume] in Capillary plasma |
| 772 | cp-shco3 | mmol/l | mmol/l | 1530 | 917 | 95% | name+unit+values | 0 | [21, 23, 23, 24, 25, 25, 26, 27, 30] | AF[22,26] AM[22,26] | A[612] |  |  |  |  |  | Standard bicarbonate [Moles/volume] in Capillary plasma |
| 773 | e-cmbc3c |  |  | 875 | 783 | 100% | name | 100 |  |  | N[247] | NEG 99% |  |  | Erythrocyte |  | Direct antiglobulin test.C3c specific reagent [Presence] on Red Blood Cells |
| 774 | e-cmbc3d |  |  | 891 | 797 | 100% | name | 100 |  |  | N[251] | POS 2%, NEG 96% |  |  | Erythrocyte |  | Direct antiglobulin test.C3d specific reagent [Presence] on Red Blood Cells |
| 775 | e-cmbiga |  |  | 902 | 806 | 100% | name | 100 |  |  | N[254] | NEG 98% |  |  | Erythrocyte |  | Direct antiglobulin test.IgA specific reagent [Presence] on Red Blood Cells |
| 776 | e-cmbigg |  |  | 902 | 806 | 100% | name | 100 |  |  | N[254];A[11] | POS 9%, NEG 88% |  |  | Erythrocyte |  | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells |
| 777 | e-cmbigm |  |  | 902 | 806 | 100% | name | 100 |  |  | N[254] | NEG 98% |  |  | Erythrocyte |  | Direct antiglobulin test.IgM specific reagent [Presence] on Red Blood Cells |
| 778 | e-mchcp | g/l | g/l | 1281 | 194 | 99% | name+unit+values | 0 | [315, 319, 322, 324, 327, 329, 333, 336, 340] | AF[320,355] AM[320,355] | N[1004];L[266];H[11] |  |  |  | Erythrocyte |  | MCHC [Mass/volume] in Red Blood Cells |
| 779 | e-mchp | pg | pg | 1279 | 194 | 99% | name+unit+values | 0 | [27.5, 28.5, 28.9, 29.4, 29.8, 30.3, 30.7, 31.3, 32.1] | AF[27,33] AM[27,33] | N[1146];L[92];H[41] |  |  |  | Erythrocyte |  | MCH [Entitic mass] in Red Blood Cells |
| 780 | e-mcvp | fl | fl | 1282 | 194 | 99% | name+unit+values | 0 | [85, 86.9, 88.4, 89.5, 90.6, 92, 93.2, 94.5, 97.2] | AF[82,98] AM[82,98] | N[1126];L[56];H[100] |  |  |  | Erythrocyte |  | MCV [Entitic mean volume] in Red Blood Cells |
| 781 | fp-ctx | ug/l | ug/l | 1474 | 889 | 74% | name+unit+values | 0.34 | [0.09, 0.14, 0.19, 0.25, 0.3, 0.38, 0.48, 0.61, 0.82] | AF[,0.57] | N[283];A[89];H[15] |  |  |  | Fasting plasma |  | Collagen cross-linked C-telopeptide [Mass/volume] in Serum or Plasma --fasting |
| 782 | hcgbvkmom |  | ratio | 22241 | 14861 | 100% | name+unit+values | 5.3 | [0.48, 0.62, 0.74, 0.87, 1.01, 1.18, 1.39, 1.68, 2.19] |  | N[4345] |  |  |  |  |  | Choriogonadotropin.beta subunit free [Multiple of the median] in Serum or Plasma |
| 783 | hct | % | % | 3088 | 568 | 97% | name+unit+values | 0 | [0.34, 0.36, 0.38, 0.39, 0.4, 0.42, 0.43, 0.44, 0.46] | AF[0.35,0.46] AM[0.39,0.5] | A[715] |  |  |  |  |  | Hematocrit [Volume Fraction] in Blood |
| 784 | hgb | g/l | g/l | 3107 | 564 | 100% | name+unit+values | 0 | [114, 122, 128, 131, 135, 139, 144, 148, 155] | AF[117,155] AM[134,167] | A[723] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 785 | hoi-crp-pi |  |  | 3689 | 1511 | 100% | name+values | 39.12 | [7, 9, 13, 17, 24, 33, 46, 63, 99] |  |  | ABOVE <1%, BELOW 38% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 786 | hoicrp |  |  | 3458 | 2394 | 94% | name+values | 45.26 | [7, 9, 12, 17, 23, 32, 43, 61, 95] |  |  | ABOVE <1%, BELOW 41% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 787 | mb-ahco3 | mmol/l | mmol/l | 2772 | 161 | 96% | name+unit+values | 0 | [20.5, 22.1, 23, 23.7, 24.5, 25.1, 25.8, 26.5, 27.7] | AF[22,27] AM[22,27] | A[388] |  |  |  |  |  | Bicarbonate [Moles/volume] in Mixed venous blood |
| 788 | mb-hco3-st | mmol/l | mmol/l | 973 | 265 | 100% | name+unit+values | 0 | [19, 21, 22, 23, 23, 24, 25, 25, 27] |  | N[473] |  |  |  |  | Stability | Standard bicarbonate [Moles/volume] in Mixed venous blood |
| 789 | mb-phhco3 |  |  | 1010 | 240 | 100% | name | 100 |  |  |  |  |  |  |  |  | pH and Bicarbonate panel - Mixed venous blood |
| 790 | np-pikcv19 |  |  | 4239 | 3248 | 100% | name | 100 |  |  | A[91] | POS 1%, NEG 90% |  |  |  |  | SARS-CoV-2 (COVID-19) [Presence] in Nasopharynx |
| 791 | oma-crp-pi |  |  | 2049 | 1055 | 100% | name+values | 37.77 | [8, 11, 14, 18, 26, 34, 47, 70, 104] | AF[0,10] AM[0,10] | N[89];H[67] | ABOVE 1%, BELOW 35% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 792 | oma-crp-pika |  |  | 1928 | 1025 | 99% | name+values | 31.64 | [8, 10, 14, 19, 26, 37, 49, 66, 95] | AF[0,10] AM[0,10] | N[168];H[190] | ABOVE 1%, BELOW 30% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 793 | p-hbcfdn |  |  | 3484 | 2816 | 100% | name | 100 |  |  | N[2732] |  |  |  | Plasma |  |  |
| 794 | p-hs-crp | mg/l | mg/l | 1316 | 502 | 95% | name+unit+values | 0 | [0.3, 0.5, 0.7, 1, 1.3, 1.8, 2.55, 3.8, 6.2] | AF[0,3] AM[0,3] | A[287];H[54] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 795 | pm-scl100 |  |  | 2199 | 1857 | 100% | name | 100 |  |  | N[53];A[13] | POS 2%, NEG 97% |  |  |  |  | PM-Scl 100 Ab [Presence] in Serum |
| 796 | pm-scl75 |  |  | 2197 | 1857 | 100% | name | 100 |  |  | N[52];A[13] | POS 3%, NEG 96% |  |  |  |  | PM-Scl 75 Ab [Presence] in Serum |
| 797 | s-hcgbv | ug/l | ug/l | 3404 | 2622 | 82% | name+unit+values | 0.06 | [23, 32.8, 41.4, 49.1, 58, 68, 80, 99, 128.4] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 798 | s-hcgbv |  |  | 762 | 708 | 18% | name+values | 9.32 | [26.5, 34.6, 42.5, 49.7, 57.7, 66, 79.4, 95.3, 122] |  |  | BELOW 1% |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 799 | s-hcgbv/d | ug/l | ug/l | 19832 | 12675 | 99% | name+unit+values | 0 | [22.5, 30.9, 38.3, 45.8, 54.3, 64.3, 76.9, 93.3, 124] |  | N[4634] |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 800 | s-hcgbvtr | ug/l | ug/l | 1332 | 1081 | 100% | name+unit+values | 0 | [21, 30, 39, 47, 57, 69, 83, 102, 134] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 801 | s-hcrp | mg/l | mg/l | 6473 | 5098 | 52% | name+unit+values | 0 | [0.5, 0.7, 1, 1.4, 1.8, 2.3, 3.1, 4.4, 7.3] | AF[,3] | H[1975] |  |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 802 | s-hcrp |  |  | 5999 | 4767 | 48% | name | 100 |  | AF[,3] AM[,3] MF[,3] |  | ABOVE <1%, BELOW 99% |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 803 | s-hs-crp | mg/l | mg/l | 8813 | 3829 | 94% | name+unit+values | 0.05 | [0.31, 0.5, 0.73, 1, 1.38, 1.93, 2.79, 4.47, 8.13] | AF[0.05,3] AM[0.05,2.5] | N[1986];A[1035];H[1555] |  |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 804 | s-hs-crp |  |  | 537 | 384 | 6% | name+values | 75.98 | [0.3, 0.5, 0.81, 1.04, 1.4, 1.79, 2.79, 4.35, 9.6] | AF[0.05,3] AM[0.05,2.5] | N[38];A[46] | ABOVE 1%, BELOW 71% |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 805 | s-ucrp | mg/l | mg/l | 3231 | 1928 | 88% | name+unit+values | 0 | [0.4, 0.6, 1, 1.4, 1.9, 2.8, 4.2, 6.4, 10] | AF[,3] | A[1278] |  |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 806 | thc50 |  |  | 507 | 22 | 100% | name | 100 |  |  |  | POS 5%, NEG 95% |  |  |  |  | Cannabinoids [Presence] in Urine |
| 807 | ts-cc |  |  | 635 | 543 | 100% | name | 100 |  |  | N[280] |  |  |  | Tissue |  |  |
| 808 | vb-ahco3 | mmol/l | mmol/l | 37306 | 10128 | 95% | name+unit+values | 0 | [20.9, 22.8, 24, 25, 25.8, 26.5, 27.3, 28.5, 30.1] | AF[22,29] AM[22,29] MF[22,29] MM[22,29] | N[12];A[13738] |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 809 | vb-ahco3 |  |  | 1866 | 1118 | 5% | name | 97.48 |  | AF[22,29] AM[22,29] MM[22,29] |  |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 810 | vb-hco3-st | mmol/l | mmol/l | 113481 | 23569 | 100% | name+unit+values | 0 | [20, 21, 22, 23, 24, 25, 25, 26, 28] | AF[24,28] AM[24,28] MF[22,26] MM[22,26] | N[31054];A[20874];L[32479];LL[32];H[7405];HH[82] |  |  |  | Venous blood | Stability | Standard bicarbonate [Moles/volume] in Venous blood |
| 811 | vb-shco3 | mmol/l | mmol/l | 21009 | 6901 | 99% | name+unit+values | 0 | [20.3, 22.1, 23.2, 24.1, 24.8, 25.5, 26.3, 27.4, 29.1] | AF[24,28] AM[24,28] MF[24,28] MM[24,28] | A[7243];L[2626];H[1158];HH[140] |  |  |  | Venous blood |  | Standard bicarbonate [Moles/volume] in Venous blood |
| 812 | vp-shco3 | mmol/l | mmol/l | 7449 | 1371 | 99% | name+unit+values | 0 | [19, 21, 22, 23, 23, 24, 25, 26, 28] | AM[24,28] | A[4429] |  |  |  |  |  | Standard bicarbonate [Moles/volume] in Venous plasma |
| 813 | zb-ahco3 | mmol/l | mmol/l | 4383 | 605 | 80% | name+unit+values | 0 | [22, 23.2, 24, 25, 26, 27, 28, 29, 31] | AF[22,29] AM[22,29] | A[1177] |  |  |  | Central blood |  | Bicarbonate [Moles/volume] in Central venous blood |
| 814 | zb-ahco3 |  |  | 1065 | 142 | 20% | name | 100 |  |  |  |  |  |  | Central blood |  | Bicarbonate [Moles/volume] in Central venous blood |

