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
Here is group 1019.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 24,831,800 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 1,240,060 |
| 3025817 | Bicarbonate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 1.000 | 275,350 |
| 3018954 | Choriogonadotropin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 18,414,760 |
| 40758990 | Choriogonadotropin.beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 150,100 |
| 3005785 | Creatine kinase.MB [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 8,158,990 |
| 3033236 | Creatine kinase.MB [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 12,645,080 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 1.000 | 545,330 |
| 3018738 | Hemoglobin F/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 990,390 |
| 3004376 | Choriogonadotropin [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 23,990 |
| 3015040 | Creatine kinase.BB/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 1.000 | 8,830 |
| 3008558 | Creatine kinase.MM/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 1.000 | 5,890 |
| 3042596 | Human coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,730 |
| 3019145 | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.991 | 53,260 |
| 1091714 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.984 | 0 |
| 3011325 | HIV 1+2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.975 | 6,461,530 |
| 3019284 | Hepatitis B virus surface Ag [Presence] in Serum | LOINC | TRUE |  | 0.970 | 13,563,770 |
| 3011473 | Hemoglobin.gastrointestinal [Presence] in Stool --3rd specimen | LOINC | TRUE |  | 0.970 | 5,801,040 |
| 3020277 | Hemoglobin F1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.969 | 0 |
| 3024622 | Hemoglobin.gastrointestinal [Presence] in Stool --2nd specimen | LOINC | TRUE |  | 0.967 | 5,044,910 |
| 3017143 | Hepatitis C virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.966 | 11,539,260 |
| 3035962 | HIV 1+2 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.965 | 1,444,800 |
| 3011996 | Choriogonadotropin.beta subunit [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.958 | 604,090 |
| 3011465 | Choriogonadotropin.beta subunit free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.958 | 17,610 |
| 3038136 | Choriogonadotropin.beta subunit [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.955 | 602,210 |
| 3008714 | Choriogonadotropin [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.953 | 205,500 |
| 40760007 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.952 | 6,811,540 |
| 3019497 | Choriogonadotropin.beta subunit free [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.951 | 2,860 |
| 3034979 | HIV 1+2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.950 | 0 |
| 3041008 | Bicarbonate [Moles/volume] standard in Arterial cord blood | LOINC | TRUE | mmol/L | 0.949 | 0 |
| 3039234 | HIV 1+2 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.948 | 0 |
| 42529209 | Creatine kinase.MB [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.947 | 957,450 |
| 36304988 | Human coronavirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 3019510 | Hepatitis B virus surface Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.947 | 5,099,370 |
| 3013801 | Hepatitis C virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.947 | 5,576,950 |
| 3053246 | HIV 1+O+2 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.946 | 1,447,250 |
| 1091333 | Human coronavirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 3012471 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.945 | 8,500,280 |
| 3016311 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.944 | 829,190 |
| 3029790 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.942 | 756,270 |
| 3008105 | Epstein Barr virus capsid IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 867,410 |
| 3012732 | Epstein Barr virus nuclear IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.941 | 0 |
| 649335 | Creatine kinase.MB [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.940 | 0 |
| 3006538 | Bicarbonate [Moles/volume] standard in Mixed venous blood | LOINC | TRUE | mmol/L | 0.940 | 0 |
| 36303746 | Microscopic observation [Identifier] in Bone marrow by Giemsa stain | LOINC | TRUE |  | 0.940 | 0 |
| 3014837 | Microscopic observation [Identifier] in Bone marrow by Wright Giemsa stain | LOINC | TRUE |  | 0.938 | 46,710 |
| 3007628 | Bicarbonate [Moles/volume] standard in Venous blood | LOINC | TRUE | mmol/L | 0.938 | 1,034,110 |
| 3013906 | HIV 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.937 | 676,320 |
| 3014218 | Bicarbonate [Moles/volume] standard in Arterial blood | LOINC | TRUE | mmol/L | 0.937 | 3,062,860 |
| 3027227 | Creatine kinase.BB/Creatine kinase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.937 | 81,190 |
| 3043871 | Choriogonadotropin.intact [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.934 | 0 |
| 3032557 | Hemoglobin.gastrointestinal [Presence] in Specimen --2nd specimen | LOINC | TRUE |  | 0.933 | 0 |
| 3017809 | Bicarbonate [Moles/volume] in Arterial cord blood | LOINC | TRUE | mmol/L | 0.933 | 584,490 |
| 3017675 | HIV 1 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.932 | 274,610 |
| 3027299 | Hemoglobin.gastrointestinal [Presence] in Stool --4th specimen | LOINC | TRUE |  | 0.932 | 53,680 |
| 40765160 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 720,310 |
| 36303355 | Human coronavirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3004490 | Bicarbonate [Moles/volume] standard in Capillary blood | LOINC | TRUE | mmol/L | 0.929 | 0 |
| 3017979 | Hepatitis C virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.928 | 254,950 |
| 3048252 | Creatine kinase.MiMi/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.927 | 0 |
| 647911 | Choriogonadotropin.beta subunit free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.927 | 0 |
| 3007220 | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.926 | 25,107,120 |
| 21492860 | Hemoglobin.gastrointestinal [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.926 | 3,160 |
| 3017797 | Hepatitis B virus surface Ab [Presence] in Serum | LOINC | TRUE |  | 0.925 | 2,521,900 |
| 3041642 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 714,800 |
| 3032287 | HIV 1+2 Ab [Presence] in Specimen | LOINC | TRUE |  | 0.925 | 69,100 |
| 40758988 | Choriogonadotropin.beta subunit free [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.925 | 0 |
| 645803 | Choriogonadotropin.beta subunit [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.924 | 0 |
| 3016913 | Creatine kinase.MM [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.923 | 10,080 |
| 3042208 | Human coronavirus RNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.923 | 31,410 |
| 3029071 | Hemoglobin F/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.923 | 18,170 |
| 3041870 | Hepatitis C virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.923 | 332,110 |
| 37021050 | Human coronavirus RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.922 | 7,490 |
| 40763320 | Human coronavirus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 3027833 | Creatine kinase.MM/Creatine kinase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.921 | 79,840 |
| 3040359 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 720,260 |
| 3005720 | Hemoglobin.gastrointestinal [Presence] in Stool --6th specimen | LOINC | TRUE |  | 0.919 | 0 |
| 40759612 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay --3rd specimen | LOINC | TRUE |  | 0.919 | 135,560 |
| 40759611 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay --2nd specimen | LOINC | TRUE |  | 0.919 | 135,490 |
| 1002102 | Choriogonadotropin.intact+Beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.919 | 0 |
| 3024867 | Hemoglobin F/Hemoglobin.total in Blood from Newborn | LOINC | TRUE | % | 0.919 | 0 |
| 3028134 | Hemoglobin.gastrointestinal [Presence] in Stool --5th specimen | LOINC | TRUE |  | 0.918 | 0 |
| 3027352 | Epstein Barr virus nuclear IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.917 | 0 |
| 3023293 | Hemoglobin.gastrointestinal [Presence] in Stool --7th specimen | LOINC | TRUE |  | 0.917 | 0 |
| 3048929 | Epstein Barr virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.917 | 72,210 |
| 1469504 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --3rd specimen | LOINC | TRUE | ug/L | 0.916 | 0 |
| 3015235 | Bicarbonate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.916 | 953,280 |
| 3033106 | HIV 1 p24 Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 0 |
| 3025556 | Hemoglobin.gastrointestinal [Presence] in Stool --8th specimen | LOINC | TRUE |  | 0.915 | 0 |
| 36659666 | Hemoglobin panel - Blood by HPLC | LOINC | TRUE |  | 0.915 | 0 |
| 3019209 | Epstein Barr virus capsid IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.914 | 29,500 |
| 1470053 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --2nd specimen | LOINC | TRUE | ug/L | 0.911 | 0 |
| 3040890 | HIV 1 p24 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.910 | 1,020 |
| 3020647 | HIV 1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.910 | 110,020 |
| 3048150 | Creatine kinase.MB [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 2,250 |
| 3015531 | Creatine kinase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.909 | 0 |
| 3024098 | Hemoglobin.gastrointestinal [Presence] in Stool --1st specimen | LOINC | TRUE |  | 0.908 | 7,808,600 |
| 40768325 | Hepatitis B virus surface Ag [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.908 | 36,640 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.908 | 11,072,790 |
| 3021849 | Epstein Barr virus nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.908 | 31,380 |
| 3006585 | Epstein Barr virus capsid IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.907 | 823,320 |
| 3028734 | HIV 1 p24 Ag [Presence] in Serum | LOINC | TRUE |  | 0.907 | 648,660 |
| 21493421 | Microscopic observation [Identifier] in Bone marrow by Toluidine blue O stain | LOINC | TRUE |  | 0.907 | 0 |
| 21492990 | Choriogonadotropin [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.907 | 1,240 |
| 648393 | HIV 1+2 Ab+HIV1 p24 Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.905 | 0 |
| 40758989 | Choriogonadotropin.beta subunit [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.905 | 12,870 |
| 3040400 | Epstein Barr virus capsid IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.905 | 2,200 |
| 3002861 | Epstein Barr virus early IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.905 | 47,160 |
| 3030170 | Creatine kinase [Mass/volume] in Blood | LOINC | TRUE |  | 0.905 | 0 |
| 36660550 | Hepatitis B virus surface Ag [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.904 | 0 |
| 3006576 | Bicarbonate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.904 | 9,677,810 |
| 43055396 | Creatine kinase.MM/Creatine kinase.total [Pure catalytic fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.904 | 0 |
| 3045564 | Choriogonadotropin.intact [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.903 | 0 |
| 1616317 | Hemoglobin [Mass/volume] in Capillary blood by Oximetry | LOINC | TRUE | g/L | 0.903 | 0 |
| 3965683 | Creatine kinase.MB [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3045405 | Hemoglobin F/Hemoglobin.total in Blood by Electrophoresis | LOINC | TRUE | % | 0.902 | 108,140 |
| 1616794 | Bicarbonate [Moles/volume] in Central venous blood | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3040637 | Bicarbonate [Moles/volume] standard in Venous cord blood | LOINC | TRUE | mmol/L | 0.901 | 0 |
| 43055399 | Creatine kinase.BB/Creatine kinase.total [Pure catalytic fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.899 | 0 |
| 3009417 | Choriogonadotropin.beta subunit [Presence] in Urine | LOINC | TRUE |  | 0.898 | 1,099,750 |
| 36304954 | Microscopic observation [Identifier] in Bone marrow by Gram stain | LOINC | TRUE |  | 0.898 | 0 |
| 43055007 | Hepatitis C virus Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.897 | 13,340 |
| 3051274 | Microscopic observation [Identifier] in Bone marrow by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.896 | 0 |
| 3018650 | Bicarbonate [Moles/volume] in Venous cord blood | LOINC | TRUE | mmol/L | 0.895 | 105,290 |
| 3018883 | Hepatitis C virus 100-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.895 | 0 |
| 36659788 | Hepatitis C virus Ab [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.894 | 29,280 |
| 3025884 | Choriogonadotropin.alpha subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.893 | 0 |
| 649586 | Hepatitis B virus surface Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.893 | 0 |
| 3042397 | Hepatitis B virus surface Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.893 | 24,450 |
| 3006453 | Hepatitis B virus surface Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 1,970,780 |
| 46234931 | Hepatitis B virus surface Ag [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.893 | 0 |
| 3014635 | Creatine Kinase.macromolecular type 2/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.892 | 54,110 |
| 648034 | Choriogonadotropin [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 37208994 | Hepatitis B virus surface antigen presence in serum | SNOMED | TRUE |  | 0.891 | 0 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3037749 | Bicarbonate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.888 | 41,200 |
| 3022659 | Hepatitis C virus c33c Ab [Presence] in Serum | LOINC | TRUE |  | 0.888 | 0 |
| 3002751 | Creatine Kinase.macromolecular type 1/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.888 | 54,250 |
| 3014801 | Hepatitis C virus 22-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.887 | 0 |
| 3040849 | Epstein Barr virus early IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.887 | 15,620 |
| 21494565 | Hepatitis C virus core Ab+Ag [Presence] in Serum | LOINC | TRUE |  | 0.887 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 40761014 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay --1st specimen | LOINC | TRUE |  | 0.885 | 1,413,640 |
| 3018663 | Hemoglobin F/Hemoglobin.total in Amniotic fluid | LOINC | TRUE | % | 0.884 | 0 |
| 3002302 | Hepatitis C virus Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.884 | 261,620 |
| 3011668 | Microscopic observation [Identifier] in Bone marrow by Myeloperoxidase stain | LOINC | TRUE |  | 0.883 | 2,850 |
| 3007339 | Hemoglobin H/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.883 | 0 |
| 3016070 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.882 | 42,220 |
| 36303378 | Microscopic observation [Identifier] in Bone marrow by Acid fast stain | LOINC | TRUE |  | 0.882 | 0 |
| 3016251 | Hemoglobin.gastrointestinal [Presence] in Stool | LOINC | TRUE |  | 0.881 | 11,360,700 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 21493422 | Microscopic observation [Identifier] in Bone marrow by Oil red O stain | LOINC | TRUE |  | 0.879 | 0 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.879 | 765,260 |
| 648986 | Creatine kinase.MM [Enzymatic activity/volume] in DBS | LOINC | FALSE |  | 0.878 | 0 |
| 40761554 | Hemoglobin.gastrointestinal.lower [Mass/volume] in Stool by Immunoassay | LOINC | TRUE | ug/L | 0.878 | 389,550 |
| 1617100 | Bicarbonate [Moles/volume] standard in Central venous blood | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 42868453 | Bicarbonate [Moles/volume] standard in Plasma | LOINC | TRUE | mmol/L | 0.876 | 0 |
| 3010164 | Choriogonadotropin.beta subunit [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.874 | 60,790 |
| 3011372 | Choriogonadotropin.beta subunit free [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.872 | 0 |
| 3007150 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.871 | 82,850 |
| 3002719 | Hemoglobin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.871 | 2,338,500 |
| 3006044 | Creatine kinase.total/Creatine kinase.MB [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.869 | 268,020 |
| 3048863 | Creatine kinase.MB/Creatine kinase.total [Ratio] in Serum or Plasma | LOINC | TRUE | % | 0.869 | 91,670 |
| 42869619 | Hemoglobin F/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.869 | 0 |
| 3040832 | Hemoglobin G/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.867 | 0 |
| 3025909 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma by calculation | LOINC | TRUE | % | 0.865 | 2,001,260 |
| 3015760 | Choriogonadotropin [Presence] in Body fluid | LOINC | TRUE |  | 0.864 | 5,250 |
| 3003191 | Choriogonadotropin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 3,894,180 |
| 3045854 | Choriogonadotropin [Multiple of the median] in Amniotic fluid | LOINC | TRUE | 1 | 0.863 | 0 |
| 37208988 | Haemoglobin presence in urine | SNOMED | TRUE |  | 0.863 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3018171 | Choriogonadotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.859 | 8,059,370 |
| 3023511 | Choriogonadotropin [Units/volume] in Urine | LOINC | TRUE | [iU]/L | 0.859 | 54,630 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 1989578 | Choriogonadotropin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.858 | 0 |
| 3031166 | Choriogonadotropin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.857 | 12,330 |
| 21493420 | Microscopic observation [Identifier] in Bone marrow by Acetate esterase stain | LOINC | TRUE |  | 0.852 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 1092073 | Hemoglobin.gastrointestinal.lower [Presence] in Stool | LOINC | TRUE |  | 0.851 | 0 |
| 1761323 | Chloride [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3046071 | Choriogonadotropin.intact+Beta subunit [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.847 | 977,420 |
| 3041392 | Hydrogen ion [Moles/volume] in Mixed venous blood | LOINC | TRUE | nmol/L | 0.846 | 0 |
| 3018543 | Iron.microscopic observation [Identifier] in Bone marrow by Potassium ferrocyanide stain | LOINC | TRUE |  | 0.846 | 13,090 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.842 | 45,060 |
| 36659964 | Hemoglobin HPLC and electrophoresis panel - Blood | LOINC | TRUE |  | 0.841 | 0 |
| 3030282 | Creatine kinase.total/Creatine kinase.MB [Enzymatic activity ratio] in Blood | LOINC | TRUE | 1 | 0.837 | 0 |
| 1092194 | Hemoglobin [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.834 | 0 |
| 3041217 | Hepatitis C virus Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.833 | 3,210 |
| 3035173 | Hydrogen ion [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.829 | 534,400 |
| 3016293 | Bicarbonate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.823 | 32,866,510 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.813 | 39,235,080 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.807 | 0 |
| 3041041 | Hemoglobin [Mass/volume] in Cord blood | LOINC | TRUE | g/L | 0.802 | 2,080 |
| 37170326 | Bicarbonate molar concentration in arterial blood | SNOMED | TRUE |  | 0.800 | 0 |
| 3019108 | Free Hemoglobin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.800 | 0 |
| 3029704 | Hydrogen ion [Moles/volume] in Arterial cord blood | LOINC | TRUE | nmol/L | 0.798 | 0 |
| 3016650 | Hepatitis A virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.797 | 637,090 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.797 | 754,820 |
| 3032868 | Hemoglobin electrophoresis panel in Blood | LOINC | TRUE |  | 0.795 | 48,250 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.788 | 83,500 |
| 3030267 | Hemoglobin [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.769 | 604,640 |
| 3031412 | Hemoglobin.other/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.751 | 76,800 |
| 3031973 | Hemoglobin A/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.751 | 37,940 |
| 2212388 | Hemoglobin fractionation and quantitation; chromatography (eg, A2, S, C, and/or F) | CPT4 | TRUE |  | 0.747 | 5,186,380 |
| 3049862 | Hemoglobin pattern [Interpretation] in Blood by HPLC | LOINC | TRUE |  | 0.743 | 5,330 |
| 3001643 | Hemoglobin and Hematocrit panel - Blood | LOINC | TRUE |  | 0.737 | 9,436,140 |
| 1989112 | Hemoglobinopathy panel | LOINC | TRUE |  | 0.735 | 0 |
| 3011470 | Myoglobin [Presence] in Urine | LOINC | TRUE |  | 0.728 | 6,480 |
| 43533989 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free DNA | LOINC | TRUE |  | 0.727 | 11,590 |
| 46235339 | Cell-free DNA.fetal/Cell-free DNA.total in Plasma cell-free DNA by Dosage of chromosome-specific cfDNA Narrative | LOINC | TRUE |  | 0.723 | 17,100 |
| 1988680 | Cell-free DNA.donor/Cell-free DNA.total in Plasma cell-free DNA --post cardiac transplant | LOINC | TRUE | % | 0.721 | 0 |
| 1989610 | Cell-free DNA.donor/Cell-free DNA.total in Plasma cell-free DNA --post lung transplant | LOINC | TRUE | % | 0.719 | 0 |
| 3966008 | Cell-free DNA.donor/Cell-free DNA.total in Blood by Sequencing --post transplant | LOINC | TRUE | % | 0.710 | 0 |
| 46235338 | Cell-free DNA.fetal/Cell-free DNA.total in Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | % | 0.706 | 86,190 |
| 1989582 | Cell-free DNA.donor/Cell-free DNA.total in Plasma cell-free DNA --post kidney transplant | LOINC | TRUE | % | 0.706 | 0 |
| 46236730 | Fetal RhD antigen in Plasma cell-free DNA by MS.MALDI-TOF | LOINC | TRUE |  | 0.705 | 0 |
| 1617363 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.687 | 0 |
| 37020081 | Noninvasive prenatal fetal aneuploidy and microdeletion panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.685 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 763 | -hcgbsuh | % | % | 349 | 86 | 13% | name+unit+values | 0 | [2, 3.5, 5.1, 7.3, 10.1, 13.7, 18, 34.3, 53.8] |  | N[105] |  |  |  |  |  | Choriogonadotropin.beta subunit.free/Choriogonadotropin [Ratio] in Serum or Plasma |
| 764 | -hcgbsuh |  |  | 2317 | 410 | 87% | name | 100 |  |  | N[841] |  |  |  |  |  | Choriogonadotropin.beta subunit.free/Choriogonadotropin [Ratio] in Serum or Plasma |
| 765 | ab-ahco3vt |  |  | 160 | 109 | 64% | name+values | 1.25 | [18.8, 20.9, 21.9, 23.1, 23.8, 24.6, 25.4, 26.8, 29.2] |  | A[49] |  |  |  | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 766 | ab-hco3-st | mmol/l | mmol/l | 287123 | 25032 | 100% | name+unit+values | 0 | [20.6, 22, 23, 24, 25, 25, 26, 27, 29] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | N[132881];A[9404];L[49790];H[86779] |  |  |  | Arterial blood | Stability | Standard bicarbonate [Moles/volume] in Arterial blood |
| 767 | ab-hco3-st |  |  | 295 | 255 | 0% | name | 100 |  |  | N[100] |  |  |  | Arterial blood | Stability | Standard bicarbonate [Moles/volume] in Arterial blood |
| 768 | ab-shco3 | mmol/l | mmol/l | 51290 | 11084 | 99% | name+unit+values | 0 | [21.5, 23, 24, 24.8, 25.4, 26.1, 26.9, 27.9, 29.6] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | A[20974];L[1513];H[4798] |  |  |  | Arterial blood |  | Standard bicarbonate [Moles/volume] in Arterial blood |
| 769 | ab-shco3 |  |  | 260 | 197 | 1% | name+values | 69.23 | [19.4, 22.2, 23.5, 24.6, 25.3, 26, 27, 28.8, 31.6] | AF[22,26] AM[22,26] | A[9];L[13];H[31] |  |  |  | Arterial blood |  | Standard bicarbonate [Moles/volume] in Arterial blood |
| 770 | ap-shco3 | mmol/l | mmol/l | 192 | 141 | 83% | name+unit+values | 0 | [21, 23, 24, 24, 25, 26, 26, 27, 29] |  | A[81] |  |  |  |  |  | Standard bicarbonate [Moles/volume] in Arterial plasma |
| 771 | b-ckmbmv |  |  | 265 | 155 | 100% | name+values | 34.34 | [1.1, 1.2, 1.3, 1.5, 1.7, 1.9, 2.1, 3, 4.5] |  | A[18] | BELOW 34% |  |  | Blood |  | Creatine kinase.MB [Mass/volume] in Blood |
| 772 | b-hb-hoi |  |  | 230 | 94 | 100% | name+values | 3.91 | [104, 112, 118, 123, 127, 132, 136, 143, 149] |  |  |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 773 | b-hb-poc |  |  | 106 | 68 | 80% | name+values | 0.94 | [109, 115, 121, 126, 128, 131, 135, 137, 145] |  |  |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 774 | b-hb-pt | g/l | g/l | 651 | 540 | 80% | name+unit+values | 0 | [100, 115, 122, 129, 134, 139, 144, 149, 155] | AF[117,155] AM[134,167] | N[274];A[228] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 775 | b-hb-pt |  |  | 166 | 136 | 20% | name+values | 5.42 | [102, 109, 120, 127, 134, 138, 144, 152, 161] | AF[117,155] AM[134,167] | N[86];A[60] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 776 | b-hbfvol |  |  | 156 | 146 | 91% | name | 100 |  |  | N[75] | BELOW 94% |  |  | Blood |  | Hemoglobin F/Hemoglobin.total in Blood |
| 777 | b-hbhoi | g/l | g/l | 496 | 377 | 88% | name+unit+values | 0 | [98, 111, 120, 125, 130, 136, 144, 151, 159] |  | A[205] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 778 | b-hbhplc |  |  | 323 | 314 | 100% | name | 100 |  |  | N[75] |  |  |  | Blood |  | Hemoglobin fractionation panel - Blood by HPLC |
| 779 | bm-bpvalm |  |  | 146 | 87 | 100% | name | 100 |  |  | N[60] |  |  |  | Bone marrow |  | Microscopic observation [Identifier] in Bone marrow by Light microscopy |
| 780 | cb-hb-v |  |  | 312 | 233 | 100% | name+values | 0 | [96, 108, 116, 122, 130, 135, 139, 146, 153] |  | A[127] |  |  |  | Capillary blood | Free or unconjugated | Hemoglobin [Mass/volume] in Capillary blood |
| 781 | cb-hco3-st | mmol/l | mmol/l | 72302 | 16520 | 99% | name+unit+values | 0 | [21, 22.4, 23.3, 24, 25, 25.7, 26.5, 27.7, 29.7] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | N[3424];A[33734];L[687];H[1685] |  |  |  | Capillary blood | Stability | Standard bicarbonate [Moles/volume] in Capillary blood |
| 782 | cb-hco3-st |  |  | 402 | 352 | 1% | name | 100 |  | AF[22,26] | N[22];A[7] |  |  |  | Capillary blood | Stability | Standard bicarbonate [Moles/volume] in Capillary blood |
| 783 | cp-hco3st | mmol/l | mmol/l | 453 | 219 | 97% | name+unit+values | 0 | [20, 21, 22, 23, 23, 23, 24, 25, 26] |  | A[173] |  |  |  |  |  | Standard bicarbonate [Moles/volume] in Capillary plasma |
| 784 | f-hb-hum |  |  | 457 | 157 | 100% | name | 100 |  |  | A[202] | NEG 55% |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool by Immunoassay |
| 785 | f-hb-o2 |  |  | 146 | 130 | 100% | name | 100 |  |  | A[26] | POS 18%, NEG 82% |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool --2nd specimen |
| 786 | f-hb-o3 |  |  | 125 | 113 | 100% | name | 100 |  |  | A[31] | NEG 73% |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool --3rd specimen |
| 787 | f-hhb-ox3 |  |  | 141 | 127 | 100% | name | 100 |  |  |  |  |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool by Immunoassay |
| 788 | hbsag-o/ko |  |  | 156 | 132 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatitis B virus surface Ag [Presence] in Serum or Plasma |
| 789 | hbsag-o/lä |  |  | 130 | 117 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatitis B virus surface Ag [Presence] in Serum or Plasma |
| 790 | hcov |  |  | 102 | 72 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus RNA [Presence] in Specimen by NAA with probe detection |
| 791 | hcvab-o/ko |  |  | 157 | 134 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatitis C virus Ab [Presence] in Serum or Plasma |
| 792 | hcvab-o/lä |  |  | 108 | 100 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatitis C virus Ab [Presence] in Serum or Plasma |
| 793 | hivagab/ko |  |  | 159 | 135 | 100% | name | 100 |  |  |  |  |  |  |  |  | HIV 1+2 Ab and HIV 1 p24 Ag [Presence] in Serum or Plasma |
| 794 | hivagab/lä |  |  | 132 | 119 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | HIV 1+2 Ab and HIV 1 p24 Ag [Presence] in Serum or Plasma |
| 795 | mb-ahco3 | mmol/l | mmol/l | 2772 | 161 | 96% | name+unit+values | 0 | [20.5, 22.1, 23, 23.7, 24.5, 25.1, 25.8, 26.5, 27.7] | AF[22,27] AM[22,27] | A[388] |  |  |  |  |  | Bicarbonate [Moles/volume] in Mixed venous blood |
| 796 | mb-ahco3 |  |  | 122 | 45 | 4% | name | 100 |  | AF[22,27] AM[22,27] |  |  |  |  |  |  | Bicarbonate [Moles/volume] in Mixed venous blood |
| 797 | p-ckmbm | ug/l | ug/l | 372 | 292 | 98% | name+unit+values | 0 | [1, 2, 2, 3, 3, 4, 5, 6, 9] |  | A[94] |  |  |  | Plasma |  | Creatine kinase.MB [Mass/volume] in Serum or Plasma |
| 798 | p-hbcfdna |  |  | 340 | 244 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Cell free DNA in Plasma |
| 799 | s-ck-bb |  |  | 266 | 148 | 78% | name | 94.36 |  |  | N[76] | BELOW 89% |  |  | Serum |  | Creatine kinase.BB/Creatine kinase.total in Serum or Plasma |
| 800 | s-ck-mm | % | % | 114 | 105 | 34% | name+unit+values | 0 | [91, 95, 96, 97, 98, 98, 99, 99, 100] |  | N[33] |  |  |  | Serum |  | Creatine kinase.MM/Creatine kinase.total in Serum or Plasma |
| 801 | s-ck-mm | u/l | u/l | 172 | 163 | 51% | name+unit+values | 0 | [56, 76, 108, 140, 201, 277, 361, 446, 641] |  | N[33];A[10] |  |  |  | Serum |  | Creatine kinase.MM [Enzymatic activity/volume] in Serum or Plasma |
| 802 | s-ebvabmo |  |  | 433 | 399 | 100% | name | 100 |  |  | A[59] | POS 14%, NEG 78% |  |  | Serum |  | Epstein Barr virus IgM Ab [Presence] in Serum or Plasma |
| 803 | s-hcg-b/d | ug/l | ug/l | 205 | 199 | 81% | name+unit+values | 0 | [6.98, 9.24, 12.19, 13.99, 16.62, 19.82, 23.52, 27.81, 38.22] |  | N[75] |  |  |  | Serum |  | Choriogonadotropin.beta subunit [Mass/volume] in Serum or Plasma |
| 804 | s-hcgbsuh |  |  | 101 | 38 | 92% | name | 100 |  |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit.free/Choriogonadotropin [Ratio] in Serum or Plasma |
| 805 | s-hcgbv/d | ug/l | ug/l | 19832 | 12675 | 99% | name+unit+values | 0 | [22.5, 30.9, 38.3, 45.8, 54.3, 64.3, 76.9, 93.3, 124] |  | N[4634] |  |  |  | Serum |  | Choriogonadotropin.beta subunit.free [Mass/volume] in Serum or Plasma |
| 806 | s-hcgbv/d |  |  | 125 | 119 | 1% | name | 100 |  |  | N[19] | BELOW 20% |  |  | Serum |  | Choriogonadotropin.beta subunit.free [Mass/volume] in Serum or Plasma |
| 807 | s-hcgxmom | mom | mom | 478 | 453 | 100% | name+unit+values | 0 | [0.45, 0.59, 0.71, 0.83, 1, 1.18, 1.38, 1.73, 2.16] |  |  |  |  |  | Serum |  | Choriogonadotropin [Multiple of the median] in Serum or Plasma |
| 808 | s-hcvabjt |  |  | 124 | 112 | 100% | name | 100 |  |  | A[14] | POS 13% |  |  | Serum |  | Hepatitis C virus Ab [Presence] in Serum or Plasma |
| 809 | s-hivab+tod |  |  | 172 | 128 | 100% | name | 100 |  |  | N[87] | NEG 100% |  |  | Serum |  | HIV 1+2 Ab [Presence] in Serum or Plasma |
| 810 | u-hb-dec |  |  | 152 | 150 | 100% | name+values | 0 | [1035, 1048, 1065, 1082, 1117, 1183, 1369, 1697, 1914] |  |  |  |  |  | Urine |  | Hemoglobin in Urine |
| 811 | u-hcgo-lb |  |  | 122 | 102 | 100% | name | 100 |  |  | A[12] | POS 10%, NEG 90% |  |  | Urine |  | Choriogonadotropin [Presence] in Urine |
| 812 | ua-hco3-st | mmol/l | mmol/l | 360 | 353 | 100% | name+unit+values | 0 | [16, 17, 18, 19, 20, 20, 21, 22, 23] |  | N[62] |  |  |  | Umbilical artery blood | Stability | Standard bicarbonate [Moles/volume] in Arterial cord blood |
| 813 | vb-ahco3vt | mmol/l | mmol/l | 354 | 236 | 46% | name+unit+values | 0 | [21.2, 22.5, 23.5, 24.3, 25, 25.7, 26.6, 27.8, 29.4] |  | N[36];A[94] |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 814 | vb-ahco3vt |  |  | 409 | 302 | 54% | name+values | 0.73 | [21.5, 23.1, 23.8, 24.7, 25.3, 26, 26.7, 27.8, 29.1] |  | A[77] |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 815 | vb-hco3-st | mmol/l | mmol/l | 113481 | 23569 | 100% | name+unit+values | 0 | [20, 21, 22, 23, 24, 25, 25, 26, 28] | AF[24,28] AM[24,28] MF[22,26] MM[22,26] | N[31054];A[20874];L[32479];LL[32];H[7405];HH[82] |  |  |  | Venous blood | Stability | Standard bicarbonate [Moles/volume] in Venous blood |
| 816 | vb-hco3-st |  |  | 363 | 327 | 0% | name | 100 |  | AF[24,28] AM[24,28] | N[135];A[16] |  |  |  | Venous blood | Stability | Standard bicarbonate [Moles/volume] in Venous blood |
| 817 | vb-hco3-vt |  |  | 185 | 146 | 100% | name+values | 0 | [21.6, 22.8, 23.9, 24.7, 25.3, 26.4, 26.9, 28.3, 29.9] |  |  |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 818 | vb-shco3 | mmol/l | mmol/l | 21009 | 6901 | 99% | name+unit+values | 0 | [20.3, 22.1, 23.2, 24.1, 24.8, 25.5, 26.3, 27.4, 29.1] | AF[24,28] AM[24,28] MF[24,28] MM[24,28] | A[7243];L[2626];H[1158];HH[140] |  |  |  | Venous blood |  | Standard bicarbonate [Moles/volume] in Venous blood |
| 819 | vb-shco3 |  |  | 193 | 142 | 1% | name+values | 38.86 | [19, 21.3, 22.7, 23.8, 24.8, 25.4, 26.8, 29.8, 31.5] | AF[24,28] AM[24,28] | A[58];L[22] |  |  |  | Venous blood |  | Standard bicarbonate [Moles/volume] in Venous blood |
| 820 | vp-hco3st | mmol/l | mmol/l | 123 | 45 | 93% | name+unit | 0 |  |  | A[58] |  |  |  |  |  | Standard bicarbonate [Moles/volume] in Venous plasma |
| 821 | vt-hcvkomb |  |  | 319 | 285 | 100% | name | 100 |  |  | N[94] |  |  |  | Point-of-care test |  | Hepatitis C virus Ab and Ag [Presence] in Blood |

