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
Here is group 245.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 14,770 |
| 3000764 | Benzodiazepines [Presence] in Urine | LOINC | TRUE |  | 1.000 | 3,467,410 |
| 3035732 | Benzodiazepines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 645,360 |
| 3004982 | Buprenorphine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 243,670 |
| 3007463 | Buprenorphine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 3,135,670 |
| 3014603 | Buprenorphine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 745,350 |
| 3014310 | Cannabinoids [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 576,000 |
| 3013830 | Methadone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 770,660 |
| 3023562 | Opiates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 1,023,680 |
| 3044011 | Niacin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 46234844 | Buprenorphine [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | ug/L | 0.976 | 0 |
| 40758434 | Fungus [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.966 | 48,660 |
| 40769760 | Cannabinoids synthetic [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.955 | 17,350 |
| 21491928 | Buprenorphine [Presence] in Blood by Confirmatory method | LOINC | TRUE |  | 0.942 | 0 |
| 3001797 | Niacin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.937 | 9,040 |
| 3052141 | Buprenorphine+Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.937 | 132,200 |
| 3052961 | Cannabinoids [Presence] in Specimen by Confirmatory method | LOINC | TRUE |  | 0.935 | 25,500 |
| 1988963 | Designer benzodiazepines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.931 | 0 |
| 3014941 | Methadone [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.921 | 260,110 |
| 3034447 | Opiates [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.920 | 84,550 |
| 43054903 | Holo-transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.920 | 0 |
| 3001272 | Opiates [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.919 | 0 |
| 3045942 | Benzodiazepines [Presence] in Specimen | LOINC | TRUE |  | 0.918 | 55,450 |
| 3051872 | Methadone [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.916 | 0 |
| 3036165 | Opiates [Presence] in Unknown substance by Confirmatory method | LOINC | TRUE |  | 0.914 | 0 |
| 1091400 | Fungus [Presence] in Tissue by KOH preparation | LOINC | TRUE |  | 0.913 | 0 |
| 3012131 | Cannabinoids [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.913 | 1,600,880 |
| 3000756 | Opiates [Presence] in Meconium by Confirmatory method | LOINC | TRUE |  | 0.912 | 0 |
| 3045532 | Bacteria [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.911 | 0 |
| 1001926 | Buprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.911 | 30,570 |
| 3021477 | Benzodiazepines [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.911 | 109,910 |
| 647589 | Buprenorphine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.909 | 0 |
| 647106 | Designer benzodiazepines [Presence] in Urine | LOINC | FALSE |  | 0.908 | 0 |
| 46235087 | Buprenorphine [Presence] in Saliva (oral fluid) by Confirmatory method | LOINC | TRUE |  | 0.907 | 10,370 |
| 3032729 | Buprenorphine [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.907 | 247,260 |
| 3013041 | Opiates [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.906 | 319,260 |
| 3003071 | Tetrahydrocannabinol [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.905 | 18,060 |
| 3016361 | Cannabinoids [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.904 | 0 |
| 3006932 | Cannabinoids [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.903 | 20,704,000 |
| 3050904 | Buprenorphine [Mass/volume] in Serum or Plasma by Confirmatory method | LOINC | TRUE | ug/L | 0.901 | 0 |
| 3049958 | Benzodiazepines [Presence] in Meconium by Confirmatory method | LOINC | TRUE |  | 0.901 | 0 |
| 3007682 | Benzodiazepines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.901 | 22,087,550 |
| 3036477 | Cannabinoids positive [Identifier] in Urine by Confirmatory method | LOINC | TRUE |  | 0.900 | 0 |
| 40761463 | Norbuprenorphine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.899 | 121,850 |
| 3043568 | Methadone+Metabolite [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.898 | 0 |
| 1247077 | Benzodiazepine in urine by confirmatory technique | SNOMED | TRUE |  | 0.898 | 0 |
| 44816554 | Opiates [Presence] in Saliva (oral fluid) by Confirmatory method | LOINC | TRUE |  | 0.896 | 20,840 |
| 3032223 | Cannabinoids [Presence] in Meconium by Confirmatory method | LOINC | TRUE |  | 0.894 | 0 |
| 3034789 | Benzodiazepines positive [Identifier] in Urine by Confirmatory method | LOINC | TRUE |  | 0.894 | 0 |
| 3028300 | Cannabinoids [Presence] in Urine | LOINC | TRUE |  | 0.894 | 647,870 |
| 21492680 | Niacin [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.893 | 0 |
| 43055087 | Benzodiazepines [Presence] in Saliva (oral fluid) by Confirmatory method | LOINC | TRUE |  | 0.893 | 15,500 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 0.892 | 9,729,720 |
| 40758432 | Fungus [Presence] in Skin by KOH preparation | LOINC | TRUE |  | 0.891 | 0 |
| 3006302 | Buprenorphine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.891 | 2,360,400 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.891 | 6,580,830 |
| 3006003 | Nicotinamide [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.890 | 2,320 |
| 40761460 | Buprenorphine+Norbuprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.890 | 19,000 |
| 3031951 | Benzodiazepines [Presence] in Blood | LOINC | TRUE |  | 0.889 | 35,930 |
| 43055018 | Methadone [Presence] in Saliva (oral fluid) by Confirmatory method | LOINC | TRUE |  | 0.889 | 20,140 |
| 3042871 | Bacteria [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.888 | 3,160 |
| 3008221 | Opiates positive [Identifier] in Urine by Confirmatory method | LOINC | TRUE |  | 0.888 | 0 |
| 3014028 | Methamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.887 | 155,360 |
| 647935 | Buprenorphine [Measurement] in Urine | LOINC | FALSE |  | 0.887 | 0 |
| 3012728 | Benzodiazepines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.886 | 192,410 |
| 37155636 | Buprenorphine mass concentration in serum | SNOMED | TRUE |  | 0.885 | 0 |
| 46235084 | Buprenorphine+Norbuprenorphine [Presence] in Saliva (oral fluid) by Confirmatory method | LOINC | TRUE |  | 0.885 | 0 |
| 1092282 | Methadone Confirmatory panel - Urine | LOINC | TRUE |  | 0.884 | 0 |
| 3005639 | oxyCODONE [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.884 | 817,620 |
| 3039741 | Norbuprenorphine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.883 | 45,780 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.883 | 25,430,930 |
| 1175388 | Benzodiazepines panel - Urine by Confirmatory method | LOINC | TRUE |  | 0.883 | 0 |
| 3015093 | Bacteria [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.880 | 8,220 |
| 42868608 | Yeast.hyphae [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.879 | 0 |
| 647235 | Benzodiazepines [Measurement] in Urine | LOINC | FALSE |  | 0.875 | 0 |
| 40758444 | Yeast [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.874 | 0 |
| 40758433 | Fungus [Presence] in Sputum by KOH preparation | LOINC | TRUE |  | 0.873 | 55,230 |
| 3049465 | Glutathione.oxidized/Glutathione.reduced [Molar ratio] in Red Blood Cells | LOINC | TRUE |  | 0.872 | 0 |
| 3046905 | Bacteria [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.870 | 1,030 |
| 1092378 | Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.869 | 0 |
| 37173010 | Buprenorphine mass concentration in plasma | SNOMED | TRUE |  | 0.869 | 0 |
| 42529510 | Buprenorphine [Presence] in Specimen by Screen method | LOINC | TRUE |  | 0.869 | 39,530 |
| 40758447 | Fungus [Presence] in Bronchial specimen by KOH preparation | LOINC | TRUE |  | 0.865 | 24,540 |
| 1469855 | Buprenorphine [Presence] in Hair | LOINC | TRUE |  | 0.863 | 0 |
| 3027515 | Transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.863 | 0 |
| 1001641 | Benzodiazepines panel [Presence] - Urine by Screen method | LOINC | TRUE |  | 0.863 | 0 |
| 40758435 | Fungus [Presence] in Nail by KOH preparation | LOINC | TRUE |  | 0.862 | 0 |
| 40758436 | Fungus [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.862 | 0 |
| 36305319 | Buprenorphine-3-glucuronide [Mass/volume] in Serum or Plasma by Confirmatory method | LOINC | TRUE | ug/L | 0.859 | 0 |
| 3015271 | Benzodiazepines [Presence] in Stool | LOINC | TRUE |  | 0.857 | 0 |
| 46234846 | Norbuprenorphine [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | ug/L | 0.853 | 0 |
| 649524 | Glutathione reductase [Measurement] in Red Blood Cells | LOINC | FALSE |  | 0.853 | 0 |
| 1175818 | Buprenorphine-3-glucuronide [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.851 | 3,480 |
| 3005435 | Aspartate aminotransferase [Enzymatic activity/volume] in Red Blood Cells | LOINC | TRUE | U/L | 0.850 | 0 |
| 3003979 | Glutathione reductase [Enzymatic activity/volume] in Red Blood Cells | LOINC | TRUE | 10*3.U/L | 0.846 | 0 |
| 1091634 | Fungus [Presence] in Specimen | LOINC | TRUE |  | 0.845 | 0 |
| 3011241 | Epithelial cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.840 | 3,590 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.839 | 15,520 |
| 3021539 | Glutathione reductase [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.837 | 0 |
| 40760080 | Nicotinamide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.831 | 7,020 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.829 | 61,170 |
| 3011287 | Niacin [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.826 | 0 |
| 3022893 | Aspartate aminotransferase/Alanine aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.824 | 4,675,240 |
| 3002766 | Leukocytes [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.820 | 7,890 |
| 3033078 | Glutathione reductase [Enzymatic activity/mass] in Red Blood Cells | LOINC | TRUE | 10*3.U/kg | 0.814 | 0 |
| 40762302 | Transcobalamin I+Transcobalamin III [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.807 | 0 |
| 3038876 | Glutathione.reduced/glutathione.oxidized [Molar ratio] in Blood | LOINC | TRUE |  | 0.807 | 0 |
| 3017647 | Transcobalamin [Mass/volume] in Serum | LOINC | TRUE |  | 0.807 | 0 |
| 43055271 | Nicotinurate [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.806 | 0 |
| 43054900 | Apo-transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.805 | 0 |
| 43054901 | Apo-transcobalamin I [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.803 | 0 |
| 3008214 | Nickel [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.803 | 0 |
| 37169517 | Transketolase, red blood cell enzyme activity in serum | SNOMED | TRUE |  | 0.802 | 0 |
| 3009648 | Yeast [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.794 | 1,480 |
| 3006844 | Transcobalamin I [Mass/volume] in Serum | LOINC | TRUE |  | 0.793 | 0 |
| 3042585 | Pyridoxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.787 | 2,970 |
| 3019056 | Alanine aminotransferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.787 | 20,710 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.786 | 1,050,440 |
| 3015912 | Alanine aminotransferase [Enzymatic activity/volume] in Red Blood Cells | LOINC | TRUE | U/L | 0.785 | 11,300 |
| 3031760 | Transketolase [Enzymatic activity/mass] in Blood | LOINC | TRUE | 10*3.U/kg | 0.785 | 0 |
| 3009035 | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.785 | 175,910 |
| 3015188 | Glutathione.reduced [Mass/volume] in Red Blood Cells | LOINC | TRUE | mg/L | 0.784 | 0 |
| 3044028 | Biotin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.782 | 0 |
| 44806062 | Aspartate transaminase/alanine transaminase ratio measurement | SNOMED | TRUE |  | 0.782 | 0 |
| 4196840 | Red cell transketolase measurement | SNOMED | TRUE |  | 0.779 | 0 |
| 4019456 | Aspartate amino transferase/alanine amino transferase ratio measurement | SNOMED | TRUE |  | 0.779 | 0 |
| 3033142 | Glutathione reductase phenotype [Interpretation] in Red Blood Cells | LOINC | TRUE |  | 0.776 | 0 |
| 3015416 | Glutathione [Mass/volume] in Red Blood Cells | LOINC | TRUE | mg/L | 0.776 | 7,480 |
| 3053249 | Glutathione.reduced [Units/mass] in Red Blood Cells | LOINC | TRUE | 10*3.U/kg | 0.775 | 0 |
| 40759002 | Hydroxocobalamin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.768 | 0 |
| 3006729 | Transketolase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.761 | 0 |
| 3010307 | Gamma glutamyl transferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE |  | 0.756 | 0 |
| 3040057 | Carnitine palmitoyltransferase 2/Citrate synthase [Enzymatic activity ratio] in Red Blood Cells | LOINC | TRUE |  | 0.751 | 0 |
| 4020116 | Transketolase measurement | SNOMED | TRUE |  | 0.745 | 0 |
| 44787112 | Glucose-6-Phosphate dehydrogenase/Pyruvate kinase [Ratio] in Blood | LOINC | TRUE | 1 | 0.730 | 0 |
| 44817215 | Pyruvate kinase/Glucose-6-Phosphate dehydrogenase [Enzymatic activity ratio] in Red Blood Cells | LOINC | TRUE | 1 | 0.729 | 0 |
| 37165156 | AST/ALT (aspartate aminotransferase/alanine aminotransferase) arbitrary concentration ratio in serum | SNOMED | TRUE |  | 0.720 | 0 |
| 40759014 | Hypoxanthine phosphoribosyltransferase/Adenine phosphoribosyltransferase [Enzymatic activity ratio] in Red Blood Cells | LOINC | TRUE |  | 0.680 | 0 |
| 3033572 | Triosephosphate isomerase [Enzymatic activity/volume] in Red Blood Cells | LOINC | TRUE | 10*3.U/L | 0.675 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10518 | -sieni,natiivivalmiste |  |  | 244 | 205 | 100% | name | 100 |  |  | N[211] | NEG 54% |  |  |  |  | Fungi [Presence] in Specimen by KOH preparation |
| 10519 | -sienna |  |  | 1334 | 1250 | 100% | name | 100 |  |  | N[27];A[52] | NEG 42% | -Sieni, natiivivalmiste |  |  |  | Fungi [Presence] in Specimen by KOH preparation |
| 10520 | b1-vitentsyymiaktiivisuus |  |  | 307 | 250 | 100% | name+values | 0.33 | [0.85, 0.87, 0.89, 0.91, 0.93, 0.94, 0.95, 0.97, 0.98] |  | N[307] |  |  |  |  |  | Transketolase [Ratio] in Red Blood Cells |
| 10521 | b2-vitentsyymiaktiivisuus |  |  | 311 | 254 | 100% | name+values | 0.64 | [0.69, 0.74, 0.78, 0.82, 0.86, 0.9, 0.93, 0.95, 0.97] |  | N[311] |  |  |  |  |  | Glutathione reductase [Ratio] in Red Blood Cells |
| 10522 | b3-vitamiini(niasiini) | umol/l | umol/l | 103 | 87 | 100% | name+unit+values | 0 | [0.06, 0.07, 0.08, 0.1, 0.1, 0.12, 0.14, 0.17, 0.21] |  | N[92];A[11] |  |  |  |  |  | Niacin [Moles/volume] in Serum or Plasma |
| 10523 | b6-vitentsyymiaktiivisuus |  |  | 334 | 263 | 100% | name+values | 0.3 | [0.43, 0.47, 0.5, 0.55, 0.58, 0.61, 0.65, 0.71, 0.78] |  | N[334] |  |  |  |  |  | Aspartate aminotransferase [Ratio] in Red Blood Cells |
| 10524 | bentsodiatsepiini |  |  | 105 | 52 | 100% | name | 100 |  |  |  | POS 38%, NEG 62% |  |  |  |  | Benzodiazepines [Presence] in Urine |
| 10525 | bentsodiatsepiinit(kval) |  |  | 975 | 442 | 100% | name | 100 |  |  |  | POS 22%, NEG 71% |  |  |  |  | Benzodiazepines [Presence] in Urine |
| 10526 | bentsodiatsepiinit,varmistus |  |  | 282 | 106 | 100% | name | 100 |  |  |  | POS 71%, NEG 21% |  |  |  |  | Benzodiazepines [Presence] in Urine by Confirmatory method |
| 10527 | bentsodiatsepiinitkval |  |  | 407 | 151 | 100% | name | 100 |  |  |  | POS 29%, NEG 67% |  |  |  |  | Benzodiazepines [Presence] in Urine |
| 10528 | buprenorfiini |  |  | 211 | 136 | 100% | name | 100 |  |  | N[106] | NEG 77% |  |  |  |  | Buprenorphine [Presence] in Urine |
| 10529 | buprenorfiini(kval) |  |  | 1063 | 510 | 100% | name | 100 |  |  | N[45] | POS 14%, NEG 78% |  |  |  |  | Buprenorphine [Presence] in Urine |
| 10530 | buprenorfiini,kval |  |  | 407 | 151 | 100% | name | 100 |  |  |  | POS 29%, NEG 68% |  |  |  |  | Buprenorphine [Presence] in Urine |
| 10531 | buprenorfiini,varmistus |  |  | 234 | 31 | 100% | name | 100 |  |  |  | POS 94% |  |  |  |  | Buprenorphine [Presence] in Urine by Confirmatory method |
| 10532 | fl-baktna |  |  | 154 | 140 | 100% | name | 100 |  |  |  | POS 81%, NEG 19% |  | Bakteeri, natiivivalmiste | Vaginal discharge |  | Bacteria [Presence] in Vaginal fluid by Wet preparation |
| 10533 | kannabis,varmistus |  |  | 113 | 39 | 100% | name | 100 |  |  |  | POS 81% |  |  |  |  | Cannabinoids [Presence] in Urine by Confirmatory method |
| 10534 | s-b12-tc2 | pmol/l | pmol/l | 246844 | 133495 | 54% | name+unit+values | 0.22 | [52.2, 66, 77, 86.8, 96, 105, 115, 125, 141] | AF[35,] AM[35,] MF[35,] MM[35,] | N[75383];A[5027];L[1929];H[769] |  | S -B12-vitamiini, transkobalamiini II:een sitoutunut |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 10535 | s-b12-tc2 |  |  | 206153 | 117024 | 46% | name | 100 |  | AF[35,] AM[35,] MF[35,] MM[35,] | N[74617];A[176];L[8239];H[21] | ABOVE 96%, BELOW <1% | S -B12-vitamiini, transkobalamiini II:een sitoutunut |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 10536 | s-b12-vitamiini,aktiivinen | pmol/l | pmol/l | 1762 | 1272 | 71% | name+unit+values | 0 | [58, 75, 89, 101, 115, 128, 153, 178, 211] | AF[50,] | N[27];A[88];L[26] |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 10537 | s-b12-vitamiini,aktiivinen |  |  | 713 | 645 | 29% | name+values | 89.2 | [64, 71, 87, 95, 102, 116, 128, 135, 140] | AF[50,] AM[50,] | N[297] | ABOVE 88% |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 10538 | s-b12-vitamiini,transkobalamiiniii:eensit. |  |  | 194 | 175 | 67% | name | 100 |  | AF[50,] AM[50,] | N[184] | ABOVE 95% |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 10539 | s-b12-vitamiini,transkobalamiiniii:eensitoutun | pmol/l | pmol/l | 2545 | 1885 | 36% | name+unit+values | 0 | [53, 67, 79, 89, 100, 109, 118, 126, 136] | AM[35,] | A[75] |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 10540 | s-b12-vitamiini,transkobalamiiniii:eensitoutun |  |  | 4430 | 3302 | 64% | name | 100 |  | AF[35,] AM[35,] |  | ABOVE 99% |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 10541 | s-b12-vitamiini,transkobalamiiniii:eensitoutunut |  |  | 3039 | 2944 | 100% | name+values | 8.95 | [58, 72, 84, 96, 108, 122, 139, 156, 203] | AF[38,] AM[38,] | N[2990] | ABOVE 9% |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 10542 | s-b12-vitamiini,transkobalamiiniii:nsitoutunut | pmol/l | pmol/l | 2019 | 1803 | 63% | name+unit+values | 0 | [50.4, 63.8, 74.6, 83.7, 92.7, 102, 111, 122, 135] | AF[35,] | N[1965];L[54] |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 10543 | s-b12-vitamiini,transkobalamiiniii:nsitoutunut |  |  | 1162 | 1070 | 37% | name | 100 |  | AF[35,] |  |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 10544 | s-b12-vitamiini.aktiivinen | pmol/l | pmol/l | 3362 | 2793 | 61% | name+unit+values | 0 | [54, 66, 77, 87, 97, 105, 115, 125, 137] | AF[35,] AM[35,] | A[55] |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 10545 | s-b12-vitamiini.aktiivinen |  |  | 2155 | 1780 | 39% | name | 100 |  | AF[35,] AM[35,] |  | ABOVE 99% |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 10546 | s-bupre | ug/l | ug/l | 103 | 46 | 39% | name+unit | 0 |  |  |  |  | S -Buprenorfiini |  | Serum |  | Buprenorphine [Mass/volume] in Serum or Plasma |
| 10547 | s-bupre |  |  | 113 | 46 | 43% | name | 84.96 |  |  |  |  | S -Buprenorfiini |  | Serum |  | Buprenorphine [Mass/volume] in Serum or Plasma |
| 10548 | u-bendi-o | estimate | estimate | 210 | 143 | 0% | name+unit | 100 |  |  |  |  | U -Bentsodiatsepiinit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Benzodiazepines [Presence] in Urine |
| 10549 | u-bendi-o |  |  | 55702 | 26034 | 100% | name | 100 |  |  | N[7986];A[2747] | POS 16%, NEG 80% | U -Bentsodiatsepiinit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Benzodiazepines [Presence] in Urine |
| 10550 | u-bendict |  |  | 2141 | 740 | 99% | name | 100 |  |  | N[78];A[129] | POS 16%, NEG 9% | U -Bentsodiatsepiinit, varmistus |  | Urine |  | Benzodiazepines [Presence] in Urine by Confirmatory method |
| 10551 | u-bentsodiatsepiinit(kval) |  |  | 2209 | 1716 | 100% | name | 100 |  |  | N[1299];A[59] | POS 7%, NEG 85% |  |  | Urine |  | Benzodiazepines [Presence] in Urine |
| 10552 | u-bentsodiatsepiinit,kvalitatiivinen |  |  | 116 | 94 | 100% | name | 100 |  |  | A[7] | POS 8%, NEG 84% |  |  | Urine |  | Benzodiazepines [Presence] in Urine |
| 10553 | u-bentsodiatsepiinit,varmistus |  |  | 108 | 63 | 100% | name | 100 |  |  | N[15] | POS 72%, NEG 18% |  |  | Urine |  | Benzodiazepines [Presence] in Urine by Confirmatory method |
| 10554 | u-bupre-o | estimate | estimate | 207 | 141 | 0% | name+unit | 100 |  |  |  |  | U -Buprenorfiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Buprenorphine [Presence] in Urine |
| 10555 | u-bupre-o |  |  | 46676 | 20725 | 100% | name | 100 |  |  | N[6922];A[2949] | POS 16%, NEG 80% | U -Buprenorfiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Buprenorphine [Presence] in Urine |
| 10556 | u-buprect |  |  | 1905 | 250 | 100% | name | 100 |  |  | N[100];A[82] | POS 15%, NEG 2% | U -Buprenorfiini, varmistus |  | Urine |  | Buprenorphine [Presence] in Urine by Confirmatory method |
| 10557 | u-buprenorfiini(kval) |  |  | 1940 | 1574 | 100% | name | 100 |  |  | N[1401];A[51] | POS 3%, NEG 92% |  |  | Urine |  | Buprenorphine [Presence] in Urine |
| 10558 | u-cannact |  |  | 674 | 268 | 99% | name | 100 |  |  | N[28];A[33] | POS 15%, NEG 5% | U -Kannabis, varmistus |  | Urine |  | Cannabinoids [Presence] in Urine by Confirmatory method |
| 10559 | u-metadct |  |  | 374 | 132 | 100% | name | 100 |  |  | N[46];A[45] | POS 17%, NEG 48% | U -Metadoni, varmistus |  | Urine |  | Methadone [Presence] in Urine by Confirmatory method |
| 10560 | u-opiaact |  |  | 248 | 167 | 100% | name | 100 |  |  | N[17];A[13] | POS 21%, NEG 20% | U -Opiaatit, varmistus |  | Urine |  | Opiates [Presence] in Urine by Confirmatory method |

