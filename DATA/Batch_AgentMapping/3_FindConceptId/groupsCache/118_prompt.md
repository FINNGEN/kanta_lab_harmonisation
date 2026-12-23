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
Here is group 118.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3023530 | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 3,310 |
| 3009461 | 5-Hydroxyindoleacetate [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 1.000 | 0 |
| 3030136 | 5-Hydroxyindoleacetate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3044532 | 9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3038864 | risperiDONE [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 1.000 | 6,953,000 |
| 3026470 | Cobalt [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 7,880 |
| 3044336 | Cobalt [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3027880 | Dehydroepiandrosterone (DHEA) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,830 |
| 3016616 | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 8,290 |
| 40758672 | Hydroxychloroquine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 33,315,770 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 1.000 | 1,614,860 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.988 | 0 |
| 3024172 | Erythropoietin (EPO) [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.980 | 359,580 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.971 | 1,516,890 |
| 3005148 | 5-Hydroxyindoleacetate [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.961 | 45,760 |
| 3010801 | 5-Hydroxyindoleacetate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.959 | 0 |
| 3022725 | Serotonin [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.955 | 6,930 |
| 3035085 | Serotonin [Moles/volume] in Plasma | LOINC | TRUE | umol/L | 0.953 | 0 |
| 3021106 | 5-Hydroxyindoleacetate [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.951 | 2,670 |
| 3010566 | Parathyrin.intact [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.949 | 116,490 |
| 3000067 | Parathyrin.intact [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.945 | 4,824,320 |
| 3044343 | Cobalt [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.943 | 0 |
| 3024085 | Cobalt [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.939 | 2,320 |
| 3018676 | Antithrombin [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[iU]/L | 0.938 | 34,400 |
| 3003195 | risperiDONE [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.937 | 4,360 |
| 3033973 | Parathyrin.intact [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.934 | 2,330 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.934 | 16,525,740 |
| 3052240 | Parathyrin.intact [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | pmol/L | 0.934 | 0 |
| 3025848 | Cobalt [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.932 | 0 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.931 | 2,422,920 |
| 3023194 | 9-Hydroxyrisperidone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 3,560 |
| 3015884 | Dehydroepiandrosterone sulfate (DHEA-S) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.927 | 1,153,640 |
| 3003985 | Beta hydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.927 | 208,010 |
| 1092084 | Beta hydroxybutyrate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.926 | 0 |
| 42868350 | 3-Hydroxyisobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.926 | 0 |
| 3002170 | Hydroxychloroquine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.924 | 15,350 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.923 | 12,080 |
| 3028718 | 17-Hydroxyprogesterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.922 | 174,990 |
| 3008009 | Antithrombin Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 25,090 |
| 46234771 | C reactive protein [Moles/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | nmol/L | 0.921 | 1,340 |
| 3050084 | Parathyrin [Mass/volume] in Serum or Plasma --pre dose calcium | LOINC | TRUE | ng/L | 0.921 | 0 |
| 1616424 | Nucleated erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.918 | 0 |
| 3038267 | risperiDONE+9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.917 | 0 |
| 3022000 | Dehydroepiandrosterone (DHEA) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.917 | 155,610 |
| 3023028 | 5-Hydroxyindoleacetate [Mass/volume] in 24 hour Urine | LOINC | TRUE | g/L | 0.913 | 19,900 |
| 3007238 | Nucleated erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.913 | 20,005,040 |
| 3036309 | 5-Hydroxyindoleacetate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.913 | 6,910 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.910 | 14,530 |
| 3029044 | Parathyrin.intact [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ng/L | 0.910 | 0 |
| 40763125 | Cobalt [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.910 | 0 |
| 3020337 | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 3009695 | 17-Hydroxypregnenolone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 1175563 | Parathyrin.1-84 [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.909 | 0 |
| 40758603 | Dehydroepiandrosterone (DHEA) [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.908 | 0 |
| 3006135 | Nucleated erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.908 | 9,040,580 |
| 3002348 | Coagulation factor XII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.907 | 6,310 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.906 | 358,790 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.906 | 0 |
| 3011525 | 17-Hydroxyprogesterone [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 19,578,100 |
| 36031886 | Parathyrin.1-84 [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.904 | 0 |
| 3036168 | 5-Hydroxyindoleacetate [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.904 | 2,130 |
| 3053259 | Parathyrin [Mass/volume] in Serum or Plasma --2 hours post dose calcium | LOINC | TRUE | ng/L | 0.904 | 0 |
| 3005551 | Serotonin [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.903 | 0 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.903 | 8,740 |
| 3019815 | Chloroquine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.902 | 0 |
| 3034708 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood | LOINC | TRUE | % | 0.902 | 9,465,980 |
| 3028961 | Parathyrin.intact [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ng/L | 0.901 | 0 |
| 3031604 | Parathyrin.intact [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ng/L | 0.901 | 0 |
| 3005080 | Thrombin time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.900 | 1,570 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.900 | 2,507,330 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.898 | 7,810 |
| 40761952 | Parathyrin.intact [Mass/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | ng/L | 0.898 | 0 |
| 3015367 | Cobalt [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.897 | 0 |
| 3031021 | Cobalt [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.897 | 0 |
| 3028447 | Cobalt [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.896 | 8,780 |
| 3036347 | Cobalt [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.896 | 0 |
| 645657 | Cobalt [Measurement] in Urine | LOINC | FALSE |  | 0.894 | 0 |
| 3052201 | Parathyrin.intact [Moles/volume] in Serum or Plasma --5 minutes post excision | LOINC | TRUE | pmol/L | 0.894 | 0 |
| 3031042 | Nucleated cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.893 | 43,730 |
| 21491052 | 3,4-Dihydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.893 | 0 |
| 3052320 | Parathyrin.intact [Moles/volume] in Serum or Plasma --10 minutes post excision | LOINC | TRUE | pmol/L | 0.892 | 0 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.892 | 38,655,570 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.889 | 359,320 |
| 3044334 | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.888 | 0 |
| 3026136 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation.2 stage | LOINC | TRUE | % | 0.886 | 1,060 |
| 1616938 | Parathyrin.intact [Moles/volume] in Body fluid | LOINC | TRUE | pmol/L | 0.886 | 0 |
| 3001850 | Coagulation factor XI activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.885 | 10,350 |
| 3051403 | 5-Hydroxyindoleacetate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | nmol/L | 0.885 | 0 |
| 645314 | Parathyrin.intact [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.881 | 0 |
| 646647 | Antithrombin Ag [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.881 | 0 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.880 | 0 |
| 3021385 | 5-Hydroxyindoleacetate [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.880 | 23,250 |
| 3016005 | Antithrombin Ag [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | mg/L | 0.880 | 15,100 |
| 648775 | risperiDONE [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.879 | 0 |
| 43055490 | risperiDONE [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.879 | 0 |
| 3006109 | Coagulation factor IX activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.879 | 44,230 |
| 42868348 | 3-Hydroxyglutarate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.876 | 0 |
| 3033625 | Serotonin [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.876 | 31,650 |
| 3051057 | 5-Hydroxyindoleacetate/Creatinine [Molar ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.876 | 0 |
| 42868344 | 2-Hydroxyisobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.874 | 0 |
| 37169561 | Cobalt molar concentration in urine | SNOMED | TRUE |  | 0.874 | 0 |
| 646438 | 5-Hydroxyindoleacetate [Measurement] in Urine | LOINC | FALSE |  | 0.874 | 0 |
| 3024025 | Serotonin [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.873 | 7,510 |
| 3045218 | Dehydroepiandrosterone (DHEA) [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.873 | 0 |
| 3014914 | Antithrombin [Moles/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE |  | 0.873 | 5,490 |
| 3032768 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE |  | 0.872 | 0 |
| 40765176 | Nucleated erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.872 | 0 |
| 3965153 | 2-Ketobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.871 | 0 |
| 3032971 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by Detection limit <= 0.01 ng/mL | LOINC | TRUE | ug/L | 0.871 | 480,220 |
| 42868340 | Alpha hydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.869 | 0 |
| 3044096 | 5-Hydroxyindoleacetate panel - 24 hour Urine | LOINC | TRUE |  | 0.869 | 0 |
| 44816877 | Hydroxychloroquine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.869 | 0 |
| 44786993 | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma --20M post dose corticotropin | LOINC | TRUE | nmol/L | 0.868 | 0 |
| 40763174 | 9-Hydroxyrisperidone [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.868 | 0 |
| 40760658 | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma --pre dose dexamethasone | LOINC | TRUE | nmol/L | 0.868 | 0 |
| 40758599 | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma --1 hour post dose corticotropin | LOINC | TRUE | nmol/L | 0.868 | 0 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.867 | 9,850 |
| 40761514 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Automated count | LOINC | TRUE | % | 0.866 | 71,043,200 |
| 3002082 | risperiDONE+9-Hydroxyrisperidone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.866 | 2,870 |
| 44816667 | 5-Hydroxyindoleacetate [Moles/volume] in Platelet rich plasma | LOINC | TRUE | nmol/L | 0.866 | 0 |
| 40759672 | Dehydroepiandrosterone sulfate (DHEA-S) [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.866 | 0 |
| 42868409 | Thrombin time.high dose in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.866 | 0 |
| 3042324 | Beta hydroxybutyrate + Gamma aminobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 40765009 | Nucleated erythrocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*9/L | 0.865 | 0 |
| 646177 | 17-Hydroxyprogesterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.865 | 0 |
| 646756 | 9-Hydroxyrisperidone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.865 | 0 |
| 3028955 | 5-Hydroxytryptophan [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.865 | 0 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 0.865 | 362,010,460 |
| 37208545 | Cardiac troponin I mass concentration in serum by high sensitivity technique | SNOMED | TRUE |  | 0.864 | 0 |
| 3003311 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Manual count | LOINC | TRUE | % | 0.864 | 16,986,780 |
| 3006944 | 17-Hydroxyprogesterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.864 | 7,000 |
| 3006032 | Nucleated erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.864 | 49,780 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.864 | 0 |
| 647414 | Erythropoietin (EPO) [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.862 | 0 |
| 3003419 | risperiDONE [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.862 | 0 |
| 3053291 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid | LOINC | TRUE | % | 0.862 | 2,380,050 |
| 3014670 | 5-Hydroxyindoleacetate [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.861 | 0 |
| 3018747 | Beta hydroxybutyrate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.860 | 132,520 |
| 3015449 | Antithrombin Ag [Moles/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE |  | 0.860 | 0 |
| 648351 | Dehydroepiandrosterone sulfate (DHEA-S) [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | FALSE |  | 0.860 | 0 |
| 42868331 | 3-Hydroxy,3-Methylglutarate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.857 | 0 |
| 3027356 | Cobalt [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.857 | 6,030 |
| 3022519 | Antithrombin [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.857 | 5,430 |
| 3019205 | Cobalt [Mass/volume] in Specimen | LOINC | TRUE | mg/L | 0.856 | 0 |
| 40769422 | Nucleated erythrocytes/Leukocytes [Ratio] in Cord blood | LOINC | TRUE | % | 0.856 | 0 |
| 3003603 | Dehydroepiandrosterone (DHEA).unconjugated [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.855 | 55,400 |
| 3044625 | Serotonin [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.855 | 0 |
| 21492206 | 9-Hydroxyrisperidone [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.854 | 0 |
| 3044342 | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.854 | 0 |
| 3013686 | Dehydroepiandrosterone (DHEA) [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.853 | 0 |
| 648240 | Dehydroepiandrosterone sulfate (DHEA-S) [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.851 | 0 |
| 3005296 | Entamoeba histolytica [Presence] in Stool by Trichrome stain | LOINC | TRUE |  | 0.849 | 1,240 |
| 3021311 | Cobalt [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.849 | 0 |
| 3037945 | Nucleated erythrocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.849 | 2,100 |
| 43055437 | Beta hydroxybutyrate + Acetoacetate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.849 | 0 |
| 42868644 | Nucleated erythrocytes/cells in Pleural fluid | LOINC | TRUE | % | 0.848 | 0 |
| 3053315 | Nucleated erythrocytes/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.846 | 0 |
| 3006762 | Serine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.845 | 13,040 |
| 3029886 | Cobalt [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.844 | 0 |
| 40763175 | 9-Hydroxyrisperidone [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.842 | 0 |
| 3048415 | Thrombin time in Platelet poor plasma by Coagulation assay --after addition of heparinase | LOINC | TRUE | s | 0.842 | 1,250 |
| 3000515 | Antithrombin actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.842 | 142,730 |
| 40769146 | Heparin unfractionated [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.841 | 168,540 |
| 3041426 | Ketones [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.841 | 15,450 |
| 3034254 | C reactive protein [Quintile] in Serum or Plasma by High sensitivity method | LOINC | TRUE |  | 0.840 | 5,440 |
| 40758604 | Dehydroepiandrosterone (DHEA) [Moles/volume] in Serum or Plasma --1 hour post dose corticotropin | LOINC | TRUE | umol/L | 0.840 | 0 |
| 40765177 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid by Automated count | LOINC | TRUE | % | 0.840 | 0 |
| 40761050 | Cobalt [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ug/L | 0.838 | 0 |
| 3019320 | Dehydroepiandrosterone (DHEA) [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.837 | 0 |
| 40762274 | C reactive protein [Mass/volume] in Cerebral spinal fluid by High sensitivity method | LOINC | TRUE | mg/L | 0.837 | 0 |
| 3033367 | Chloroquine [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.836 | 0 |
| 21490951 | L-serine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.836 | 0 |
| 40771130 | Nucleated erythrocytes/Leukocytes [Ratio] in Synovial fluid | LOINC | TRUE | % | 0.836 | 0 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.835 | 0 |
| 3028166 | Beta hydroxybutyrate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.835 | 6,080 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.835 | 0 |
| 36031303 | Hydroxychloroquine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.832 | 2,160 |
| 3045452 | LMW Heparin [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.832 | 75,490 |
| 3013676 | Sertraline [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.823 | 0 |
| 44787074 | Acetoacetate [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.822 | 0 |
| 3007392 | Haloperidol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.821 | 0 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.820 | 1,440 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.818 | 3,020 |
| 40769111 | Beta hydroxybutyrate [Moles/volume] in Blood by Test strip | LOINC | TRUE | mmol/L | 0.817 | 58,060 |
| 3020269 | Mesoridazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.817 | 0 |
| 42870303 | Y chromosome AZFc region deletion [Identifier] in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.815 | 0 |
| 42870302 | Y chromosome AZFb region deletion [Identifier] in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.810 | 0 |
| 3036489 | Thrombin time | LOINC | TRUE | s | 0.809 | 528,230 |
| 43055048 | Beta hydroxybutyrate [Moles/volume] in Blood --pre-meal | LOINC | TRUE | mmol/L | 0.809 | 0 |
| 3052944 | ARIPiprazole [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.807 | 0 |
| 37169081 | Erythropoietin mass concentration in plasma | SNOMED | TRUE |  | 0.806 | 0 |
| 3045640 | Choriogonadotropin [Units/volume] in Amniotic fluid | LOINC | TRUE | [iU]/L | 0.804 | 0 |
| 42870301 | Y chromosome AZFa region deletion [Identifier] in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.803 | 0 |
| 40758673 | hydrOXYzine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.803 | 0 |
| 3043980 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after addition of normal plasma | LOINC | TRUE | s | 0.802 | 4,260 |
| 4212897 | Thrombin time reference | SNOMED | TRUE |  | 0.802 | 0 |
| 3040175 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after addition of XXX | LOINC | TRUE | s | 0.799 | 0 |
| 3049710 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after addition of bovine thrombin | LOINC | TRUE | s | 0.799 | 2,030 |
| 3046008 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after addition of protamine sulfate | LOINC | TRUE | s | 0.799 | 1,010 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.798 | 4,080 |
| 37168460 | Erythropoietin mass concentration in serum | SNOMED | TRUE |  | 0.797 | 0 |
| 3035485 | Oxytocin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.797 | 0 |
| 40758670 | hydroCHLOROthiazide [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 21494434 | Karyotype in Bone marrow | LOINC | TRUE |  | 0.787 | 17,050 |
| 40759002 | Hydroxocobalamin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.786 | 0 |
| 3036969 | Erythropoietin (EPO) given [Units/volume] of Dose | LOINC | TRUE | [iU]/L | 0.779 | 0 |
| 3027505 | Alpha-1-Fetoprotein [Units/volume] in Amniotic fluid | LOINC | TRUE | 10*3.[iU]/L | 0.778 | 0 |
| 40765089 | Chromosome analysis panel - Blood by G-banded | LOINC | TRUE |  | 0.777 | 9,650 |
| 1259712 | Giardia lamblia trophozoites [Presence] in Stool by Microscopy | LOINC | TRUE |  | 0.775 | 0 |
| 36032319 | Chromium and cobalt panel [Mass/volume] - Synovial fluid | LOINC | TRUE |  | 0.775 | 0 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.774 | 0 |
| 3018148 | Heavy metals panel - Blood | LOINC | TRUE |  | 0.773 | 1,430 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.773 | 79,800 |
| 3018171 | Choriogonadotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.773 | 8,059,370 |
| 40765098 | Chromosome analysis overall interpretation Qualitative | LOINC | TRUE |  | 0.773 | 5,030 |
| 46236024 | Chromosome analysis basic associated observations panel - Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.770 | 0 |
| 3016244 | Insulin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.765 | 993,040 |
| 42529191 | Alpha-1-Fetoprotein [Units/volume] in Amniotic fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.765 | 0 |
| 3009947 | Choriogonadotropin.beta subunit [Units/volume] in Amniotic fluid | LOINC | TRUE | [iU]/L | 0.765 | 0 |
| 3005346 | Estradiol (E2) [Mass/volume] in Amniotic fluid | LOINC | TRUE | ng/L | 0.764 | 0 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.763 | 3,700 |
| 40760874 | Microscopic exam [Interpretation] of Bone marrow by Cytology | LOINC | TRUE |  | 0.761 | 2,770 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.758 | 8,070 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.755 | 78,070,970 |
| 1002418 | Chromosome analysis in Blood or Tissue by Microarray | LOINC | TRUE |  | 0.754 | 0 |
| 3023894 | Epithelial cells [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.753 | 0 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.751 | 0 |
| 3034599 | Y chromosome deletion [Identifier] in Blood or Tissue Nominal | LOINC | TRUE |  | 0.751 | 3,140 |
| 3044689 | Choriogonadotropin.intact [Units/volume] in Amniotic fluid | LOINC | TRUE | [iU]/L | 0.751 | 0 |
| 649150 | Giardia sp [Presence] in Stool by Light microscopy | LOINC | FALSE |  | 0.750 | 0 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.750 | 0 |
| 3009150 | Pregnanediol [Mass/volume] in Amniotic fluid | LOINC | TRUE | ug/L | 0.747 | 0 |
| 1092180 | Entamoeba histolytica DNA [Presence] in Stool | LOINC | TRUE |  | 0.746 | 0 |
| 3053279 | X and Y chromosome [Interpretation] in Blood or Marrow by FISH--post bone marrow transplant | LOINC | TRUE |  | 0.746 | 0 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.745 | 0 |
| 3028018 | Entamoeba histolytica Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.742 | 75,620 |
| 3036500 | Entamoeba histolytica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.741 | 57,840 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.739 | 0 |
| 37020440 | Trichomonas vaginalis [Presence] in Genital specimen by Light microscopy | LOINC | TRUE |  | 0.738 | 0 |
| 3048921 | Eosinophils [Presence] in Specimen by Light microscopy | LOINC | TRUE |  | 0.732 | 22,800,600 |
| 3027056 | Estriol (E3) [Mass/volume] in Amniotic fluid | LOINC | TRUE | ug/L | 0.731 | 0 |
| 3013799 | Entamoeba histolytica Ag [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.729 | 0 |
| 40758037 | Alkaline phosphatase [Enzymatic activity/volume] in Amniotic fluid | LOINC | TRUE | U/L | 0.728 | 0 |
| 21493621 | Subtelomere analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.727 | 0 |
| 3040291 | Chromium panel - Urine | LOINC | TRUE |  | 0.723 | 0 |
| 46234980 | Fetal Y chromosome [Interpretation] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.713 | 31,310 |
| 3043308 | 1p chromosome deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.706 | 0 |
| 3046258 | 19q chromosome deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.706 | 0 |
| 36659886 | Heavy metals panel - Nail | LOINC | TRUE |  | 0.696 | 0 |
| 46284142 | Whole blood chromium concentration measurement | SNOMED | TRUE |  | 0.688 | 0 |
| 3005962 | Chromium [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.686 | 0 |
| 3025577 | Chromium [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.684 | 8,720 |
| 46284143 | Whole blood cobalt concentration measurement | SNOMED | TRUE |  | 0.684 | 0 |
| 21492145 | 9q34 chromosome region deletion [Interpretation] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.683 | 0 |
| 40480934 | Measurement of cobalt in blood specimen | SNOMED | TRUE |  | 0.681 | 0 |
| 3017324 | Toxicology panel - Blood | LOINC | TRUE |  | 0.678 | 4,180 |
| 3032651 | Heavy metals panel - Hair | LOINC | TRUE |  | 0.661 | 0 |
| 3004752 | Heavy metals panel - Urine | LOINC | TRUE |  | 0.649 | 0 |
| 37399732 | Whole blood titanium concentration | SNOMED | TRUE |  | 0.641 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5341 | -amebvr |  |  | 731 | 357 | 100% | name | 100 |  |  | N[16];A[45] |  | -Ameeba, värjäys (trofozoiitit) |  |  |  | Entamoeba histolytica trophozoites [Presence] in Specimen by Light microscopy |
| 5342 | am-epo | u/l | u/l | 274 | 204 | 71% | name+unit+values | 0.73 | [2.6, 3.4, 4.2, 4.9, 5.8, 7.1, 8.1, 10.7, 21.1] |  | N[9];A[148];H[69] |  | Am-Erytropoietiini |  | Amniotic fluid |  | Erythropoietin [Units/volume] in Amniotic fluid |
| 5343 | antitrombiiniiii,hus | % | % | 107 | 102 | 100% | name+unit+values | 0 | [97, 103, 107, 110, 115, 118, 122, 127, 131] | AF[85,125] AM[85,125] | N[13];A[22];H[6] |  |  |  |  |  | Antithrombin [Units/volume] in Platelet poor plasma |
| 5344 | b-beeta-hydroksibutyraatti,pikatutkimus,verestä | mmol/l | mmol/l | 169 | 117 | 100% | name+unit+values | 0 | [0.1, 0.1, 0.2, 0.2, 0.3, 0.6, 0.7, 1.3, 3.4] |  | N[33];A[42];H[82] |  |  |  | Blood |  | 3-Hydroxybutyrate [Moles/volume] in Blood |
| 5345 | b-co | ug/l | ug/l | 4409 | 2035 | 89% | name+unit+values | 0.02 | [0.6, 0.8, 1.1, 1.4, 1.9, 2.8, 4.2, 6.6, 11] | AF[0.5,3.9] AM[0.5,3.9] | N[300];A[2032];H[312] |  | B -Koboltti |  | Blood |  | Cobalt [Mass/volume] in Blood |
| 5346 | b-co |  |  | 540 | 439 | 11% | name+values | 83.7 | [0.9, 1, 1, 1.1, 1.6, 2, 3.1, 4.1, 6] | AF[0.5,3.9] AM[0.5,3.9] | N[120];A[142];H[21] | BELOW 68% | B -Koboltti |  | Blood |  | Cobalt [Mass/volume] in Blood |
| 5347 | b-erytroblasti | e9/l | e9/l | 1459 | 814 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] |  |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 5348 | b-erytroblastit | e9/l | e9/l | 230510 | 33938 | 99% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] MF[,0.02] MM[,0.02] | N[961];A[4580];H[1113] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 5349 | b-erytroblastit |  |  | 1776 | 1273 | 1% | name | 100 |  | AF[,0.02] AM[,0.02] | N[9] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 5350 | b-koboltti | ug/l | ug/l | 173 | 128 | 96% | name+unit+values | 0 | [0.5, 0.7, 0.9, 1.2, 1.7, 2.2, 3.9, 6.2, 10] |  | A[102] |  |  |  | Blood |  | Cobalt [Mass/volume] in Blood |
| 5351 | b-kromhem |  |  | 664 | 599 | 100% | name | 100 |  |  | N[35] |  | B -Kromosomitutkimus, hematologinen |  | Blood |  | Chromosome analysis [Interpretation] in Blood |
| 5352 | b-kromijakoboltti |  |  | 169 | 147 | 100% | name | 100 |  |  | N[14] |  |  |  | Blood |  | Chromium and Cobalt panel - Blood |
| 5353 | b-kromikobolttititaani |  |  | 212 | 203 | 100% | name | 100 |  |  | N[89] |  |  |  | Blood |  | Chromium and Cobalt and Titanium panel - Blood |
| 5354 | b-ohbutyr | mmol/l | mmol/l | 148 | 113 | 73% | name+unit+values | 0 | [0.1, 0.2, 0.2, 0.3, 0.4, 0.9, 1.7, 2.5, 4.1] |  | N[6];A[71] |  | B -Beeta-hydroksibutyraatti |  | Blood |  | 3-Hydroxybutyrate [Moles/volume] in Blood |
| 5355 | b-ykrom-d |  |  | 148 | 146 | 95% | name | 100 |  |  | N[34] |  | B -Y-kromosomin poikkeavuuksia |  | Blood | DNA test | Y chromosome microdeletion [Interpretation] in Blood by Molecular genetics method |
| 5356 | bm-kromhem |  |  | 388 | 356 | 100% | name | 100 |  |  |  |  |  | Kromosomitutkimus, hematologinen | Bone marrow |  | Chromosome analysis [Interpretation] in Bone marrow |
| 5357 | crp,herkkä | mg/l | mg/l | 227 | 185 | 73% | name+unit+values | 0 | [0.44, 0.68, 0.93, 1.19, 1.6, 2.33, 3.29, 5.8, 12.13] |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 5358 | du-5hiaa | umol | umol | 335 | 285 | 49% | name+unit+values | 1.49 | [15, 18, 20, 22, 24, 27, 29, 35, 52] | AF[10,42] | N[15];A[49] |  | dU-Hydroksi-indolyyliasetaatti (5-) |  | 24-hour urine |  | 5-Hydroxyindoleacetate [Moles/time] in 24 hour Urine |
| 5359 | du-5hiaa | umol/24h | umol/24h | 179 | 150 | 26% | name+unit+values | 0 | [12.55, 16.21, 19.09, 23, 25.16, 29.92, 36.14, 46, 67.26] | AF[,47] | N[20];A[31];L[6];H[8] |  | dU-Hydroksi-indolyyliasetaatti (5-) |  | 24-hour urine |  | 5-Hydroxyindoleacetate [Moles/time] in 24 hour Urine |
| 5360 | du-5hiaa |  |  | 148 | 140 | 22% | name | 67.57 |  |  | A[13] |  | dU-Hydroksi-indolyyliasetaatti (5-) |  | 24-hour urine |  | 5-Hydroxyindoleacetate [Moles/time] in 24 hour Urine |
| 5361 | erikois-nä |  |  | 210 | 171 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5362 | erytroblastit | e9/l | e9/l | 256126 | 46318 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] MF[,0.02] MM[,0.02] | N[136684];A[3537];H[4751] |  |  |  |  |  | Nucleated erythrocytes [#/volume] in Blood |
| 5363 | erytroblastit |  |  | 5798 | 4004 | 2% | name | 100 |  | AF[,0.02] AM[,0.02] | N[461] | BELOW 7% |  |  |  |  | Nucleated erythrocytes [#/volume] in Blood |
| 5364 | erytropoietiini | iu/l | iu/l | 186 | 173 | 85% | name+unit+values | 0 | [5.1, 7, 8, 9.2, 10.8, 12.9, 16.1, 18.8, 27.8] |  | A[25] |  |  |  |  |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 5365 | fp-parathormoni(intakti) | ng/l | ng/l | 268 | 125 | 100% | name+unit+values | 0 | [30.9, 42.3, 51.4, 64.1, 75.4, 91.4, 110, 132, 175] |  | A[161] |  |  |  | Fasting plasma |  | Parathyrin.intact [Mass/volume] in Serum or Plasma --fasting |
| 5366 | fp-parathormoni,intakti | ng/l | ng/l | 718 | 529 | 65% | name+unit+values | 0 | [41, 53, 65, 77, 87, 101, 116, 138, 193] |  | A[418] |  |  |  | Fasting plasma |  | Parathyrin.intact [Mass/volume] in Serum or Plasma --fasting |
| 5367 | fp-parathormoni,intakti | pmol/l | pmol/l | 366 | 136 | 33% | name+unit+values | 0 | [5.3, 7.2, 8.9, 11.9, 15.5, 21.2, 29.3, 41.8, 58.8] |  | A[240];H[50] |  |  |  | Fasting plasma |  | Parathyrin.intact [Moles/volume] in Serum or Plasma --fasting |
| 5368 | kroon.inf. |  |  | 730 | 629 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5369 | kroonineninfektio/y |  |  | 146 | 134 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5370 | l-erytroblastit | u/100le | u/100le | 102 | 38 | 28% | name+unit | 0 |  |  |  |  |  |  | Leukocyte |  | Nucleated erythrocytes/100 leukocytes in Blood |
| 5371 | l-erytroblastit | u/100leuk | u/100leuk | 199 | 64 | 55% | name+unit+values | 0 | [1, 1, 1, 1, 1, 2, 3, 3, 5] |  |  |  |  |  | Leukocyte |  | Nucleated erythrocytes/100 leukocytes in Blood |
| 5372 | p-antitrombiiniiii | % | % | 315 | 251 | 95% | name+unit+values | 0 | [74, 88, 97, 103, 106, 110, 115, 120, 127] |  | N[71];A[79] |  |  |  | Plasma |  | Antithrombin [Units/volume] in Platelet poor plasma |
| 5373 | p-at3 | % | % | 35169 | 12575 | 98% | name+unit+values | 0.01 | [55, 68, 78, 86, 92, 98, 104, 111, 121] | AF[85,125] AM[85,125] MF[85,125] MM[85,125] | N[9358];A[7803];L[6548];H[1392] |  | P -Antitrombiini III |  | Plasma |  | Antithrombin [Units/volume] in Platelet poor plasma |
| 5374 | p-at3 |  |  | 770 | 661 | 2% | name+values | 51.69 | [78, 89, 93, 98, 102, 107, 110, 115, 120] | AF[87,111] AM[87,111] | N[56];A[167];L[41];H[33] | ABOVE 3%, BELOW 3% | P -Antitrombiini III |  | Plasma |  | Antithrombin [Units/volume] in Platelet poor plasma |
| 5375 | p-fii | % | % | 888 | 794 | 47% | name+unit+values | 0.34 | [62, 77, 83, 88, 93, 98, 102, 107, 113] | AF[80,110] AM[80,110] | N[117];A[235];L[35] |  | P -Protrombiini |  | Plasma |  | Coagulation factor II activity actual/normal in Platelet poor plasma |
| 5376 | p-fii |  |  | 1014 | 945 | 53% | name+values | 88.46 | [77, 84, 88, 91, 93, 97, 101, 106, 112] | AF[80,110] AM[80,110] | N[232];A[28] |  | P -Protrombiini |  | Plasma |  | Coagulation factor II activity actual/normal in Platelet poor plasma |
| 5377 | p-ohbutyr | mmol/l | mmol/l | 1116 | 413 | 74% | name+unit+values | 2.78 | [0.13, 0.2, 0.33, 0.5, 0.79, 1.15, 1.81, 2.6, 3.8] | AF[0,0.3] AM[0,0.3] | N[50];A[537];H[248];HH[21] |  | P -Beeta-hydroksibutyraatti |  | Plasma |  | 3-Hydroxybutyrate [Moles/volume] in Serum or Plasma |
| 5378 | p-ohbutyr |  |  | 384 | 256 | 26% | name | 94.79 |  | AF[0,0.3] AM[0,0.3] | N[103];A[11] | BELOW 87% | P -Beeta-hydroksibutyraatti |  | Plasma |  | 3-Hydroxybutyrate [Moles/volume] in Serum or Plasma |
| 5379 | p-trombai | s | s | 32404 | 13827 | 90% | name+unit+values | 0.01 | [17, 18, 19, 20, 21, 22, 23, 25, 28] | AF[17,25] AM[17,25] MF[17,25] MM[17,25] | N[12128];A[4232];L[471];H[3651] |  | P -Trombiiniaika |  | Plasma |  | Thrombin time in Platelet poor plasma |
| 5380 | p-trombai |  |  | 3542 | 2175 | 10% | name+values | 94.44 | [16, 17, 18, 18, 19, 20, 21, 21, 24] | AF[17,25] AM[17,25] MF[17,25] MM[17,25] | N[250];A[747];L[20];H[686] | ABOVE 40%, BELOW 1% | P -Trombiiniaika |  | Plasma |  | Thrombin time in Platelet poor plasma |
| 5381 | p-trombiiniaika | s | s | 166 | 136 | 90% | name+unit+values | 0 | [16, 17, 17, 17, 18, 18, 18, 19, 22] | AF[16,19] AM[16,19] | N[20];A[33] |  |  |  | Plasma |  | Thrombin time in Platelet poor plasma |
| 5382 | p-troponiinii,herkkä | ng/l | ng/l | 455 | 304 | 100% | name+unit+values | 0 | [1, 2, 3, 4, 6, 8, 12, 22, 48] |  | A[88] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method |
| 5383 | p.-trombai | s | s | 5497 | 4867 | 95% | name+unit+values | 0 | [17, 18, 19, 19, 20, 20, 21, 22, 23] | AF[17,25] AM[17,25] MF[17,25] MM[17,25] | N[1893];A[472];L[136];H[175] |  |  |  |  |  | Thrombin time in Platelet poor plasma |
| 5384 | p.-trombai |  |  | 302 | 284 | 5% | name+values | 34.44 | [16, 17, 17, 18, 18, 19, 20, 20, 21] | AF[17,25] AM[17,25] | N[16];A[30];L[27];H[19] | ABOVE 10% |  |  |  |  | Thrombin time in Platelet poor plasma |
| 5385 | s-17hprog | nmol/l | nmol/l | 681 | 344 | 92% | name+unit+values | 0 | [0.6, 1, 1.4, 1.9, 2.6, 3.8, 5.4, 13.3, 81] |  | N[87];A[148];H[71] |  | S -Hydroksiprogesteroni (17-) |  | Serum |  | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma |
| 5386 | s-5-ht | nmol/l | nmol/l | 231 | 172 | 87% | name+unit+values | 0 | [98, 210, 392, 489, 647, 823, 919, 1107, 1583] | AF[227,1135] AM[230,1135] | N[68];A[99];L[14];H[10] |  | S -Hydroksitryptamiini (5-) |  | Serum |  | Serotonin [Moles/volume] in Serum or Plasma |
| 5387 | s-5hiaa | nmol/l | nmol/l | 11195 | 3181 | 99% | name+unit+values | 0.06 | [45, 54, 62, 72, 83, 99, 127, 204, 554] | AF[0,123] AM[0,123] | N[2085];A[2559];H[915] |  | S-Hydroksi-indolyyliasetaatti (5-) |  | Serum |  | 5-Hydroxyindoleacetate [Moles/volume] in Serum or Plasma |
| 5388 | s-5hiaa |  |  | 154 | 119 | 1% | name | 81.17 |  | AF[,123] AM[,123] | N[14];A[35] | BELOW 19% | S-Hydroksi-indolyyliasetaatti (5-) |  | Serum |  | 5-Hydroxyindoleacetate [Moles/volume] in Serum or Plasma |
| 5389 | s-9-hydroksirisperidoni | nmol/l | nmol/l | 119 | 80 | 100% | name+unit+values | 0 | [24, 31, 44.5, 56, 63, 68, 82, 98, 118] |  | N[20] |  |  |  | Serum |  | 9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma |
| 5390 | s-crp,herkkä | mg/l | mg/l | 12275 | 9217 | 71% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.95, 1.2, 1.6, 2.2, 3.1, 5.6] | AF[0,3] AM[0,5] MF[,5] | N[10151] |  |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 5391 | s-crp,herkkä |  |  | 4899 | 4050 | 29% | name | 100 |  | AF[,5] | N[837] | ABOVE <1%, BELOW 83% |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 5392 | s-dhea | nmol/l | nmol/l | 437 | 314 | 86% | name+unit+values | 0 | [2.7, 4, 5.4, 7.6, 10.4, 13.9, 18.3, 23.6, 35.6] | AF[9,29.5] | N[87];A[81];L[41];H[32] |  | S -Dehydroepiandrosteroni |  | Serum |  | Dehydroepiandrosterone (DHEA) [Moles/volume] in Serum or Plasma |
| 5393 | s-dheas | umol/l | umol/l | 4087 | 3163 | 92% | name+unit+values | 0.02 | [1.1, 1.9, 2.8, 3.7, 4.5, 5.4, 6.6, 7.9, 10] | AF[1.7,9.2] AM[3.5,11.6] | N[1066];A[385];L[125];H[125] |  | S -Dehydroepiandrosteroni, sulfaatti |  | Serum |  | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in Serum or Plasma |
| 5394 | s-dheas |  |  | 371 | 286 | 8% | name+values | 57.95 | [1.3, 2, 3, 3.9, 5, 5.7, 7, 7.8, 9.5] | AF[1.7,11] | N[23];A[97];L[27] | BELOW 38% | S -Dehydroepiandrosteroni, sulfaatti |  | Serum |  | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in Serum or Plasma |
| 5395 | s-epo | iu/l | iu/l | 2562 | 2029 | 26% | name+unit+values | 0.43 | [4.9, 6.9, 8.8, 10.7, 13, 15.4, 19.6, 28.8, 50.1] | AF[4.3,29] AM[4.3,29] | N[356];A[662];L[24];H[24] |  | S -Erytropoietiini |  | Serum |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 5396 | s-epo | u/l | u/l | 6837 | 5459 | 70% | name+unit+values | 0 | [4.4, 6.4, 8, 9.8, 11.8, 14.3, 18.3, 27.3, 55.9] | AF[5.4,21.8] AM[5.4,21.8] | N[1292];A[1398];L[427];H[604] |  | S -Erytropoietiini |  | Serum |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 5397 | s-epo |  |  | 271 | 250 | 3% | name | 100 |  | AF[5.4,21.8] AM[4.3,29] | A[145];L[58] | ABOVE 8%, BELOW 61% | S -Erytropoietiini |  | Serum |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 5398 | s-erytropoietiini | iu/l | iu/l | 168 | 153 | 28% | name+unit+values | 0 | [3.1, 5.4, 6.8, 8.1, 9.4, 11, 12.6, 16.6, 30] |  | N[30];A[26];L[10] |  |  |  | Serum |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 5399 | s-erytropoietiini | u/l | u/l | 408 | 388 | 69% | name+unit+values | 0.25 | [3.8, 5.6, 6.8, 8.2, 9.3, 11.2, 12.6, 15.4, 23.3] | AF[5.4,21.8] AM[5.4,21.8] | N[69];A[96];L[9];H[6] |  |  |  | Serum |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 5400 | s-hydroksi-indolyyliasetaatti(5-) | nmol/l | nmol/l | 102 | 45 | 100% | name+unit | 0 |  |  | A[23] |  |  |  | Serum |  | 5-Hydroxyindoleacetate [Moles/volume] in Serum or Plasma |
| 5401 | s-ohkloro | umol/l | umol/l | 136 | 83 | 91% | name+unit+values | 0 | [0.32, 0.4, 0.53, 0.64, 0.79, 0.89, 1.01, 1.21, 1.42] |  | N[30];A[13] |  | S -Hydroksiklorokiini |  | Serum |  | Hydroxychloroquine [Moles/volume] in Serum or Plasma |
| 5402 | s-risper | nmol/l | nmol/l | 436 | 281 | 34% | name+unit+values | 3.67 | [2.9, 4.1, 5.9, 8, 11, 14.6, 22.2, 36, 68.3] |  | N[78] |  | S -Risperidoni |  | Serum |  | Risperidone [Moles/volume] in Serum or Plasma |
| 5403 | s-risper |  |  | 841 | 362 | 65% | name+values | 84.9 | [3.9, 5.4, 7.6, 10.2, 11.7, 16.3, 20.5, 30.7, 56.1] |  | N[83] | BELOW 50% | S -Risperidoni |  | Serum |  | Risperidone [Moles/volume] in Serum or Plasma |
| 5404 | trombiiniaika,hus | s | s | 149 | 141 | 100% | name+unit+values | 0 | [16, 17, 17, 17, 17, 18, 18, 18, 19] | AF[16,19] AM[16,19] | N[33];A[14] |  |  |  |  |  | Thrombin time in Platelet poor plasma |
| 5405 | ts-kromhem |  |  | 895 | 734 | 100% | name | 100 |  |  | N[17] |  | Ts-Kromosomitutkimus, hematologinen |  | Tissue |  | Chromosome analysis [Interpretation] in Tissue |
| 5406 | u-co | nmol/l | nmol/l | 205 | 79 | 66% | name+unit+values | 2.44 | [4, 6, 9, 16, 24, 37, 57, 91, 164] | AM[,25] | N[21];H[58] |  | U -Koboltti |  | Urine |  | Cobalt [Moles/volume] in Urine |
| 5407 | u-proj.nä |  |  | 121 | 24 | 100% | name | 100 |  |  | N[34] |  |  |  | Urine |  |  |

