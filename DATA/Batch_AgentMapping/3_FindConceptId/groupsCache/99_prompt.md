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
  - **A code that tests for several analytes or pathogens at once is a panel, not its first one.** When the name or `LongName` joins them (`ja`, `+`, or an abbreviation built from several, such as a respiratory test for influenza A and B and SARS-CoV-2), take the panel that covers all of them; mapping it to one of them silently drops the others.
  - **A row with no unit and no values of a bundle code is the order, not a value.** The same `TEST_NAME` often also arrives with a unit and numbers (a component reported under the panel's code); that does not make the empty row a component. If the code orders a bundle, answer the panel for the row with no unit and no values, whatever its other rows are.
  - **The cells of a body fluid** (`Li-`, `Pf-`, `Sy-`, `As-`, `Pd-Solut`: *solut*, cells) are counted and classified together; for the row with no unit and no values, take the fluid's `Cell count panel` when the candidates offer one, not `Cells [#/volume]`.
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
Here is group 99.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006610 | Coxiella burnetii Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 0 |
| 3004176 | fentaNYL [Presence] in Urine | LOINC | TRUE |  | 1.000 | 357,830 |
| 3011708 | FEV1 measured/predicted | LOINC | TRUE |  | 1.000 | 466,750 |
| 3005600 | FVC measured/predicted | LOINC | TRUE |  | 1.000 | 87,500 |
| 42868459 | FEV1/FVC --post bronchodilation | LOINC | TRUE |  | 1.000 | 148,800 |
| 3011505 | FEV1/FVC | LOINC | TRUE |  | 1.000 | 3,314,540 |
| 3029569 | Fibrillarin Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 7,990 |
| 1092112 | Fibrillarin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 36714577 | Fibrosis-4 index | SNOMED | TRUE |  | 1.000 | 0 |
| 1176102 | Trichomonas vaginalis [Presence] in Vaginal fluid by Light microscopy | LOINC | TRUE |  | 1.000 | 0 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.958 | 9,850 |
| 3004424 | FVC post bronchodilation measured/predicted | LOINC | TRUE |  | 0.957 | 163,730 |
| 3027000 | Coxiella burnetii phase 2 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.953 | 0 |
| 3010393 | Coxiella burnetii phase 1 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.951 | 0 |
| 3041416 | Fibrillarin Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.948 | 0 |
| 42529531 | Fibrillarin Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.946 | 0 |
| 3023550 | FEV1 --post bronchodilation | LOINC | TRUE |  | 0.943 | 163,210 |
| 3022830 | FEV1 Predicted --post bronchodilation | LOINC | TRUE |  | 0.940 | 8,650 |
| 40763806 | fentaNYL [Presence] in Specimen | LOINC | TRUE |  | 0.938 | 27,440 |
| 3002655 | Coxiella burnetii Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.937 | 0 |
| 37020440 | Trichomonas vaginalis [Presence] in Genital specimen by Light microscopy | LOINC | TRUE |  | 0.936 | 0 |
| 3015944 | Coxiella burnetii Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.935 | 0 |
| 42529050 | Fibrillarin IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.929 | 1,570 |
| 3006270 | Folate [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.927 | 0 |
| 3020076 | FVC pre bronchodilation measured/predicted | LOINC | TRUE |  | 0.925 | 645,000 |
| 40762735 | fentaNYL [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.922 | 405,930 |
| 42529530 | Fibrillarin Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 3,020 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.919 | 8,070 |
| 647779 | Fibrillarin Ab [Measurement] in Serum | LOINC | FALSE |  | 0.918 | 0 |
| 3002253 | Trichomonas vaginalis [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.916 | 3,991,070 |
| 3008477 | fentaNYL [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.916 | 11,300 |
| 1175326 | Trichomonas vaginalis [Presence] in Cervix by Light microscopy | LOINC | TRUE |  | 0.915 | 0 |
| 3042448 | fentaNYL [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.912 | 716,980 |
| 43055242 | Trichomonas vaginalis [Presence] in Prostatic fluid by Light microscopy | LOINC | TRUE |  | 0.910 | 0 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.905 | 1,440 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.905 | 61,170 |
| 3032768 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE |  | 0.902 | 0 |
| 3004086 | Coxiella burnetii IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.896 | 0 |
| 42870366 | Fibrin D-dimer [Mass/volume] in Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.896 | 26,150 |
| 645697 | fentaNYL [Measurement] in Urine | LOINC | FALSE |  | 0.896 | 0 |
| 3035565 | Coxiella burnetii IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.895 | 0 |
| 3019480 | FEV1 Predicted --pre bronchodilation | LOINC | TRUE |  | 0.894 | 0 |
| 3009480 | Coxiella burnetii phase 2 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.894 | 0 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.894 | 4,080 |
| 3010384 | Coxiella burnetii phase 1 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.893 | 0 |
| 37170189 | Coxiella burnetii phase II antibody titre in serum by complement fixation | SNOMED | TRUE |  | 0.893 | 0 |
| 3028897 | Trichomonas sp [Presence] in Urine by Light microscopy | LOINC | TRUE |  | 0.889 | 2,941,920 |
| 3048530 | Fibrin D-dimer DDU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.888 | 228,960 |
| 37021210 | Fibrin D-dimer [Mass/volume] in Blood by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.885 | 0 |
| 3039126 | Fibrillarin Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.884 | 0 |
| 3007785 | fentaNYL [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.881 | 1,089,430 |
| 3022891 | FEV1 Predicted | LOINC | TRUE |  | 0.880 | 647,080 |
| 21493694 | Trichomonas sp [Presence] in Semen by Light microscopy | LOINC | TRUE |  | 0.874 | 0 |
| 3026640 | FEV 25%-75% post bronchodilation measured/predicted | LOINC | TRUE |  | 0.873 | 0 |
| 37208754 | Fibrinogen mass concentration in plasma | SNOMED | TRUE |  | 0.868 | 0 |
| 3024653 | FEV1 | LOINC | TRUE |  | 0.868 | 6,682,300 |
| 40761480 | fentaNYL+Norfentanyl [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.866 | 82,920 |
| 43533958 | fentaNYL [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.864 | 22,720 |
| 3005025 | FEV1 --pre bronchodilation | LOINC | TRUE |  | 0.863 | 646,720 |
| 3051714 | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.861 | 1,760,430 |
| 3024594 | FEV1/FVC Predicted | LOINC | TRUE |  | 0.861 | 647,240 |
| 3010896 | FEV 25%-75% measured/predicted | LOINC | TRUE |  | 0.860 | 0 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.860 | 0 |
| 40768812 | fentaNYL+Norfentanyl [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.859 | 44,810 |
| 3032246 | Trichomonas vaginalis Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.858 | 11,020 |
| 4294874 | FEV1 after bronchodilation | SNOMED | TRUE |  | 0.858 | 46,980 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.858 | 358,790 |
| 42868462 | FEF 25-75% --post bronchodilation | LOINC | TRUE |  | 0.857 | 37,150 |
| 3047204 | Trichomonas vaginalis [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.856 | 81,010 |
| 3027461 | FEV 25%-75% pre bronchodilation measured/predicted | LOINC | TRUE |  | 0.855 | 0 |
| 3044947 | aPTT.lupus sensitive in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.854 | 11,420 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.853 | 0 |
| 3021960 | Folate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.852 | 172,080 |
| 4196583 | FEV1/FVC percent | SNOMED | TRUE |  | 0.850 | 0 |
| 3011832 | Coagulation factor VIII activity [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.845 | 2,190 |
| 1616312 | Fibrinogen [Mass/volume] in Blood by calculation | LOINC | TRUE | mg/L | 0.843 | 3,430,800 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.842 | 41,598,930 |
| 3002112 | Folate [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.842 | 9,457,600 |
| 1469950 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Bovine factor X substrate + Chromogenic | LOINC | TRUE | % | 0.842 | 0 |
| 37172928 | D-dimer mass concentration in plasma | SNOMED | TRUE |  | 0.842 | 0 |
| 3052716 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.838 | 3,550 |
| 36032410 | aPTT.lupus sensitive.factor substitution in Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE | s | 0.838 | 0 |
| 36031617 | aPTT.lupus sensitive.factor substitution in Platelet poor plasma by Coagulation assay --1H post incubation with 1:1 normal plasma | LOINC | TRUE | s | 0.835 | 0 |
| 3019309 | Folate [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.834 | 5,340 |
| 3013720 | FEV1/FEV total | LOINC | TRUE |  | 0.834 | 10,750 |
| 3027408 | Cryofibrinogen [Mass/volume] in Blood | LOINC | TRUE |  | 0.833 | 2,690 |
| 3020066 | Coagulation factor XIII activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.832 | 5,040 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.832 | 0 |
| 3041793 | FEV2/FEV total | LOINC | TRUE |  | 0.830 | 0 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.830 | 0 |
| 3004313 | Fibronectin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.830 | 0 |
| 44811460 | Percentage of predicted forced vital capacity after bronchodilation | SNOMED | TRUE |  | 0.827 | 0 |
| 3030959 | Coagulation factor X activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.825 | 4,170 |
| 44811087 | FVC (forced vital capacity) post bronchodilator percentage change | SNOMED | TRUE |  | 0.822 | 0 |
| 647499 | Fibrin D-dimer [Mass/volume] in Serum, Plasma or Blood by Immunoassay.FEU | LOINC | FALSE |  | 0.821 | 0 |
| 4250005 | Forced expiratory volume 1 (FEV1)/ forced vital capacity (FVC) ratio after bronchodilator | SNOMED | TRUE |  | 0.820 | 0 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.819 | 7,649,810 |
| 3052648 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.FEU | LOINC | TRUE | mg/L | 0.819 | 176,770 |
| 40759842 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.819 | 0 |
| 36304905 | Coagulation factor IX activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.817 | 0 |
| 3012335 | Coagulation factor VIII Activity.Xa activator [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.816 | 0 |
| 3013178 | Coagulation factor XIII Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.816 | 0 |
| 40768347 | FEV6 Predicted | LOINC | TRUE |  | 0.813 | 0 |
| 3038606 | aPTT.lupus insensitive in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.813 | 0 |
| 3026136 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation.2 stage | LOINC | TRUE | % | 0.810 | 1,060 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.809 | 8,740 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.808 | 48,490 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.807 | 30,113,660 |
| 40766287 | aPTT actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.805 | 0 |
| 3024402 | Coagulation factor VII+Acarboxy Ag activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.805 | 0 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.805 | 0 |
| 40765087 | Chromosome analysis.interphase panel - Amniotic fluid by FISH | LOINC | TRUE |  | 0.805 | 0 |
| 3026785 | Coagulation factor VII activity actual/normal [Molar ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.804 | 0 |
| 3044009 | aPTT.lupus sensitive (LA screen) | LOINC | TRUE | s | 0.804 | 285,390 |
| 1002269 | aPTT.lupus sensitive in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | s | 0.804 | 61,100 |
| 3002846 | Reticulin Ab [Presence] in Serum | LOINC | TRUE |  | 0.804 | 0 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 0.803 | 0 |
| 37209010 | D-dimer FEU (fibrinogen equivalent units) mass concentration in whole blood | SNOMED | TRUE |  | 0.803 | 0 |
| 46235692 | aPTT.lupus sensitive/aPTT.lupus sensitive W excess phospholipid (screen to confirm ratio) | LOINC | TRUE | 1 | 0.803 | 14,260 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.800 | 702,620 |
| 46235122 | aPTT.lupus sensitive with 1:1 PNP actual/Normal (normalized LA mix) | LOINC | TRUE | % | 0.800 | 2,050 |
| 645985 | Folate [Measurement] in Blood | LOINC | FALSE |  | 0.800 | 0 |
| 3052074 | Coagulation factor VIII Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.799 | 2,770 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.798 | 14,530 |
| 3052964 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation.derived | LOINC | TRUE | g/L | 0.797 | 243,480 |
| 3037202 | Fibrin+Fibrinogen fragments [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.796 | 66,690 |
| 3010568 | Globulin [Mass/volume] in Plasma | LOINC | TRUE | g/L | 0.794 | 5,787,200 |
| 1002376 | aPTT.lupus sensitive.excess phospholipid actual/normal in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | % | 0.792 | 0 |
| 3016819 | Reticulin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.792 | 2,490 |
| 3048518 | aPTT.lupus sensitive actual/normal (normalized LA screen) | LOINC | TRUE |  | 0.791 | 9,210 |
| 3002348 | Coagulation factor XII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.791 | 6,310 |
| 37174157 | Coagulation factor VIII arbitrary concentration in plasma | SNOMED | TRUE |  | 0.790 | 0 |
| 3042636 | FEV3/FEV total | LOINC | TRUE |  | 0.790 | 0 |
| 37174166 | Coagulation factor XIII arbitrary concentration in plasma | SNOMED | TRUE |  | 0.788 | 0 |
| 36660277 | F2 gene.c.20210G>A and c.1691G>A panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.788 | 0 |
| 46235123 | aPTT.lupus sensitive with 1:1 PNP (LA mix) | LOINC | TRUE | s | 0.786 | 90,980 |
| 1091380 | TIF1-gamma Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.784 | 0 |
| 3036987 | Folate [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.784 | 15,426,500 |
| 37172678 | Folate molar concentration in whole blood | SNOMED | TRUE |  | 0.783 | 0 |
| 3035613 | Coagulation factor XIII activated [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.782 | 1,190 |
| 3009393 | Reticulin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.782 | 1,060 |
| 3001850 | Coagulation factor XI activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.782 | 10,350 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.781 | 7,810 |
| 1002443 | aPTT.lupus sensitive.excess phospholipid in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | s | 0.779 | 0 |
| 3048264 | Fibrosis score | LOINC | TRUE | 1 | 0.779 | 181,520 |
| 3042436 | aPTT in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.779 | 0 |
| 4150245 | Expected FEV1/FVC ratio | SNOMED | TRUE |  | 0.776 | 0 |
| 3009299 | Lupus anticoagulant neutralization platelet [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.776 | 58,100 |
| 1616617 | Liver fibrosis score panel by Calculated by FIB4 | LOINC | TRUE |  | 0.776 | 0 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.776 | 0 |
| 3005794 | Folate [Presence] in Blood | LOINC | TRUE |  | 0.775 | 0 |
| 37174108 | Fibrinogen mass concentration in plasma by Clauss technique | SNOMED | TRUE |  | 0.775 | 0 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.774 | 58,160 |
| 46235801 | aPTT.lupus sensitive W excess phospholipid actual/Normal (normalized LA confirm) | LOINC | TRUE | % | 0.774 | 14,200 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.772 | 0 |
| 4253179 | Forced vital capacity (FVC)/expected Forced vital capacity (FVC) percent | SNOMED | TRUE |  | 0.771 | 0 |
| 3018955 | Inspiratory capacity measured/predicted | LOINC | TRUE |  | 0.771 | 0 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.770 | 795,060 |
| 36676223 | NAFLD (Non-Alcoholic Fatty Liver Disease) fibrosis score | SNOMED | TRUE |  | 0.769 | 0 |
| 40765108 | Chromosome analysis panel by FISH | LOINC | TRUE |  | 0.768 | 86,190 |
| 21493621 | Subtelomere analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.767 | 0 |
| 3053279 | X and Y chromosome [Interpretation] in Blood or Marrow by FISH--post bone marrow transplant | LOINC | TRUE |  | 0.765 | 0 |
| 3033826 | Folate [Interpretation] in Blood | LOINC | TRUE |  | 0.764 | 0 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.764 | 3,020 |
| 1616554 | Liver fibrosis score in Serum Calculated by FIB4 | LOINC | TRUE | 1 | 0.762 | 10,600 |
| 40757581 | CYP2C9 and VKORC1 panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.759 | 0 |
| 40482503 | Percentage of predicted forced vital capacity | SNOMED | TRUE |  | 0.757 | 36,280 |
| 3031349 | 5-Methyltetrahydrofolate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.756 | 0 |
| 40765088 | Chromosome analysis.prenatal panel by FISH | LOINC | TRUE |  | 0.754 | 0 |
| 42742303 | F5 (coagulation factor V) (eg, hereditary hypercoagulability) gene analysis, Leiden variant | CPT4 | TRUE |  | 0.750 | 1,603,720 |
| 40485063 | Detection of factor V Leiden mutation and prothrombin G20210A mutation | SNOMED | TRUE |  | 0.745 | 0 |
| 40758363 | Alpha thalassemia gene panel - Blood by Molecular genetics method | LOINC | TRUE |  | 0.742 | 0 |
| 1092066 | VWF and GP1BA gene mutation analysis in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.736 | 0 |
| 43534060 | CYP2D6 gene and CYP2C19 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.734 | 0 |
| 1091071 | Hereditary bleeding disorders factor and von Willebrand multigene analysis in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.730 | 0 |
| 3040040 | HTT gene mutation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.728 | 0 |
| 1092115 | Hereditary thrombosis disorders multigene analysis in Blood by Molecular genetics method | LOINC | TRUE |  | 0.727 | 0 |
| 40760526 | Reticulin Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.721 | 9,820 |
| 42528593 | TIF1-gamma Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.716 | 4,730 |
| 738874 | Bronchodilatation test | OMOP Extension | TRUE |  | 0.702 | 0 |
| 36674756 | Liver transient elastography fibrosis score | SNOMED | TRUE |  | 0.695 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.694 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.694 | 0 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.691 | 0 |
| 646017 | Liver fibrosis progression [Interpretation] in Serum or Blood by Calculated by FIB4 Narrative | LOINC | FALSE |  | 0.677 | 0 |
| 1761797 | Liver fibrosis score in Serum or Plasma by Calculated.Agile4 | LOINC | TRUE | 1 | 0.671 | 0 |
| 1761552 | Liver fibrosis score in Serum or Plasma by Calculated.Agile3+ | LOINC | TRUE | 1 | 0.668 | 0 |
| 46236279 | Liver fibrosis score in Serum or Plasma Calculated by FibroMeter | LOINC | TRUE | 1 | 0.666 | 5,250 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4480 | -fibrc |  |  | 132 | 132 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fibrinogen [Mass/volume] in Plasma |
| 4481 | -fibrillarin(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | Fibrillarin Ab [Presence] in Serum by Immunoblot |
| 4482 | -fishhyb |  |  | 174 | 164 | 78% | name | 100 |  |  |  |  |  |  |  |  | Chromosome analysis.interphase [Interpretation] by FISH |
| 4483 | b-fidd-pt | mg/l | mg/l | 187 | 167 | 76% | name+unit+values | 0 | [0.19, 0.2, 0.3, 0.39, 0.5, 0.6, 0.82, 1.15, 2.16] | AF[0,0.49] AM[0,0.5] | N[33];A[87] |  |  |  | Blood |  | Fibrin D-dimer [Mass/volume] in Blood |
| 4484 | b-fiddp | mg/l | mg/l | 777 | 704 | 86% | name+unit+values | 0 | [0.1, 0.2, 0.2, 0.2, 0.3, 0.3, 0.4, 0.5, 1] |  | H[151] |  |  |  | Blood |  | Fibrin D-dimer [Mass/volume] in Blood |
| 4485 | b-fiddp |  |  | 122 | 110 | 14% | name | 100 |  |  |  | NEG 18%, BELOW 70% |  |  | Blood |  | Fibrin D-dimer [Mass/volume] in Blood |
| 4486 | b-fvfii-d |  |  | 765 | 704 | 94% | name | 100 |  |  | N[8] | POS 9%, NEG 71% |  |  | Blood | DNA test | Factor V Leiden and Factor II gene mutation panel - Blood by Molecular genetics method |
| 4487 | bm-fish-mm |  |  | 127 | 110 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH |
| 4488 | bm-fishmm |  |  | 147 | 130 | 84% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH |
| 4489 | bm-fishvar |  |  | 149 | 141 | 100% | name | 100 |  |  | N[61] |  |  |  | Bone marrow |  | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH |
| 4490 | fb-folat | nmol/l | nmol/l | 247 | 218 | 96% | name+unit+values | 0 | [116, 141, 164, 203, 256, 338, 384, 444, 579] | AF[150,] AM[150,] | N[247] |  |  |  | Fasting blood; Foreign body / implant |  | Folate [Moles/volume] in Blood --fasting |
| 4491 | fev |  |  | 178 | 148 | 100% | name+values | 41.01 | [55, 62, 69, 72, 74, 75, 78, 80, 84] |  |  |  |  |  |  |  | FEV1/FVC |
| 4492 | fev/brdil |  |  | 163 | 138 | 100% | name+values | 36.2 | [56, 64, 71, 75, 77, 79, 81, 83, 86] |  |  |  |  |  |  |  | FEV1/FVC --post bronchodilation |
| 4493 | fev1 |  |  | 217 | 170 | 80% | name+values | 51.61 | [49, 59, 70, 74, 79, 84, 87, 93, 103] |  | N[37] |  |  |  |  |  | FEV1 measured/predicted |
| 4494 | fev1/brdil |  |  | 163 | 138 | 100% | name+values | 36.2 | [54, 61, 73, 76, 82, 88, 91, 97, 106] |  |  |  |  |  |  |  | FEV1 measured/predicted --post bronchodilation |
| 4495 | fibrillar |  |  | 466 | 436 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Fibrillarin Ab [Presence] in Serum |
| 4496 | fish-dg |  |  | 519 | 421 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chromosome analysis.interphase [Interpretation] by FISH |
| 4497 | fish-i-kll |  |  | 124 | 88 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chromosome analysis.interphase [Interpretation] by FISH |
| 4498 | fish-i-mm |  |  | 220 | 192 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chromosome analysis.interphase [Interpretation] by FISH |
| 4499 | fish-mrd |  |  | 229 | 54 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chromosome analysis.interphase [Interpretation] by FISH |
| 4500 | fl-flag |  |  | 134 | 85 | 100% | name | 100 |  |  | A[24] | NEG 83% |  |  | Vaginal discharge |  | Trichomonas vaginalis [Presence] in Vaginal fluid by Light microscopy |
| 4501 | fvc |  |  | 198 | 167 | 89% | name+values | 46.46 | [63, 73, 78, 82, 86, 91, 96, 101, 107] |  | N[20] |  |  |  |  |  | FVC measured/predicted |
| 4502 | fvc/brdil |  |  | 163 | 138 | 100% | name+values | 36.2 | [68, 75, 81, 84, 87, 93, 96, 101, 106] |  |  |  |  |  |  |  | FVC measured/predicted --post bronchodilation |
| 4503 | fyl |  |  | 297 | 74 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Fentanyl [Presence] in Urine |
| 4504 | fyl10 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fentanyl [Presence] in Urine |
| 4505 | p-fibr. | g/l | g/l | 813 | 745 | 95% | name+unit+values | 0 | [2.1, 2.4, 2.7, 2.9, 3.2, 3.4, 3.7, 4.2, 5] | AF[2,4] | N[217];A[131];L[24];H[75] |  |  |  | Plasma |  | Fibrinogen [Mass/volume] in Plasma |
| 4506 | p-fibrspr | g/l | g/l | 138 | 132 | 77% | name+unit+values | 0.72 | [2.7, 3.1, 3.4, 3.6, 3.8, 4, 4.2, 4.6, 5.3] | AF[1.8,4] | A[54] |  |  |  | Plasma |  | Fibrinogen [Mass/volume] in Plasma |
| 4507 | p-fidd,tk |  |  | 296 | 261 | 100% | name+values | 5.07 | [0.15, 0.22, 0.27, 0.32, 0.4, 0.52, 0.68, 0.98, 1.56] |  |  | BELOW 4% |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Plasma |
| 4508 | p-fidd-hy | mg/l | mg/l | 119 | 114 | 66% | name+unit+values | 0 | [0.2, 0.22, 0.3, 0.36, 0.48, 0.6, 0.8, 1.1, 2.1] |  | A[33];H[12] |  |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Plasma |
| 4509 | p-fidd-lb | mg/l | mg/l | 808 | 613 | 93% | name+unit+values | 0 | [0.2, 0.2, 0.3, 0.3, 0.4, 0.5, 0.7, 1, 1.7] |  | A[305] |  |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Plasma |
| 4510 | p-fiddpik | mg/l | mg/l | 310 | 275 | 70% | name+unit+values | 0 | [0.2, 0.2, 0.3, 0.33, 0.4, 0.49, 0.63, 0.84, 1.32] |  | N[6];A[92];H[29] |  |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Plasma |
| 4511 | p-fiddpik |  |  | 130 | 122 | 30% | name | 100 |  |  | N[14];A[7] | ABOVE 5%, BELOW 88% |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Plasma |
| 4512 | p-fs | s | s | 319 | 270 | 17% | name+unit+values | 0 | [28, 29, 31, 32, 33, 35, 37, 39, 46] |  |  |  |  |  | Plasma |  | aPTT [Time] in Plasma by Coagulation assay |
| 4513 | p-fs |  |  | 1596 | 1324 | 83% | name | 100 |  |  | N[32] |  |  |  | Plasma |  | aPTT [Time] in Plasma by Coagulation assay |
| 4514 | p-fsl | s | s | 1808 | 1477 | 95% | name+unit+values | 0 | [24, 25, 26, 26, 27, 28, 29, 31, 34] |  | N[9] |  |  |  | Plasma |  | aPTT.lupus sensitive [Time] in Plasma by Coagulation assay |
| 4515 | p-fsl/fs |  |  | 1900 | 1514 | 100% | name+values | 83.42 | [0.93, 0.98, 1.01, 1.03, 1.06, 1.1, 1.14, 1.19, 1.27] |  | N[33] |  |  |  | Plasma |  | aPTT.lupus sensitive/aPTT [Ratio] in Plasma by Coagulation assay |
| 4516 | p-fviii. | % | % | 28772 | 11058 | 93% | name+unit+values | 0 | [100, 128, 149, 171, 193, 217, 246, 283, 344] | AF[60,160] AM[60,160] MF[60,160] MM[60,160] | N[3856];A[9842];L[238];H[9486] |  |  |  | Plasma |  | Coagulation factor VIII activity actual/normal [Relative activity] in Plasma |
| 4517 | p-fviii. |  |  | 2054 | 1133 | 7% | name+values | 76.24 | [102, 122, 137, 154, 170, 188, 206, 229, 275] | AF[60,160] AM[60,160] MF[60,160] | N[575];A[195];L[6];H[342] | ABOVE 10%, BELOW <1% |  |  | Plasma |  | Coagulation factor VIII activity actual/normal [Relative activity] in Plasma |
| 4518 | p-fviiikr | % | % | 123 | 28 | 71% | name+unit | 0 |  |  | N[106] |  |  |  | Plasma |  | Coagulation factor VIII activity actual/normal [Relative activity] in Plasma by Chromogenic method |
| 4519 | p-fviiit | % | % | 361 | 145 | 90% | name+unit+values | 0 | [17, 39, 57, 87, 109, 132, 147, 189, 227] |  | A[207] |  |  |  | Plasma |  | Coagulation factor VIII activity actual/normal [Relative activity] in Plasma |
| 4520 | p-fxiii. | % | % | 814 | 746 | 97% | name+unit+values | 0 | [69, 81, 90, 100, 110, 120, 130, 139, 147] | AF[76,156] | N[250];A[88];L[44];H[17] |  |  |  | Plasma |  | Coagulation factor XIII activity actual/normal [Relative activity] in Plasma |
| 4521 | pt-fib-4 |  |  | 12780 | 9829 | 100% | name+values | 2.62 | [0.55, 0.75, 0.91, 1.06, 1.21, 1.39, 1.6, 1.9, 2.38] | AF[,2.67] AM[,2.67] | N[5297];A[256];H[426] |  |  |  | Patient |  | Fibrosis-4 index |
| 4522 | pt-fibrosis-4 |  |  | 198 | 158 | 100% | name+values | 1.01 | [0.6, 0.76, 0.86, 0.98, 1.2, 1.39, 1.71, 2.22, 3.27] |  | A[17];H[12] |  |  |  | Patient |  | Fibrosis-4 index |
| 4523 | pt-fvsirod |  |  | 441 | 332 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry pre and post bronchodilation panel |
| 4524 | pt-fvspdo6 |  |  | 226 | 150 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry pre and post bronchodilation panel |
| 4525 | pt-fvspid |  |  | 451 | 244 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry pre and post bronchodilation panel |
| 4526 | pt-fvspidl |  |  | 4655 | 3420 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry pre and post bronchodilation panel |
| 4527 | s-fibrilla | u/ml | u/ml | 150 | 147 | 55% | name+unit+values | 0 | [1, 1, 1, 1, 1, 2, 2, 2, 3] | AF[,7] | A[6] |  |  |  | Serum |  | Fibrillarin Ab [Units/volume] in Serum |
| 4528 | s-fibrilla |  |  | 124 | 122 | 45% | name | 100 |  |  |  |  |  |  | Serum |  | Fibrillarin Ab in Serum |
| 4529 | s-qfevcf |  |  | 211 | 191 | 100% | name | 100 |  |  |  | BELOW 97% |  |  | Serum |  | Coxiella burnetii Ab [Titer] in Serum by Complement fixation |
| 4530 | u-fyl |  |  | 145 | 12 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Urine |  | Fentanyl [Presence] in Urine |

