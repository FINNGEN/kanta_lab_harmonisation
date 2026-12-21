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
Here is group 129.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3000764 | Benzodiazepines [Presence] in Urine | LOINC | TRUE |  | 1.000 | 3,467,410 |
| 3018954 | Choriogonadotropin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 18,414,760 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 255,264,390 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 267,035,210 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 4,637,190 |
| 3027018 | Heart rate | LOINC | TRUE |  | 1.000 | 821,913,490 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 324,020 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3016825 | Microscopic observation [Identifier] in Body fluid by Cyto stain | LOINC | TRUE |  | 1.000 | 2,530 |
| 3035651 | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE |  | 1.000 | 1,570 |
| 3021614 | Rheumatoid factor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 3,621,630 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 18,073,290 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.987 | 15,420 |
| 36032269 | Testosterone Free [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | pmol/L | 0.983 | 3,660 |
| 3027401 | Testosterone Free/Testosterone.total in Serum or Plasma | LOINC | TRUE | % | 0.973 | 373,910 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.964 | 3,940 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 0.963 | 361,155,380 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.955 | 169,163,810 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 1,380 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 2,160 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.944 | 80,500 |
| 3030625 | Rheumatoid factor IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 37,100 |
| 3039914 | Respiratory syncytial virus Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE |  | 0.941 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.934 | 16,730,830 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.934 | 7,427,620 |
| 3022005 | Segmented neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.933 | 680,130 |
| 3020426 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.932 | 59,180 |
| 3022632 | Rheumatoid factor IgM [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.931 | 53,760 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.928 | 0 |
| 36305564 | Microscopic observation [Identifier] in Body fluid by Giemsa stain | LOINC | TRUE |  | 0.928 | 0 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 13,580 |
| 3005444 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.926 | 459,470 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.926 | 1,803,510 |
| 3009370 | Microscopic observation [Identifier] in Body fluid by Other stain | LOINC | TRUE |  | 0.925 | 0 |
| 3015688 | Rheumatoid factor [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.924 | 38,810 |
| 3966536 | Testosterone Free [Mass/volume] in Serum or Plasma by Calculation | LOINC | TRUE | ng/L | 0.922 | 0 |
| 3000012 | Reticulocyte production index | LOINC | TRUE | % | 0.922 | 202,730 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.922 | 10,781,090 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 3035868 | Respiratory syncytial virus Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.919 | 0 |
| 3024763 | Rheumatoid factor [Units/volume] in Serum by Nephelometry | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 199,410 |
| 1091917 | Rheumatoid factor [Units/volume] in Specimen | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 0 |
| 3045942 | Benzodiazepines [Presence] in Specimen | LOINC | TRUE |  | 0.918 | 55,450 |
| 3011136 | Eosinophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.917 | 7,070 |
| 3016970 | Eosinophils/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.917 | 221,780 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.917 | 153,493,630 |
| 36304759 | Respiratory syncytial virus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.917 | 0 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 1,283,810 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.913 | 2,660 |
| 3024408 | Eosinophils/Leukocytes in Urine sediment by Manual count | LOINC | TRUE | % | 0.912 | 122,460 |
| 36031764 | Microscopic observation [Identifier] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.912 | 0 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.912 | 1,650 |
| 3015057 | Respiratory syncytial virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 0 |
| 647106 | Designer benzodiazepines [Presence] in Urine | LOINC | FALSE |  | 0.908 | 0 |
| 21492990 | Choriogonadotropin [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.907 | 1,240 |
| 3020688 | Eosinophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.906 | 2,130 |
| 3006803 | Eosinophils/Leukocytes in Nose by Manual count | LOINC | TRUE | % | 0.906 | 3,710 |
| 3008947 | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE |  | 0.905 | 0 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.904 | 919,580 |
| 3027003 | Microscopic observation [Identifier] in Body fluid by Gram stain | LOINC | TRUE |  | 0.904 | 72,150 |
| 3021508 | Respiratory syncytial virus Ag [Presence] in Throat | LOINC | TRUE |  | 0.902 | 0 |
| 3030930 | Rheumatoid factor IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 43,860 |
| 3025986 | Microscopic observation [Identifier] in Specimen by Cyto stain | LOINC | TRUE |  | 0.900 | 43,000 |
| 3025472 | Microscopic observation [Identifier] in Body fluid by Wet preparation | LOINC | TRUE |  | 0.899 | 0 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 483,130 |
| 3009417 | Choriogonadotropin.beta subunit [Presence] in Urine | LOINC | TRUE |  | 0.898 | 1,099,750 |
| 3007682 | Benzodiazepines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.898 | 22,087,550 |
| 3035732 | Benzodiazepines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 645,360 |
| 3046856 | Respiratory syncytial virus Ag [Presence] in Nose | LOINC | TRUE |  | 0.896 | 13,490 |
| 42529563 | Testosterone [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.896 | 0 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.895 | 1,963,280 |
| 3016656 | Respiratory syncytial virus IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.895 | 0 |
| 3023837 | Testosterone.free+weakly bound/Testosterone.total in Serum or Plasma | LOINC | TRUE | % | 0.894 | 97,670 |
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.893 | 67,010 |
| 1092223 | Testosterone [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ng/L | 0.893 | 0 |
| 3016102 | Rheumatoid factor IgM [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 58,790 |
| 40771500 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.893 | 1,320 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.893 | 3,119,440 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 1,335,220 |
| 3003095 | Rheumatoid factor [Units/volume] in Synovial fluid | LOINC | TRUE | 10*3.[iU]/L | 0.892 | 0 |
| 3015490 | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation --2nd specimen | LOINC | TRUE |  | 0.892 | 0 |
| 3037590 | Respiratory syncytial virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.892 | 0 |
| 648034 | Choriogonadotropin [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 3031951 | Benzodiazepines [Presence] in Blood | LOINC | TRUE |  | 0.889 | 35,930 |
| 3023800 | Rheumatoid factor [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 3,200 |
| 40758732 | Microscopic observation [Identifier] in Synovial fluid by Cyto stain | LOINC | TRUE |  | 0.889 | 0 |
| 43534059 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Rapid immunoassay | LOINC | TRUE |  | 0.888 | 1,340 |
| 3032917 | Immature eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3023609 | Respiratory syncytial virus Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.887 | 0 |
| 46236091 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.887 | 0 |
| 40758230 | Respiratory syncytial virus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.886 | 2,590 |
| 4339534 | Obstetric panel | SNOMED | TRUE |  | 0.886 | 0 |
| 3016643 | Respiratory syncytial virus IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.886 | 0 |
| 3012728 | Benzodiazepines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.886 | 192,410 |
| 3037285 | Segmented neutrophils/cells in Bone marrow | LOINC | TRUE | % | 0.886 | 22,720 |
| 3035004 | Microscopic observation [Identifier] in Urine by Cyto stain | LOINC | TRUE |  | 0.885 | 12,620 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 14,850 |
| 3018301 | Testosterone Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.885 | 32,580 |
| 37020439 | Respiratory syncytial virus [Presence] in Upper respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.884 | 0 |
| 645187 | Iron [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3966513 | Influenza virus A and Influenza virus B and SARS coronavirus 2 RNA panel - Nose by NAA with non-probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 3008586 | Respiratory syncytial virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.883 | 0 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.882 | 36,630 |
| 40758731 | Microscopic observation [Identifier] in Pleural fluid by Cyto stain | LOINC | TRUE |  | 0.880 | 0 |
| 36661375 | Influenza virus A and B and SARS-CoV-2 (COVID-19) identified in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 36032352 | SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.876 | 0 |
| 37019563 | Respiratory syncytial virus [Presence] in Lower respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.876 | 0 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.876 | 9,610 |
| 647235 | Benzodiazepines [Measurement] in Urine | LOINC | FALSE |  | 0.875 | 0 |
| 3023500 | Segmented neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.872 | 71,460 |
| 44787047 | Eosinophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.871 | 0 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.870 | 0 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.869 | 0 |
| 3030345 | Segmented neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.869 | 0 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.866 | 18,074,310 |
| 3044254 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.865 | 666,060 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.865 | 64,780 |
| 1092081 | Respiratory syncytial virus RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.864 | 0 |
| 3015760 | Choriogonadotropin [Presence] in Body fluid | LOINC | TRUE |  | 0.864 | 5,250 |
| 3003191 | Choriogonadotropin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 3,894,180 |
| 1001641 | Benzodiazepines panel [Presence] - Urine by Screen method | LOINC | TRUE |  | 0.863 | 0 |
| 1633488 | Minimal residual disease | Cancer Modifier | TRUE |  | 0.862 | 0 |
| 3020896 | Bacterial susceptibility panel | LOINC | TRUE |  | 0.862 | 1,810 |
| 3032929 | Immature eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 3005156 | Respiratory syncytial virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.862 | 59,790 |
| 3046728 | Iron [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.861 | 2,930 |
| 3020979 | Major crossmatch.re-crossmatch [Interpretation] | LOINC | TRUE |  | 0.860 | 0 |
| 3023511 | Choriogonadotropin [Units/volume] in Urine | LOINC | TRUE | [iU]/L | 0.859 | 54,630 |
| 3010424 | Ferritin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.859 | 132,980 |
| 1989578 | Choriogonadotropin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.858 | 0 |
| 3015271 | Benzodiazepines [Presence] in Stool | LOINC | TRUE |  | 0.857 | 0 |
| 3016049 | Testosterone Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.856 | 3,283,860 |
| 3038697 | Lupus anticoagulant neutralization platelet [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.853 | 2,790 |
| 40762045 | Testosterone free and total panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.853 | 84,720 |
| 40766210 | Pseudomonas aeruginosa.multidrug resistant isolate [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.849 | 0 |
| 3017427 | Lupus anticoagulant neutralization dilute phospholipid [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.848 | 16,880 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.847 | 25,700 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.847 | 0 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.846 | 252,239,060 |
| 3021862 | Iron [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.845 | 78,030 |
| 648106 | Testosterone Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.845 | 0 |
| 3027184 | Lupus anticoagulant [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.844 | 113,720 |
| 21491103 | Multiple drug resistant gram negative organism [Identifier] in Specimen by Culture | LOINC | TRUE |  | 0.843 | 15,120 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.842 | 0 |
| 3048593 | Testosterone Free/Testosterone.total in Serum or Plasma by Detection limit <= 1.0 ng/dL | LOINC | TRUE | % | 0.842 | 11,810 |
| 645112 | Stenotrophomonas maltophilia.multidrug resistant [Presence] in Specimen by Organism specific culture | LOINC | FALSE |  | 0.842 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.842 | 0 |
| 42529564 | Testosterone [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.840 | 16,310 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 0.840 | 824,550 |
| 3039152 | Microscopic observation [Identifier] in Blood by Giemsa stain | LOINC | TRUE |  | 0.840 | 0 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.840 | 35,660 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.839 | 0 |
| 3032072 | Eosinophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.836 | 1,110 |
| 40761810 | Testosterone.free+weakly bound and total panel - Serum or Plasma | LOINC | TRUE |  | 0.836 | 2,100 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 40758648 | Testosterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.835 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.835 | 18,125,380 |
| 3012512 | Microscopic observation [Identifier] in Sputum by Cyto stain | LOINC | TRUE |  | 0.834 | 0 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.833 | 0 |
| 37473899 | Testosterone molar concentration in serum by mass spectrometry | SNOMED | FALSE |  | 0.833 | 0 |
| 40758729 | Microscopic observation [Identifier] in Peritoneal fluid by Cyto stain | LOINC | TRUE |  | 0.832 | 0 |
| 4301868 | Pulse rate | SNOMED | TRUE |  | 0.830 | 402,059,520 |
| 3031354 | Microscopic observation [Identifier] in Cerebral spinal fluid by Cyto stain | LOINC | TRUE |  | 0.830 | 0 |
| 3036664 | Testosterone Free [Moles/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | pmol/L | 0.830 | 7,350 |
| 3036932 | Minor crossmatch [Interpretation] | LOINC | TRUE |  | 0.825 | 0 |
| 3008893 | Testosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.822 | 6,572,560 |
| 3033521 | Obstetric 1996 panel - Serum and Blood | LOINC | TRUE |  | 0.822 | 11,350 |
| 3005687 | Testosterone.bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.821 | 0 |
| 42868713 | Testosterone [Moles/volume] in Serum or Plasma by Detection limit <= 3.47 pmol/L | LOINC | TRUE | pmol/L | 0.819 | 0 |
| 46235835 | Testosterone/Cortisol [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.818 | 0 |
| 3027945 | Reticulocytes/Erythrocytes in Blood | LOINC | TRUE | % | 0.818 | 3,837,440 |
| 1091931 | Rheumatoid Factor IgM and IgA antibody panel - Serum or Plasma | LOINC | TRUE |  | 0.818 | 0 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.816 | 0 |
| 3013770 | Testosterone [Mass/volume] adjusted for sex hormone binding globulin in Serum or Plasma | LOINC | TRUE | ng/L | 0.816 | 53,640 |
| 1616739 | Blood pressure panel 24 hour mean | LOINC | TRUE |  | 0.816 | 0 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 3043079 | Bacterial Ag panel - Urine | LOINC | TRUE |  | 0.815 | 0 |
| 3004248 | Sex hormone binding globulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.814 | 843,460 |
| 37170198 | Calculated free testosterone molar concentration in serum | SNOMED | TRUE |  | 0.814 | 0 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.813 | 11,134,140 |
| 4194579 | 24 hour blood pressure | SNOMED | TRUE |  | 0.811 | 0 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 3036005 | Urine sediment comments by Light microscopy Narrative | LOINC | TRUE |  | 0.808 | 7,583,050 |
| 3011099 | Sex hormone binding globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.807 | 151,630 |
| 3028973 | Iron [Mass/volume] in Serum or Plasma --7th specimen | LOINC | TRUE | ug/L | 0.807 | 0 |
| 3033067 | Iron [Mass/volume] in Serum or Plasma --8th specimen | LOINC | TRUE | ug/L | 0.806 | 0 |
| 3030122 | Iron [Mass/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.802 | 3,768,370 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.801 | 125,016,930 |
| 40761534 | Crystals panel - Urine sediment | LOINC | TRUE |  | 0.801 | 24,290 |
| 46235366 | Rheumatoid arthritis disease activity panel - Serum or Plasma by VectraDA | LOINC | TRUE |  | 0.800 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 3015222 | Testosterone.free+weakly bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.800 | 369,900 |
| 3030187 | Testosterone.free+weakly bound [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.799 | 0 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.797 | 39,847,170 |
| 36659876 | Respiratory viral pathogens DNA and RNA panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.796 | 0 |
| 3027112 | dRVVT actual/normal [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.795 | 20,130 |
| 37392288 | Respiratory virus screen by polymerase chain reaction | SNOMED | TRUE |  | 0.794 | 0 |
| 3038571 | Testosterone.free+weakly bound [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.794 | 0 |
| 42868714 | Testosterone Free [Moles/volume] in Serum or Plasma by Detection limit <= 3.47 pmol/L | LOINC | TRUE | pmol/L | 0.793 | 0 |
| 40481601 | Resting heart rate | SNOMED | TRUE |  | 0.792 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 871,840 |
| 3009299 | Lupus anticoagulant neutralization platelet [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.789 | 58,100 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.789 | 0 |
| 706162 | Respiratory viral pathogens DNA and RNA panel - Respiratory system specimen Qualitative by NAA with probe detection | LOINC | TRUE |  | 0.789 | 15,350 |
| 40762373 | Cardiac stress echo study | LOINC | TRUE |  | 0.789 | 0 |
| 40761533 | Casts panel - Urine sediment | LOINC | TRUE |  | 0.788 | 0 |
| 3000481 | Estrogen+Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.787 | 0 |
| 3003488 | Major crossmatch [Interpretation] by Immediate spin | LOINC | TRUE |  | 0.787 | 18,646,360 |
| 3017523 | Thyroxine (T4)/Thyroxine binding globulin [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.787 | 2,310 |
| 3050667 | Rheumatoid Factor and Cyclic Citrullinated Peptide IgG panel [Units/volume] - Serum | LOINC | TRUE |  | 0.786 | 3,300 |
| 3038950 | Acinetobacter sp multidrug resistant identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.784 | 0 |
| 37020688 | Human metapneumovirus and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.783 | 0 |
| 3039189 | Lupus anticoagulant neutralization dilute phospholipid [Time] in Platelet poor plasma | LOINC | TRUE |  | 0.782 | 28,000 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 37020812 | Human metapneumovirus and Respiratory syncytial virus RNA panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.781 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 37021212 | Respiratory pathogens DNA and RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.780 | 0 |
| 40758231 | Respiratory pathogens panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.779 | 63,970 |
| 3003160 | Major crossmatch [Interpretation] --post immediate spin | LOINC | TRUE |  | 0.778 | 0 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.778 | 0 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.775 | 130,388,900 |
| 647875 | Respiratory pathogens DNA and RNA panel - Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.775 | 0 |
| 37393424 | Rheumatoid arthritis screening test | SNOMED | TRUE |  | 0.772 | 0 |
| 44789342 | Rheumatoid arthritis test | SNOMED | TRUE |  | 0.772 | 0 |
| 3019902 | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.770 | 5,977,360 |
| 3023601 | Vancomycin resistant enterococcus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.770 | 68,020 |
| 4178181 | Heart rate response | SNOMED | TRUE |  | 0.769 | 0 |
| 1246796 | Rheumatoid factor in serum | SNOMED | TRUE |  | 0.769 | 0 |
| 3049997 | Major crossmatch [Interpretation] --after transfusion reaction | LOINC | TRUE |  | 0.766 | 0 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.766 | 59,584,140 |
| 3015717 | Testosterone.weakly bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.766 | 0 |
| 4173097 | Estrogen-progesterone receptor assay measurement | SNOMED | TRUE |  | 0.766 | 0 |
| 3002809 | Reticulocytes/Erythrocytes in Blood by Manual | LOINC | TRUE | % | 0.765 | 210,660 |
| 4064383 | Rheumatoid arthritis screening | SNOMED | TRUE |  | 0.764 | 34,030 |
| 3001997 | Major crossmatch [Interpretation] by Prewarmed | LOINC | TRUE |  | 0.763 | 0 |
| 40761537 | Casts [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.761 | 633,130 |
| 3027627 | Lupus anticoagulant neutralization high phospholipid [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.761 | 2,440 |
| 3028334 | Neisseria gonorrhoeae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.761 | 10,740 |
| 1091032 | Multiple myeloma minimal residual disease analysis [Presence] in Bone marrow by NAA with non-probe detection | LOINC | TRUE |  | 0.761 | 0 |
| 36303714 | Connective tissue autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.761 | 0 |
| 1259791 | Lupus anticoagulant aPTT screening panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.760 | 0 |
| 3033295 | Lupus anticoagulant neutralization dilute phospholipid actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.760 | 0 |
| 3019512 | Cardiac stress study Procedure | LOINC | TRUE |  | 0.760 | 0 |
| 37393267 | Urine microscopy | SNOMED | TRUE |  | 0.758 | 0 |
| 36203273 | Bacterial identification and susceptibility panel - Isolate | LOINC | TRUE |  | 0.758 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3003291 | Casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.756 | 4,190,140 |
| 1761772 | Urinary tract pathogens panel - Urine by Culture | LOINC | TRUE |  | 0.756 | 0 |
| 3013901 | Heart rate 1 hour | LOINC | TRUE |  | 0.755 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3038224 | Microscopic observation [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.755 | 15,257,480 |
| 3040891 | Heart rate --resting | LOINC | TRUE |  | 0.754 | 0 |
| 3019174 | dRVVT (LA screen) | LOINC | TRUE | s | 0.754 | 330,650 |
| 3007124 | Reticulocytes/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.753 | 2,886,790 |
| 3051807 | B cell crossmatch [Interpretation] | LOINC | TRUE |  | 0.753 | 49,260 |
| 3046513 | Cardiolipin IgA and IgG and IgM panel - Serum | LOINC | TRUE |  | 0.752 | 26,040 |
| 3012487 | Cardiolipin IgG and IgM panel - Serum | LOINC | TRUE |  | 0.752 | 11,570 |
| 3043075 | Burkholderia sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.751 | 0 |
| 3003289 | Progesterone receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.750 | 4,870 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.749 | 0 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.748 | 0 |
| 1092060 | Bacterial resistance panel | LOINC | TRUE |  | 0.748 | 0 |
| 3038350 | Major crossmatch [Interpretation] by Electronic | LOINC | TRUE |  | 0.747 | 13,187,150 |
| 37208697 | Reticulocyte count in blood | SNOMED | TRUE |  | 0.746 | 0 |
| 3000996 | Heart rate method | LOINC | TRUE |  | 0.746 | 0 |
| 40758546 | Short blood pressure panel | LOINC | TRUE |  | 0.745 | 0 |
| 1761723 | Pseudomonas aeruginosa [Presence] in Lower respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.744 | 0 |
| 3006863 | Aeromonas sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.744 | 80,560 |
| 3002500 | Reticulocytes.aggregate/Erythrocytes in Blood | LOINC | TRUE | % | 0.742 | 7,260 |
| 3004390 | Estrogen receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.738 | 4,480 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.738 | 4,910 |
| 3044016 | Orthostatic blood pressure panel | LOINC | TRUE |  | 0.737 | 0 |
| 3039958 | Megaloblasts/cells in Bone marrow | LOINC | TRUE | % | 0.737 | 0 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.736 | 83,500 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3022318 | Heart rate rhythm | LOINC | TRUE |  | 0.734 | 2,673,820 |
| 2212094 | Obstetric panel This panel must include the following: Blood count, complete (CBC), automated and automated differential WBC count (85025 or 85027 and 85004) OR Blood count, complete (CBC), automated (85027) and appropriate manual differential WBC coun... | CPT4 | TRUE |  | 0.733 | 4,167,020 |
| 3031939 | Bacterial susceptibility panel by Gradient strip | LOINC | TRUE |  | 0.733 | 0 |
| 3015006 | Heart rate 10 hour | LOINC | TRUE |  | 0.732 | 0 |
| 3030687 | Bacterial susceptibility panel by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.732 | 22,150 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.731 | 2,795,540 |
| 44816659 | Microcytes/Erythrocytes in Blood | LOINC | TRUE | % | 0.730 | 0 |
| 46235810 | Reticulocytes.hypochromic/Erythrocytes in Blood by Automated count | LOINC | TRUE | % | 0.729 | 0 |
| 3041343 | Estrogen receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.729 | 11,420 |
| 3031455 | OB ultrasound panel | LOINC | TRUE |  | 0.726 | 0 |
| 3003594 | Reticulocytes.punctate/Erythrocytes in Blood | LOINC | TRUE | % | 0.726 | 0 |
| 3966397 | Mean heart rate | LOINC | TRUE |  | 0.726 | 0 |
| 42628031 | Obstetric panel (includes HIV testing) This panel must include the following: Blood count, complete (CBC), and automated differential WBC count (85025 or 85027 and 85004) OR Blood count, complete (CBC), automated (85027) and appropriate manual differen... | CPT4 | TRUE |  | 0.725 | 2,095,850 |
| 40758505 | Megaloblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.725 | 0 |
| 1001763 | ABO and Rh group panel - Cord blood | LOINC | TRUE |  | 0.724 | 0 |
| 37174440 | Medium RNA reticulocyte percent count in blood | SNOMED | TRUE |  | 0.722 | 0 |
| 46235184 | Cardiac stress test EKG study Type | LOINC | TRUE |  | 0.721 | 17,430 |
| 40760201 | Antepartum record panel | LOINC | TRUE |  | 0.719 | 0 |
| 3044630 | ABO and Rh group panel - Blood | LOINC | TRUE |  | 0.718 | 519,720 |
| 1002387 | ABO and Rh group during infancy panel - Blood | LOINC | TRUE |  | 0.716 | 0 |
| 3965536 | Acute myeloid leukemia minimal residual disease in Bone marrow by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.714 | 0 |
| 37174474 | Reticulocyte percent count in blood | SNOMED | TRUE |  | 0.712 | 0 |
| 3965612 | Streptococcus agalactiae [Susceptibility] in Urine by Culture | LOINC | TRUE |  | 0.711 | 0 |
| 1450303 | Average 24 hour blood pressure | SNOMED | TRUE |  | 0.710 | 0 |
| 1450315 | Minimum 24 hour blood pressure | SNOMED | TRUE |  | 0.706 | 0 |
| 1989494 | Urinary tract pathogens panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.704 | 0 |
| 3021725 | Central cardiovascular Study observation by US | LOINC | TRUE |  | 0.704 | 0 |
| 3029385 | Bacterial susceptibility panel by Disk diffusion (KB) | LOINC | TRUE |  | 0.703 | 0 |
| 4197167 | 24 hour systolic blood pressure | SNOMED | TRUE |  | 0.703 | 0 |
| 3014424 | Cardiac echo study Procedure stress method | LOINC | TRUE |  | 0.703 | 0 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.701 | 0 |
| 4263581 | Reticulocyte count | SNOMED | TRUE |  | 0.700 | 1,205,270 |
| 1450333 | Average ambulatory day interval blood pressure | SNOMED | TRUE |  | 0.699 | 0 |
| 3041608 | Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.699 | 11,390 |
| 4197837 | Reticulocyte percent count | SNOMED | TRUE |  | 0.695 | 31,450 |
| 3044303 | Reticulocytes.mid/Reticulocytes.total in Blood | LOINC | TRUE | % | 0.694 | 0 |
| 3028846 | Blood pressure device panel | LOINC | TRUE |  | 0.694 | 0 |
| 647819 | Reticulocytes [Measurement] in Blood | LOINC | FALSE |  | 0.693 | 0 |
| 3016794 | Cells.estrogen receptor/cells in Tissue by Immune stain | LOINC | TRUE | % | 0.693 | 7,310 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.692 | 0 |
| 3022156 | Cells.progesterone receptor/cells in Tissue by Immune stain | LOINC | TRUE | % | 0.692 | 7,340 |
| 37174421 | Status of progesterone receptor stain in control cells by immunohistochemistry | SNOMED | TRUE |  | 0.691 | 0 |
| 3031639 | Reticulocytes panel - Blood | LOINC | TRUE |  | 0.689 | 79,990 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 3023520 | Reticulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.683 | 2,797,090 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.682 | 2,250 |
| 649098 | B-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.680 | 0 |
| 648479 | CLL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.670 | 0 |
| 645216 | T-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.667 | 0 |
| 3045253 | Malignant cells/cells in Bone marrow | LOINC | TRUE | % | 0.663 | 0 |
| 3015618 | Central cardiovascular Overall Study observation by US | LOINC | TRUE |  | 0.663 | 0 |
| 3965853 | B-Cell lymphoblastic leukemia monitoring minimal residual disease detection in Blood or Marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.660 | 0 |
| 40762190 | Left ventricular Meridional wall stress [Pressure] by US | LOINC | TRUE |  | 0.659 | 0 |
| 44786698 | BCR-ABL1 p210 Major Molecular Response (MMR) [Presence] in Blood or Tissue by Molecular genetics method --post treatment | LOINC | TRUE |  | 0.656 | 0 |
| 3010322 | Cardiac catheterization study | LOINC | TRUE |  | 0.656 | 0 |
| 3013905 | Stress study Stage by US | LOINC | TRUE |  | 0.655 | 0 |
| 3026936 | Central cardiovascular Study observation Narrative by US | LOINC | TRUE |  | 0.648 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5883 | -neuvola1 |  |  | 593 | 420 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5884 | -respcv19 |  |  | 197 | 193 | 100% | name | 100 |  |  |  |  |  |  |  |  | Influenza virus A and B and SARS-CoV-2 and Respiratory syncytial virus RNA panel - Respiratory specimen by NAA with probe detection |
| 5885 | -respvt |  |  | 3458 | 2723 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory virus panel - Respiratory specimen |
| 5886 | -rsv |  |  | 220 | 211 | 100% | name | 100 |  |  |  | POS 4%, NEG 96% |  |  |  |  | Respiratory syncytial virus [Presence] in Respiratory specimen |
| 5887 | -rsvagvt |  |  | 297 | 213 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory syncytial virus Ag [Presence] in Respiratory specimen |
| 5888 | -rsvvt |  |  | 3458 | 2723 | 100% | name | 100 |  |  | A[92] | POS 3%, NEG 96% |  |  |  |  | Respiratory syncytial virus [Presence] in Respiratory specimen |
| 5889 | b-eosin | e9/l | e9/l | 33276 | 12749 | 100% | name+unit+values | 0 | [0.04, 0.08, 0.11, 0.14, 0.17, 0.21, 0.25, 0.32, 0.44] | AF[0.03,0.44] AM[0.03,0.44] MF[0.03,0.44] MM[0.03,0.44] | N[8];A[5579] |  |  |  | Blood |  | Eosinophils [#/volume] in Blood |
| 5890 | b-retind | osuus | % | 11249 | 5142 | 82% | name+unit+values | 0.61 | [0.4, 0.5, 0.7, 0.8, 0.9, 1, 1.2, 1.4, 1.9] |  | N[165] |  |  |  | Blood |  | Reticulocyte production index in Blood |
| 5891 | b-retind |  |  | 2429 | 1626 | 18% | name | 100 |  |  | N[18] |  |  |  | Blood |  | Reticulocyte production index in Blood |
| 5892 | b-retlnd | osuus | osuus | 111 | 96 | 77% | name+unit+values | 0 | [0.5, 0.5, 0.7, 0.7, 0.8, 0.9, 1, 1.1, 1.4] |  | N[75] |  |  |  | Blood |  | Reticulocyte production index in Blood |
| 5893 | b-ristaus |  |  | 4487 | 2025 | 100% | name | 100 |  |  | N[2801] | POS 3%, NEG 94% |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 5894 | bentsod |  |  | 170 | 29 | 100% | name | 100 |  |  |  | POS 59%, NEG 31% |  |  |  |  | Benzodiazepines [Presence] in Urine |
| 5895 | bioneuvola |  |  | 2832 | 2695 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5896 | bm-resid |  |  | 474 | 137 | 100% | name | 100 |  |  | N[118] |  |  |  | Bone marrow |  | Minimal residual disease [Presence] in Bone marrow |
| 5897 | e-rdv | % | % | 3960 | 1415 | 99% | name+unit+values | 0 | [12.7, 13, 13, 13.8, 14, 14, 15, 15, 17] | AF[0,15] AM[0,14] | N[960];A[1012];H[30] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 5898 | e-reti-ma | % | % | 227 | 56 | 100% | name+unit | 0 |  |  | N[119] |  |  |  | Erythrocyte | Macro | Macrocytic reticulocytes/100 reticulocytes in Red Blood Cells |
| 5899 | eosin | % | % | 18343 | 13259 | 97% | name+unit+values | 0 | [1, 1.5, 1.9, 2.3, 2.7, 3.2, 3.8, 4.5, 5.9] | AF[1,6] AM[1,6] MF[1,6] | L[1633];H[1698] |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 5900 | eosin |  |  | 495 | 60 | 3% | name | 9.7 |  | AF[1,6] AM[1,6] | A[462];L[17] |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 5901 | fd-syto |  |  | 340 | 328 | 100% | name | 100 |  |  |  |  |  | -Irtosolututkimus, muu; Peritoneaalinesteen irtosolututkimus; Bronkuseritteen irtosolututkimus; Likvorin irtosolututkimus; Mahalaukun irtosolututkimus; Nenän irtosolututkimus; Pleuranesteen irtosolututkimus; Rintarauhaseritteen irtosolututkimus; Virtsan irtosolututkimus; Ysköksen irtosolututkimus; Kohdun irtosolututkimus; Irtosolututkimus, nivelneste; Irtosolututkimus, poskiontelo; Irtosolututkimus, silmän sidekalvo |  |  | Microscopic observation [Identifier] in Body fluid by Cyto stain |
| 5902 | fp-fe | umol/l | umol/l | 170684 | 63198 | 99% | name+unit+values | 0.03 | [5, 7, 8.7, 10.3, 11.9, 13.6, 15.5, 18, 22] | AF[9,34] AM[9,34] MF[9,34] MM[9,34] | N[49631];A[32146];L[22762];H[1108] |  | fP-Rauta |  | Fasting plasma |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 5903 | fp-fe |  |  | 1548 | 1267 | 1% | name | 100 |  | AF[9,34] AM[9,34] | N[38];A[19];L[13] | BELOW 2% | fP-Rauta |  | Fasting plasma |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 5904 | fp-rauta | umol/l | umol/l | 6749 | 3757 | 93% | name+unit+values | 0.03 | [5, 7.1, 9, 10.6, 12.3, 14.2, 16, 18.6, 22.5] | AF[9,34] AM[9,34] | N[404];A[2057];L[84] |  |  |  | Fasting plasma |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 5905 | fp-rauta |  |  | 543 | 470 | 7% | name+values | 11.05 | [5, 7, 8, 10, 12, 14, 16, 18, 22] | AF[9,34] AM[9,34] | N[328];A[155] |  |  |  | Fasting plasma |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 5906 | fs-fe | umol/l | umol/l | 44959 | 21495 | 97% | name+unit+values | 0 | [5, 7.5, 9, 11, 13, 15, 17, 20, 24] | AF[9,34] AM[9,34] MF[9,34] MM[9,34] | N[4910];A[11156];L[1320];H[209] |  | fS-Rauta |  | Fasting serum |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 5907 | fs-fe |  |  | 1241 | 816 | 3% | name+values | 52.86 | [5, 7, 9, 10, 12, 13.4, 15, 18, 23] | AF[9,34] AM[9,34] | N[293];A[344];AA[22];L[32] | BELOW <1% | fS-Rauta |  | Fasting serum |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 5908 | fs-rauta | umol/l | umol/l | 156 | 123 | 90% | name+unit+values | 0 | [6, 8, 10, 12, 14, 16, 18, 21, 26] | AF[9,34] AM[9,34] | N[113] |  |  |  | Fasting serum |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 5909 | l-eos-hy | % | % | 144 | 121 | 96% | name+unit+values | 1.39 | [0, 0, 1, 1, 1, 2, 2, 3, 3] |  | A[39] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 5910 | l-eos-kd | % | % | 111 | 56 | 100% | name+unit | 0 |  | AM[1,6] | N[63];L[35];H[13] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 5911 | l-eos-m | % | % | 7452 | 2232 | 91% | name+unit+values | 0.01 | [0, 0, 1, 1, 1, 2, 3, 3.5, 5] | AF[1,6] AM[1,6] | N[17];A[2746] |  |  |  | Leukocyte | Supine (lying down) | Eosinophils/100 leukocytes in Blood by Manual count |
| 5912 | l-eos-m |  |  | 775 | 356 | 9% | name+values | 47.23 | [0, 0, 1, 1, 1, 2, 3, 3, 5] | AF[1,6] AM[1,6] | N[38];A[286] |  |  |  | Leukocyte | Supine (lying down) | Eosinophils/100 leukocytes in Blood by Manual count |
| 5913 | l-eosin | % | % | 103921 | 22348 | 100% | name+unit+values | 0 | [1, 1, 2, 2, 3, 3, 4, 5, 6] | AF[1,5] AM[1,5] MF[1,5] MM[1,5] | A[24712] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 5914 | l-eosin |  |  | 303 | 216 | 0% | name | 100 |  | AF[1,5] AM[1,5] | A[9] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 5915 | l-segm | % | % | 135 | 83 | 39% | name+unit+values | 0 | [8, 17, 28, 36, 43, 48, 57, 65, 74] | AF[40,75] AM[40,75] | N[14];A[71] |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 5916 | l-segm |  |  | 207 | 122 | 61% | name+values | 46.86 | [11, 20, 31, 40, 47, 53, 58, 65, 75] | AF[40,75] AM[40,75] | N[149] |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 5917 | neuvola1 |  |  | 12334 | 7694 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5918 | neuvolanäy |  |  | 1938 | 1258 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5919 | p-fe | umol/l | umol/l | 2840 | 1754 | 79% | name+unit+values | 0 | [5.5, 7.7, 9.5, 11.2, 13.2, 14.9, 16.9, 19.4, 23.3] | AF[9,34] AM[9,34] MF[9,34] | A[211];L[584];H[45] |  |  | Rauta | Plasma |  | Iron [Moles/volume] in Serum or Plasma |
| 5920 | p-fe |  |  | 760 | 564 | 21% | name+values | 35.66 | [5.1, 6.8, 8.6, 10, 12.2, 14, 16.4, 19.5, 23.5] |  | L[162];H[13] |  |  | Rauta | Plasma |  | Iron [Moles/volume] in Serum or Plasma |
| 5921 | p-rasuraat | umol/l | umol/l | 153 | 51 | 62% | name+unit | 0 |  |  | A[129] |  |  |  | Plasma |  | Iron [Moles/volume] in Serum or Plasma |
| 5922 | p-rauta | umol/l | umol/l | 140 | 91 | 100% | name+unit+values | 0 | [4.8, 6.5, 7.4, 10.3, 12.5, 14.8, 16.7, 21.9, 28.4] |  | A[55] |  |  |  | Plasma |  | Iron [Moles/volume] in Serum or Plasma |
| 5923 | p-reumafa |  |  | 198 | 171 | 75% | name | 100 |  |  |  | BELOW 100% |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5924 | p-rvvt-l |  |  | 1905 | 1521 | 100% | name | 100 |  |  | N[34] | POS 6%, NEG 76% |  |  | Plasma |  | Lupus anticoagulant [Presence] in Platelet poor plasma by dRVVT |
| 5925 | pt-notsd |  |  | 226 | 211 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 5926 | pt-rasukg |  |  | 109 | 104 | 100% | name | 100 |  |  | N[6] |  |  |  | Patient |  | Cardiac stress study by US |
| 5927 | pt-rr-pa |  |  | 378 | 323 | 100% | name | 100 |  |  |  |  |  |  | Patient | Long-term / prolonged | 24 hour ambulatory blood pressure panel |
| 5928 | pt-sprneuvolanäytteet |  |  | 315 | 228 | 100% | name | 100 |  |  | N[82] |  |  |  | Patient |  | Obstetric panel - Blood |
| 5929 | pt-syke | times/min | times/min | 159 | 146 | 100% | name+unit+values | 0 | [55, 60, 63, 67, 71, 74, 78, 83, 89] |  |  |  |  |  | Patient |  | Heart rate |
| 5930 | pt-syn |  |  | 947 | 594 | 100% | name | 100 |  |  | N[947] |  |  |  | Patient |  |  |
| 5931 | rasvat |  |  | 811 | 461 | 100% | name | 100 |  |  |  |  |  |  |  |  | Lipid panel - Serum or Plasma |
| 5932 | rauta | umol/l | umol/l | 4737 | 2896 | 97% | name+unit+values | 0 | [5.2, 7.4, 9.2, 10.9, 12.5, 14.2, 16.1, 18.6, 22.9] | AF[9,34] AM[9,34] MM[5,25] | N[3068];A[127];L[1227];H[91] |  |  |  |  |  | Iron [Moles/volume] in Serum or Plasma |
| 5933 | rauta |  |  | 170 | 124 | 3% | name+values | 44.71 | [3, 4.2, 4.9, 5.5, 6, 7.3, 7.9, 8.6, 8.9] |  | A[94] |  |  |  |  |  | Iron [Moles/volume] in Serum or Plasma |
| 5934 | resgnsvi |  |  | 2111 | 966 | 100% | name | 100 |  |  |  | NEG 11% |  |  |  |  | Multidrug resistant Gram negative bacteria [Presence] in Specimen by Organism specific culture |
| 5935 | reuma |  |  | 264 | 255 | 100% | name | 100 |  |  |  |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5936 | rsv |  |  | 1507 | 946 | 100% | name | 100 |  |  |  | POS 2%, NEG 98% |  |  |  |  | Respiratory syncytial virus [Presence] in Respiratory specimen |
| 5937 | s-leusyto |  |  | 276 | 37 | 100% | name | 100 |  |  | A[12] |  |  |  | Serum |  | Microscopic observation [Identifier] in Serum by Cyto stain |
| 5938 | s-reumapa |  |  | 172 | 167 | 100% | name | 100 |  |  | N[7] |  |  |  | Serum |  | Rheumatoid arthritis panel - Serum |
| 5939 | s-reumpak |  |  | 583 | 570 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Rheumatoid arthritis panel - Serum |
| 5940 | s-rsvcf | titre | titre | 605 | 521 | 58% | name+unit+values | 0 | [8, 8, 8, 8, 8, 16, 16, 32, 32] |  | N[11];H[6] |  |  |  | Serum |  | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation |
| 5941 | s-rsvcf |  |  | 447 | 395 | 42% | name | 91.05 |  |  | N[27] | BELOW 84% |  |  | Serum |  | Respiratory syncytial virus Ab [Titer] in Serum by Complement fixation |
| 5942 | s-tes-vlik | pmol/l | pmol/l | 3054 | 2284 | 98% | name+unit+values | 0 | [132, 163, 184, 200, 217, 234, 255, 280, 327] | AM[220,800] | L[1402];H[13] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 5943 | s-tesmsvl | pmol/l | pmol/l | 151 | 137 | 100% | name+unit+values | 0.66 | [8, 9, 12, 14, 16, 22, 28, 47, 140] |  | N[77];A[8];L[39];H[17] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 5944 | s-testo-vl | pmol/l | pmol/l | 1580 | 911 | 81% | name+unit+values | 0 | [89, 124, 145, 163, 183, 203, 230, 266, 334] | AM[190,560] | N[12];A[815] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 5945 | s-testo-vl |  |  | 381 | 223 | 19% | name+values | 49.08 | [69, 109, 118, 129, 142, 148, 157, 174, 243] |  | A[172] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 5946 | s-testoms | nmol/l | nmol/l | 869 | 572 | 90% | name+unit+values | 0 | [0.4, 0.6, 0.9, 1.2, 1.8, 3.5, 7.3, 11.3, 15.5] | AF[0.4,2] | N[409];A[84];L[118];H[101] |  |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma by Tandem mass spectrometry |
| 5947 | s-testov | % | % | 149 | 118 | 69% | name+unit+values | 0 | [1, 1.2, 1.3, 1.4, 1.5, 1.5, 1.6, 1.7, 1.8] | AM[0.9,2.1] |  |  |  |  | Serum |  | Testosterone.free/Testosterone.total in Serum or Plasma |
| 5948 | testo/shbg |  |  | 667 | 523 | 100% | name+values | 0 | [9.3, 15.3, 23.3, 36.8, 69, 220.6, 343.8, 438, 592.6] | AM[410,1400] | A[244] |  |  |  |  |  | Testosterone/Sex hormone binding globulin [Molar ratio] in Serum or Plasma |
| 5949 | ts-resepto |  |  | 1079 | 933 | 100% | name | 100 |  |  | A[74] |  |  |  | Tissue |  | Estrogen and Progesterone receptor panel - Tissue |
| 5950 | u-kems-hy |  |  | 1450 | 960 | 100% | name | 100 |  |  |  | POS 21%, NEG 13% |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 5951 | u-raskaus |  |  | 157 | 130 | 100% | name | 100 |  |  |  | NEG 89% |  |  | Urine |  | Choriogonadotropin [Presence] in Urine |
| 5952 | u-resist. |  |  | 931 | 326 | 100% | name | 100 |  |  | N[931] |  |  |  | Urine |  | Bacterial susceptibility panel - Urine |
| 5953 | u-sed |  |  | 2162 | 622 | 100% | name | 100 |  |  | N[2162] |  |  |  | Urine |  | Urinalysis sediment panel - Urine by Light microscopy |
| 5954 | u-sg | kg/l | kg/l | 3821 | 2147 | 98% | name+unit+values | 0 | [1.005, 1.01, 1.01, 1.01, 1.015, 1.015, 1.02, 1.02, 1.025] |  | N[130] |  |  |  | Urine |  | Specific gravity of Urine by Test strip |

