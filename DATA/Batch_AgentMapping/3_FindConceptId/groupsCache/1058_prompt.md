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
Here is group 1058.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 607590 | Body height | SNOMED | TRUE |  | 1.000 | 7,489,310 |
| 3044532 | 9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3038267 | risperiDONE+9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3029143 | Chylomicrons [Presence] in Pleural fluid | LOINC | TRUE |  | 1.000 | 0 |
| 3030703 | Everolimus [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 30,850 |
| 3021374 | Sirolimus [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 80,270 |
| 3002082 | risperiDONE+9-Hydroxyrisperidone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.950 | 2,870 |
| 646756 | 9-Hydroxyrisperidone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.942 | 0 |
| 40761863 | Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.939 | 4,160 |
| 3047352 | Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.937 | 257,130 |
| 3023194 | 9-Hydroxyrisperidone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 3,560 |
| 3038864 | risperiDONE [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.914 | 0 |
| 46236054 | Everolimus [Mass/volume] in Blood by LC/MS/MS --trough | LOINC | TRUE | ug/L | 0.906 | 1,750 |
| 3041293 | ARIPiprazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.905 | 0 |
| 43055505 | Everolimus [Mass/volume] in Plasma --trough | LOINC | TRUE | ug/L | 0.901 | 0 |
| 43055510 | Sirolimus [Mass/volume] in Plasma --trough | LOINC | TRUE | mg/L | 0.899 | 0 |
| 1175665 | 9-Hydroxyrisperidone [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.896 | 0 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.896 | 1,440 |
| 3000588 | Chylomicrons [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 0.886 | 0 |
| 37208678 | Sirolimus mass concentration in whole blood | SNOMED | TRUE |  | 0.878 | 0 |
| 4006866 | 9-Hydroxyrisperidone measurement | SNOMED | TRUE |  | 0.877 | 0 |
| 37172731 | Everolimus mass concentration in whole blood | SNOMED | TRUE |  | 0.877 | 0 |
| 3003195 | risperiDONE [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.874 | 4,360 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.871 | 4,080 |
| 3029782 | Chylomicrons [Presence] in Body fluid | LOINC | TRUE |  | 0.870 | 1,030 |
| 40763174 | 9-Hydroxyrisperidone [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.868 | 0 |
| 3032321 | Pathology report addendum in Specimen Narrative | LOINC | TRUE |  | 0.867 | 4,460 |
| 3015514 | Body height --standing | LOINC | TRUE |  | 0.859 | 0 |
| 649166 | 9-Hydroxyrisperidone [Measurement] in Urine | LOINC | FALSE |  | 0.857 | 0 |
| 21492206 | 9-Hydroxyrisperidone [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.854 | 0 |
| 21493227 | Everolimus [Mass/volume] in DBS | LOINC | TRUE | ug/L | 0.853 | 0 |
| 36032083 | Sirolimus [Moles/volume] in Blood by Immunoassay | LOINC | TRUE | nmol/L | 0.853 | 0 |
| 21493246 | Sirolimus [Mass/volume] in DBS | LOINC | TRUE | ug/L | 0.853 | 0 |
| 40758287 | risperiDONE and 9-Hydroxyrisperidone panel - Serum or Plasma | LOINC | TRUE |  | 0.851 | 0 |
| 36304010 | Dehydroaripiprazole [Mass/volume] in Serum or Plasma by Confirmatory method | LOINC | TRUE | ug/L | 0.850 | 0 |
| 4177340 | Body height measure | SNOMED | TRUE |  | 0.849 | 6,959,870 |
| 3052868 | Fetal Trisomy 18 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.846 | 205,910 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.845 | 0 |
| 4093975 | Standing height | SNOMED | TRUE |  | 0.844 | 0 |
| 3023540 | Body height Measured | LOINC | TRUE |  | 0.843 | 10,059,280 |
| 40763175 | 9-Hydroxyrisperidone [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.842 | 0 |
| 3008561 | Activated protein C resistance [Time Ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.842 | 29,200 |
| 21491453 | ARIPiprazole [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.841 | 0 |
| 44816822 | ARIPiprazole [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.841 | 0 |
| 4216481 | Activated protein C ratio (factor V Leiden deficient plasma) | SNOMED | TRUE |  | 0.837 | 0 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.836 | 0 |
| 21492422 | ARIPiprazole [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.836 | 0 |
| 3019171 | Body height Stated | LOINC | TRUE |  | 0.835 | 506,340 |
| 3026250 | Tacrolimus [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.834 | 1,049,950 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.834 | 9,850 |
| 648775 | risperiDONE [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.833 | 0 |
| 3043238 | Trisomy 21 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.833 | 253,240 |
| 40770418 | Trisomy 18 + Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.832 | 6,510 |
| 3052944 | ARIPiprazole [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.831 | 0 |
| 46235159 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.831 | 0 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.831 | 8,070 |
| 3031312 | Sirolimus [Mass] of Dose | LOINC | TRUE | mg | 0.830 | 0 |
| 3049860 | Trisomy 21+Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.828 | 0 |
| 46235238 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.823 | 0 |
| 42527659 | Body height method | LOINC | TRUE |  | 0.822 | 0 |
| 43055490 | risperiDONE [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.822 | 0 |
| 3007392 | Haloperidol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.821 | 0 |
| 40759151 | Karyotype [Identifier] in Urine by FISH Narrative | LOINC | TRUE |  | 0.819 | 11,820 |
| 46235163 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.819 | 1,920 |
| 3020132 | Chylomicrons [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.813 | 128,170 |
| 36031376 | Chylomicrons [Presence] in Urine | LOINC | TRUE |  | 0.812 | 0 |
| 37174447 | Patient height | SNOMED | TRUE |  | 0.812 | 0 |
| 3035463 | Body height Estimated | LOINC | TRUE |  | 0.810 | 18,930 |
| 42528767 | Chromosome painting analysis in Blood or Tissue by FISH | LOINC | TRUE |  | 0.809 | 0 |
| 46235240 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.806 | 1,920 |
| 40765108 | Chromosome analysis panel by FISH | LOINC | TRUE |  | 0.802 | 86,190 |
| 646343 | ARIPiprazole [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.800 | 0 |
| 3040976 | Activated protein C resistance [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.795 | 3,070 |
| 1761539 | Cariprazine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.794 | 0 |
| 3027805 | Pathology report supplemental reports Narrative | LOINC | TRUE |  | 0.793 | 8,910,280 |
| 3966320 | B-cell lymphoma chromosome analysis in Tissue by FISH | LOINC | TRUE |  | 0.790 | 0 |
| 1761365 | Brexpiprazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.790 | 0 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.786 | 0 |
| 37173171 | APCR (activated protein C resistance) presence in plasma | SNOMED | TRUE |  | 0.786 | 0 |
| 3014149 | Body height --lying | LOINC | TRUE |  | 0.786 | 0 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.784 | 0 |
| 40762358 | Karyotype [Identifier] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.783 | 0 |
| 43533991 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.783 | 4,840 |
| 3053274 | Subtelomere analysis [Interpretation] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.782 | 0 |
| 4306426 | Plasma activated protein C resistance | SNOMED | TRUE |  | 0.781 | 0 |
| 3048887 | Activated protein C resistance [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.773 | 0 |
| 3015418 | Coagulation factor VIII [Interpretation] in Specimen | LOINC | TRUE |  | 0.772 | 0 |
| 3014761 | Prosthetic cardiac pacemaker [Interpretation] by EKG | LOINC | TRUE |  | 0.771 | 0 |
| 4222561 | Activated protein C resistance assay | SNOMED | TRUE |  | 0.770 | 350,370 |
| 46235161 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.769 | 0 |
| 3965407 | Pathology report additional specified observation in Specimen Narrative | LOINC | TRUE |  | 0.769 | 0 |
| 3003010 | Lipoprotein.pre-beta [Presence] in Pleural fluid | LOINC | TRUE |  | 0.766 | 0 |
| 46235164 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA Narrative | LOINC | TRUE |  | 0.764 | 1,920 |
| 3035265 | Fatty acids [Presence] in Pleural fluid | LOINC | TRUE |  | 0.763 | 0 |
| 3049207 | Fetal Trisomy 21 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.762 | 248,480 |
| 40765088 | Chromosome analysis.prenatal panel by FISH | LOINC | TRUE |  | 0.762 | 0 |
| 43533990 | Fetal Trisomy 18 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.754 | 4,840 |
| 4339098 | Special blood coagulation test, explain by report | SNOMED | TRUE |  | 0.752 | 0 |
| 40765087 | Chromosome analysis.interphase panel - Amniotic fluid by FISH | LOINC | TRUE |  | 0.750 | 0 |
| 40765016 | Lipoprotein insulin resistance score in Serum or Plasma | LOINC | TRUE | 1 | 0.748 | 446,620 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.746 | 0 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.743 | 247,690 |
| 40771570 | Coagulation specialist review of results | LOINC | TRUE |  | 0.740 | 12,080 |
| 3014391 | Thrombin time [Interpretation] in Blood | LOINC | TRUE |  | 0.739 | 2,290 |
| 3025891 | Pathology report final diagnosis Narrative | LOINC | TRUE |  | 0.736 | 16,562,420 |
| 3015175 | Prosthetic cardiac pacemaker [Interpretation] Narrative by EKG | LOINC | TRUE |  | 0.736 | 0 |
| 4191946 | Advanced coagulation studies | SNOMED | TRUE |  | 0.733 | 0 |
| 37021342 | Insulin resistance score in Serum by Calculated.CardioIQ | LOINC | TRUE | 1 | 0.730 | 33,110 |
| 3029242 | Protein C/Coagulation factor X [Mass Ratio] in Platelet poor plasma | LOINC | TRUE |  | 0.729 | 0 |
| 42869893 | Pathology report.section heading | LOINC | TRUE |  | 0.725 | 0 |
| 3048571 | Activated protein C resistance panel - Platelet poor plasma | LOINC | TRUE |  | 0.724 | 0 |
| 37394217 | Blood coagulation test | SNOMED | TRUE |  | 0.721 | 0 |
| 3007211 | Activated protein C resistance [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.720 | 9,720 |
| 3022519 | Antithrombin [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.719 | 5,430 |
| 3007597 | Pathology report gross observation Narrative | LOINC | TRUE |  | 0.719 | 2,926,940 |
| 40758333 | Macroamylase [Presence] in Pleural fluid | LOINC | TRUE |  | 0.719 | 0 |
| 3036450 | Triglyceride in Chylomicrons [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.718 | 1,310 |
| 3035806 | Cholesterol.in chylomicrons [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.718 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.715 | 57,870 |
| 3005983 | Pathology report Cancer Narrative | LOINC | TRUE |  | 0.714 | 16,470 |
| 3965876 | Thrombin generation test [Interpretation] in Platelet poor plasma Narrative | LOINC | TRUE |  | 0.705 | 0 |
| 3052985 | von Willebrand evaluation [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.704 | 2,920 |
| 3032984 | Metabolic syndrome [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.701 | 14,240 |
| 2212703 | Fibrinolysins or coagulopathy screen, interpretation and report | CPT4 | TRUE |  | 0.701 | 662,570 |
| 3043962 | Cytokines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.695 | 0 |
| 1091828 | Rheumatoid arthritis disease activity [Score] in Serum or Plasma Qualitative | LOINC | TRUE |  | 0.695 | 0 |
| 645232 | Inflammatory illness severity [Score] in Blood by Calculated.mRNA expression | LOINC | FALSE |  | 0.694 | 0 |
| 46235363 | Resistin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.692 | 17,700 |
| 647994 | Insulin receptor Ab [Measurement] in Serum | LOINC | FALSE |  | 0.690 | 0 |
| 3005282 | Insulin receptor Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.690 | 0 |
| 4092037 | Cardiac pacemaker electrocardiographic pattern | SNOMED | TRUE |  | 0.689 | 0 |
| 3042945 | Cardiac monitor interpretation Narrative | LOINC | TRUE |  | 0.689 | 0 |
| 1091285 | Rheumatoid arthritis disease activity risk category [Score] in Serum or Plasma Qualitative | LOINC | TRUE |  | 0.688 | 0 |
| 647615 | Insulin Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.684 | 0 |
| 21494434 | Karyotype in Bone marrow | LOINC | TRUE |  | 0.683 | 17,050 |
| 3046092 | Insulin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.683 | 1,250 |
| 36659912 | Diabetes risk [Score] Calculated | LOINC | TRUE |  | 0.682 | 0 |
| 4252860 | Bone marrow culture | SNOMED | TRUE |  | 0.681 | 0 |
| 1091078 | Diabetes mellitus type 1 autoimmune panel - Serum or Plasma | LOINC | TRUE |  | 0.680 | 0 |
| 4205487 | Holter monitor test interpretation | SNOMED | TRUE |  | 0.676 | 0 |
| 36659738 | Gene fusion transcript details in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.676 | 0 |
| 3044296 | Interleukin 1 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.674 | 0 |
| 1002455 | Nonalcoholic steatohepatitis score in Serum or Plasma | LOINC | TRUE | 1 | 0.673 | 3,920 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.669 | 17,650 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.669 | 59,270 |
| 3044155 | Interleukin 6 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.667 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.666 | 0 |
| 4094377 | Bone marrow laboratory procedure | SNOMED | TRUE |  | 0.666 | 0 |
| 647128 | Immune complex [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.663 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.662 | 131,460 |
| 21493621 | Subtelomere analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.657 | 0 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.654 | 0 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.643 | 2,719,960 |
| 3016652 | QRS complex [Interpretation] by EKG | LOINC | TRUE |  | 0.636 | 0 |
| 1988463 | Pacemaker Atrial electrical activity captured | LOINC | TRUE |  | 0.630 | 0 |
| 4043761 | Bone marrow examination | SNOMED | TRUE |  | 0.629 | 803,960 |
| 1259729 | D13S319 deletion in Bone marrow by FISH | LOINC | TRUE |  | 0.629 | 0 |
| 44786880 | Cytochemical stains in Bone marrow Narrative | LOINC | TRUE |  | 0.626 | 0 |
| 44786878 | Immunohistochemical stains in Bone marrow Narrative | LOINC | TRUE |  | 0.625 | 0 |
| 1988903 | Pacemaker Ventricular electrical activity captured | LOINC | TRUE |  | 0.621 | 0 |
| 1091264 | Cells.recipient derived/cells in Bone marrow by Molecular genetics method --post stem cell transplant | LOINC | TRUE | % | 0.619 | 0 |
| 3030987 | CD1 blasts in Bone marrow | LOINC | TRUE |  | 0.617 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.611 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.606 | 0 |
| 3031442 | DNA index in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.593 | 0 |
| 36660157 | Sarcoma targeted gene fusion transcript analysis in Tissue by Sequencing | LOINC | TRUE |  | 0.592 | 0 |
| 3964908 | in Blood or Tissue by FISH | LOINC | TRUE |  | 0.590 | 0 |
| 3048597 | Karyotype [Identifier] in Tissue from Fetus Nominal | LOINC | TRUE |  | 0.590 | 0 |
| 1259701 | Karyotype [Identifier] in Tissue from Fetus Narrative | LOINC | TRUE |  | 0.588 | 0 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.585 | 0 |
| 19644112 | GASK1B::TMEM144 gene fusion measurement | OMOP Genomic | FALSE |  | 0.582 | 0 |
| 3041893 | Gene XXX mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.581 | 6,390 |
| 3028175 | Heavy metals [Identifier] in Tissue | LOINC | TRUE |  | 0.578 | 0 |
| 3038971 | TH gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.576 | 0 |
| 37398966 | Histology laboratory test | SNOMED | TRUE |  | 0.575 | 65,290 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.574 | 0 |
| 19644201 | IGK::TPD52 gene fusion measurement | OMOP Genomic | FALSE |  | 0.573 | 0 |
| 3032311 | GALT gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.572 | 3,450 |
| 3031196 | DNA index 2 in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.572 | 0 |
| 3014845 | Stager.pathology Cancer | LOINC | TRUE |  | 0.571 | 0 |
| 3031431 | DNA index 3 in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.569 | 0 |
| 43055123 | DNA double strand [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.569 | 11,070 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.560 | 0 |
| 46236023 | DNA analysis discrete sequence variation basic associated observations panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.553 | 0 |
| 3015081 | Mycobacterium tuberculosis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.552 | 0 |
| 3966771 | DNAI1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.550 | 0 |
| 3035405 | HTLV I+II DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.547 | 1,270 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2636 | -patlis2 |  |  | 135 | 70 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2637 | b-dnaex | form | form | 420 | 412 | 35% | name+unit | 100 |  |  |  |  |  | -DNA, eristys | Blood |  | DNA isolation in Blood |
| 2638 | b-dnaex |  |  | 766 | 731 | 65% | name | 100 |  |  |  |  |  | -DNA, eristys | Blood |  | DNA isolation in Blood |
| 2639 | b-everoli | ug/l | ug/l | 275 | 18 | 92% | name+unit | 0 |  |  | A[65] |  | B -Everolimuusi |  | Blood |  | Everolimus [Mass/volume] in Blood |
| 2640 | b-everolimuusi | ug/l | ug/l | 101 | 10 | 100% | name+unit | 0 |  |  |  |  |  |  | Blood |  | Everolimus [Mass/volume] in Blood |
| 2641 | b-kllfish |  |  | 245 | 196 | 100% | name | 100 |  |  | N[84] |  |  |  | Blood |  | Chromosome analysis [Interpretation] in Blood by FISH |
| 2642 | b-sirolim | ug/l | ug/l | 463 | 48 | 90% | name+unit | 0.86 |  |  |  |  | B -Sirolimuusi |  | Blood |  | Sirolimus [Mass/volume] in Blood |
| 2643 | bm-dnaex |  |  | 148 | 122 | 77% | name | 100 |  |  |  |  |  | -DNA, eristys | Bone marrow |  | DNA isolation in Bone marrow |
| 2644 | hyytlaus |  |  | 281 | 271 | 100% | name | 100 |  |  | N[159] |  |  |  |  |  | Coagulation study [Interpretation] |
| 2645 | p-apcres |  |  | 265 | 228 | 95% | name+values | 15.85 | [1.8, 2, 2.5, 2.7, 2.8, 3, 3, 3.2, 3.5] | AF[2.2,] AM[2.2,] | N[37];A[30];L[15];H[10] |  | P -APC-resistenssi |  | Plasma |  | Activated protein C resistance [Ratio] in Plasma |
| 2646 | patlislaus |  |  | 454 | 447 | 100% | name | 100 |  |  |  |  |  |  |  |  | Surgical pathology report addendum |
| 2647 | pf-chylus |  |  | 174 | 125 | 100% | name | 100 |  |  | N[39] |  |  |  | Pleural fluid |  | Chylomicrons [Presence] in Pleural fluid |
| 2648 | pt-pituus | cm | cm | 348 | 334 | 100% | name+unit+values | 0.29 | [160, 163, 165, 167, 169.5, 172, 175, 179, 183] |  |  |  |  |  | Patient |  | Body height |
| 2649 | pt-tahdist |  |  | 211 | 209 | 100% | name | 100 |  |  | N[73] |  |  |  | Patient |  | Cardiac pacemaker evaluation [Interpretation] |
| 2650 | s-9-hrisp | nmol/l | nmol/l | 357 | 231 | 72% | name+unit+values | 0.56 | [20, 32.4, 39, 45.6, 54, 64.9, 84.6, 103.2, 141] |  | N[98] |  |  |  | Serum |  | 9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma |
| 2651 | s-9-hrisp |  |  | 141 | 77 | 28% | name | 21.28 |  |  |  | BELOW 14% |  |  | Serum |  | 9-Hydroxyrisperidone in Serum or Plasma |
| 2652 | s-9hrispe | nmol/l | nmol/l | 177 | 103 | 88% | name+unit+values | 0 | [23.2, 32.8, 42.1, 46.8, 53.8, 66, 77.2, 86.6, 107.6] |  | N[31] |  |  |  | Serum |  | 9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma |
| 2653 | s-aridhas | ug/l | ug/l | 106 | 89 | 67% | name+unit+values | 0 | [141, 203, 233, 284, 324, 360, 420, 485, 645] |  | N[37];A[17];H[7] |  |  |  | Serum |  | Aripiprazole+Dehydroaripiprazole [Mass/volume] in Serum or Plasma |
| 2654 | s-diabetesresistenssi |  |  | 267 | 245 | 100% | name+values | 0 | [60, 68, 73, 77, 82, 86, 88, 90, 93] |  |  |  |  |  | Serum |  | Diabetes resistance [Score] in Serum or Plasma |
| 2655 | s-sumrisp | nmol/l | nmol/l | 167 | 120 | 49% | name+unit+values | 2.99 | [33, 45, 57, 67.9, 81, 97.6, 113.1, 151, 195.2] |  | N[43];A[19];L[18];H[25] |  |  |  | Serum |  | Risperidone+9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma |
| 2656 | s-sumrisp |  |  | 175 | 128 | 51% | name | 94.29 |  |  | N[53] |  |  |  | Serum |  | Risperidone+9-Hydroxyrisperidone in Serum or Plasma |
| 2657 | s-tulehdus |  |  | 267 | 245 | 100% | name+values | 0 | [58, 65, 68, 70, 73, 75, 77, 80, 85] |  |  |  |  |  | Serum |  | Inflammation [Score] in Serum or Plasma |
| 2658 | tr13risuh |  |  | 461 | 439 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 13 risk [Likelihood] |
| 2659 | tr18risuh |  |  | 461 | 439 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 18 risk [Likelihood] |
| 2660 | ts-padfish |  |  | 294 | 279 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Chromosome analysis [Interpretation] in Tissue by FISH |
| 2661 | ts-patlask |  |  | 281 | 244 | 100% | name | 100 |  |  | N[99] |  |  |  | Tissue |  | Pathology study in Tissue |
| 2662 | ts-tmrfuus |  |  | 150 | 143 | 100% | name | 100 |  |  | N[120] |  |  |  | Tissue |  | Gene fusion [Identifier] in Tissue |
| 2663 | tu-fish | form | form | 102 | 99 | 35% | name+unit | 100 |  |  |  |  |  | Fluoresenssi in situ hybridisaatiotutkimus, virtsan solut |  |  | Chromosome analysis [Interpretation] in Urine by FISH |
| 2664 | tu-fish |  |  | 193 | 177 | 65% | name | 100 |  |  |  |  |  | Fluoresenssi in situ hybridisaatiotutkimus, virtsan solut |  |  | Chromosome analysis [Interpretation] in Urine by FISH |
| 2665 | tunnistus |  |  | 128 | 97 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |

