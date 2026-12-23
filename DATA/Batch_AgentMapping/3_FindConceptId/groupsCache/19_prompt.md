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
Here is group 19.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 1.000 | 394,980,000 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 1.000 | 232,970 |
| 3044938 | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 704,380 |
| 3009401 | levoFLOXacin [Susceptibility] | LOINC | TRUE |  | 1.000 | 1,671,670 |
| 3043453 | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 18,110 |
| 3003284 | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 1.000 | 193,180 |
| 3034708 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood | LOINC | TRUE | % | 1.000 | 9,465,980 |
| 3000068 | oxyCODONE [Presence] in Urine | LOINC | TRUE |  | 1.000 | 4,962,540 |
| 706170 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 4,132,310 |
| 3040147 | Neutrophil cytoplasmic Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.982 | 13,500 |
| 3026712 | Neutrophil cytoplasmic Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.982 | 28,420 |
| 3025059 | Transferrin.carbohydrate deficient [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.980 | 39,050 |
| 3009628 | Neutrophil cytoplasmic Ab [Presence] in Serum | LOINC | TRUE |  | 0.977 | 121,560 |
| 37019810 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 36031325 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 1988089 | Influenza virus A N1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 0 |
| 40765199 | Influenza virus A+B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 54,600 |
| 647158 | Influenza virus A RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.970 | 0 |
| 3004789 | Transferrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.967 | 7,008,090 |
| 46236265 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.965 | 0 |
| 3028967 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.964 | 188,700 |
| 649402 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.962 | 0 |
| 3030120 | Influenza virus A H1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 96,550 |
| 3036588 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum | LOINC | TRUE |  | 0.957 | 15,340 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 40761091 | Influenza virus A H2 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 36031212 | Human papilloma virus 31 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 1091443 | Influenza virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 36203321 | Influenza virus A RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 191,140 |
| 40758279 | BCR-ABL1 e1a2 fusion protein [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.950 | 1,210 |
| 3036107 | Influenza virus A H5 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 42868635 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3032077 | Neutrophil cytoplasmic Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.949 | 21,080 |
| 3004383 | Neutrophil cytoplasmic Ab.classic [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.949 | 189,950 |
| 3047713 | Influenza virus A cDNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 102,220 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 3,940 |
| 42869584 | Hematocrit [Pure volume fraction] of Venous blood by calculation | LOINC | TRUE |  | 0.948 | 5,970 |
| 46236100 | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.947 | 1,887,370 |
| 40761514 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Automated count | LOINC | TRUE | % | 0.947 | 71,043,200 |
| 3018757 | Neutrophil cytoplasmic IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.947 | 12,500 |
| 37021472 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.945 | 0 |
| 3033006 | BCR-ABL1 e1a1 fusion protein [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.943 | 0 |
| 36032213 | Human papilloma virus 51 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 3031317 | BCR-ABL1 b2a2 fusion protein [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.942 | 0 |
| 3040548 | Neutrophil Cytoplasmic Ab atypical [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.941 | 10,640 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 1,380 |
| 3032498 | BCR-ABL1 b3a2 fusion protein [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.940 | 1,760 |
| 36031312 | Human papilloma virus 45 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 36032296 | Human papilloma virus 52 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.939 | 2,160 |
| 3053291 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid | LOINC | TRUE | % | 0.938 | 2,380,050 |
| 3003311 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Manual count | LOINC | TRUE | % | 0.936 | 16,986,780 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 16,821,960 |
| 46236101 | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.936 | 1,887,060 |
| 40766734 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 354,370 |
| 3031852 | SARS coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 109,410 |
| 3046294 | Neutrophil cytoplasmic Ab.classic [Titer] in Serum | LOINC | TRUE | 1 | 0.933 | 2,610 |
| 3005268 | Transferrin.carbohydrate deficient [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.933 | 17,440 |
| 3029511 | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.932 | 170,440 |
| 3000423 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.931 | 63,960 |
| 36305433 | Neutrophil cytoplasmic Ab panel - Serum by Immunofluorescence | LOINC | TRUE |  | 0.930 | 0 |
| 40769422 | Nucleated erythrocytes/Leukocytes [Ratio] in Cord blood | LOINC | TRUE | % | 0.930 | 0 |
| 3004490 | Bicarbonate [Moles/volume] standard in Capillary blood | LOINC | TRUE | mmol/L | 0.929 | 0 |
| 3007534 | oxyCODONE [Presence] in Specimen | LOINC | TRUE |  | 0.927 | 34,800 |
| 3014218 | Bicarbonate [Moles/volume] standard in Arterial blood | LOINC | TRUE | mmol/L | 0.926 | 3,062,860 |
| 586526 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.926 | 134,970 |
| 3013321 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.926 | 59,550 |
| 3018030 | Neutrophil cytoplasmic Ab.perinuclear [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 5,380 |
| 36032027 | Human papilloma virus 56+59+66 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 13,580 |
| 3045887 | Human papilloma virus DNA [Presence] in Cervix by Probe | LOINC | TRUE |  | 0.924 | 24,390 |
| 36031448 | Human papilloma virus 33+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 40766024 | Neutrophil cytoplasmic Ab [Titer] in Body fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.922 | 0 |
| 3004097 | Oxygen content in Capillary blood | LOINC | TRUE | mol/L | 0.922 | 29,550 |
| 3011265 | Neutrophil cytoplasmic Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 0 |
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.919 | 24,831,800 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.919 | 1,080,290 |
| 3008518 | Immunoglobulin light chains [Presence] in Serum | LOINC | TRUE |  | 0.918 | 0 |
| 706175 | SARS-CoV-2 (COVID-19) N gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 10,470 |
| 646231 | Neutrophil cytoplasmic Ab.perinuclear [Measurement] in Serum | LOINC | FALSE |  | 0.918 | 0 |
| 3021016 | oxyCODONE [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.918 | 3,753,820 |
| 706173 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 0 |
| 3015235 | Bicarbonate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.916 | 953,280 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.916 | 127,870 |
| 723472 | SARS-related coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 3022600 | Neutrophil cytoplasmic IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 186,780 |
| 3036073 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum | LOINC | TRUE |  | 0.915 | 20,170 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.915 | 9,094,230 |
| 3965719 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 42868636 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 44816909 | t(9;22)(q34.1;q11)(ABL1,BCR) e19a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.914 | 1,170 |
| 40765177 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid by Automated count | LOINC | TRUE | % | 0.913 | 0 |
| 3020326 | Toxoplasma gondii Ab [Titer] in Serum by Hemagglutination | LOINC | TRUE | 1 | 0.912 | 0 |
| 1091466 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum | LOINC | TRUE |  | 0.910 | 0 |
| 3033239 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.909 | 19,440 |
| 3032265 | Toxoplasma gondii Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 0 |
| 647872 | Neutrophil cytoplasmic Ab.perinuclear.IgG [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.908 | 0 |
| 3016193 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.908 | 54,260 |
| 3041690 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.906 | 14,460 |
| 44816906 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.906 | 0 |
| 3034974 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.905 | 44,060 |
| 3020489 | Escherichia coli shiga-like toxin [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.904 | 567,380 |
| 43055688 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen | LOINC | TRUE |  | 0.902 | 109,370 |
| 3041798 | Escherichia coli shiga-like toxin 1 [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.901 | 18,200 |
| 3045281 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.901 | 48,860 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.901 | 2,069,150 |
| 3039835 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid by Manual count | LOINC | TRUE | % | 0.901 | 64,540 |
| 3003398 | Neutrophil Cytoplasmic Ab atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.901 | 31,030 |
| 3040222 | Escherichia coli shiga-like toxin 2 [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.899 | 18,200 |
| 40771130 | Nucleated erythrocytes/Leukocytes [Ratio] in Synovial fluid | LOINC | TRUE | % | 0.898 | 0 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.897 | 35,660 |
| 40766153 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2+e1a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.897 | 0 |
| 3011198 | Toxoplasma gondii IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.896 | 0 |
| 3036736 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 32,420 |
| 3005639 | oxyCODONE [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.896 | 817,620 |
| 42868637 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 3005878 | Neutrophil cytoplasmic IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.895 | 0 |
| 3001334 | Neutrophil cytoplasmic Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.894 | 123,400 |
| 646007 | Neutrophil cytoplasmic Ab.perinuclear.IgA [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.894 | 0 |
| 42868638 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 37208861 | Transferrin mass concentration in serum | SNOMED | TRUE |  | 0.893 | 0 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.892 | 3,170,000 |
| 3012868 | oxyCODONE [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.891 | 6,670 |
| 3034270 | Neutrophil cytoplasmic Ab.perinuclear [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.891 | 6,940 |
| 3034037 | Hematocrit [Volume Fraction] of Mixed venous blood by calculation | LOINC | TRUE | % | 0.891 | 2,510 |
| 3021592 | Neutrophil cytoplasmic IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.889 | 0 |
| 3011358 | Neutrophil Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.889 | 0 |
| 3006637 | Toxoplasma gondii IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.888 | 0 |
| 3006770 | Pefloxacin [Susceptibility] | LOINC | TRUE |  | 0.887 | 0 |
| 706169 | SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 224,890 |
| 3008042 | Lomefloxacin [Susceptibility] | LOINC | TRUE |  | 0.882 | 7,260 |
| 3966513 | Influenza virus A and Influenza virus B and SARS coronavirus 2 RNA panel - Nose by NAA with non-probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 3007886 | Transferrin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.880 | 0 |
| 42529405 | Escherichia coli shiga-like toxin 1+2 [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.879 | 0 |
| 3010463 | Neutrophil cytoplasmic Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.879 | 0 |
| 3016123 | Toxoplasma gondii IgG Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.878 | 1,700 |
| 3023921 | Ofloxacin [Susceptibility] | LOINC | TRUE |  | 0.877 | 66,940 |
| 3013758 | Toxoplasma gondii IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.875 | 4,450 |
| 3036628 | Sparfloxacin [Susceptibility] | LOINC | TRUE |  | 0.875 | 0 |
| 3041449 | Collagen crosslinked C-telopeptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.875 | 321,910 |
| 36032352 | SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.873 | 0 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.872 | 544,310 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.872 | 0 |
| 3025564 | Escherichia coli verotoxin 2 [Presence] in Stool | LOINC | TRUE |  | 0.871 | 0 |
| 1091794 | Escherichia coli Stx1 and Stx2 toxin stx1+stx2 genes [Presence] in Stool | LOINC | TRUE |  | 0.869 | 0 |
| 3006574 | Escherichia coli verotoxin 1 [Presence] in Stool | LOINC | TRUE |  | 0.869 | 0 |
| 3034223 | HYDROcodone [Presence] in Urine | LOINC | TRUE |  | 0.868 | 178,920 |
| 3036563 | Toxoplasma gondii Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.868 | 0 |
| 40759246 | Immunoglobulin light chains.free [Presence] in Serum | LOINC | TRUE |  | 0.867 | 0 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.867 | 64,470 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.867 | 0 |
| 3019095 | Fleroxacin [Susceptibility] | LOINC | TRUE |  | 0.865 | 0 |
| 3035551 | levoFLOXacin [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.865 | 92,580 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.864 | 0 |
| 3016719 | Toxoplasma gondii IgM Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.864 | 0 |
| 648044 | oxyCODONE [Measurement] in Urine | LOINC | FALSE |  | 0.864 | 0 |
| 3052708 | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.864 | 5,860 |
| 3034172 | Ethylene glycol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 0 |
| 3017620 | Toxoplasma gondii IgM Ab [Titer] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 1 | 0.862 | 0 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.862 | 487,640 |
| 1259483 | Plasma cell myeloma multigene analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.862 | 0 |
| 648872 | Transferrin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.862 | 0 |
| 40761531 | oxyCODONE+oxyMORphone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.862 | 354,240 |
| 40763483 | Toxoplasma gondii IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.861 | 0 |
| 42869585 | Hematocrit [Pure volume fraction] of Mixed venous blood by calculation | LOINC | TRUE |  | 0.860 | 0 |
| 3034399 | Trovafloxacin [Susceptibility] | LOINC | TRUE |  | 0.860 | 52,510 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.859 | 3,880,820 |
| 40762366 | Oxygen capacity [Volume Fraction] in Arterial blood | LOINC | TRUE | % | 0.858 | 98,620 |
| 3023143 | Ciprofloxacin [Susceptibility] | LOINC | TRUE |  | 0.858 | 1,740,340 |
| 37208860 | Transferrin mass concentration in plasma | SNOMED | TRUE |  | 0.857 | 0 |
| 3020952 | Immunoglobulin light chains [Presence] in Urine | LOINC | TRUE |  | 0.857 | 28,660 |
| 3000472 | levoFLOXacin [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.857 | 0 |
| 3015399 | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.856 | 26,540 |
| 37169328 | Ethylene glycol mass concentration in serum | SNOMED | TRUE |  | 0.855 | 0 |
| 37169874 | Oxycodone mass concentration in urine | SNOMED | TRUE |  | 0.855 | 0 |
| 1988962 | Transferrin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.855 | 0 |
| 3034238 | Transferrin.carbohydrate deficient.disialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.853 | 5,460 |
| 1175635 | Transferrin.carbohydrate deficient.trisialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.853 | 0 |
| 3046567 | Escherichia coli O157:H7 Ag [Presence] in Stool | LOINC | TRUE |  | 0.852 | 0 |
| 3023017 | Iron/Transferrin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | /10*6 | 0.852 | 166,840 |
| 40763958 | oxyCODONE+oxyMORphone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.852 | 0 |
| 1450285 | Oxycodone in urine qualitative result | SNOMED | TRUE |  | 0.851 | 0 |
| 3043266 | Transferrin.carbohydrate deficient.asialo/Transferrin.carbohydrate deficient.disialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.851 | 0 |
| 3036413 | Transferrin.carbohydrate deficient.asialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.849 | 1,040 |
| 3025644 | oxyMORphone [Presence] in Urine | LOINC | TRUE |  | 0.849 | 26,370 |
| 3003031 | Transferrin.carbohydrate deficient.disialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.848 | 10,830 |
| 40759018 | Immunoglobulin light chains.free [Presence] in Serum by Immunoelectrophoresis | LOINC | TRUE |  | 0.847 | 0 |
| 3034154 | Transferrin.carbohydrate deficient.trisialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.846 | 0 |
| 40760888 | Immunoglobulin light chains.free panel - Serum | LOINC | TRUE |  | 0.844 | 39,850 |
| 4231374 | Measurement of oxycodone in urine | SNOMED | TRUE |  | 0.844 | 0 |
| 3028626 | Oxygen [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.843 | 682,270 |
| 648598 | Immunoglobulin light chains.free [Measurement] in Serum | LOINC | FALSE |  | 0.843 | 0 |
| 3041008 | Bicarbonate [Moles/volume] standard in Arterial cord blood | LOINC | TRUE | mmol/L | 0.841 | 0 |
| 3030929 | Transferrin.carbohydrate deficient.XXX/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.840 | 0 |
| 4160052 | Capillary oxygen content | SNOMED | TRUE |  | 0.840 | 0 |
| 3021583 | Cardiolipin Ab [Presence] in Serum | LOINC | TRUE |  | 0.840 | 14,030 |
| 3007628 | Bicarbonate [Moles/volume] standard in Venous blood | LOINC | TRUE | mmol/L | 0.839 | 1,034,110 |
| 40759019 | Immunoglobulin light chains.free [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.837 | 0 |
| 3046795 | Immunoglobulin light chains panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.837 | 0 |
| 4080327 | Ethylene glycol measurement | SNOMED | TRUE |  | 0.836 | 76,720 |
| 3040526 | Collagen crosslinked C-telopeptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.835 | 0 |
| 3010795 | Immunoglobulin light chains [Interpretation] in Urine | LOINC | TRUE |  | 0.835 | 3,360 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.835 | 17,170,840 |
| 1091698 | Immunoglobulin light chains.free panel - Serum or Plasma | LOINC | TRUE |  | 0.835 | 0 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.834 | 32,190 |
| 40767503 | Oxygen content in Capillary blood by calculation | LOINC | TRUE | % | 0.832 | 0 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 0.830 | 3,100,570 |
| 3017809 | Bicarbonate [Moles/volume] in Arterial cord blood | LOINC | TRUE | mmol/L | 0.830 | 584,490 |
| 1001970 | Monotypic plasma cell identification and risk stratification panel - Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.828 | 0 |
| 1617100 | Bicarbonate [Moles/volume] standard in Central venous blood | LOINC | TRUE | mmol/L | 0.827 | 0 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.826 | 55,160 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.824 | 30,240,600 |
| 1092438 | Escherichia coli shiga-like toxin 1 and 2 [Identifier] in Stool | LOINC | TRUE |  | 0.824 | 0 |
| 3020475 | Ethylene glycol [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.823 | 13,640 |
| 3006576 | Bicarbonate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.822 | 9,677,810 |
| 4237318 | Vision screening | SNOMED | TRUE |  | 0.822 | 11,219,410 |
| 3004088 | Toxoplasma gondii Ab [Presence] in Serum by Sabin dye test | LOINC | TRUE |  | 0.821 | 0 |
| 3021901 | Oxygen saturation in Capillary blood | LOINC | TRUE |  | 0.821 | 682,180 |
| 4234909 | Screening for oxycodone in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 3035177 | Toxoplasma gondii AC Ab [Units/volume] in Serum by Agglutination | LOINC | TRUE | 10*3.[iU]/L | 0.819 | 0 |
| 3037402 | Toxoplasma gondii Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.819 | 0 |
| 42868453 | Bicarbonate [Moles/volume] standard in Plasma | LOINC | TRUE | mmol/L | 0.818 | 0 |
| 44810913 | Serum ethylene glycol concentration measurement | SNOMED | TRUE |  | 0.818 | 0 |
| 42869606 | Oxygen saturation [Pure mass fraction] in Capillary blood | LOINC | TRUE | % | 0.817 | 1,070 |
| 3966445 | Human papilloma virus cytology and high-risk genotypes panel - Cervix | LOINC | TRUE |  | 0.816 | 0 |
| 40758528 | Diabetes tracking panel | LOINC | TRUE |  | 0.816 | 6,700 |
| 609162 | Atherosclerotic cardiovascular disease risk assessment score | SNOMED | TRUE |  | 0.815 | 0 |
| 40763791 | Oxygen content in Venous blood by calculation | LOINC | TRUE | % | 0.815 | 7,280 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.814 | 417,580 |
| 3027318 | Ethylene glycol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.812 | 0 |
| 3040637 | Bicarbonate [Moles/volume] standard in Venous cord blood | LOINC | TRUE | mmol/L | 0.810 | 0 |
| 3049183 | Collagen crosslinked C-telopeptide [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.809 | 0 |
| 44808357 | QKidney disease risk calculator | SNOMED | TRUE |  | 0.807 | 0 |
| 1469822 | Escherichia coli shiga-like toxin DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.806 | 0 |
| 44808352 | QCancer lung cancer risk | SNOMED | TRUE |  | 0.805 | 0 |
| 3044904 | Oxygen content in Blood | LOINC | TRUE | mol/L | 0.805 | 655,970 |
| 1617445 | Oxygen content in Central venous blood | LOINC | TRUE | mol/L | 0.805 | 0 |
| 647715 | Toxoplasma gondii Ab [Measurement] in Serum | LOINC | FALSE |  | 0.804 | 0 |
| 3049714 | Procollagen type I.N-terminal propeptide [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.803 | 129,690 |
| 3033181 | Toxoplasma gondii IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.803 | 0 |
| 40761054 | Collagen crosslinked C-telopeptide [Mass/volume] in 24 hour Urine | LOINC | TRUE | ng/L | 0.803 | 0 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 0.802 | 1,972,810 |
| 42869858 | Acute and chronic leukemia fusion transcript panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.802 | 0 |
| 3008440 | Collagen crosslinked N-telopeptide [Moles/volume] in Serum | LOINC | TRUE | umol/L | 0.801 | 35,490 |
| 4235821 | QRISK cardiovascular disease risk score | SNOMED | TRUE |  | 0.801 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.801 | 2,250 |
| 37170326 | Bicarbonate molar concentration in arterial blood | SNOMED | TRUE |  | 0.800 | 0 |
| 44816885 | Collagen crosslinked C-telopeptide [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 0.800 | 0 |
| 3024741 | oxyCODONE [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.799 | 7,393,830 |
| 44808252 | QCancer lung cancer risk calculator | SNOMED | TRUE |  | 0.799 | 0 |
| 1091701 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Vagina by NAA with probe detection | LOINC | TRUE |  | 0.798 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.798 | 10,283,980 |
| 40762365 | Oxygen content in Arterial blood by calculation | LOINC | TRUE | % | 0.798 | 3,191,940 |
| 4064918 | Diabetes mellitus screening | SNOMED | TRUE |  | 0.798 | 5,901,020 |
| 3037009 | MLL gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.796 | 0 |
| 602833 | Framingham cardiovascular disease 30 year risk score | SNOMED | TRUE |  | 0.796 | 0 |
| 3028333 | Cardiolipin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.795 | 13,040 |
| 1469914 | CD3 cells/lymphocytes in Bronchoalveolar lavage by Flow cytometry (FC) | LOINC | TRUE | % | 0.795 | 0 |
| 44792509 | QRISK cardiovascular disease 10 year risk score | SNOMED | TRUE |  | 0.795 | 0 |
| 37172253 | Collagen N-telopeptide fragments mass concentration in serum | SNOMED | TRUE |  | 0.795 | 0 |
| 46236075 | Procollagen type I.N-terminal propeptide [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.793 | 17,060 |
| 37173121 | Fasting beta-carboxy-terminal telopeptide of type I collagen mass concentration in plasma | SNOMED | TRUE |  | 0.792 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.792 | 622,250 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.791 | 0 |
| 40762495 | Oxygen capacity [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.790 | 28,970 |
| 35621952 | QRISK cardiovascular disease 10 year risk calculator score | SNOMED | TRUE |  | 0.790 | 0 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 0.788 | 52,179,580 |
| 648870 | Ethylene glycol [Measurement] in Urine | LOINC | FALSE |  | 0.788 | 0 |
| 1470025 | CD3+CD4+ (T4 helper) cells/lymphocytes in Bronchoalveolar lavage by Flow cytometry (FC) | LOINC | TRUE | % | 0.787 | 0 |
| 3043792 | Cardiolipin Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.786 | 2,320 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.785 | 59,780 |
| 44807217 | Diabetes UK diabetes risk score | SNOMED | TRUE |  | 0.785 | 0 |
| 37151755 | Ethylene glycol mass concentration in plasma | SNOMED | TRUE |  | 0.785 | 0 |
| 40768547 | Cardiovascular disease 10Y risk [#] SCORE.Quick.Conroy 2003 | LOINC | TRUE |  | 0.784 | 0 |
| 43054875 | Acute and chronic leukemia fusion transcript per control transcript panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.784 | 0 |
| 649154 | Ethylene glycol [Measurement] in Gastric fluid | LOINC | FALSE |  | 0.783 | 0 |
| 1469804 | Lymphocytes/cells in Bronchoalveolar lavage | LOINC | TRUE | % | 0.783 | 0 |
| 21491354 | Glycolate [Mass/volume] in Serum or Plasma by Gas chromatography | LOINC | TRUE | mg/L | 0.781 | 0 |
| 21494738 | Vitamin intake panel | LOINC | TRUE |  | 0.779 | 0 |
| 40768546 | Cardiovascular disease 10Y risk [#] SCORE.PC.Conroy 2003 | LOINC | TRUE |  | 0.778 | 0 |
| 3004674 | Lambda LC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.777 | 0 |
| 3038071 | Oxygen [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.775 | 416,130 |
| 3018499 | Cardiolipin IgG Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.774 | 13,350 |
| 3020259 | Cardiolipin IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.774 | 2,080 |
| 3028276 | BCL2 gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.774 | 1,400 |
| 1616714 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Lower respiratory specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.773 | 0 |
| 3966328 | TCRB gene and TCRG gene rearrangements in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.773 | 0 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.772 | 545,330 |
| 36659912 | Diabetes risk [Score] Calculated | LOINC | TRUE |  | 0.772 | 0 |
| 37155033 | PLCOm2012 (Prostate, Lung, Colorectal, and Ovarian modified 2012) 6-year lung cancer risk calculator for smokers | SNOMED | TRUE |  | 0.771 | 0 |
| 1989068 | Visual acuity panel | LOINC | TRUE |  | 0.769 | 0 |
| 646891 | Cardiolipin Ab [Measurement] in Serum | LOINC | FALSE |  | 0.769 | 0 |
| 36684442 | Chronic Obstructive Pulmonary Disease Assessment Test scale | SNOMED | TRUE |  | 0.768 | 0 |
| 40759888 | Lymphocytes/Leukocytes in Bronchial specimen by Flow cytometry (FC) | LOINC | TRUE | % | 0.767 | 0 |
| 37393256 | Drug screening test | SNOMED | TRUE |  | 0.767 | 0 |
| 1091097 | Acute myeloid Leukemia multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.766 | 0 |
| 3041524 | t(9;22)(q34.1;q11)(ABL1,BCR) transcript detection panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.765 | 0 |
| 3001982 | Cardiolipin IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.765 | 8,320 |
| 1091820 | Cells.CD3+HLA DR+/Lymphocytes in Bronchoalveolar lavage | LOINC | TRUE | % | 0.765 | 0 |
| 4064928 | Chronic obstructive pulmonary disease screening | SNOMED | TRUE |  | 0.763 | 42,230 |
| 646786 | Synthetic opioids [Presence] in Urine | LOINC | FALSE |  | 0.762 | 0 |
| 1469794 | CD3+CD8+ (T8 suppressor) cells/lymphocytes in Bronchoalveolar lavage by Flow cytometry (FC) | LOINC | TRUE | % | 0.761 | 0 |
| 3007766 | Cardiolipin IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.760 | 10,590 |
| 3050645 | TCRB and HC gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.759 | 0 |
| 3044182 | Acetaminophen+oxyCODONE [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 40758363 | Alpha thalassemia gene panel - Blood by Molecular genetics method | LOINC | TRUE |  | 0.758 | 0 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.756 | 13,290 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.755 | 62,320 |
| 36031337 | Human papilloma virus high-risk genotypes panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.754 | 0 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.754 | 71,900 |
| 40763634 | TCRG gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.754 | 2,390 |
| 3004874 | Cardiolipin IgM Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.754 | 13,350 |
| 40763637 | TCRB gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.754 | 0 |
| 3966516 | TCRB gene and TCRG gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.753 | 0 |
| 40481009 | Finnish diabetes risk score | SNOMED | TRUE |  | 0.751 | 0 |
| 4196272 | Framingham coronary heart disease 10 year risk score | SNOMED | TRUE |  | 0.750 | 0 |
| 1092254 | CD3+CD25+ cells/Lymphocytes in Bronchoalveolar lavage | LOINC | TRUE | % | 0.749 | 0 |
| 42528602 | Human papilloma virus 16 and 18+45 E6+E7 mRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.748 | 0 |
| 3014002 | Cardiolipin IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.748 | 1,970 |
| 647789 | Hematologic malignancy gene fusion panel - Specimen by Molecular genetics method | LOINC | FALSE |  | 0.747 | 0 |
| 4201634 | Framingham coronary heart disease 5 year risk score | SNOMED | TRUE |  | 0.746 | 0 |
| 36303714 | Connective tissue autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.745 | 0 |
| 3033110 | Human papilloma virus high and Low risk DNA panel - Cervix | LOINC | TRUE |  | 0.744 | 2,410 |
| 4167406 | Eye disorder screening | SNOMED | TRUE |  | 0.743 | 3,747,370 |
| 42868728 | Nuclear IgG Ab [Ratio] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.743 | 80,590 |
| 3043167 | Australian cervix cytology code [Interpretation] of Specimen | LOINC | TRUE |  | 0.742 | 0 |
| 1259666 | TCL-1A gene rearrangements in Bone marrow by FISH | LOINC | TRUE |  | 0.741 | 0 |
| 35609806 | Framingham Cardiovascular Disease 10 year risk score calculator | SNOMED | TRUE |  | 0.739 | 0 |
| 1988223 | Cancer related multigene analysis in Plasma cell-free DNA by Molecular genetics method | LOINC | TRUE |  | 0.739 | 0 |
| 646344 | Bone marrow failure multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.736 | 0 |
| 1175938 | Lymphocyte subset and B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.734 | 0 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.733 | 0 |
| 36303911 | Respiratory pathogens panel - Bronchoalveolar lavage by Immunofluorescence | LOINC | TRUE |  | 0.731 | 0 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.728 | 83,690 |
| 608557 | Kidney Failure Risk Equation (4 Variable) | SNOMED | TRUE |  | 0.727 | 0 |
| 3964788 | Bone marrow transplant chimerism panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.725 | 0 |
| 45890195 | Drug screen, qualitative | CPT4 | FALSE |  | 0.725 | 0 |
| 1988185 | Stimulants drug panel - Urine by Screen method | LOINC | TRUE |  | 0.722 | 0 |
| 36032200 | Hepatotocellular carcinoma risk [Score] GALAD | LOINC | TRUE | 1 | 0.722 | 0 |
| 4254074 | Children's vision screening | SNOMED | TRUE |  | 0.721 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.720 | 0 |
| 3007405 | General categories [Interpretation] of Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 0.719 | 1,660,520 |
| 764135 | Diabetic nephropathy screening | SNOMED | TRUE |  | 0.719 | 0 |
| 1002351 | Plasma cell DNA content and proliferation panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.718 | 0 |
| 37394055 | Leicester Diabetes Risk Score | SNOMED | TRUE |  | 0.716 | 0 |
| 4166727 | Cervical cytology test | SNOMED | TRUE |  | 0.714 | 407,190 |
| 36032057 | Opioids panel - Urine by Screen method | LOINC | TRUE |  | 0.710 | 0 |
| 1761575 | Hepatocellular carcinoma risk [Score] by GAAD | LOINC | TRUE | 1 | 0.707 | 0 |
| 3029301 | Asialoganglioside GM1 IgG Ab/IgM Ab [Ratio] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.706 | 2,740 |
| 3052524 | SCL-70 extractable nuclear IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.704 | 69,650 |
| 37155032 | MyLungRisk questionnaire | SNOMED | TRUE |  | 0.703 | 0 |
| 21491761 | Eye Physical findings panel | LOINC | TRUE |  | 0.703 | 0 |
| 1469937 | Drugs tested for in Urine by Screen method | LOINC | TRUE |  | 0.703 | 0 |
| 44811212 | QDiabetes risk calculator | SNOMED | TRUE |  | 0.700 | 0 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.699 | 0 |
| 3025431 | Microscopic exam [Interpretation] of Sputum by Cytology | LOINC | TRUE |  | 0.699 | 0 |
| 36203455 | Kidney failure 2-year and 5-year risk panel by KFRE | LOINC | TRUE |  | 0.695 | 0 |
| 3965814 | Lung cancer panel | LOINC | TRUE |  | 0.694 | 0 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.693 | 2,280,550 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.693 | 0 |
| 36306118 | Systemic sclerosis panel - Serum by Immunoassay | LOINC | TRUE |  | 0.692 | 0 |
| 4064920 | Vitamin B12 deficiency screening | SNOMED | TRUE |  | 0.692 | 2,030 |
| 3043090 | Cervical AndOr vaginal cytology study | LOINC | TRUE |  | 0.692 | 140,080 |
| 4269030 | Serum vitamin measurement | SNOMED | TRUE |  | 0.692 | 0 |
| 3025245 | SCL-70 extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.691 | 175,860 |
| 3015688 | Rheumatoid factor [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.690 | 38,810 |
| 3001832 | Reticulin IgA Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.688 | 18,620 |
| 3009118 | Cardiolipin IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [APL'U] | 0.688 | 223,440 |
| 4047556 | Diabetic retinopathy screening | SNOMED | TRUE |  | 0.687 | 630,780 |
| 4062495 | Glaucoma screening | SNOMED | TRUE |  | 0.686 | 633,590 |
| 4062496 | Congenital eye disorder screening | SNOMED | TRUE |  | 0.685 | 0 |
| 44808251 | QCancer risk calculator | SNOMED | TRUE |  | 0.684 | 0 |
| 4101715 | General health panel | SNOMED | TRUE |  | 0.681 | 61,285,320 |
| 40482942 | Clinical chronic obstructive pulmonary disease questionnaire | SNOMED | TRUE |  | 0.678 | 0 |
| 3025763 | Microscopic exam [Interpretation] of Tissue fine needle aspirate by Cytology | LOINC | TRUE |  | 0.677 | 2,660 |
| 44792701 | School entrant vision screening | SNOMED | TRUE |  | 0.677 | 0 |
| 645489 | Gastric cancer risk [Score] in Serum by calculation | LOINC | FALSE |  | 0.676 | 0 |
| 4191851 | Urine screening test for diabetes | SNOMED | TRUE |  | 0.676 | 0 |
| 4305715 | Retinal screening | SNOMED | TRUE |  | 0.675 | 0 |
| 1617190 | Total risk score FINDRISC | LOINC | TRUE |  | 0.674 | 0 |
| 36203454 | Kidney failure 5-year risk [Likelihood] by KFRE | LOINC | TRUE | % | 0.673 | 0 |
| 3046142 | Model for end-stage liver disease score | LOINC | TRUE |  | 0.672 | 0 |
| 3018006 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep | LOINC | TRUE |  | 0.672 | 2,172,990 |
| 1989469 | Color vision panel | LOINC | TRUE |  | 0.671 | 0 |
| 37398133 | Cervical cytology screening test | SNOMED | TRUE |  | 0.671 | 0 |
| 36203453 | Kidney failure 2-year risk [Likelihood] by KFRE | LOINC | TRUE | % | 0.671 | 0 |
| 36676223 | NAFLD (Non-Alcoholic Fatty Liver Disease) fibrosis score | SNOMED | TRUE |  | 0.670 | 0 |
| 36304968 | Acute kidney injury risk [Likelihood] by Calculated by NephroCheck | LOINC | TRUE | 1 | 0.667 | 0 |
| 37016292 | Child-Pugh score | SNOMED | TRUE |  | 0.666 | 0 |
| 4064381 | Nephropathy screening | SNOMED | TRUE |  | 0.666 | 1,419,450 |
| 44792455 | Measurement of vitamin B profile | SNOMED | TRUE |  | 0.666 | 0 |
| 37167634 | Gestational diabetes mellitus screening | SNOMED | TRUE |  | 0.664 | 0 |
| 43527958 | Endocrinology (type 2 diabetes), biochemical assays of seven analytes (glucose, HbA1c, insulin, hs-CRP, adiponectin, ferritin, interleukin 2-receptor alpha), utilizing serum or plasma, algorithm reporting a risk score | CPT4 | TRUE |  | 0.663 | 0 |
| 1002455 | Nonalcoholic steatohepatitis score in Serum or Plasma | LOINC | TRUE | 1 | 0.659 | 3,920 |
| 1616756 | Finnish diabetes risk score panel FINDRISC | LOINC | TRUE |  | 0.659 | 0 |
| 507444 | Respiratory Care for Chronic Obstructive Pulmonary Disease TOM (Therapy Outcome Measure) impairment score | SNOMED | TRUE |  | 0.657 | 0 |
| 36306168 | Chronic kidney disease education panel | LOINC | TRUE |  | 0.654 | 0 |
| 3965967 | Solitary lung nod malignancy risk [Scale] Qualitative by Calculated.Nodify CDT | LOINC | TRUE |  | 0.653 | 0 |
| 1761876 | Nonalcoholic steatohepatitis score in Serum or Plasma Calculated by FAST | LOINC | TRUE | 1 | 0.653 | 0 |
| 3964661 | Solitary lung nod malignancy risk [Scale] Qualitative by Calculated.Nodify XL2 | LOINC | TRUE |  | 0.652 | 0 |
| 3964942 | Vitamin B3 and metabolites panel - Serum or Plasma by LC/MS/MS | LOINC | TRUE |  | 0.652 | 0 |
| 4149382 | Endocrine/metabolic screening | SNOMED | TRUE |  | 0.650 | 2,214,620 |
| 759437 | Liver disease, analysis of 3 biomarkers (hyaluronic acid [HA], procollagen III amino terminal peptide [PIIINP], tissue inhibitor of metalloproteinase 1 [TIMP-1]), using immunoassays, utilizing serum, prognostic algorithm reported as a risk... (Deprecated) | CPT4 | TRUE |  | 0.649 | 1,660 |
| 44808255 | QCancer renal cancer risk calculator | SNOMED | TRUE |  | 0.648 | 0 |
| 1733799 | Nephrology (diabetic chronic kidney disease), enzyme-linked immunosorbent assay (ELISA) of apolipoprotein A4 (APOA4), CD5 antigen-like (CD5L) combined with estimated glomerular filtration rate (GFR), age, plasma, algorithm reported as a risk score for... | CPT4 | FALSE |  | 0.643 | 0 |
| 46284058 | ELF (Enhanced Liver Fibrosis) score | SNOMED | TRUE |  | 0.642 | 0 |
| 4152047 | Hyperlipidemia screening | SNOMED | TRUE |  | 0.641 | 8,339,040 |
| 36674484 | Alcohol Use Disorders Identification Test for Primary Care score | SNOMED | TRUE |  | 0.640 | 0 |
| 507445 | Respiratory Care for Chronic Obstructive Pulmonary Disease TOM (Therapy Outcome Measure) participation score | SNOMED | TRUE |  | 0.639 | 0 |
| 36685447 | GOLD (Global Initiative for Chronic Obstructive Lung Disease) 2017 ABCD assessment tool | SNOMED | TRUE |  | 0.639 | 0 |
| 46285137 | Estimated glomerular filtration rate using cystatin C Chronic Kidney Disease Epidemiology Collaboration equation | SNOMED | TRUE |  | 0.638 | 0 |
| 44806419 | Blood screening test | SNOMED | TRUE |  | 0.637 | 45,880 |
| 46285138 | Estimated glomerular filtration rate using creatinine Chronic Kidney Disease Epidemiology Collaboration equation | SNOMED | TRUE |  | 0.636 | 0 |
| 44788325 | United Kingdom Prospective Diabetes Study 10 year coronary heart disease risk score | SNOMED | TRUE |  | 0.636 | 0 |
| 507442 | Respiratory Care for Chronic Obstructive Pulmonary Disease TOM (Therapy Outcome Measure) activity score | SNOMED | TRUE |  | 0.635 | 0 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.632 | 0 |
| 40762360 | Respiratory severity score | LOINC | TRUE |  | 0.632 | 0 |
| 4182854 | Kidney panel | SNOMED | TRUE |  | 0.631 | 0 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.626 | 0 |
| 4139269 | Dopamine measurement | SNOMED | TRUE |  | 0.607 | 1,460 |
| 4091302 | Dopamine antagonist test | SNOMED | TRUE |  | 0.596 | 0 |
| 4149410 | Dopamine measurement, blood | SNOMED | TRUE |  | 0.590 | 0 |
| 44806452 | Free dopamine measurement | SNOMED | TRUE |  | 0.588 | 0 |
| 4092810 | Dopamine infusion test | SNOMED | TRUE |  | 0.560 | 0 |
| 647709 | DOPamine [Measurement] in Urine | LOINC | FALSE |  | 0.558 | 0 |
| 3008090 | DOPamine [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.555 | 55,080 |
| 3018686 | DOPamine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.549 | 29,540 |
| 3001140 | DOPamine [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.548 | 3,860 |
| 36660643 | DOPamine [Mass/volume] in Plasma --supine | LOINC | TRUE | ng/L | 0.546 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 864 | -aldrc |  |  | 147 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  | Alcoholic liver disease risk score |
| 865 | -ckdrc |  |  | 147 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chronic kidney disease risk score |
| 866 | -copdrc |  |  | 147 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chronic obstructive pulmonary disease risk score |
| 867 | -cvdrc |  |  | 147 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cardiovascular disease risk score |
| 868 | -lcrc |  |  | 147 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  | Lung cancer risk score |
| 869 | -omactgc |  |  | 606 | 360 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen by NAA with probe detection |
| 870 | -pocabrc |  |  | 35243 | 19842 | 100% | name | 100 |  |  | N[23517] |  |  |  |  |  | Influenza virus A and B and Respiratory syncytial virus and SARS-CoV-2 RNA panel - Specimen by NAA with probe detection |
| 871 | -pocabrc,-cv19nho |  |  | 400 | 313 | 100% | name | 100 |  |  | N[193] |  |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 872 | -pocabrc,-infanho |  |  | 111 | 95 | 100% | name | 100 |  |  | N[54] |  |  |  |  |  | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection |
| 873 | -t2drc |  |  | 147 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  | Type 2 diabetes mellitus risk score |
| 874 | 7-acl |  |  | 143 | 55 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cardiolipin Ab |
| 875 | ab-sbc | mmol/l | mmol/l | 138 | 73 | 100% | name+unit+values | 0 | [22.5, 23.5, 24.3, 24.8, 25.6, 26, 26.8, 28, 29.5] |  | A[63] |  |  |  | Arterial blood |  | Standard bicarbonate [Moles/volume] in Arterial blood |
| 876 | ab-to2c | ml/dl | ml/dl | 1861 | 616 | 96% | name+unit+values | 3.39 | [11.3, 11.8, 12.3, 12.9, 13.4, 14.1, 14.9, 16, 17.4] | AM[15.8,25] | A[1414] |  |  |  | Arterial blood |  | Oxygen content [Volume/volume] in Arterial blood |
| 877 | acl |  |  | 217 | 16 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cardiolipin Ab |
| 878 | b-blapcr |  |  | 138 | 102 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Acute lymphoblastic leukemia gene rearrangement panel - Blood by Molecular genetics method |
| 879 | b-cmlpcr |  |  | 568 | 73 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | BCR-ABL1 fusion transcript [Presence] in Blood by Molecular genetics method |
| 880 | b-nrbc | /100leuk | /100leuk | 1164 | 349 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  |  |  |  |  | Blood |  | Nucleated erythrocytes/100 leukocytes [Ratio] in Blood |
| 881 | bl-balfc |  |  | 397 | 372 | 100% | name | 100 |  |  |  |  |  |  | Bronchoalveolar lavage |  | Lymphocyte subsets panel - Bronchoalveolar lavage fluid by Flow cytometry |
| 882 | bm-blapcr |  |  | 753 | 227 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Acute lymphoblastic leukemia gene rearrangement panel - Bone marrow by Molecular genetics method |
| 883 | bm-mmpcr |  |  | 128 | 108 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Multiple myeloma panel - Bone marrow by Molecular genetics method |
| 884 | c-anca |  |  | 204 | 165 | 97% | name | 100 |  |  | A[17] | BELOW 87% |  | Neutrofiilien sytoplasma-antigeeni, vasta-aineet |  |  | Neutrophil cytoplasmic Ab.cytoplasmic [Titer] in Serum |
| 885 | cb-sbc | mmol/l | mmol/l | 461 | 211 | 100% | name+unit+values | 0 | [17.9, 19.1, 20, 21.1, 21.9, 22.9, 23.7, 24.8, 26.3] |  | A[286] |  |  |  | Capillary blood |  | Standard bicarbonate [Moles/volume] in Capillary blood |
| 886 | cb-to2c | % | % | 7533 | 2851 | 45% | name+unit+values | 0 | [11.8, 13.2, 14.2, 15.1, 15.9, 16.8, 17.7, 18.6, 20] |  |  |  |  |  | Capillary blood |  | Oxygen content [Volume/volume] in Capillary blood |
| 887 | cb-to2c | ml/dl | ml/dl | 8900 | 4949 | 53% | name+unit+values | 2.22 | [12, 13.5, 14.7, 15.6, 16.5, 17.4, 18.1, 19, 20.2] |  |  |  |  |  | Capillary blood |  | Oxygen content [Volume/volume] in Capillary blood |
| 888 | cb-to2c |  |  | 391 | 346 | 2% | name | 100 |  |  |  |  |  |  | Capillary blood |  | Oxygen content [Volume/volume] in Capillary blood |
| 889 | f-ehecvtx |  |  | 357 | 204 | 100% | name | 100 |  |  | N[8];A[82] | POS 6%, NEG 8% |  |  | Feces |  | Escherichia coli Shiga-like toxin [Presence] in Stool |
| 890 | fp-ctx | ug/l | ug/l | 1474 | 889 | 74% | name+unit+values | 0.34 | [0.09, 0.14, 0.19, 0.25, 0.3, 0.38, 0.48, 0.61, 0.82] | AF[,0.57] | N[283];A[89];H[15] |  |  |  | Fasting plasma |  | Collagen type I C-telopeptide [Mass/volume] in Serum or Plasma --fasting |
| 891 | fp-ctx |  |  | 493 | 375 | 25% | name+values | 17.04 | [0.11, 0.19, 0.26, 0.33, 0.41, 0.53, 0.63, 0.86, 1.5] | AF[0.15,1] AM[,0.84] | N[60];A[66];L[10];H[10] | BELOW 11% |  |  | Fasting plasma |  | Collagen type I C-telopeptide [Mass/volume] in Serum or Plasma --fasting |
| 892 | hct | % | % | 3088 | 568 | 97% | name+unit+values | 0 | [0.34, 0.36, 0.38, 0.39, 0.4, 0.42, 0.43, 0.44, 0.46] | AF[0.35,0.46] AM[0.39,0.5] | A[715] |  |  |  |  |  | Hematocrit [Volume Fraction] of Blood |
| 893 | hpvpapctgc |  |  | 116 | 113 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papillomavirus and cervical cytology and Chlamydia trachomatis and Neisseria gonorrhoeae panel - Cervix |
| 894 | hpvrefctgc |  |  | 135 | 134 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papillomavirus and Chlamydia trachomatis and Neisseria gonorrhoeae panel - Cervix |
| 895 | levofloxac |  |  | 421 | 192 | 100% | name | 100 |  |  | N[421] |  |  |  |  |  | Levofloxacin [Susceptibility] |
| 896 | mediscrn |  |  | 141 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drug screen panel |
| 897 | oxy |  |  | 290 | 71 | 100% | name | 100 |  |  |  |  |  |  |  |  | Oxycodone |
| 898 | oxy100 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Oxycodone [Presence] |
| 899 | pocabrc |  |  | 158 | 106 | 100% | name | 100 |  |  |  |  |  |  |  |  | Influenza virus A and B and Respiratory syncytial virus and SARS-CoV-2 RNA panel - Specimen by NAA with probe detection |
| 900 | pt-diascr |  |  | 527 | 460 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Diabetes screening panel |
| 901 | pt-dopatrg |  |  | 219 | 216 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Brain Dopamine transporter SPECT |
| 902 | pt-hpvlbc |  |  | 145 | 141 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Human papillomavirus DNA [Presence] in Cervix by NAA with probe detection |
| 903 | pt-papalbc |  |  | 273 | 266 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Cervical cytology [Interpretation] in Cervix |
| 904 | pt-vitascr |  |  | 522 | 422 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Vitamin screening panel |
| 905 | pt-vscr |  |  | 832 | 623 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Vision screening panel |
| 906 | s-ancif |  |  | 627 | 536 | 89% | name | 100 |  |  | N[271] |  |  |  | Serum |  | Neutrophil cytoplasmic Ab in Serum by Immunofluorescence |
| 907 | s-biofmc |  |  | 971 | 892 | 100% | name | 100 |  |  | N[91] |  |  |  | Serum |  |  |
| 908 | s-c-anca | titre | titre | 307 | 143 | 3% | name+unit+values | 0 | [20, 20, 40, 40, 80, 160, 160, 160, 320] | AF[0,20] AM[0,20] | A[259] |  |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic [Titer] in Serum |
| 909 | s-c-anca |  |  | 9249 | 7627 | 97% | name | 99.68 |  | AF[0,20] AM[0,20] MF[0,20] | N[75];A[35] | NEG 16%, ABOVE <1%, BELOW 38% |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic [Titer] in Serum |
| 910 | s-c-ancab |  |  | 342 | 327 | 100% | name | 100 |  |  | N[13] | NEG 67% |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic [Presence] in Serum |
| 911 | s-c-ancif | titre | titre | 186 | 139 | 4% | name+unit+values | 0 | [20, 50, 50, 50, 50, 200, 200, 200, 1280] | AF[,20] AM[,20] | A[124];H[25] |  |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic [Titer] in Serum by Immunofluorescence |
| 912 | s-c-ancif |  |  | 4710 | 3901 | 96% | name | 99.81 |  | AF[,20] AM[,20] MF[,20] MM[,20] | N[1608];A[13];H[7] | ABOVE <1%, BELOW 99% |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic [Titer] in Serum by Immunofluorescence |
| 913 | s-ctdscr |  |  | 123 | 121 | 100% | name+values | 15.45 | [0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.3, 0.4, 1.2] |  | H[15] | NEG 11% |  |  | Serum |  | Connective tissue disease autoantibodies [Ratio] in Serum by Immunoassay |
| 914 | s-etglygc |  |  | 108 | 99 | 74% | name | 100 |  |  |  |  |  |  | Serum |  | Ethylene glycol in Serum by GC |
| 915 | s-iglcvex |  |  | 189 | 137 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Immunoglobulin light chains in Serum |
| 916 | s-osacdt | mg/l | mg/l | 4577 | 2971 | 91% | name+unit+values | 0 | [29.3, 33, 35.9, 38.2, 40.6, 43.2, 46.4, 50.8, 59.2] |  | N[321] |  |  |  | Serum |  | Transferrin.carbohydrate deficient [Mass/volume] in Serum |
| 917 | s-osacdt |  |  | 432 | 374 | 9% | name+values | 2.55 | [27.2, 32.2, 34.2, 37.1, 40.1, 42, 45.2, 49.9, 61.7] |  |  | BELOW 2% |  |  | Serum |  | Transferrin.carbohydrate deficient [Mass/volume] in Serum |
| 918 | s-osacdtr | g/l | g/l | 4461 | 2885 | 91% | name+unit+values | 0 | [2.03, 2.22, 2.34, 2.45, 2.55, 2.67, 2.79, 2.94, 3.16] |  | N[317] |  |  |  | Serum |  | Transferrin [Mass/volume] in Serum |
| 919 | s-osacdtr |  |  | 455 | 393 | 9% | name+values | 7.69 | [1.93, 2.16, 2.32, 2.46, 2.57, 2.69, 2.84, 2.98, 3.21] |  |  | BELOW 7% |  |  | Serum |  | Transferrin [Mass/volume] in Serum |
| 920 | s-p-anca | titre | titre | 894 | 558 | 9% | name+unit+values | 0 | [40, 40, 80, 80, 160, 160, 160, 320, 640] | AF[0,20] AM[0,20] | A[821];H[23] |  |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum |
| 921 | s-p-anca |  |  | 8663 | 7281 | 91% | name | 99.17 |  | AF[0,20] AM[0,20] | N[63];A[82];H[13] | NEG 15%, ABOVE <1%, BELOW 36% |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum |
| 922 | s-p-ancab |  |  | 235 | 222 | 88% | name | 100 |  |  | N[12] | POS 11%, NEG 46%, BELOW 39% |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear in Serum |
| 923 | s-p-ancif | titre | titre | 1256 | 955 | 26% | name+unit+values | 0 | [20, 20, 50, 50, 50, 80, 200, 200, 320] | AF[,20] AM[,20] MF[,20] MM[,20] | N[328];A[562];H[101] |  |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum by Immunofluorescence |
| 924 | s-p-ancif |  |  | 3652 | 3191 | 74% | name | 99.04 |  | AF[,20] AM[,20] MF[,20] MM[,20] | N[745];A[52];H[21] | ABOVE 2%, BELOW 97% |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum by Immunofluorescence |
| 925 | s-toxabcf |  |  | 107 | 95 | 82% | name | 100 |  |  |  |  |  |  | Serum |  | Toxoplasma gondii Ab in Serum by Complement fixation |
| 926 | s-toxocf | titre | titre | 122 | 109 | 12% | name+unit+values | 1.64 | [8, 8, 8, 8, 16, 16, 32, 32, 32] |  | N[6] |  |  |  | Serum |  | Toxoplasma gondii Ab [Titer] in Serum by Complement fixation |
| 927 | s-toxocf |  |  | 924 | 787 | 88% | name | 99.03 |  |  | N[32] | BELOW 97% |  |  | Serum |  | Toxoplasma gondii Ab [Titer] in Serum by Complement fixation |
| 928 | u-omactgc |  |  | 483 | 258 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 929 | u-oxy |  |  | 145 | 12 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Oxycodone in Urine |
| 930 | u-oxy-o |  |  | 284 | 163 | 100% | name | 100 |  |  | A[20] | POS 7%, NEG 90% |  |  | Urine | Qualitative test (also semi-quantitative) | Oxycodone [Presence] in Urine |
| 931 | v-hct |  |  | 258 | 144 | 100% | name+values | 1.16 | [0.33, 0.36, 0.38, 0.4, 0.41, 0.42, 0.45, 0.46, 0.49] |  |  |  |  |  |  |  | Hematocrit [Volume Fraction] of Venous blood |
| 932 | vb-to2c | ml/dl | ml/dl | 801 | 113 | 97% | name+unit+values | 3 | [8.1, 9.4, 10.1, 10.9, 12, 13.1, 14.2, 14.9, 16.4] |  | A[343] |  |  |  | Venous blood |  | Oxygen content [Volume/volume] in Venous blood |

