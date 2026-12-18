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
Here is group 1061.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3025839 | Triglyceride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,225,460 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3026101 | Triglyceride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 1.000 | 11,160 |
| 3030136 | 5-Hydroxyindoleacetate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3010375 | cycloSPORINE [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 293,940 |
| 3016616 | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 8,290 |
| 3027880 | Dehydroepiandrosterone (DHEA) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,830 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 72,776,170 |
| 3038864 | risperiDONE [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3044532 | 9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3042010 | Triglyceride [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3009461 | 5-Hydroxyindoleacetate [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 1.000 | 0 |
| 3006433 | Cryptosporidium sp Ag [Presence] in Stool | LOINC | TRUE |  | 1.000 | 75,450 |
| 3001178 | Cryptosporidium sp [Presence] in Stool by Acid fast stain | LOINC | TRUE |  | 1.000 | 18,380 |
| 40758672 | Hydroxychloroquine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3025662 | Manual Differential panel - Blood | LOINC | TRUE |  | 1.000 | 3,594,510 |
| 3022725 | Serotonin [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 1.000 | 6,930 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.970 | 1,518,890 |
| 3005148 | 5-Hydroxyindoleacetate [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.961 | 45,760 |
| 3010801 | 5-Hydroxyindoleacetate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.959 | 0 |
| 3018950 | cycloSPORINE [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.954 | 31,440 |
| 3021106 | 5-Hydroxyindoleacetate [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.951 | 2,670 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.949 | 2,326,960 |
| 3013242 | Cryptosporidium sp Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.949 | 52,660 |
| 3014117 | Lycopene [Moles/volume] in Plasma | LOINC | TRUE | umol/L | 0.948 | 0 |
| 3034207 | Triglyceride [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 0.947 | 17,880 |
| 3042505 | cycloSPORINE [Mass/volume] in Blood --trough | LOINC | TRUE | ug/L | 0.946 | 157,500 |
| 40769111 | Beta hydroxybutyrate [Moles/volume] in Blood by Test strip | LOINC | TRUE | mmol/L | 0.946 | 58,060 |
| 3010612 | cycloSPORINE [Mass/volume] in Serum | LOINC | TRUE |  | 0.944 | 7,920 |
| 3020219 | cycloSPORINE+Metabolites [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.942 | 8,390 |
| 3034361 | Cryptosporidium sp [Presence] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.938 | 0 |
| 3005551 | Serotonin [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.938 | 0 |
| 3003195 | risperiDONE [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.937 | 4,360 |
| 3019038 | Triglyceride [Moles/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mmol/L | 0.937 | 0 |
| 3001002 | Cryptosporidium sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.935 | 0 |
| 3000637 | Triglyceride [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.933 | 9,859,270 |
| 3035085 | Serotonin [Moles/volume] in Plasma | LOINC | TRUE | umol/L | 0.932 | 0 |
| 3040003 | cycloSPORINE [Mass/volume] in Blood --post dose | LOINC | TRUE | ug/L | 0.932 | 0 |
| 3019462 | cycloSPORINE [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.932 | 0 |
| 3023194 | 9-Hydroxyrisperidone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 3,560 |
| 3015884 | Dehydroepiandrosterone sulfate (DHEA-S) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.927 | 1,153,640 |
| 3003985 | Beta hydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.927 | 208,010 |
| 3040767 | Cryptosporidium sp Ag [Presence] in Stool by Immunofluorescence | LOINC | TRUE |  | 0.927 | 10,390 |
| 1092084 | Beta hydroxybutyrate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.926 | 0 |
| 3022192 | Triglyceride [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 122,062,100 |
| 42868350 | 3-Hydroxyisobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.926 | 0 |
| 3002170 | Hydroxychloroquine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.924 | 15,350 |
| 3013480 | cycloSPORINE [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ug/L | 0.924 | 57,870 |
| 40758926 | cycloSPORINE [Mass/volume] in Blood by LC/MS/MS | LOINC | TRUE | ug/L | 0.923 | 18,700 |
| 3038267 | risperiDONE+9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.917 | 0 |
| 46237011 | cycloSPORINE [Mass/volume] in Blood --1 hour post dose | LOINC | TRUE | ug/L | 0.917 | 0 |
| 3022000 | Dehydroepiandrosterone (DHEA) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.917 | 155,610 |
| 1091403 | Cryptosporidium sp DNA [Presence] in Stool | LOINC | TRUE |  | 0.915 | 0 |
| 3023028 | 5-Hydroxyindoleacetate [Mass/volume] in 24 hour Urine | LOINC | TRUE | g/L | 0.913 | 19,900 |
| 3036309 | 5-Hydroxyindoleacetate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.913 | 6,910 |
| 3028848 | Cryptosporidium parvum Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.909 | 0 |
| 40758603 | Dehydroepiandrosterone (DHEA) [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.908 | 0 |
| 3036168 | 5-Hydroxyindoleacetate [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.904 | 2,130 |
| 3019815 | Chloroquine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.902 | 0 |
| 40758658 | Clopenthixol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 3033625 | Serotonin [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.900 | 31,650 |
| 42868436 | Triglyceride [Moles/volume] in Pericardial fluid | LOINC | TRUE | mmol/L | 0.900 | 0 |
| 1988260 | Cardiovascular disease 10Y risk [Likelihood] | LOINC | TRUE |  | 0.899 | 0 |
| 37019641 | Cryptosporidium parvum Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.899 | 0 |
| 3038920 | Triglyceride in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 1,410 |
| 21491052 | 3,4-Dihydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.893 | 0 |
| 42868692 | Triglyceride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.892 | 54,410 |
| 40769427 | Triglyceride [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.891 | 0 |
| 3052347 | Giardia lamblia+Cryptosporidium sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.889 | 0 |
| 3044334 | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.888 | 0 |
| 3044625 | Serotonin [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.888 | 0 |
| 3048530 | Fibrin D-dimer DDU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.888 | 228,960 |
| 3012789 | Triglyceride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.887 | 7,410 |
| 3051403 | 5-Hydroxyindoleacetate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | nmol/L | 0.885 | 0 |
| 3050630 | Triglyceride in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.883 | 0 |
| 647942 | Cryptosporidium sp Ag [Measurement] in Stool | LOINC | FALSE |  | 0.883 | 0 |
| 37170634 | Triglyceride molar concentration in body fluid | SNOMED | TRUE |  | 0.881 | 0 |
| 3021385 | 5-Hydroxyindoleacetate [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.880 | 23,250 |
| 648775 | risperiDONE [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.879 | 0 |
| 3013678 | Triglyceride [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.879 | 4,620 |
| 43055490 | risperiDONE [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.879 | 0 |
| 3001899 | Cryptosporidium sp [Presence] in Large intestine or small intestine Tissue by Acid fast stain | LOINC | TRUE |  | 0.879 | 0 |
| 3021352 | Cryptosporidium sp Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.876 | 348,380 |
| 42868348 | 3-Hydroxyglutarate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.876 | 0 |
| 3051057 | 5-Hydroxyindoleacetate/Creatinine [Molar ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.876 | 0 |
| 42868344 | 2-Hydroxyisobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.874 | 0 |
| 646438 | 5-Hydroxyindoleacetate [Measurement] in Urine | LOINC | FALSE |  | 0.874 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.874 | 0 |
| 3045218 | Dehydroepiandrosterone (DHEA) [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.873 | 0 |
| 3039084 | Triglyceride [Moles/volume] in Synovial fluid | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 40758667 | Flupenthixol [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.873 | 0 |
| 36659912 | Diabetes risk [Score] Calculated | LOINC | TRUE |  | 0.872 | 0 |
| 3965153 | 2-Ketobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.871 | 0 |
| 42870366 | Fibrin D-dimer [Mass/volume] in Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.871 | 26,150 |
| 42868340 | Alpha hydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.869 | 0 |
| 3044096 | 5-Hydroxyindoleacetate panel - 24 hour Urine | LOINC | TRUE |  | 0.869 | 0 |
| 44816877 | Hydroxychloroquine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.869 | 0 |
| 40763174 | 9-Hydroxyrisperidone [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.868 | 0 |
| 3002082 | risperiDONE+9-Hydroxyrisperidone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.866 | 2,870 |
| 44816667 | 5-Hydroxyindoleacetate [Moles/volume] in Platelet rich plasma | LOINC | TRUE | nmol/L | 0.866 | 0 |
| 40759672 | Dehydroepiandrosterone sulfate (DHEA-S) [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.866 | 0 |
| 3042324 | Beta hydroxybutyrate + Gamma aminobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.865 | 30,113,660 |
| 646756 | 9-Hydroxyrisperidone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.865 | 0 |
| 3028955 | 5-Hydroxytryptophan [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.865 | 0 |
| 3003419 | risperiDONE [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.862 | 0 |
| 3051714 | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.861 | 1,760,430 |
| 3014670 | 5-Hydroxyindoleacetate [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.861 | 0 |
| 3018747 | Beta hydroxybutyrate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.860 | 132,520 |
| 648351 | Dehydroepiandrosterone sulfate (DHEA-S) [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | FALSE |  | 0.860 | 0 |
| 3040324 | Triglyceride in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.858 | 0 |
| 42868331 | 3-Hydroxy,3-Methylglutarate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.857 | 0 |
| 3003603 | Dehydroepiandrosterone (DHEA).unconjugated [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.855 | 55,400 |
| 21492206 | 9-Hydroxyrisperidone [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.854 | 0 |
| 3044342 | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.854 | 0 |
| 37021210 | Fibrin D-dimer [Mass/volume] in Blood by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.853 | 0 |
| 3013686 | Dehydroepiandrosterone (DHEA) [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.853 | 0 |
| 648240 | Dehydroepiandrosterone sulfate (DHEA-S) [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.851 | 0 |
| 43055437 | Beta hydroxybutyrate + Acetoacetate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.849 | 0 |
| 3028489 | Clopenthixol [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.847 | 0 |
| 3007268 | Ketones [Moles/volume] in Serum or Plasma by Test strip | LOINC | TRUE | mmol/L | 0.844 | 17,930 |
| 40763175 | 9-Hydroxyrisperidone [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.842 | 0 |
| 3051075 | Chlorprothixene [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.842 | 0 |
| 37172928 | D-dimer mass concentration in plasma | SNOMED | TRUE |  | 0.842 | 0 |
| 3041426 | Ketones [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.841 | 15,450 |
| 40758604 | Dehydroepiandrosterone (DHEA) [Moles/volume] in Serum or Plasma --1 hour post dose corticotropin | LOINC | TRUE | umol/L | 0.840 | 0 |
| 3052716 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.838 | 3,550 |
| 3019320 | Dehydroepiandrosterone (DHEA) [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.837 | 0 |
| 3033367 | Chloroquine [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.836 | 0 |
| 3024025 | Serotonin [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.836 | 7,510 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.835 | 3,020 |
| 3028166 | Beta hydroxybutyrate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.835 | 6,080 |
| 3019482 | Serotonin [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.835 | 0 |
| 36031303 | Hydroxychloroquine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.832 | 2,160 |
| 3964758 | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.829 | 0 |
| 3023386 | Triglyceride [Mass/volume] in Peritoneal fluid | LOINC | TRUE | mg/L | 0.827 | 13,990 |
| 3022563 | Serotonin [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.827 | 30,790 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.826 | 0 |
| 3006578 | Cyclospora sp identified in Stool by Acid fast stain | LOINC | TRUE |  | 0.824 | 9,670 |
| 3038238 | Cryptosporidium parvum identified in Stool | LOINC | TRUE |  | 0.824 | 2,860 |
| 3000081 | cloZAPine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.824 | 0 |
| 3039326 | INR in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | 1 | 0.823 | 0 |
| 3008116 | Ketones [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.822 | 1,444,360 |
| 3041578 | Trifluoperazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.822 | 0 |
| 3051701 | Zopiclone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.822 | 0 |
| 44787074 | Acetoacetate [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.822 | 0 |
| 647499 | Fibrin D-dimer [Mass/volume] in Serum, Plasma or Blood by Immunoassay.FEU | LOINC | FALSE |  | 0.821 | 0 |
| 3007392 | Haloperidol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.821 | 0 |
| 40768546 | Cardiovascular disease 10Y risk [#] SCORE.PC.Conroy 2003 | LOINC | TRUE |  | 0.821 | 0 |
| 3044887 | Flupenthixol [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.820 | 0 |
| 3011592 | Carotene [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.820 | 1,140 |
| 3052648 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.FEU | LOINC | TRUE | mg/L | 0.819 | 176,770 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.818 | 702,620 |
| 40768547 | Cardiovascular disease 10Y risk [#] SCORE.Quick.Conroy 2003 | LOINC | TRUE |  | 0.817 | 0 |
| 3020269 | Mesoridazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.817 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.816 | 0 |
| 3006762 | Serine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.814 | 13,040 |
| 3965981 | Microsporum ferrugineum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.813 | 0 |
| 3965193 | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.811 | 0 |
| 3052355 | Methotrimeprazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.809 | 0 |
| 43055048 | Beta hydroxybutyrate [Moles/volume] in Blood --pre-meal | LOINC | TRUE | mmol/L | 0.809 | 0 |
| 3052944 | ARIPiprazole [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.807 | 0 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.804 | 795,060 |
| 40758673 | hydrOXYzine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.803 | 0 |
| 43055143 | Glucose [Moles/volume] in Blood by Automated test strip | LOINC | TRUE | mmol/L | 0.802 | 14,810 |
| 21492787 | Cardiovascular disease 10Y risk [Likelihood] ACC-AHA Pooled Cohort by Goff 2013 | LOINC | TRUE |  | 0.798 | 1,430 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.798 | 7,649,810 |
| 40758670 | hydroCHLOROthiazide [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 40762251 | Ketones [Moles/volume] in Urine by Automated test strip | LOINC | TRUE | mmol/L | 0.787 | 3,800 |
| 3005910 | Mycobacterium avium ss paratuberculosis [Presence] in Stool by Acid fast stain.Ziehl-Neelsen | LOINC | TRUE |  | 0.786 | 0 |
| 40759002 | Hydroxocobalamin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.786 | 0 |
| 1001759 | Serratia marcescens DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.785 | 2,480 |
| 36032156 | Cardiovascular disease lifetime risk [Likelihood] ACC-AHA Pooled Cohort by Goff 2013 | LOINC | TRUE |  | 0.785 | 0 |
| 36203580 | Serratia marcescens DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.781 | 8,990 |
| 3023539 | Ketones [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.773 | 123,481,110 |
| 1091634 | Fungus [Presence] in Specimen | LOINC | TRUE |  | 0.773 | 0 |
| 3047969 | XR Chest Diameter.lateral | LOINC | TRUE |  | 0.773 | 0 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.772 | 4,910 |
| 3020657 | XR Chest Diameter.anterior-posterior | LOINC | TRUE |  | 0.763 | 0 |
| 609162 | Atherosclerotic cardiovascular disease risk assessment score | SNOMED | TRUE |  | 0.762 | 0 |
| 3001599 | Carotene [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.758 | 17,750 |
| 3013005 | Retinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.757 | 13,370 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.753 | 237,200 |
| 3006398 | Tocopherols [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.752 | 11,050 |
| 3000208 | Alpha tocopherol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.752 | 1,000 |
| 37171787 | Microsporum species culture qualitative result | SNOMED | TRUE |  | 0.751 | 0 |
| 46236078 | Lathosterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.751 | 0 |
| 40758348 | Antioxidants [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.748 | 0 |
| 1001901 | Serratia sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.748 | 0 |
| 3037799 | Differential panel - Body fluid | LOINC | TRUE |  | 0.747 | 33,030 |
| 40761565 | Campesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.745 | 0 |
| 3016088 | Carotene.alpha [Moles/volume] in Plasma | LOINC | TRUE | umol/L | 0.744 | 0 |
| 44786676 | Probability of developing disease assessed [Likelihood] | LOINC | TRUE |  | 0.741 | 0 |
| 1761717 | Basidiobolus sp [Presence] in Specimen | LOINC | TRUE |  | 0.740 | 0 |
| 36306055 | Malassezia sp [Presence] in Ear by Light microscopy | LOINC | TRUE |  | 0.737 | 0 |
| 35621952 | QRISK cardiovascular disease 10 year risk calculator score | SNOMED | TRUE |  | 0.736 | 0 |
| 602833 | Framingham cardiovascular disease 30 year risk score | SNOMED | TRUE |  | 0.736 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.734 | 684,850 |
| 44807217 | Diabetes UK diabetes risk score | SNOMED | TRUE |  | 0.733 | 0 |
| 1091995 | Prostate cancer risk [Likelihood] | LOINC | TRUE | 1 | 0.732 | 0 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.730 | 0 |
| 3966760 | Trichophyton verrucosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.729 | 0 |
| 37172154 | Microsporum species number concentration by culture | SNOMED | TRUE |  | 0.725 | 0 |
| 3037154 | XR Chest Diameter.anterior-posterior W inspiration | LOINC | TRUE |  | 0.724 | 0 |
| 3965977 | Trichophyton equinum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.723 | 0 |
| 3965391 | Trichophyton erinacei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.721 | 0 |
| 3030494 | Manual differential performed [Presence] in Blood | LOINC | TRUE |  | 0.719 | 765,700 |
| 3036340 | XR Chest Diameter.anterior-posterior W expiration | LOINC | TRUE |  | 0.719 | 0 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.715 | 0 |
| 36659855 | Serratia marcescens DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.715 | 0 |
| 4201940 | Coronary heart disease risk | SNOMED | TRUE |  | 0.714 | 63,200 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 0.713 | 3,040 |
| 40764163 | Serratia marcescens DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.713 | 17,700 |
| 44792509 | QRISK cardiovascular disease 10 year risk score | SNOMED | TRUE |  | 0.710 | 0 |
| 1469709 | Serratia marcescens DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.708 | 0 |
| 3021223 | Hemogram without Platelets and with Manual Differential panel - Blood | LOINC | TRUE |  | 0.707 | 142,340 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.707 | 0 |
| 44787056 | Differential panel - Cord blood | LOINC | TRUE |  | 0.704 | 0 |
| 36031264 | Diabetes 8Y risk [Likelihood] Calculation | LOINC | TRUE |  | 0.702 | 0 |
| 4128423 | Duke's coronary artery disease score | SNOMED | TRUE |  | 0.701 | 0 |
| 604973 | Serratia marcescens or Serratia ureilytica | SNOMED | TRUE |  | 0.697 | 0 |
| 36304429 | Pseudomonas aeruginosa sodA gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.688 | 0 |
| 1988841 | Serratia marcescens DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.683 | 0 |
| 37398302 | Serratia screening | SNOMED | TRUE |  | 0.679 | 0 |
| 40481009 | Finnish diabetes risk score | SNOMED | TRUE |  | 0.678 | 0 |
| 37394055 | Leicester Diabetes Risk Score | SNOMED | TRUE |  | 0.675 | 0 |
| 1761575 | Hepatocellular carcinoma risk [Score] by GAAD | LOINC | TRUE | 1 | 0.673 | 0 |
| 1617190 | Total risk score FINDRISC | LOINC | TRUE |  | 0.672 | 0 |
| 36031274 | Cardiovascular disease 10Y risk goal based on ACC-AHA Pooled Cohort by Goff 2013 | LOINC | TRUE |  | 0.654 | 0 |
| 44811212 | QDiabetes risk calculator | SNOMED | TRUE |  | 0.644 | 0 |
| 36032200 | Hepatotocellular carcinoma risk [Score] GALAD | LOINC | TRUE | 1 | 0.638 | 0 |
| 43527958 | Endocrinology (type 2 diabetes), biochemical assays of seven analytes (glucose, HbA1c, insulin, hs-CRP, adiponectin, ferritin, interleukin 2-receptor alpha), utilizing serum or plasma, algorithm reporting a risk score | CPT4 | TRUE |  | 0.623 | 0 |
| 21490871 | Type of arrhythmia on EKG | LOINC | TRUE |  | 0.622 | 0 |
| 3048228 | Prostate cancer risk [Likelihood] by Estimated | LOINC | TRUE |  | 0.616 | 19,080 |
| 40765141 | PhenX - arrhythmia protocol 041101 | LOINC | TRUE |  | 0.596 | 0 |
| 36032381 | Probability of developing hepatocellular carcinoma [Likelihood] | LOINC | TRUE |  | 0.589 | 0 |
| 36032249 | Adrenal cortical carcinoma probability [Likelihood] based on clinical data | LOINC | TRUE |  | 0.579 | 0 |
| 3022318 | Heart rate rhythm | LOINC | TRUE |  | 0.572 | 2,673,820 |
| 4092037 | Cardiac pacemaker electrocardiographic pattern | SNOMED | TRUE |  | 0.567 | 0 |
| 3042945 | Cardiac monitor interpretation Narrative | LOINC | TRUE |  | 0.564 | 0 |
| 40771965 | Cardiology monitoring | LOINC | TRUE |  | 0.559 | 0 |
| 37471971 | Sleep-rest pattern | SNOMED | FALSE |  | 0.559 | 0 |
| 40765474 | PhenX - sleep disorders screener protocol 121001 | LOINC | TRUE |  | 0.551 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2742 | -microsporumcanis |  |  | 200 | 192 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microsporum canis [Presence] in Specimen |
| 2743 | -trigly | mmol/l | mmol/l | 234 | 183 | 91% | name+unit+values | 0 | [0.27, 0.44, 0.63, 0.87, 1.11, 1.34, 1.97, 3.36, 5.75] |  | N[86] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 2744 | b-beeta-hydroksibutyraatti,pikatutkimus,verestä | mmol/l | mmol/l | 169 | 117 | 100% | name+unit+values | 0 | [0.1, 0.1, 0.2, 0.2, 0.3, 0.6, 0.7, 1.3, 3.4] |  | N[33];A[42];H[82] |  |  |  | Blood |  | 3-Hydroxybutyrate [Moles/volume] in Blood by Test strip |
| 2745 | b-ohbutyr | mmol/l | mmol/l | 148 | 113 | 73% | name+unit+values | 0 | [0.1, 0.2, 0.2, 0.3, 0.4, 0.9, 1.7, 2.5, 4.1] |  | N[6];A[71] |  | B -Beeta-hydroksibutyraatti |  | Blood |  | 3-Hydroxybutyrate [Moles/volume] in Blood |
| 2746 | b-serratiamarcescens |  |  | 370 | 310 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Blood |  | Serratia marcescens [Presence] in Blood |
| 2747 | b-syklosporiinia | ug/l | ug/l | 108 | 21 | 86% | name+unit | 0 |  |  |  |  |  |  | Blood |  | Cyclosporine [Mass/volume] in Blood |
| 2748 | du-5hiaa | umol | umol | 335 | 285 | 49% | name+unit+values | 1.49 | [15, 18, 20, 22, 24, 27, 29, 35, 52] | AF[10,42] | N[15];A[49] |  | dU-Hydroksi-indolyyliasetaatti (5-) |  | 24-hour urine |  | 5-Hydroxyindoleacetate [Moles/time] in 24 hour Urine |
| 2749 | du-5hiaa | umol/24h | umol/24h | 179 | 150 | 26% | name+unit+values | 0 | [12.55, 16.21, 19.09, 23, 25.16, 29.92, 36.14, 46, 67.26] | AF[,47] | N[20];A[31];L[6];H[8] |  | dU-Hydroksi-indolyyliasetaatti (5-) |  | 24-hour urine |  | 5-Hydroxyindoleacetate [Moles/time] in 24 hour Urine |
| 2750 | du-5hiaa |  |  | 148 | 140 | 22% | name | 67.57 |  |  | A[13] |  | dU-Hydroksi-indolyyliasetaatti (5-) |  | 24-hour urine |  | 5-Hydroxyindoleacetate [Moles/time] in 24 hour Urine |
| 2751 | f-crypag |  |  | 198 | 161 | 100% | name | 100 |  |  | N[8] | NEG 95% | F -Cryptosporidium, antigeeni |  | Feces |  | Cryptosporidium sp Ag [Presence] in Stool |
| 2752 | f-crypvr |  |  | 225 | 171 | 100% | name | 100 |  |  | N[17];A[18] | NEG 4% | F -Cryptosporidium, värjäys |  | Feces |  | Cryptosporidium sp [Presence] in Stool by Acid fast stain |
| 2753 | f-gryptosporidium |  |  | 130 | 107 | 100% | name | 100 |  |  | N[130] | NEG 95% |  |  | Feces |  | Cryptosporidium sp [Presence] in Stool |
| 2754 | fp-triglyseridit | mmol/l | mmol/l | 27146 | 17082 | 99% | name+unit+values | 0 | [0.69, 0.83, 0.95, 1.08, 1.21, 1.36, 1.55, 1.82, 2.3] | AF[,1.7] AM[,1.7] | N[2609];A[5590];H[837] |  |  |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 2755 | fp-triglyseridit |  |  | 338 | 239 | 1% | name | 97.63 |  | AF[,1.7] AM[,1.7] |  |  |  |  | Fasting plasma |  | Triglyceride [Moles/volume] in Serum or Plasma --fasting |
| 2756 | hyperkineettisethäiriöt |  |  | 106 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hyperkinetic disorders |
| 2757 | lykopeeni | umol/l | umol/l | 305 | 249 | 100% | name+unit+values | 0 | [0.14, 0.24, 0.33, 0.43, 0.51, 0.57, 0.67, 0.75, 0.95] |  | N[305] |  |  |  |  |  | Lycopene [Moles/volume] in Serum or Plasma |
| 2758 | microsporumspp. |  |  | 493 | 467 | 100% | name | 100 |  |  | N[425] |  |  |  |  |  | Microsporum sp [Presence] in Specimen |
| 2759 | mikroskooppidiffi |  |  | 180 | 129 | 100% | name | 100 |  |  | N[39] |  |  |  |  |  | Manual Differential panel - Blood |
| 2760 | p-fiddosoitus | mg/l | mg/l | 147 | 143 | 82% | name+unit+values | 0 | [0.2, 0.2, 0.3, 0.4, 0.4, 0.5, 0.7, 1.1, 1.8] | AF[0,0.5] AM[0,0.5] | N[87];H[54] |  |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Plasma |
| 2761 | p-inrosoitus |  |  | 141 | 107 | 100% | name+values | 2.84 | [1, 1, 1.1, 1.2, 1.3, 1.5, 1.7, 2.1, 2.6] |  |  |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 2762 | p-ohbutyr | mmol/l | mmol/l | 1116 | 413 | 74% | name+unit+values | 2.78 | [0.13, 0.2, 0.33, 0.5, 0.79, 1.15, 1.81, 2.6, 3.8] | AF[0,0.3] AM[0,0.3] | N[50];A[537];H[248];HH[21] |  | P -Beeta-hydroksibutyraatti |  | Plasma |  | 3-Hydroxybutyrate [Moles/volume] in Serum or Plasma |
| 2763 | p-ohbutyr |  |  | 384 | 256 | 26% | name | 94.79 |  | AF[0,0.3] AM[0,0.3] | N[103];A[11] | BELOW 87% | P -Beeta-hydroksibutyraatti |  | Plasma |  | 3-Hydroxybutyrate [Moles/volume] in Serum or Plasma |
| 2764 | pf-trigly | mmol/l | mmol/l | 598 | 481 | 65% | name+unit+values | 0.67 | [0.16, 0.2, 0.24, 0.28, 0.31, 0.4, 0.46, 0.6, 1.83] |  | N[6];A[15] |  | Pf-Triglyseridit |  | Pleural fluid |  | Triglyceride [Moles/volume] in Pleural fluid |
| 2765 | pf-trigly |  |  | 329 | 292 | 35% | name | 100 |  |  |  | BELOW 4% | Pf-Triglyseridit |  | Pleural fluid |  | Triglyceride [Moles/volume] in Pleural fluid |
| 2766 | rytmihäiriöt |  |  | 139 | 137 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cardiac arrhythmia |
| 2767 | s-5-ht | nmol/l | nmol/l | 231 | 172 | 87% | name+unit+values | 0 | [98, 210, 392, 489, 647, 823, 919, 1107, 1583] | AF[227,1135] AM[230,1135] | N[68];A[99];L[14];H[10] |  | S -Hydroksitryptamiini (5-) |  | Serum |  | Serotonin [Moles/volume] in Serum |
| 2768 | s-5hiaa | nmol/l | nmol/l | 11195 | 3181 | 99% | name+unit+values | 0.06 | [45, 54, 62, 72, 83, 99, 127, 204, 554] | AF[0,123] AM[0,123] | N[2085];A[2559];H[915] |  | S-Hydroksi-indolyyliasetaatti (5-) |  | Serum |  | 5-Hydroxyindoleacetate [Moles/volume] in Serum or Plasma |
| 2769 | s-5hiaa |  |  | 154 | 119 | 1% | name | 81.17 |  | AF[,123] AM[,123] | N[14];A[35] | BELOW 19% | S-Hydroksi-indolyyliasetaatti (5-) |  | Serum |  | 5-Hydroxyindoleacetate [Moles/volume] in Serum or Plasma |
| 2770 | s-9-hydroksirisperidoni | nmol/l | nmol/l | 119 | 80 | 100% | name+unit+values | 0 | [24, 31, 44.5, 56, 63, 68, 82, 98, 118] |  | N[20] |  |  |  | Serum |  | 9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma |
| 2771 | s-dhea | nmol/l | nmol/l | 437 | 314 | 86% | name+unit+values | 0 | [2.7, 4, 5.4, 7.6, 10.4, 13.9, 18.3, 23.6, 35.6] | AF[9,29.5] | N[87];A[81];L[41];H[32] |  | S -Dehydroepiandrosteroni |  | Serum |  | Dehydroepiandrosterone (DHEA) [Moles/volume] in Serum or Plasma |
| 2772 | s-dheas | umol/l | umol/l | 4087 | 3163 | 92% | name+unit+values | 0.02 | [1.1, 1.9, 2.8, 3.7, 4.5, 5.4, 6.6, 7.9, 10] | AF[1.7,9.2] AM[3.5,11.6] | N[1066];A[385];L[125];H[125] |  | S -Dehydroepiandrosteroni, sulfaatti |  | Serum |  | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in Serum or Plasma |
| 2773 | s-dheas |  |  | 371 | 286 | 8% | name+values | 57.95 | [1.3, 2, 3, 3.9, 5, 5.7, 7, 7.8, 9.5] | AF[1.7,11] | N[23];A[97];L[27] | BELOW 38% | S -Dehydroepiandrosteroni, sulfaatti |  | Serum |  | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in Serum or Plasma |
| 2774 | s-hydroksi-indolyyliasetaatti(5-) | nmol/l | nmol/l | 102 | 45 | 100% | name+unit | 0 |  |  | A[23] |  |  |  | Serum |  | 5-Hydroxyindoleacetate [Moles/volume] in Serum or Plasma |
| 2775 | s-ohkloro | umol/l | umol/l | 136 | 83 | 91% | name+unit+values | 0 | [0.32, 0.4, 0.53, 0.64, 0.79, 0.89, 1.01, 1.21, 1.42] |  | N[30];A[13] |  | S -Hydroksiklorokiini |  | Serum |  | Hydroxychloroquine [Moles/volume] in Serum or Plasma |
| 2776 | s-risper | nmol/l | nmol/l | 436 | 281 | 34% | name+unit+values | 3.67 | [2.9, 4.1, 5.9, 8, 11, 14.6, 22.2, 36, 68.3] |  | N[78] |  | S -Risperidoni |  | Serum |  | Risperidone [Moles/volume] in Serum or Plasma |
| 2777 | s-risper |  |  | 841 | 362 | 65% | name+values | 84.9 | [3.9, 5.4, 7.6, 10.2, 11.7, 16.3, 20.5, 30.7, 56.1] |  | N[83] | BELOW 50% | S -Risperidoni |  | Serum |  | Risperidone [Moles/volume] in Serum or Plasma |
| 2778 | s-sydäntautiriski | % | % | 267 | 245 | 100% | name+unit+values | 0 | [0.98, 1.71, 2.26, 3.04, 4.68, 5.91, 8.61, 11.54, 18.36] | AF[0,100] AM[0,100] | N[260];H[7] |  |  |  | Serum |  | Cardiovascular disease risk [Likelihood] |
| 2779 | s-sydäntautiriskinpisteytys |  |  | 267 | 245 | 100% | name+values | 0 | [50, 56, 61, 66, 72, 76, 80, 83, 87] |  | L[6] |  |  |  | Serum |  | Cardiovascular disease risk [Score] |
| 2780 | s-trigly | mmol/l | mmol/l | 50745 | 40506 | 100% | name+unit+values | 0 | [0.7, 0.8, 0.92, 1.08, 1.2, 1.4, 1.6, 1.9, 2.4] | AF[,2] AM[,2] | N[40336];A[153];H[8415];I[6] |  | S -Triglyseridit |  | Serum |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 2781 | s-trigly |  |  | 173 | 163 | 0% | name | 95.95 |  |  |  | BELOW 5% | S -Triglyseridit |  | Serum |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 2782 | s-triglyseridit | mmol/l | mmol/l | 377 | 348 | 100% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1, 1.1, 1.3, 1.48, 1.7, 2.3] | AF[,2] AM[,2] | N[333];H[29] |  |  |  | Serum |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 2783 | s-tyypin2diabetesriski | % | % | 267 | 245 | 100% | name+unit+values | 0 | [1.03, 1.51, 1.74, 2.37, 2.96, 3.77, 4.83, 7.21, 11.68] | AF[0,100] AM[0,100] |  |  |  |  | Serum |  | Type 2 diabetes mellitus risk [Likelihood] |
| 2784 | s-tyypin2diabetesriskinpisteytys |  |  | 267 | 245 | 100% | name+values | 0 | [60, 68, 73, 77, 82, 86, 88, 90, 93] |  |  |  |  |  | Serum |  | Type 2 diabetes mellitus risk [Score] |
| 2785 | s-zuklop | nmol/l | nmol/l | 114 | 57 | 83% | name+unit | 0 |  |  | N[53];A[13] |  | S -Zuklopentiksoli |  | Serum |  | Zuclopenthixol [Moles/volume] in Serum or Plasma |
| 2786 | se-trigly | mmol/l | mmol/l | 366 | 257 | 95% | name+unit+values | 0 | [0.3, 0.47, 0.74, 1.1, 1.66, 2.33, 3.25, 4.87, 8.9] |  | N[49] |  | Se-Triglyseridit |  | Secretion |  | Triglyceride [Moles/volume] in Body fluid |
| 2787 | thoraxinröntgen |  |  | 118 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | XR Chest |
| 2788 | triglyseridit | mmol/l | mmol/l | 26561 | 20123 | 99% | name+unit+values | 0 | [0.7, 0.82, 0.93, 1.06, 1.19, 1.33, 1.52, 1.8, 2.29] | AF[,1.7] AM[,1.7] | N[10028];A[1400];H[2393] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 2789 | triglyseridit |  |  | 207 | 201 | 1% | name | 96.62 |  |  | N[10] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 2790 | unihäiriöt |  |  | 101 | 101 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sleep disorders |

