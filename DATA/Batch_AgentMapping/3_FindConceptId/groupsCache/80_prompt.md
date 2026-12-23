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
Here is group 80.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3023143 | Ciprofloxacin [Susceptibility] | LOINC | TRUE |  | 1.000 | 1,740,340 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 1.000 | 0 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 993,040 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 174,950 |
| 3024135 | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 1.000 | 60,470 |
| 3023316 | Promyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 7,400 |
| 3011587 | Promyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.938 | 888,630 |
| 3008607 | Semen analysis panel | LOINC | TRUE |  | 0.933 | 6,430 |
| 3040897 | Promyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.907 | 62,580 |
| 40758897 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.905 | 19,000 |
| 3022907 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.905 | 88,920 |
| 3024740 | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.903 | 1,086,600 |
| 40758898 | Direct antiglobulin test.IgM specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.894 | 0 |
| 3006770 | Pefloxacin [Susceptibility] | LOINC | TRUE |  | 0.893 | 0 |
| 3023921 | Ofloxacin [Susceptibility] | LOINC | TRUE |  | 0.891 | 66,940 |
| 3023581 | Promyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.890 | 11,410 |
| 3008051 | Streptococcus pyogenes Ag [Presence] in Specimen | LOINC | TRUE |  | 0.890 | 33,370 |
| 3014536 | Streptococcus agalactiae Ag [Presence] in Throat | LOINC | TRUE |  | 0.890 | 4,300 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.886 | 4,280 |
| 1988906 | Fluoroquinolone [Susceptibility] | LOINC | TRUE |  | 0.886 | 0 |
| 40758896 | Direct antiglobulin test.IgA specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.883 | 2,180 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.883 | 7,261,480 |
| 3029581 | Direct antiglobulin test.unspecified reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.880 | 928,130 |
| 3047233 | Neisseria sp identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.880 | 0 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.878 | 0 |
| 3010475 | Direct antiglobulin test.complement specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.877 | 21,140 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.875 | 3,361,380 |
| 3033320 | Enrofloxacin [Susceptibility] | LOINC | TRUE |  | 0.871 | 0 |
| 3017906 | Streptococcus pyogenes Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.871 | 5,070 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.869 | 8,706,620 |
| 3010629 | Chlamydia sp identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.868 | 0 |
| 3014695 | Myeloblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.867 | 0 |
| 3036234 | Promyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.866 | 0 |
| 3053028 | Streptococcus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.866 | 5,980 |
| 3006899 | Norfloxacin [Susceptibility] | LOINC | TRUE |  | 0.863 | 76,070 |
| 37020272 | Bordetella sp identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.862 | 0 |
| 40762049 | Direct antiglobulin test.complement C3b+C4d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.862 | 6,500 |
| 40758895 | Direct antiglobulin test.complement C3d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.860 | 2,280 |
| 3018121 | Streptococcus pyogenes Ag [Presence] in Serum | LOINC | TRUE |  | 0.858 | 0 |
| 3036628 | Sparfloxacin [Susceptibility] | LOINC | TRUE |  | 0.858 | 0 |
| 3009401 | levoFLOXacin [Susceptibility] | LOINC | TRUE |  | 0.857 | 1,671,670 |
| 3037474 | Gatifloxacin [Susceptibility] | LOINC | TRUE |  | 0.855 | 5,200 |
| 3019095 | Fleroxacin [Susceptibility] | LOINC | TRUE |  | 0.854 | 0 |
| 1175791 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells --after transfusion reaction | LOINC | TRUE |  | 0.852 | 0 |
| 40759592 | Direct antiglobulin test.complement C3c specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.851 | 0 |
| 3013103 | Diphtheria identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.851 | 0 |
| 40757362 | Semen analysis fertility panel | LOINC | TRUE |  | 0.847 | 3,960 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.842 | 1,470 |
| 3036007 | Streptococcus agalactiae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.842 | 41,320 |
| 37173321 | Properdin mass concentration in serum | SNOMED | TRUE |  | 0.841 | 0 |
| 3042975 | Streptococcus sp identified in Isolate by Organism specific culture | LOINC | TRUE |  | 0.835 | 3,100 |
| 3012475 | Bacteria identified in Throat by Culture | LOINC | TRUE |  | 0.833 | 765,930 |
| 3035799 | Herpes simplex virus identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.833 | 0 |
| 3002949 | Streptococcus pyogenes Ag [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.829 | 0 |
| 3005214 | Streptococcus.beta-hemolytic [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.827 | 5,460 |
| 3038101 | Streptococcus agalactiae Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.823 | 1,560 |
| 40763543 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.812 | 1,129,550 |
| 3964796 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.811 | 0 |
| 3016782 | Immunoelectrophoresis panel - Serum | LOINC | TRUE |  | 0.810 | 76,720 |
| 4106543 | Complete semen analysis | SNOMED | TRUE |  | 0.810 | 652,380 |
| 4040728 | Semen analysis | SNOMED | TRUE |  | 0.807 | 7,670 |
| 1091594 | Streptococcus.beta-hemolytic [Presence] in Specimen | LOINC | TRUE |  | 0.799 | 0 |
| 1175857 | Donor blood study | LOINC | TRUE |  | 0.790 | 0 |
| 3043277 | Bacterial Ag panel - Serum | LOINC | TRUE |  | 0.787 | 0 |
| 3049683 | HLA Ab panel - Serum | LOINC | TRUE |  | 0.787 | 18,220 |
| 3964861 | Semen and urine analysis fertility panel - Specimen | LOINC | TRUE |  | 0.781 | 0 |
| 3022562 | Streptococcus pyogenes [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.780 | 96,860 |
| 21492304 | Cold agglutinin panel - Serum | LOINC | TRUE |  | 0.778 | 0 |
| 3011263 | Bordetella pertussis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.776 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.770 | 0 |
| 36305005 | Neisseria meningitidis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.766 | 0 |
| 3047566 | Complement C4b binding protein actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.766 | 0 |
| 3965382 | Torch Ab.IgG panel - Serum | LOINC | TRUE |  | 0.765 | 0 |
| 3026966 | Neisseria gonorrhoeae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.764 | 4,500 |
| 44786689 | Arbovirus IgM panel - Serum | LOINC | TRUE |  | 0.764 | 0 |
| 36660697 | Celiac disease serology panel - Serum | LOINC | TRUE |  | 0.758 | 0 |
| 3037047 | Pigeon antibody panel - Serum | LOINC | TRUE |  | 0.757 | 0 |
| 3012487 | Cardiolipin IgG and IgM panel - Serum | LOINC | TRUE |  | 0.756 | 11,570 |
| 3011482 | Spermatozoa motility and count panel | LOINC | TRUE |  | 0.753 | 6,330 |
| 3030970 | Complement C1s actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.753 | 0 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.753 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.751 | 0 |
| 3031850 | Echovirus Ab panel - Serum | LOINC | TRUE |  | 0.750 | 0 |
| 3030682 | Semen analysis post vasectomy panel | LOINC | TRUE |  | 0.745 | 1,660 |
| 3049801 | Complement C1 esterase inhibitor actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.733 | 6,300 |
| 3040880 | Ceruloplasmin actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.731 | 0 |
| 3049875 | Spermatozoa morphology panel | LOINC | TRUE |  | 0.730 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.727 | 0 |
| 4211232 | Semen analysis, motility and count | SNOMED | TRUE |  | 0.720 | 113,630 |
| 3044000 | Complement C1r actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.718 | 0 |
| 21494998 | Respiratory assessment [Interpretation] | LOINC | TRUE |  | 0.717 | 0 |
| 4294874 | FEV1 after bronchodilation | SNOMED | TRUE |  | 0.710 | 46,980 |
| 4043595 | Semen examination - general | SNOMED | TRUE |  | 0.709 | 232,050 |
| 21493223 | Uroflowmetry panel | LOINC | TRUE |  | 0.708 | 0 |
| 3020287 | Protein C actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.707 | 80,090 |
| 3023550 | FEV1 --post bronchodilation | LOINC | TRUE |  | 0.704 | 163,210 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.703 | 0 |
| 738874 | Bronchodilatation test | OMOP Extension | TRUE |  | 0.702 | 0 |
| 3022830 | FEV1 Predicted --post bronchodilation | LOINC | TRUE |  | 0.701 | 8,650 |
| 42868459 | FEV1/FVC --post bronchodilation | LOINC | TRUE |  | 0.698 | 148,800 |
| 3005025 | FEV1 --pre bronchodilation | LOINC | TRUE |  | 0.696 | 646,720 |
| 3031800 | Alpha 1 antitrypsin actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.695 | 0 |
| 3019601 | Blood group antibody investigation [Interpretation] in Plasma or RBC | LOINC | TRUE |  | 0.694 | 33,330 |
| 3037384 | Protein C actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.693 | 29,520 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.691 | 0 |
| 3019831 | Blood group antibody investigation [Interpretation] in Plasma or RBC by Senior review | LOINC | TRUE |  | 0.690 | 3,870 |
| 3036669 | Protein S actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.689 | 118,250 |
| 4152369 | Hematology interpretation | SNOMED | TRUE |  | 0.675 | 0 |
| 4158471 | Respiratory function interpretation | SNOMED | TRUE |  | 0.674 | 0 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.670 | 0 |
| 3047312 | Blood group Ag [Interpretation] on Red Blood Cells from Blood product unit | LOINC | TRUE |  | 0.669 | 1,620 |
| 3034937 | Oxygen saturation device panel | LOINC | TRUE |  | 0.665 | 0 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.657 | 0 |
| 3008111 | Hemolytic disease of newborn screen [Interpretation] in Blood | LOINC | TRUE |  | 0.651 | 0 |
| 4101778 | Blood transfusion test | SNOMED | TRUE |  | 0.649 | 0 |
| 42528786 | Vital capacity [Volume] Respiratory system by Spirometry --post bronchodilation | LOINC | TRUE |  | 0.649 | 0 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 0.648 | 824,550 |
| 3034112 | Fetal cell screen [Interpretation] in Blood | LOINC | TRUE |  | 0.646 | 13,630 |
| 3036884 | Blood group antibody screen.autologous [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.644 | 2,300 |
| 42528785 | Vital capacity [Volume] Respiratory system by Spirometry --pre bronchodilation | LOINC | TRUE |  | 0.642 | 0 |
| 4219447 | Culture of blood bank product | SNOMED | TRUE |  | 0.635 | 0 |
| 4101773 | Blood cell analysis | SNOMED | TRUE |  | 0.633 | 0 |
| 3004625 | Vital capacity [Volume] Respiratory system by Spirometry | LOINC | TRUE |  | 0.627 | 0 |
| 44783056 | Spirometric lung age | SNOMED | TRUE |  | 0.626 | 0 |
| 3002777 | Forced vital capacity [Volume] Respiratory system by Spirometry --post bronchodilation | LOINC | TRUE |  | 0.626 | 0 |
| 44805781 | Haemoglobin separation study | SNOMED | TRUE |  | 0.624 | 0 |
| 1617281 | Inspiratory capacity by Spirometry --post bronchodilation | LOINC | TRUE |  | 0.618 | 0 |
| 4132407 | Laboratory test related to immunohematology | SNOMED | TRUE |  | 0.600 | 0 |
| 44805798 | Red blood cell membrane protein study | SNOMED | TRUE |  | 0.599 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3551 | -straag-vt |  |  | 111 | 88 | 100% | name | 100 |  |  |  | POS 32%, NEG 68% |  |  |  |  | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay |
| 3552 | e-sprcoom |  |  | 118 | 61 | 100% | name | 100 |  |  |  | POS 92% |  |  | Erythrocyte |  | Direct antiglobulin test [Presence] on Red Blood Cells |
| 3553 | l-prom | % | % | 11801 | 3690 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,0] AM[,0] MF[,0] | N[118];A[1147];H[150] |  |  |  | Leukocyte |  | Promyelocytes/100 leukocytes in Blood |
| 3554 | p-prop | % | % | 139 | 135 | 93% | name+unit+values | 0 | [85, 93, 98, 103, 111, 118, 125, 138, 151] |  | A[6] |  |  |  | Plasma |  | Properdin actual/normal in Serum or Plasma |
| 3555 | prom | % | % | 5960 | 2101 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0] AM[,0] MF[,0] | N[51];A[293] |  |  |  |  |  | Promyelocytes/100 leukocytes in Blood |
| 3556 | ps-str1vrk |  |  | 166 | 131 | 100% | name | 100 |  |  |  | NEG 41% |  |  | Pharyngeal secretion |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 3557 | ps-stra-ag |  |  | 621 | 413 | 100% | name | 100 |  |  | A[36] | POS 11%, NEG 88% |  |  | Pharyngeal secretion | Antigen | Streptococcus pyogenes Ag [Presence] in Throat |
| 3558 | ps-stra-o |  |  | 204 | 141 | 100% | name | 100 |  |  |  | POS 15%, NEG 78% |  |  | Pharyngeal secretion | Qualitative test (also semi-quantitative) | Streptococcus pyogenes Ag [Presence] in Throat |
| 3559 | ps-straagp |  |  | 150 | 133 | 100% | name | 100 |  |  | N[28] | NEG 80% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay |
| 3560 | ps-stragho |  |  | 583 | 477 | 100% | name | 100 |  |  | A[120] | NEG 79% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 3561 | ps-straohy |  |  | 1140 | 866 | 100% | name | 100 |  |  | A[125] | POS 14%, NEG 85% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 3562 | ps-straolb |  |  | 774 | 588 | 100% | name | 100 |  |  | A[91] | NEG 87% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 3563 | ps-stravt |  |  | 182 | 152 | 100% | name | 100 |  |  |  | NEG 57% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay |
| 3564 | ps-strcult |  |  | 3207 | 2416 | 100% | name | 100 |  |  |  | POS 26%, NEG 68% |  |  | Pharyngeal secretion |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 3565 | ps-strtunn |  |  | 170 | 138 | 100% | name | 100 |  |  | A[38] | NEG 41% |  |  | Pharyngeal secretion |  | Streptococcus identified in Throat by Organism specific culture |
| 3566 | pt-sperma |  |  | 160 | 130 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Semen analysis panel - Semen |
| 3567 | pt-spird-x |  |  | 9267 | 7226 | 100% | name | 100 |  |  | N[695] |  |  |  | Patient |  | Spirometry pre and post bronchodilation panel |
| 3568 | pt-spirlau |  |  | 493 | 447 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry [Interpretation] |
| 3569 | pt-spiro-b |  |  | 103 | 95 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry pre and post bronchodilation panel |
| 3570 | pt-spiro-x |  |  | 850 | 781 | 100% | name | 100 |  |  | N[23] |  |  |  | Patient |  | Spirometry panel |
| 3571 | pt-spirob, |  |  | 746 | 586 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry pre and post bronchodilation panel |
| 3572 | pt-spirob,tk |  |  | 986 | 724 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry pre and post bronchodilation panel |
| 3573 | pt-spr/thl |  |  | 164 | 119 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry panel |
| 3574 | s-serol-n |  |  | 190 | 182 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Serology panel - Serum |
| 3575 | siproflok |  |  | 109 | 66 | 100% | name | 100 |  |  |  |  |  |  |  |  | Ciprofloxacin [Susceptibility] |
| 3576 | spr-nla |  |  | 225 | 138 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood bank study [Interpretation] |
| 3577 | sprkiirlis |  |  | 1318 | 714 | 100% | name | 100 |  |  | N[658] |  |  |  |  |  | Blood bank study |
| 3578 | sprv-helau |  |  | 398 | 333 | 100% | name | 100 |  |  | N[9] |  |  |  |  |  | Blood bank study [Interpretation] |
| 3579 | sprv-laus |  |  | 5452 | 3421 | 100% | name | 100 |  |  | N[650] |  |  |  |  |  | Blood bank study [Interpretation] |
| 3580 | sprv-lelau |  |  | 7672 | 1743 | 100% | name | 100 |  |  | N[2496] |  |  |  |  |  | Blood bank study [Interpretation] |
| 3581 | sprv-neula |  |  | 794 | 492 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood bank study [Interpretation] |
| 3582 | sprvlaus |  |  | 226 | 156 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood bank study [Interpretation] |
| 3583 | straag-vt |  |  | 212 | 184 | 100% | name | 100 |  |  |  | NEG 87% |  |  |  |  | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay |
| 3584 | strep-a |  |  | 1498 | 1068 | 100% | name | 100 |  |  |  | POS 13%, NEG 84% |  |  |  |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 3585 | strepa |  |  | 406 | 291 | 100% | name | 100 |  |  | N[167] | POS 8%, NEG 49% |  |  |  |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 3586 | strvi1.vrk |  |  | 508 | 312 | 100% | name | 100 |  |  |  | POS 7%, NEG 59% |  |  |  |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 3587 | strvi1vrk |  |  | 1079 | 921 | 100% | name | 100 |  |  |  | NEG 82% |  |  |  |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 3588 | strvi2.vrk |  |  | 490 | 307 | 100% | name | 100 |  |  |  | POS 4%, NEG 64% |  |  |  |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 3589 | strvi2vrk |  |  | 977 | 840 | 100% | name | 100 |  |  |  | NEG 87% |  |  |  |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |

