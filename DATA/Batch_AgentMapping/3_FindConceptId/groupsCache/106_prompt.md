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
Here is group 106.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006923 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 246,945,240 |
| 3012516 | Albumin [Mass/volume] in Urine | LOINC | TRUE | g/L | 1.000 | 18,841,060 |
| 3020682 | Albumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 1.000 | 547,330 |
| 3003191 | Choriogonadotropin [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 3,894,180 |
| 3018954 | Choriogonadotropin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 18,414,760 |
| 3018171 | Choriogonadotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 1.000 | 8,059,370 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 1.000 | 60,350 |
| 3032068 | Clostridioides difficile toxin A+B [Presence] in Stool | LOINC | TRUE |  | 1.000 | 4,120,010 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 42868767 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 80,210 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3045462 | Protein/Creatinine [Ratio] in Urine | LOINC | TRUE | kg/mol | 1.000 | 225,930 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 42868427 | Trichomonas vaginalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 144,770 |
| 3019497 | Choriogonadotropin.beta subunit free [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.992 | 2,860 |
| 3019145 | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.991 | 53,260 |
| 3051552 | Clostridioides difficile toxin genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.989 | 5,518,630 |
| 3011372 | Choriogonadotropin.beta subunit free [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.986 | 0 |
| 37020466 | Trichomonas vaginalis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.976 | 0 |
| 46236949 | Alanine aminotransferase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.975 | 12,980 |
| 21493466 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.969 | 69,620 |
| 3025892 | Trichomonas vaginalis Ag [Presence] in Genital specimen | LOINC | TRUE |  | 0.967 | 18,720 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3011996 | Choriogonadotropin.beta subunit [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.963 | 604,090 |
| 40758990 | Choriogonadotropin.beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.963 | 150,100 |
| 1469830 | Clostridioides difficile toxin A DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 44816714 | Clostridioides difficile toxin B tcdB gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.963 | 303,690 |
| 40758989 | Choriogonadotropin.beta subunit [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.960 | 12,870 |
| 1469781 | Clostridioides difficile toxin B DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 3023270 | Clostridioides difficile toxin B [Presence] in Stool | LOINC | TRUE |  | 0.958 | 264,680 |
| 3011465 | Choriogonadotropin.beta subunit free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.958 | 17,610 |
| 1469864 | Clostridioides difficile toxin A+B DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 3034485 | Albumin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.957 | 18,042,310 |
| 21493566 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 42529203 | Choriogonadotropin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.949 | 2,180 |
| 3002812 | Albumin/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*3 | 0.947 | 77,890 |
| 40765198 | Trichomonas vaginalis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.947 | 188,060 |
| 46235897 | Albumin/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | g/mol | 0.946 | 0 |
| 3010991 | Clostridioides difficile [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.945 | 0 |
| 3001582 | Protein/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.943 | 6,359,740 |
| 3966351 | Clostridioides difficile DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 37020981 | Trichomonas vaginalis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.937 | 3,310 |
| 3031166 | Choriogonadotropin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.937 | 12,330 |
| 3036988 | Choriogonadotropin.intact [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.936 | 12,210 |
| 3032246 | Trichomonas vaginalis Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.934 | 11,020 |
| 46235106 | Alanine aminotransferase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.933 | 3,050,320 |
| 3038136 | Choriogonadotropin.beta subunit [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.933 | 602,210 |
| 1091847 | Trichomonas vaginalis [Presence] in Specimen | LOINC | TRUE |  | 0.931 | 0 |
| 1761788 | Trichomonas vaginalis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.931 | 0 |
| 3010164 | Choriogonadotropin.beta subunit [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.930 | 60,790 |
| 3038404 | Protein/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | kg/mol | 0.930 | 15,480 |
| 3044936 | Clostridioides difficile toxin A+B [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.929 | 449,910 |
| 21493465 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.929 | 41,580 |
| 649500 | Albumin/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.927 | 0 |
| 647911 | Choriogonadotropin.beta subunit free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.927 | 0 |
| 1175208 | Trichomonas vaginalis DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 40758988 | Choriogonadotropin.beta subunit free [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.925 | 0 |
| 3008960 | Albumin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.923 | 25,290 |
| 3966163 | Shigella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 3004624 | Choriogonadotropin.intact [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.921 | 115,540 |
| 3002091 | Choriogonadotropin [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.921 | 46,860 |
| 649062 | Plesiomonas shigelloides and aeromonas sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.920 | 0 |
| 3027035 | Albumin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.920 | 136,390 |
| 3000819 | Albumin/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.918 | 137,720 |
| 3025307 | Clostridioides difficile toxin A+B [Presence] in Stool by Cytotoxin tissue culture assay | LOINC | TRUE |  | 0.918 | 17,460 |
| 3045342 | Trichomonas vaginalis rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 1,468,660 |
| 1469742 | Trichomonas vaginalis DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 1091690 | Plesiomonas shigelloides DNA [Presence] in Specimen | LOINC | TRUE |  | 0.915 | 0 |
| 3009004 | Clostridioides difficile toxin A [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.914 | 54,420 |
| 37173623 | Albumin mass concentration in urine | SNOMED | TRUE |  | 0.909 | 0 |
| 3004998 | Trichomonas vaginalis Ag [Presence] in Genital specimen by Immunoassay | LOINC | TRUE |  | 0.909 | 2,270 |
| 1002102 | Choriogonadotropin.intact+Beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.908 | 0 |
| 3052018 | Alanine aminotransferase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.908 | 0 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3005755 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by With P-5'-P | LOINC | TRUE | U/L | 0.907 | 5,494,120 |
| 21492990 | Choriogonadotropin [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.907 | 1,240 |
| 1091171 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool | LOINC | TRUE |  | 0.906 | 0 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3050449 | Albumin [Mass/time] in Urine collected for unspecified duration | LOINC | TRUE |  | 0.905 | 108,160 |
| 3048762 | Shigella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 87,540 |
| 3046743 | Choriogonadotropin [Presence] in Control Serum | LOINC | TRUE |  | 0.904 | 0 |
| 645803 | Choriogonadotropin.beta subunit [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.903 | 0 |
| 3013721 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.903 | 244,847,400 |
| 1617136 | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.902 | 0 |
| 1092427 | Trichomonas vaginalis DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 648716 | Choriogonadotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3009417 | Choriogonadotropin.beta subunit [Presence] in Urine | LOINC | TRUE |  | 0.898 | 1,099,750 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.898 | 0 |
| 3022826 | Microalbumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.897 | 527,850 |
| 3011149 | Choriogonadotropin.beta subunit [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.896 | 560,590 |
| 37020653 | Trichomonas vaginalis DNA [Presence] in Vaginal fluid by Probe | LOINC | TRUE |  | 0.895 | 0 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3046198 | Clostridioides difficile toxin B [Presence] in Stool by Cytotoxin tissue culture assay | LOINC | TRUE |  | 0.894 | 34,040 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.894 | 192,550 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 40764128 | Clostridioides difficile DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.892 | 13,720 |
| 3037791 | Protein/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.892 | 161,310 |
| 1469633 | Shigella species+EIEC DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 648034 | Choriogonadotropin [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 3023155 | Clostridioides difficile [Presence] in Stool by Aerobe culture | LOINC | TRUE |  | 0.891 | 29,070 |
| 3007473 | Trichomonas vaginalis Ag [Presence] in Genital specimen by Immunofluorescence | LOINC | TRUE |  | 0.891 | 0 |
| 3005901 | Choriogonadotropin.beta subunit free [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.891 | 0 |
| 3004536 | Choriogonadotropin [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.890 | 1,610 |
| 21492991 | Choriogonadotropin [Presence] in Serum by Rapid immunoassay | LOINC | TRUE |  | 0.890 | 0 |
| 3047204 | Trichomonas vaginalis [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.890 | 81,010 |
| 3019056 | Alanine aminotransferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.890 | 20,710 |
| 3038624 | Choriogonadotropin.tumor marker [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.889 | 33,120 |
| 3032057 | Clostridioides difficile [Presence] in Stool | LOINC | TRUE |  | 0.888 | 64,100 |
| 3046071 | Choriogonadotropin.intact+Beta subunit [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.887 | 977,420 |
| 3004376 | Choriogonadotropin [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.887 | 23,990 |
| 3037641 | Choriogonadotropin [Units/volume] in Body fluid | LOINC | TRUE | [iU]/L | 0.885 | 134,890 |
| 1469822 | Escherichia coli shiga-like toxin DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.885 | 0 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 647267 | Clostridioides difficile toxin A+B [Measurement] in Stool | LOINC | FALSE |  | 0.884 | 0 |
| 3019257 | Choriogonadotropin.beta subunit [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.884 | 35,470 |
| 3000784 | Alanine aminotransferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.884 | 6,111,260 |
| 1616933 | Salmonella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.884 | 0 |
| 3023191 | Choriogonadotropin.alpha subunit [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 0 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3008392 | Creatinine/Protein [Mass Ratio] in Urine | LOINC | TRUE |  | 0.884 | 64,610 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 645672 | Alanine aminotransferase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.883 | 0 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.882 | 61,170 |
| 3966738 | Aeromonas hydrophila DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 36304170 | Clostridioides difficile BI-NAP1-027 strain DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.881 | 154,290 |
| 37173201 | Albumin/creatinine mass concentration ratio in urine | SNOMED | TRUE |  | 0.880 | 0 |
| 3042983 | Choriogonadotropin.beta subunit free [Multiple of the median] in Amniotic fluid | LOINC | TRUE | 1 | 0.878 | 0 |
| 40758434 | Fungus [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.878 | 48,660 |
| 3031357 | Vibrio parahaemolyticus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 3027388 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by No addition of P-5'-P | LOINC | TRUE | U/L | 0.878 | 3,425,910 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.878 | 15,852,820 |
| 646827 | Protein/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.877 | 0 |
| 36303984 | Clostridium botulinum [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.877 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.876 | 880,220 |
| 3014506 | Trichomonas vaginalis [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.876 | 5,610 |
| 40763957 | Albumin [Mass/volume] in Urine from Fetus | LOINC | TRUE | mg/L | 0.876 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3015760 | Choriogonadotropin [Presence] in Body fluid | LOINC | TRUE |  | 0.871 | 5,250 |
| 3033268 | Albumin [Mass/time] in Urine collected for unspecified duration --supine | LOINC | TRUE |  | 0.871 | 0 |
| 3043871 | Choriogonadotropin.intact [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.871 | 0 |
| 3035595 | Trichomonas vaginalis [Presence] in Urethra by Wet preparation | LOINC | TRUE |  | 0.870 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 1091634 | Fungus [Presence] in Specimen | LOINC | TRUE |  | 0.869 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 3034835 | Trichomonas vaginalis [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.866 | 25,230 |
| 40763732 | Protein/Creatinine [Mass Ratio] in 12 hour Urine | LOINC | TRUE | /10*3 | 0.864 | 26,180 |
| 3008512 | Albumin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.864 | 111,620 |
| 3002000 | Albumin [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.863 | 20,960 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3000837 | Albumin/Creatinine [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.863 | 19,700 |
| 4108431 | Albumin/creatinine ratio measurement | SNOMED | TRUE |  | 0.861 | 2,174,500 |
| 37173249 | Protein/creatinine mass concentration ratio in urine | SNOMED | TRUE |  | 0.861 | 0 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3023511 | Choriogonadotropin [Units/volume] in Urine | LOINC | TRUE | [iU]/L | 0.859 | 54,630 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.858 | 118,510 |
| 1989578 | Choriogonadotropin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.858 | 0 |
| 3000955 | Protein/Creatinine [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.857 | 110,860 |
| 40764159 | Escherichia coli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.856 | 231,800 |
| 40764162 | Pseudomonas aeruginosa DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.856 | 17,060 |
| 3038276 | Urea/Creatinine [Ratio] in Urine | LOINC | TRUE | mol/kg | 0.855 | 4,370 |
| 3046121 | Yeast.hyphae [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.854 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.851 | 1,355,120 |
| 37172388 | Albumin mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.850 | 0 |
| 1761492 | Campylobacter sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.850 | 0 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.847 | 544,340 |
| 646199 | Trichomonas vaginalis Ag [Measurement] in Genital specimen | LOINC | FALSE |  | 0.846 | 0 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.844 | 2,453,870 |
| 46235279 | Trichomonas vaginalis [Presence] in Specimen by Gram stain | LOINC | TRUE |  | 0.841 | 0 |
| 42529410 | Plesiomonas shigelloides [Presence] in Stool by Culture | LOINC | TRUE |  | 0.841 | 0 |
| 3047178 | Yeast [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.835 | 93,320 |
| 1091271 | Trichomonas vaginalis rRNA [Presence] in Specimen | LOINC | TRUE |  | 0.835 | 0 |
| 1091400 | Fungus [Presence] in Tissue by KOH preparation | LOINC | TRUE |  | 0.831 | 0 |
| 3046905 | Bacteria [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.829 | 1,030 |
| 36304847 | Helicobacter pylori [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.825 | 0 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.825 | 29,610 |
| 3018097 | Albumin [Mass/time] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/(24.h) | 0.822 | 20,000 |
| 3013754 | Clostridioides difficile [Presence] in Stool by Agglutination | LOINC | TRUE |  | 0.820 | 27,050 |
| 3006284 | Serpulina hyodysenteria [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.820 | 0 |
| 46236875 | Albumin [Mass/volume] by Electrophoresis in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.812 | 0 |
| 3028897 | Trichomonas sp [Presence] in Urine by Light microscopy | LOINC | TRUE |  | 0.811 | 2,941,920 |
| 4045646 | Clostridium difficile culture | SNOMED | TRUE |  | 0.806 | 13,360 |
| 36659872 | Clostridioides difficile toxin and BI-NAP1-027 strain DNA panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.805 | 7,670 |
| 40758433 | Fungus [Presence] in Sputum by KOH preparation | LOINC | TRUE |  | 0.803 | 55,230 |
| 37020440 | Trichomonas vaginalis [Presence] in Genital specimen by Light microscopy | LOINC | TRUE |  | 0.802 | 0 |
| 40758447 | Fungus [Presence] in Bronchial specimen by KOH preparation | LOINC | TRUE |  | 0.798 | 24,540 |
| 40758432 | Fungus [Presence] in Skin by KOH preparation | LOINC | TRUE |  | 0.797 | 0 |
| 3050675 | Wet mount panel - Vaginal fluid | LOINC | TRUE |  | 0.795 | 4,990 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.790 | 15,520 |
| 1176102 | Trichomonas vaginalis [Presence] in Vaginal fluid by Light microscopy | LOINC | TRUE |  | 0.788 | 0 |
| 42868608 | Yeast.hyphae [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.786 | 0 |
| 3022184 | Cyclospora cayetanensis [Presence] in Specimen | LOINC | TRUE |  | 0.784 | 3,540 |
| 4327663 | Clostridium difficile toxin assay | SNOMED | TRUE |  | 0.782 | 32,270 |
| 4133765 | Clostridium difficile toxin detection | SNOMED | TRUE |  | 0.774 | 7,340 |
| 3045665 | Trichomonas vaginalis [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.773 | 0 |
| 4047059 | Clostridium difficile toxin A assay | SNOMED | TRUE |  | 0.765 | 0 |
| 3051608 | Shigella sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.764 | 0 |
| 3042736 | Bacteria [Presence] in Specimen | LOINC | TRUE |  | 0.762 | 0 |
| 4304972 | Clostridium difficile toxin A AND B assay | SNOMED | TRUE |  | 0.759 | 0 |
| 37021285 | Candida sp and Gardnerella vaginalis and Trichomonas vaginalis DNA panel - Vaginal fluid by Probe | LOINC | TRUE |  | 0.748 | 0 |
| 4005673 | Clostridium difficile toxin B assay | SNOMED | TRUE |  | 0.747 | 0 |
| 1091817 | Yersinia enterocolitica DNA [Presence] in Specimen | LOINC | TRUE |  | 0.740 | 0 |
| 3032857 | Shigella dysenteriae Ag [Presence] in Isolate | LOINC | TRUE |  | 0.740 | 0 |
| 3025093 | Yeast [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.738 | 24,710 |
| 3009949 | Aeromonas salmonicida [Presence] in Specimen | LOINC | TRUE |  | 0.737 | 0 |
| 1091428 | Vibrio cholerae DNA [Presence] in Specimen | LOINC | TRUE |  | 0.736 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4764 | -sienna |  |  | 1334 | 1250 | 100% | name | 100 |  |  | N[27];A[52] | NEG 42% | -Sieni, natiivivalmiste |  |  |  | Fungi [Presence] in Specimen by Wet preparation |
| 4765 | -trvaag |  |  | 774 | 696 | 100% | name | 100 |  |  | N[134];A[10] | POS 2%, NEG 92% | -Trichomonas vaginalis, antigeeni |  |  |  | Trichomonas vaginalis Ag [Presence] in Specimen |
| 4766 | -trvanho |  |  | 960 | 817 | 100% | name | 100 |  |  | N[225] | NEG 93% | -Trichomonas vaginalis, nukleiinihappo (kval) |  |  |  | Trichomonas vaginalis DNA [Presence] in Specimen by NAA with probe detection |
| 4767 | albumiininjakreatiininsuhde(virtsa) | mg/mmol | mg/mmol | 693 | 440 | 60% | name+unit+values | 0 | [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 1, 1.6, 4.1] | AF[0,2.3] AM[0,2.3] | N[591];A[102] |  |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 4768 | albumiininjakreatiniininsuhde |  |  | 797 | 533 | 67% | name | 100 |  | AF[0,2.3] AM[0,2.3] | N[483] | BELOW 26% |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 4769 | clostridiumdifficile,toksiinigeeni,nukleiinihappo |  |  | 850 | 640 | 100% | name | 100 |  |  | N[16];A[91] | NEG 56% |  |  |  |  | Clostridioides difficile toxin gene [Presence] in Stool by NAA with probe detection |
| 4770 | clostridiumdifficile,toksiinigeeni,nukleiinihappo(kval),␤ulosteesta |  |  | 627 | 458 | 100% | name | 100 |  |  | A[65] | POS 10%, NEG 89% |  |  |  |  | Clostridioides difficile toxin gene [Presence] in Stool by NAA with probe detection |
| 4771 | cu-alb-mi | ug/min | ug/min | 7267 | 3631 | 80% | name+unit+values | 0 | [2, 3, 5, 7, 12, 22, 45.3, 98, 247.6] | AF[,20] AM[,20] | N[789];A[2757];H[234] |  | cU-Albumiini, mikroalbuminuria |  | Collected urine | Micro | Albumin [Mass/time] in Timed Urine |
| 4772 | cu-alb-mi |  |  | 1840 | 1256 | 20% | name | 100 |  | AF[,20] AM[,20] | N[187] | BELOW 62% | cU-Albumiini, mikroalbuminuria |  | Collected urine | Micro | Albumin [Mass/time] in Timed Urine |
| 4773 | f-clditox |  |  | 1085 | 902 | 100% | name | 100 |  |  | N[9];A[29] | NEG 7% | F -Clostridium difficile -toksiini |  | Feces |  | Clostridioides difficile toxin A+B [Presence] in Stool |
| 4774 | f-cldivi |  |  | 1848 | 1539 | 100% | name | 100 |  |  | N[19];A[71] | NEG 9% | F -Clostridium difficile, viljely |  | Feces |  | Clostridioides difficile [Presence] in Stool by Organism specific culture |
| 4775 | f-cldivit |  |  | 992 | 791 | 100% | name | 100 |  |  | N[114];A[68] | NEG 15% | F -Clostridium difficile, viljely ja toksiinin osoittaminen |  | Feces |  | Clostridioides difficile culture and toxin panel - Stool |
| 4776 | f-cldtnho |  |  | 58410 | 34926 | 100% | name | 100 |  |  | N[8027];A[3482] | POS 10%, NEG 78% | F -Clostridium difficile, toksiinigeeni, nukleiinihappo (kval); F -Clostridioides difficile, nukleiinihappo (kval) |  | Feces |  | Clostridioides difficile toxin gene [Presence] in Stool by NAA with probe detection |
| 4777 | f-clostridiumdifficile,toksiinigeeni,nukleiinihappo(kval) |  |  | 597 | 499 | 100% | name | 100 |  |  | N[116];A[63] | POS 10%, NEG 77% |  |  | Feces |  | Clostridioides difficile toxin gene [Presence] in Stool by NAA with probe detection |
| 4778 | f-plesiomonasshigelloidesnukl.haponos. |  |  | 607 | 473 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Feces |  | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection |
| 4779 | f-plesnho |  |  | 3800 | 2908 | 100% | name | 100 |  |  | N[179];A[6] | NEG 98% | F -Plesiomonas shigelloides, nukleiinihappo (kval) |  | Feces |  | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection |
| 4780 | f-tricna |  |  | 552 | 464 | 100% | name | 100 |  |  | N[256] | NEG 98% | F -Trichomonas, natiivivalmiste |  | Feces |  | Trichomonas sp [Presence] in Stool by Wet preparation |
| 4781 | fl-trihina |  |  | 1691 | 1161 | 100% | name | 98.58 |  |  | N[998];A[37] |  | Fl-Trichomonas ja hiiva, natiivivalmiste |  | Vaginal discharge |  | Trichomonas and Yeast panel - Vaginal fluid by Wet preparation |
| 4782 | koriongonadotropiini | u/l | u/l | 593 | 300 | 45% | name+unit+values | 0 | [1.5, 3.4, 16, 65, 183, 391, 1070, 3381, 19820] | AF[0,1] | N[67];A[462] |  |  |  |  |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 4783 | koriongonadotropiini |  |  | 732 | 483 | 55% | name | 100 |  | AF[0,1] | N[82] | BELOW 96% |  |  |  |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 4784 | nu-albkre |  |  | 2493 | 1336 | 85% | name+values | 64.54 | [0.4, 0.5, 0.7, 0.9, 1.2, 1.7, 2.8, 6.2, 19] | AF[,3] AM[,3] | N[1267];A[8];H[248] | BELOW 44% |  | Albumiinin ja kreatiniinin suhde | Night (morning) urine |  | Albumin/Creatinine [Ratio] in Urine |
| 4785 | p-alaniiniaminotransferaasi,paikallisanalytiikka,kuivakemia | u/l | u/l | 647 | 532 | 93% | name+unit+values | 0 | [13, 15, 16, 19, 22, 25, 30, 34, 49] | AF[,35] AM[,50] | N[322];A[9];H[78] |  |  |  | Plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 4786 | p-hcg | iu/l | iu/l | 932 | 406 | 3% | name+unit+values | 0 | [3.6, 10.3, 26.6, 65.5, 184.8, 467.6, 1384, 5083, 14820] | AF[,5] | N[21];A[652] |  | P -Koriongonadotropiini |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 4787 | p-hcg | u/l | u/l | 13836 | 6252 | 44% | name+unit+values | 11.13 | [0, 1.8, 5.4, 25, 103, 348, 1115, 3737, 18600] | AF[0,5] AM[0,5] MF[,1] | N[374];A[3640];H[2020] |  | P -Koriongonadotropiini |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 4788 | p-hcg |  |  | 16479 | 8931 | 53% | name+values | 94.95 | [2, 12, 34, 96, 269, 806, 2791, 7190, 31360] | AF[0,5] AM[0,5] MF[0,5] | N[2063];A[96];H[264] | BELOW 91% | P -Koriongonadotropiini |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 4789 | p-hcg-tot | iu/l | iu/l | 9807 | 4263 | 42% | name+unit+values | 0 | [4.1, 10.3, 31.1, 84.5, 207.8, 494.4, 1176, 3478, 15170] | AF[,5] MF[,5] | N[624];A[3177];H[5333] |  | P -Koriongonadotropiini, totaali |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 4790 | p-hcg-tot |  |  | 13512 | 8283 | 58% | name | 100 |  | AF[,5] MF[,5] | N[8289];H[12] | ABOVE <1%, BELOW 98% | P -Koriongonadotropiini, totaali |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 4791 | p-kalium,paikallisanalytiikka,kuivakemia | mmol/l | mmol/l | 2880 | 1560 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.2, 4.3, 4.4, 4.7] | AF[3.4,4.7] AM[3.4,4.7] | N[1176];A[47];L[161];H[213] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 4792 | p-koriongonadotropiini |  |  | 1169 | 729 | 76% | name | 96.75 |  | AF[0,5] | N[924] | BELOW 96% |  |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 4793 | p-koriongonadotropiini,ihmisen |  |  | 568 | 415 | 62% | name | 100 |  | AF[0,1] | N[165] |  |  |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 4794 | p-kreatiniini,paikallisanalytiikka,kuivakemia | umol/l | umol/l | 1756 | 1026 | 100% | name+unit+values | 0 | [48, 54, 59, 64, 69, 75, 84, 97, 120] | AF[50,90] AM[60,100] | N[813];A[184];L[244];H[269] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4795 | p-kreatiniini,paikallisanalytiikka,kuivakemiap-kreatiniini,paikallisanalytiikka,kuivakemia | umol/l | umol/l | 936 | 482 | 100% | name+unit+values | 0 | [47, 55, 60, 66, 72, 83, 96, 119, 170] |  | L[178];H[276] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4796 | p-natrium,paikallisanalytiikka,kuivakemia | mmol/l | mmol/l | 2848 | 1551 | 100% | name+unit+values | 0 | [134, 137, 139, 140, 141, 142, 143, 144, 145] | AF[137,144] AM[137,144] | N[992];A[124];L[463];H[290] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 4797 | plesiomonasshigelloides |  |  | 1909 | 1542 | 100% | name | 100 |  |  | N[432] | NEG 99% |  |  |  |  | Plesiomonas shigelloides [Presence] in Specimen |
| 4798 | plesnho |  |  | 7819 | 5522 | 100% | name | 100 |  |  | N[248];A[6] | POS <1%, NEG 99% |  | Plesiomonas shigelloides, nukleiinihappo (kval) |  |  | Plesiomonas shigelloides DNA [Presence] in Specimen by NAA with probe detection |
| 4799 | s-hcg | iu/l | iu/l | 2282 | 1179 | 9% | name+unit+values | 0 | [2, 4, 11.1, 40.8, 137, 385, 942, 3009, 13610] | AF[0,5] AM[0,1] | N[168];A[733];H[485] |  | S -Koriongonadotropiini |  | Serum |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 4800 | s-hcg | u/l | u/l | 6048 | 2835 | 24% | name+unit+values | 0.08 | [6, 20.6, 67, 173, 360, 659, 1450, 4172, 16210] | AF[,5] | N[72];A[305];H[967] |  | S -Koriongonadotropiini |  | Serum |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 4801 | s-hcg |  |  | 17084 | 9468 | 67% | name+values | 96.34 | [8.2, 18.4, 41, 113, 308.3, 899, 3196, 10000, 38880] | AF[0,5] AM[0,1] MF[,5] MM[0,1] | N[2809];A[204];H[11] | ABOVE <1%, BELOW 89% | S -Koriongonadotropiini |  | Serum |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 4802 | s-hcg-b-v | pmol/l | pmol/l | 1175 | 464 | 5% | name+unit+values | 1.45 | [1.1, 1.4, 1.9, 3, 5.5, 18, 51.6, 138, 1485] | AF[,2] AM[,2] | N[245];A[392];H[273] |  | S -Koriongonadotropiini-B-alayksikkö, vapaa |  | Serum | Free or unconjugated | Choriogonadotropin.beta subunit.free [Moles/volume] in Serum or Plasma |
| 4803 | s-hcg-b-v | ug/l | ug/l | 18797 | 11787 | 84% | name+unit+values | 0 | [22, 30.4, 38, 45, 53.82, 63.4, 75.84, 93, 123.8] | AF[0,2] AM[0,2] | N[443];A[10] |  | S -Koriongonadotropiini-B-alayksikkö, vapaa |  | Serum | Free or unconjugated | Choriogonadotropin.beta subunit.free [Mass/volume] in Serum or Plasma |
| 4804 | s-hcg-b-v |  |  | 2338 | 655 | 10% | name | 100 |  | AF[,2] AM[,2] | N[674] | BELOW 92% | S -Koriongonadotropiini-B-alayksikkö, vapaa |  | Serum | Free or unconjugated | Choriogonadotropin.beta subunit.free [Mass/volume] in Serum or Plasma |
| 4805 | s-hcg-o |  |  | 11307 | 7397 | 100% | name | 100 |  |  | N[1243];A[173] | POS 5%, NEG 72%, BELOW <1% | S -Koriongonadotropiini (kval) |  | Serum | Qualitative test (also semi-quantitative) | Choriogonadotropin [Presence] in Serum or Plasma |
| 4806 | s-koriongonadotropiini-b-alayksikkö,ihmisen,vapaa | ug/l | ug/l | 630 | 565 | 96% | name+unit+values | 0 | [21, 28, 35, 42, 51, 62, 73, 92, 121] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit.free [Mass/volume] in Serum or Plasma |
| 4807 | s-koriongonadotropiini-b-alayksikkö,vapaa1.trimesterinseula | ug/l | ug/l | 593 | 563 | 100% | name+unit+values | 0 | [21.6, 29.7, 36.8, 43.6, 51.3, 59, 69.8, 89.8, 119.5] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit.free [Mass/volume] in Serum or Plasma |
| 4808 | s-koriongonadotropiini-b-alayksikkö,vapaaxmom,down-seulassa | mom | mom | 526 | 503 | 100% | name+unit+values | 0 | [0.45, 0.56, 0.69, 0.81, 0.97, 1.11, 1.3, 1.53, 2.03] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit.free [Multiple of the median] in Serum or Plasma |
| 4809 | u-alb-mi | mg/l | mg/l | 7488 | 2787 | 71% | name+unit+values | 0 | [3, 4, 5.1, 7, 10.6, 17, 32, 75.2, 290] | AF[,25] AM[,25] | N[1299];A[89] |  |  | Albumiini, mikroalbuminuria | Urine | Micro | Albumin [Mass/volume] in Urine |
| 4810 | u-alb-mi |  |  | 3032 | 1676 | 29% | name | 100 |  | AF[,25] AM[,25] | N[542] | ABOVE <1%, BELOW 96% |  | Albumiini, mikroalbuminuria | Urine | Micro | Albumin [Mass/volume] in Urine |
| 4811 | u-albkre | mg/mmol | mg/mmol | 328695 | 101566 | 59% | name+unit+values | 0.23 | [0.3, 0.5, 0.7, 1, 1.6, 2.7, 5.5, 13.5, 49.7] | AF[0,3] AM[0,3] MF[0,3] MM[0,3] | N[56186];A[90988];H[36846] |  | U -Albumiinin ja kreatiniinin suhde |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 4812 | u-albkre |  |  | 224218 | 86223 | 41% | name | 100 |  | AF[,3] AM[0,3] MF[,3] MM[,3] | N[40212];A[688];H[51] | ABOVE <1%, BELOW 55% | U -Albumiinin ja kreatiniinin suhde |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 4813 | u-albumiini-kreatiniini-suhde,osatutk. |  |  | 716 | 534 | 100% | name+values | 44.97 | [0.3, 0.5, 0.6, 0.8, 1, 1.7, 2.7, 4.9, 19.1] | AF[,3] AM[,3] | N[605];A[111] | BELOW 23% |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 4814 | u-albumiinimikroalbuminuriamg/l(u-albkre) | mg/l | mg/l | 1114 | 762 | 68% | name+unit+values | 0 | [3.7, 4.7, 6.2, 8.3, 11.5, 18.5, 32.5, 72.3, 245.3] |  | N[20];A[412] |  |  |  | Urine |  | Albumin [Mass/volume] in Urine |
| 4815 | u-albumiinimikroalbuminuriamg/l(u-albkre) |  |  | 529 | 445 | 32% | name | 100 |  |  | N[9] | BELOW 96% |  |  | Urine |  | Albumin [Mass/volume] in Urine |
| 4816 | u-albumiininjakreatiniininsuhde | mg/mmol | mg/mmol | 9337 | 6231 | 58% | name+unit+values | 0 | [0.4, 0.5, 0.7, 1, 1.4, 2.2, 3.7, 7.8, 24.5] | AF[,3] AM[,3] | N[285];A[3152];H[7] |  |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 4817 | u-albumiininjakreatiniininsuhde |  |  | 6865 | 5106 | 42% | name | 100 |  | AF[,3] AM[,3] | N[251];A[9] | BELOW 96% |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 4818 | u-albumiininjakreatiniininsuhde(mikroalbumiini) |  |  | 518 | 403 | 96% | name | 100 |  |  | N[117] |  |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 4819 | u-albumiininjakreatiniininsuhde,klooni |  |  | 3513 | 3371 | 100% | name+values | 41.87 | [0.4, 0.5, 0.7, 1, 1.4, 2, 3.2, 5.4, 12.3] | AF[,3] AM[,3] | N[2866];A[634] | BELOW 42% |  |  | Urine |  | Albumin/Creatinine [Ratio] in Urine |
| 4820 | u-hcg-o |  |  | 15372 | 11258 | 100% | name | 99.95 |  |  | N[2127];A[447] | POS 8%, NEG 83% | U -Koriongonadotropiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Choriogonadotropin [Presence] in Urine |
| 4821 | u-prokre | g/mol | g/mol | 1078 | 237 | 26% | name+unit+values | 0.37 | [5, 7, 9, 11, 14, 19, 26.7, 48.1, 143] | AF[0,20] AM[0,20] | N[98];A[181];H[142] |  | U -Proteiinin ja kreatiniinin suhde |  | Urine |  | Protein/Creatinine [Ratio] in Urine |
| 4822 | u-prokre | mg/mmol | mg/mmol | 2295 | 652 | 56% | name+unit+values | 0 | [9, 12, 15, 18, 25, 36, 64, 185, 758] |  | N[686];A[433];H[923] |  | U -Proteiinin ja kreatiniinin suhde |  | Urine |  | Protein/Creatinine [Ratio] in Urine |
| 4823 | u-prokre |  |  | 703 | 254 | 17% | name | 100 |  |  | N[117];A[56] | BELOW 33% | U -Proteiinin ja kreatiniinin suhde |  | Urine |  | Protein/Creatinine [Ratio] in Urine |

