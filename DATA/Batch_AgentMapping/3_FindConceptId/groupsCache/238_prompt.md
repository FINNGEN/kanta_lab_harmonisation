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
Here is group 238.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 0 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 255,264,390 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 64,780 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 267,035,210 |
| 3022640 | Eosinophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 126,470 |
| 3035611 | Eosinophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 31,280 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 1,687,850 |
| 3003221 | Pneumocystis jirovecii Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 0 |
| 3009595 | Pneumocystis jirovecii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 53,860 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 18,073,290 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.981 | 0 |
| 40760949 | Eosinophils/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.952 | 0 |
| 3043849 | Epstein Barr virus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.952 | 6,480 |
| 3005791 | Eosinophil cationic protein (ECP) [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.948 | 44,250 |
| 3010034 | Eosinophils/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.948 | 34,500 |
| 40760503 | Eosinophils/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.946 | 22,680 |
| 43055120 | Cytomegalovirus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.946 | 141,110 |
| 647485 | Pneumocystis jirovecii DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | FALSE |  | 0.946 | 0 |
| 3038413 | Eosinophils/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.945 | 20,480 |
| 36304562 | Pneumocystis jirovecii DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 3023510 | Pneumocystis jirovecii Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.944 | 0 |
| 1001833 | Epstein Barr virus DNA [Units/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.943 | 0 |
| 3018948 | Eosinophils/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.941 | 53,180 |
| 36032393 | Pneumocystis jirovecii DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 1761722 | Cytomegalovirus DNA [Units/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.940 | 10,980 |
| 1176131 | Pneumocystis jirovecii DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 3021125 | Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.935 | 723,080 |
| 649459 | Epstein Barr virus DNA [log units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | FALSE |  | 0.935 | 0 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.934 | 0 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.934 | 7,427,620 |
| 3022005 | Segmented neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.933 | 680,130 |
| 3049056 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.933 | 12,020 |
| 3021309 | Pneumocystis jirovecii Ag [Presence] in Sputum | LOINC | TRUE |  | 0.931 | 1,810 |
| 3028531 | Enolase.neuron specific [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 29,420 |
| 3022369 | Pneumocystis jirovecii Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.929 | 218,790 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.926 | 1,803,510 |
| 3002233 | Pneumocystis jirovecii Ag [Presence] in Serum | LOINC | TRUE |  | 0.925 | 0 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.925 | 9,380 |
| 1001594 | Epstein Barr virus DNA [log units/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.924 | 0 |
| 43055121 | Cytomegalovirus DNA [log units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.924 | 59,880 |
| 1091130 | Pneumocystis murina DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 3041559 | t(9;22)(q34.1;q11)(ABL1,BCR) b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.923 | 25,960 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.923 | 4,637,190 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.922 | 10,781,090 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.920 | 169,163,810 |
| 3008075 | Hepatitis C virus RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.919 | 765,570 |
| 3050079 | Epstein Barr virus DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.919 | 86,920 |
| 3042391 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.919 | 28,840 |
| 3039381 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.918 | 25,960 |
| 1761336 | Cytomegalovirus DNA [log units/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.918 | 0 |
| 3030558 | Cytomegalovirus DNA [Units/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.917 | 34,700 |
| 648911 | Epstein Barr virus DNA [Units/volume] (viral load) in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.917 | 0 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.917 | 153,493,630 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.915 | 79,800 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 1,283,810 |
| 1761482 | Bacteria [#/volume] in Urine by Culture | LOINC | TRUE | 10*6/L | 0.913 | 0 |
| 3012381 | Cytomegalovirus DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.912 | 114,420 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.912 | 1,650 |
| 3037329 | Epstein Barr virus DNA [#/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.911 | 101,270 |
| 3029315 | Leukocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.911 | 2,363,030 |
| 1761893 | Epstein Barr virus DNA [Log #/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.910 | 0 |
| 3005489 | Leukocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.908 | 1,484,820 |
| 3009628 | Neutrophil cytoplasmic Ab [Presence] in Serum | LOINC | TRUE |  | 0.908 | 121,560 |
| 40758277 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.908 | 11,600 |
| 3029271 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.904 | 3,090 |
| 3024974 | Cytomegalovirus DNA [#/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.904 | 380,060 |
| 648782 | Epstein Barr virus DNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | FALSE |  | 0.903 | 0 |
| 3012570 | Epstein Barr virus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.902 | 21,310 |
| 3964883 | Cytomegalovirus DNA [Units/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 0 |
| 3030141 | Hepatitis C virus RNA panel (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.901 | 13,080 |
| 40771901 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript/control transcript (International Scale) [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.901 | 41,100 |
| 40757337 | Cytomegalovirus DNA [Log #/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.900 | 22,160 |
| 3019298 | Eosinophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.900 | 89,410 |
| 3021488 | Cytomegalovirus DNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.897 | 49,050 |
| 3031040 | Bacteria [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.895 | 2,363,030 |
| 21491980 | Prolactin monomeric/Prolactin in Serum or Plasma | LOINC | TRUE | % | 0.893 | 0 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 1,335,220 |
| 3032183 | Eosinophils [Presence] in Nose by Hansel stain | LOINC | TRUE |  | 0.892 | 0 |
| 40760485 | Enolase.neuron specific [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.889 | 16,960 |
| 3014749 | Leukocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.889 | 4,275,810 |
| 42868452 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.888 | 0 |
| 1092217 | Leukocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.888 | 0 |
| 3032917 | Immature eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3028754 | Eosinophils [Presence] in Nose by Wright stain | LOINC | TRUE |  | 0.887 | 0 |
| 3002845 | Eosinophils/Leukocytes in Nose | LOINC | TRUE | % | 0.886 | 5,310 |
| 3037285 | Segmented neutrophils/cells in Bone marrow | LOINC | TRUE | % | 0.886 | 22,720 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 14,850 |
| 3032072 | Eosinophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.884 | 1,110 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.882 | 36,630 |
| 3004338 | Enolase.neuron specific [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.882 | 0 |
| 37156002 | Neurone specific enolase mass concentration in serum | SNOMED | TRUE |  | 0.881 | 0 |
| 40761899 | Leukocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.880 | 94,940 |
| 3015451 | Hepatitis C virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.878 | 20,130 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.876 | 9,610 |
| 42529041 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | 1 | 0.875 | 0 |
| 3039401 | Hepatitis C virus RNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.874 | 0 |
| 3031309 | Prolactin monomeric/Prolactin.total in Serum or Plasma | LOINC | TRUE | % | 0.873 | 3,590 |
| 3036588 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum | LOINC | TRUE |  | 0.873 | 15,340 |
| 3018447 | Hepatitis C virus RNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*6.[iU]/L | 0.873 | 2,322,600 |
| 3015834 | Enolase.neuron specific [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.872 | 1,530 |
| 3023500 | Segmented neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.872 | 71,460 |
| 44787047 | Eosinophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.871 | 0 |
| 42529228 | Prolactin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*-3.[iU]/L | 0.871 | 0 |
| 44816844 | Macroprolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.871 | 0 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.870 | 0 |
| 3032077 | Neutrophil cytoplasmic Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.869 | 21,080 |
| 3030345 | Segmented neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.869 | 0 |
| 3016487 | Eosinophils/Leukocytes in Pericardial fluid by Manual count | LOINC | TRUE | % | 0.869 | 2,760 |
| 3026712 | Neutrophil cytoplasmic Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.868 | 28,420 |
| 3012610 | Eosinophils/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.868 | 0 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.868 | 375,926,800 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.868 | 80,500 |
| 3050934 | HIV 1+Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.868 | 0 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.866 | 18,074,310 |
| 3010463 | Neutrophil cytoplasmic Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.865 | 0 |
| 3042503 | Neutrophils/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.865 | 4,430 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.864 | 23,920 |
| 3036073 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum | LOINC | TRUE |  | 0.864 | 20,170 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.864 | 1,509,540 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.862 | 0 |
| 3032929 | Immature eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 649280 | Hepatitis A virus RNA [Presence] in Blood by NAA with probe detection | LOINC | FALSE |  | 0.860 | 0 |
| 646099 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Specimen by Molecular genetics method | LOINC | FALSE |  | 0.859 | 0 |
| 1091309 | Bacteria [#/area] in Urine sediment | LOINC | TRUE | 10*6/L | 0.859 | 0 |
| 3031163 | Eosinophils [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.858 | 16,350 |
| 3020829 | Basophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.857 | 88,090 |
| 1091922 | Leukocytes [#/volume] in Urethra by Wet preparation | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 43055354 | Eosinophils/Leukocytes [Pure number fraction] in Cerebral spinal fluid by Manual count | LOINC | TRUE |  | 0.856 | 0 |
| 3034868 | Hepatitis C virus RNA [log units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.856 | 931,260 |
| 1091466 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum | LOINC | TRUE |  | 0.855 | 0 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.852 | 68,730 |
| 43055315 | Eosinophils/Leukocytes [Pure number fraction] in Synovial fluid by Manual count | LOINC | TRUE |  | 0.852 | 0 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.852 | 11,507,800 |
| 37169326 | Monomeric prolactin arbitrary concentration in serum | SNOMED | TRUE |  | 0.850 | 0 |
| 645609 | Neutrophil cytoplasmic Ab [Measurement] in Serum | LOINC | FALSE |  | 0.850 | 0 |
| 3049473 | Enolase.neuron specific [Mass/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | ug/L | 0.850 | 0 |
| 3001334 | Neutrophil cytoplasmic Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.850 | 123,400 |
| 3049680 | Hepatitis C virus RNA [Log #/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.850 | 51,110 |
| 3022600 | Neutrophil cytoplasmic IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.849 | 186,780 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.849 | 4,810 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.847 | 25,700 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.846 | 252,239,060 |
| 1469786 | Eosinophils/cells in Bronchoalveolar lavage | LOINC | TRUE | % | 0.842 | 0 |
| 3005377 | Eosinophils/Leukocytes in Stool | LOINC | TRUE | % | 0.836 | 0 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 645382 | Bacteria [Measurement] in Urine | LOINC | FALSE |  | 0.836 | 0 |
| 3040615 | Basophils/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.835 | 20,480 |
| 647727 | Enolase.neuron specific [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.835 | 0 |
| 1092248 | Bacteria [#/area] in Urine sediment by Microscopy | LOINC | TRUE | /[HPF] | 0.834 | 0 |
| 3049111 | Enolase.neuron specific [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.831 | 0 |
| 40760208 | Eosinophil cationic protein (ECP) [Mass/volume] in Nasal fluid | LOINC | TRUE | ug/L | 0.829 | 0 |
| 3051273 | Basophils/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.823 | 0 |
| 1091949 | Eosinophils/Leukocytes in Urine sediment | LOINC | TRUE | % | 0.823 | 0 |
| 40762526 | Lymphocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.822 | 4,430 |
| 3028923 | Bacteria [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.816 | 6,735,360 |
| 3042779 | Enolase.neuron specific [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ug/L | 0.815 | 1,850 |
| 40770433 | Eosinophils [#/volume] in Pleural fluid from Fetus | LOINC | TRUE | 10*6/L | 0.814 | 0 |
| 3048400 | Enolase.neuron specific [Mass/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | ug/L | 0.813 | 8,770 |
| 36304419 | Bacteria [Presence] in Urine | LOINC | TRUE |  | 0.809 | 560,830 |
| 40770987 | Eosinophils [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.803 | 0 |
| 1989355 | Bacilliform bacteria [#/volume] in Urine sediment by Automated count | LOINC | TRUE | 10*6/L | 0.800 | 0 |
| 3045014 | Basophils [Presence] in Nose by Light microscopy | LOINC | TRUE |  | 0.796 | 0 |
| 3022036 | Colony count [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.795 | 131,340 |
| 43055306 | Eosinophils/Leukocytes [Pure number fraction] in Pleural fluid by Manual count | LOINC | TRUE |  | 0.794 | 0 |
| 3011136 | Eosinophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.787 | 7,070 |
| 40759890 | Eosinophils/Leukocytes in Bronchial specimen by Flow cytometry (FC) | LOINC | TRUE | % | 0.785 | 0 |
| 40770427 | Eosinophils [#/volume] in Pericardial fluid | LOINC | TRUE | 10*6/L | 0.779 | 0 |
| 3050957 | Infectious diseases newborn screening panel | LOINC | TRUE |  | 0.779 | 0 |
| 4001671 | Eosinophil count, nasal | SNOMED | TRUE |  | 0.778 | 410,680 |
| 3006803 | Eosinophils/Leukocytes in Nose by Manual count | LOINC | TRUE | % | 0.771 | 3,710 |
| 3015817 | Epithelial cells [Presence] in Nose by Light microscopy | LOINC | TRUE |  | 0.757 | 6,670 |
| 40771453 | Erythrocytes [Presence] in Dialysis fluid | LOINC | TRUE |  | 0.747 | 0 |
| 3965552 | Eosinophil derived neurotoxin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.740 | 0 |
| 3029802 | Eosinophils [Presence] in Sputum by Hansel stain | LOINC | TRUE |  | 0.740 | 0 |
| 3050081 | Neutrophils [Presence] in Nose by Wright stain | LOINC | TRUE |  | 0.737 | 0 |
| 1259672 | Eosinophil derived neurotoxin [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | ug/L | 0.734 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.729 | 0 |
| 3016604 | IgE [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.729 | 334,980 |
| 3039479 | Monocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.727 | 4,430 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.721 | 0 |
| 21494992 | Neurological assessment [Interpretation] | LOINC | TRUE |  | 0.718 | 0 |
| 646145 | Sexually transmitted blood borne infections panel - Serum by Immunoassay | LOINC | FALSE |  | 0.714 | 0 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.712 | 44,370 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.711 | 7,160 |
| 40760813 | Infectious diseases newborn screen interpretation | LOINC | TRUE |  | 0.708 | 0 |
| 3006773 | TORCH 1996 panel - Serum | LOINC | TRUE |  | 0.702 | 0 |
| 3030572 | Parvovirus B19 IgG and IgM panel - Serum | LOINC | TRUE |  | 0.700 | 2,090 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.698 | 1,300 |
| 3033002 | Advanced oxidation protein products [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.697 | 0 |
| 3000374 | Elastase.pancreatic [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.690 | 7,030 |
| 3004185 | IgE.monoclonal [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.690 | 0 |
| 40758348 | Antioxidants [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.684 | 0 |
| 3007675 | Apolipoprotein E [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.683 | 0 |
| 3966389 | Mitochondrial metabolites panel - Serum or Plasma | LOINC | TRUE |  | 0.657 | 0 |
| 46235180 | Neurology study | LOINC | TRUE |  | 0.649 | 0 |
| 40757516 | Dehydroascorbate/Ascorbate in Serum or Plasma | LOINC | TRUE | % | 0.649 | 0 |
| 4210176 | Neuromuscular junction testing | SNOMED | TRUE |  | 0.646 | 0 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.630 | 0 |
| 21491284 | Glutathione.oxidized [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.625 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.618 | 131,460 |
| 3004794 | Pyruvate oxidase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.615 | 0 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.613 | 0 |
| 648246 | LDL.oxidized [Mass/volume] in Serum or Plasma | LOINC | FALSE |  | 0.613 | 0 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.582 | 0 |
| 3028042 | Fetal Limbs Activity US | LOINC | TRUE |  | 0.578 | 0 |
| 3020855 | Comparison study [Interpretation] by EKG | LOINC | TRUE |  | 0.574 | 0 |
| 3007944 | Fetal Trunk Activity US | LOINC | TRUE |  | 0.574 | 0 |
| 21491904 | Overall study interpretation Left retina by EOG | LOINC | TRUE |  | 0.572 | 0 |
| 4171351 | Electromyography of urethral sphincter | SNOMED | TRUE |  | 0.569 | 14,910 |
| 21491925 | Overall study interpretation Left retina by ERG | LOINC | TRUE |  | 0.567 | 0 |
| 21491903 | Overall study interpretation Right retina by EOG | LOINC | TRUE |  | 0.567 | 0 |
| 46235082 | Evoked potential study | LOINC | TRUE |  | 0.566 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.563 | 0 |
| 21492785 | Neuromuscular functional index [CareConnections] | LOINC | TRUE |  | 0.561 | 0 |
| 4154954 | Neurological test finding | SNOMED | TRUE |  | 0.557 | 0 |
| 21491924 | Overall study interpretation Right retina by ERG | LOINC | TRUE |  | 0.552 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10256 | -eos | % | ratio | 1176 | 341 | 100% | name+unit+values | 0 | [0.006, 0.013, 0.019, 0.023, 0.027, 0.033, 0.04, 0.051, 0.067] |  | A[309] |  |  |  |  |  | Eosinophils/Leukocytes in Blood |
| 10257 | -pnjiag |  |  | 188 | 169 | 100% | name | 100 |  |  |  |  | -Pneumocystis jirovecii, antigeeni |  |  |  | Pneumocystis jirovecii Ag [Presence] in Specimen |
| 10258 | -pnjinho |  |  | 4510 | 2719 | 100% | name | 100 |  |  | N[783];A[370] | POS 6%, NEG 22% | -Pneumocystis jirovecii, nukleiinihappo (kval) |  |  |  | Pneumocystis jirovecii DNA [Presence] in Specimen by NAA with probe detection |
| 10259 | b-kroonisenmyeloisenleukemiankvantitatiivinenjäännöstautianalyysi |  |  | 103 | 22 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Ratio] in Blood |
| 10260 | bf-eos |  |  | 199 | 197 | 100% | name | 100 |  |  |  | NEG 54% |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Bronchial fluid |  | Eosinophils in Bronchial fluid |
| 10261 | cytomegalovirus,dna-osoitus,kvant.,plasmasta |  |  | 114 | 60 | 88% | name | 100 |  |  |  | BELOW 9% |  |  |  |  | Cytomegalovirus DNA [Units/volume] in Plasma by NAA with probe detection |
| 10262 | di-eos | % | % | 130 | 18 | 30% | name+unit | 0 |  |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Dialysis fluid |  | Eosinophils/100 leukocytes in Dialysis fluid |
| 10263 | di-eos |  |  | 308 | 16 | 70% | name | 100 |  |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Dialysis fluid |  | Eosinophils in Dialysis fluid |
| 10264 | eos | % | % | 64284 | 17994 | 93% | name+unit+values | 0 | [0, 1, 2, 2, 3, 3, 4, 5, 7] | AF[1,5] AM[1,5] MF[1,5] MM[1,5] | N[8873];A[20038];L[54];H[958] |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös |  |  | Eosinophils/100 leukocytes in Blood |
| 10265 | eos | e9/l | e9/l | 4351 | 591 | 6% | name+unit+values | 0 | [0, 0, 0.01, 0.07, 0.11, 0.16, 0.21, 0.28, 0.41] | AF[0.01,0.4] AM[0.01,0.4] | A[1558] |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös |  |  | Eosinophils [#/volume] in Blood |
| 10266 | eos |  |  | 217 | 179 | 0% | name | 100 |  | AF[0,6] AM[0,6] | N[6] |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös |  |  | Eosinophils/100 leukocytes in Blood |
| 10267 | epstein-barrvirus(ebv),nhkvantitatiivinen,plasmasta |  |  | 318 | 93 | 91% | name | 100 |  |  |  |  |  |  |  |  | Epstein Barr virus DNA [Units/volume] in Plasma by NAA with probe detection |
| 10268 | fras,oksidatiivinenstressi |  |  | 508 | 407 | 100% | name | 100 |  |  |  |  |  |  |  |  | Reactive oxygen metabolites in Serum or Plasma |
| 10269 | hepatiittic-virus,nh,jatkotutkimus,plasmasta |  |  | 512 | 387 | 100% | name | 100 |  |  |  | NEG 23% |  |  |  |  | Hepatitis C virus RNA in Plasma by NAA with probe detection |
| 10270 | l-liuskatumaisetneutrofiilit | % | % | 1558 | 476 | 100% | name+unit+values | 0 | [12, 25, 35, 42, 47, 54, 61, 69, 78] | AM[40,75] | A[765] |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 10271 | li-eos | % | % | 231 | 154 | 75% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 7] |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Cerebrospinal fluid |  | Eosinophils/100 leukocytes in Cerebral spinal fluid |
| 10272 | liuskatumaisetneutrofiilit | % | % | 176 | 110 | 100% | name+unit+values | 0 | [43, 49, 52, 55, 57, 60, 64, 67, 73] |  | N[80];A[15] |  |  |  |  |  | Segmented neutrophils/100 leukocytes in Blood |
| 10273 | ns-eos |  |  | 1464 | 1156 | 100% | name+values | 92.01 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  | N[247];A[63] | POS 10%, NEG 47% | Ns-Eosinofiilit nenän limakalvolta |  | Nasal secretion |  | Eosinophils [Presence] in Nose |
| 10274 | pd-eos | % | % | 126 | 23 | 100% | name+unit | 0 |  |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Peritoneal dialysis fluid |  | Eosinophils/100 leukocytes in Peritoneal dialysis fluid |
| 10275 | pf-eos | % | % | 1318 | 992 | 82% | name+unit+values | 3.57 | [0, 0, 0, 0, 1, 1, 2, 3, 7] |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Pleural fluid |  | Eosinophils/100 leukocytes in Pleural fluid |
| 10276 | pf-eos |  |  | 299 | 243 | 18% | name | 100 |  |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Pleural fluid |  | Eosinophils in Pleural fluid |
| 10277 | pt-konsn-1 |  |  | 125 | 81 | 100% | name | 100 |  |  | N[8] |  | Pt-Lausunto neurofysiologisesta tutkimuksesta, tavallinen |  | Patient |  | Neurophysiology study [Interpretation] |
| 10278 | pt-konsnh |  |  | 128 | 126 | 100% | name | 100 |  |  |  |  | Pt-Neurofysiologinen konsultaatio, hoitajan tekemä |  | Patient |  | Neurophysiology Nurse Consult note |
| 10279 | pt-lausuntoneurofysiologisestatutkimuksesta,hälytysindikaatiot |  |  | 185 | 129 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Neurophysiology study [Interpretation] |
| 10280 | pt-nmus-1 |  |  | 190 | 145 | 100% | name | 100 |  |  |  |  | Pt-Neuromuskulaarinen ultraäänitutkimus, tavallinen |  | Patient |  | Neuromuscular US |
| 10281 | raskaudenaikaineninfektioseula,seerumista |  |  | 325 | 277 | 100% | name | 100 |  |  |  |  |  |  |  |  | Prenatal infectious disease screening panel - Serum |
| 10282 | s-ecp | ug/l | ug/l | 5078 | 1992 | 96% | name+unit+values | 0.02 | [6.8, 9.5, 12, 14.8, 17.5, 20.6, 24.7, 31, 43.2] | AF[,16] AM[,16] MF[,16] MM[,16] | N[931];A[1108];H[1743] |  | S -Eosinofiilisten granulosyyttien kationinen proteiini |  | Serum |  | Eosinophil cationic protein [Mass/volume] in Serum |
| 10283 | s-ecp |  |  | 208 | 163 | 4% | name+values | 66.35 | [6.2, 9.2, 11.5, 13.9, 15.4, 19.8, 26, 29.3, 44.7] | AF[,16] AM[,16] | N[47];A[19];H[22] | BELOW 22% | S -Eosinofiilisten granulosyyttien kationinen proteiini |  | Serum |  | Eosinophil cationic protein [Mass/volume] in Serum |
| 10284 | s-neuronispesifinenenolaasi | ug/l | ug/l | 140 | 56 | 100% | name+unit | 0 |  |  | A[24] |  |  |  | Serum |  | Neuron specific enolase [Mass/volume] in Serum or Plasma |
| 10285 | s-nse | ug/l | ug/l | 10781 | 5433 | 98% | name+unit+values | 0.04 | [9.3, 11, 12, 13, 14.34, 16, 19, 24, 44.4] | AF[0,17] AM[0,17] MF[,18] MM[,18] | N[1667];A[2848];H[994];HH[9] |  | S -Neuronispesifinen enolaasi |  | Serum |  | Neuron specific enolase [Mass/volume] in Serum or Plasma |
| 10286 | s-nse |  |  | 228 | 202 | 2% | name+values | 50 | [8.6, 10, 10.8, 12, 14, 17, 20.3, 23.6, 29.1] | AF[0,16] AM[0,16] | A[67] | ABOVE 10% | S -Neuronispesifinen enolaasi |  | Serum |  | Neuron specific enolase [Mass/volume] in Serum or Plasma |
| 10287 | s-prlbio,biologisestiaktiivinenprolaktiini | mu/l | mu/l | 111 | 79 | 100% | name+unit+values | 0 | [116, 162, 202, 230, 260, 308, 396, 602, 1004] |  |  |  |  |  | Serum |  | Prolactin.monomeric [Units/volume] in Serum or Plasma |
| 10288 | s-raskaudenaikaisetinfektioseulonnat |  |  | 189 | 175 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Prenatal infectious disease screening panel - Serum |
| 10289 | s-sytoplasminenneutrofiiliensytoplasmava |  |  | 102 | 101 | 100% | name | 100 |  |  |  | BELOW 20% |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic in Serum |
| 10290 | sy-eos | % | % | 361 | 204 | 80% | name+unit+values | 0 | [0, 0, 0, 0.1, 0.1, 0.3, 0.4, 0.7, 1.9] |  | N[6] |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Synovial fluid |  | Eosinophils/100 leukocytes in Synovial fluid |
| 10291 | u-bakteerit,virtsatieinfektionseulonta | e6/l | e6/l | 1610 | 932 | 95% | name+unit+values | 0 | [1, 2, 5, 7, 15, 40, 154, 1564, 16370] |  | N[6] |  |  |  | Urine |  | Bacteria [#/volume] in Urine |
| 10292 | u-leukosyytit,virtsatieinfektionseulonta | e6/l | e6/l | 1619 | 937 | 95% | name+unit+values | 0 | [1, 1, 2, 4, 8, 18, 46, 154, 818] |  | N[6] |  |  |  | Urine |  | Leukocytes [#/volume] in Urine |

