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
Here is group 111.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1761492 | Campylobacter sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 1.000 | 0 |
| 3009008 | Bacteria identified in Burn by Culture | LOINC | TRUE |  | 1.000 | 0 |
| 3009986 | Bacteria identified in Catheter tip by Culture | LOINC | TRUE |  | 1.000 | 219,690 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 12,736,890 |
| 3023419 | Bacteria identified in Sputum by Culture | LOINC | TRUE |  | 1.000 | 992,120 |
| 3004809 | Band form neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 19,107,730 |
| 3002951 | Fungus identified in Skin by Culture | LOINC | TRUE |  | 1.000 | 159,350 |
| 3000494 | Fungus identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 543,550 |
| 3042582 | Sindbis virus Ab [Titer] in Serum by Hemagglutination inhibition | LOINC | TRUE | 1 | 1.000 | 0 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 0 |
| 3020321 | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 1.000 | 216,800 |
| 3024135 | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 1.000 | 60,470 |
| 1176352 | Trichomonas vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 1.000 | 0 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3020717 | Zinc [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 29,220 |
| 3021466 | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.962 | 17,550 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.951 | 325,230 |
| 3025099 | Bacteria identified in Sputum by Respiratory culture | LOINC | TRUE |  | 0.945 | 835,070 |
| 3023601 | Vancomycin resistant enterococcus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.943 | 68,020 |
| 42529408 | Campylobacter sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.943 | 0 |
| 3017161 | Band form neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.935 | 614,200 |
| 36304115 | Bacteria identified in Burn by Aerobe culture | LOINC | TRUE |  | 0.933 | 0 |
| 37019610 | Trichomonas vaginalis [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.932 | 0 |
| 1616369 | Campylobacter sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.931 | 0 |
| 44816737 | Sindbis virus Ab [Presence] in Serum by Hemagglutination inhibition | LOINC | TRUE |  | 0.930 | 0 |
| 3007591 | Band form neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.930 | 6,906,650 |
| 3025073 | Bacteria # 2 identified in Burn by Culture | LOINC | TRUE |  | 0.930 | 0 |
| 3013607 | Fungus # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.929 | 152,390 |
| 3039355 | Methicillin resistant Staphylococcus aureus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 0.928 | 44,330 |
| 3027190 | Salmonella enteritidis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.927 | 0 |
| 42529407 | Salmonella sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.926 | 11,640 |
| 1176221 | Bacteria identified in Catheter tip by Aerobe culture | LOINC | TRUE |  | 0.926 | 0 |
| 3013978 | Campylobacter sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.924 | 670,600 |
| 3024461 | Microorganism identified in Specimen by Culture | LOINC | TRUE |  | 0.924 | 3,642,490 |
| 46236184 | Clostridium perfringens [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.923 | 0 |
| 3026389 | Candida sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.922 | 42,010 |
| 1175370 | Bacteria identified in Catheter tip by Anaerobe culture | LOINC | TRUE |  | 0.922 | 0 |
| 3025233 | Bacteria identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.921 | 29,730 |
| 1091634 | Fungus [Presence] in Specimen | LOINC | TRUE |  | 0.919 | 0 |
| 3025913 | Bacteria # 3 identified in Burn by Culture | LOINC | TRUE |  | 0.919 | 0 |
| 3004716 | Salmonella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.919 | 0 |
| 3014948 | Fungus # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.918 | 151,960 |
| 46236183 | Bacillus cereus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.917 | 0 |
| 3012147 | Bacteria # 4 identified in Burn by Culture | LOINC | TRUE |  | 0.916 | 0 |
| 36304976 | Bacteria identified in Burn by Anaerobe culture | LOINC | TRUE |  | 0.915 | 0 |
| 3006293 | Bacteria # 5 identified in Burn by Culture | LOINC | TRUE |  | 0.914 | 0 |
| 3027244 | Fungus identified in Specimen by Environmental culture | LOINC | TRUE |  | 0.914 | 7,540 |
| 3046138 | Fungus # 5 identified in Specimen by Culture | LOINC | TRUE |  | 0.914 | 0 |
| 3052845 | Fungus # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.912 | 0 |
| 3003007 | Microscopic observation [Identifier] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.912 | 2,520 |
| 3011033 | Fungus # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.911 | 151,950 |
| 3017394 | Zinc [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.910 | 272,840 |
| 3029977 | Fungus # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.910 | 0 |
| 3049736 | Fungus # 7 identified in Specimen by Culture | LOINC | TRUE |  | 0.908 | 0 |
| 3045560 | Bacteria # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.907 | 191,810 |
| 21492880 | Trichomonas vaginalis [Presence] in Urine sediment by Organism specific culture | LOINC | TRUE |  | 0.907 | 0 |
| 3022042 | Bacteria # 6 identified in Burn by Culture | LOINC | TRUE |  | 0.907 | 0 |
| 3033427 | Fungus identified in Specimen | LOINC | TRUE |  | 0.906 | 3,560 |
| 3000855 | Microscopic observation [Identifier] in Vaginal fluid by Gram stain | LOINC | TRUE |  | 0.906 | 0 |
| 3024740 | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.903 | 1,086,600 |
| 3003736 | Streptococcus agalactiae [Presence] in Cervix by Organism specific culture | LOINC | TRUE |  | 0.902 | 0 |
| 3019902 | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.900 | 5,977,360 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 0.899 | 85,160 |
| 1761558 | Vancomycin resistant enterococcus [Identifier] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.899 | 0 |
| 3036000 | Streptococcus agalactiae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.898 | 196,250 |
| 3019439 | Fungus identified in Tissue by Culture | LOINC | TRUE |  | 0.896 | 8,120 |
| 40762244 | Vancomycin resistant enterococcus [Presence] in Urine by Organism specific culture | LOINC | TRUE |  | 0.896 | 0 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.896 | 0 |
| 3002638 | Streptococcus agalactiae [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.896 | 182,970 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.895 | 1,859,200 |
| 3046647 | Bacteria # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.895 | 119,400 |
| 3034073 | Sindbis virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.894 | 0 |
| 1175680 | Candida auris [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.894 | 0 |
| 3023764 | Bacteria identified in Specimen by Respiratory culture | LOINC | TRUE |  | 0.892 | 1,460,670 |
| 3045058 | Bacteria # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 149,150 |
| 3043867 | Bacteria # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.888 | 5,898,250 |
| 3044420 | Bacteria # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.888 | 0 |
| 36303984 | Clostridium botulinum [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.888 | 0 |
| 43055441 | Streptococcus agalactiae [Presence] in Vag+Rectum by Organism specific culture | LOINC | TRUE |  | 0.886 | 195,930 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.884 | 60,350 |
| 1091323 | Fungus identified in Catheter tip by Culture | LOINC | TRUE |  | 0.884 | 0 |
| 40762243 | Vancomycin resistant enterococcus [Presence] in Anal by Organism specific culture | LOINC | TRUE |  | 0.884 | 0 |
| 1176136 | Gardnerella vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.880 | 0 |
| 1091465 | Bacteria # 2 identified in Catheter tip by Aerobe culture | LOINC | TRUE |  | 0.880 | 0 |
| 3006595 | Microscopic observation [Identifier] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.879 | 50,450 |
| 1246791 | Identification of bacteria in sputum by culture | SNOMED | TRUE |  | 0.879 | 0 |
| 1091341 | Vancomycin resistant enterococcus [Presence] in Specimen | LOINC | TRUE |  | 0.878 | 0 |
| 1092049 | Bacteria identified in Bronchial specimen by Culture | LOINC | TRUE |  | 0.877 | 0 |
| 3042845 | Band form neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.876 | 0 |
| 1469485 | Fungus identified in Pus by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 1091909 | Bacteria # 2 identified in Catheter tip by Anaerobe culture | LOINC | TRUE |  | 0.875 | 0 |
| 3040138 | Bacteria identified in Sputum tracheal aspirate by Culture | LOINC | TRUE |  | 0.875 | 0 |
| 3005433 | Fungus identified in Nail by Culture | LOINC | TRUE |  | 0.874 | 5,760 |
| 3042645 | Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.874 | 547,870 |
| 3034171 | Yeast [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.873 | 2,560,900 |
| 3004167 | Zinc [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.872 | 15,020 |
| 3035133 | Fungus identified in Wound by Culture | LOINC | TRUE |  | 0.871 | 11,950 |
| 3042206 | Streptococcus agalactiae Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.871 | 0 |
| 3017638 | Chlamydia trachomatis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.869 | 1,180 |
| 3014725 | Band form neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.867 | 141,640 |
| 1091623 | Bacteria # 3 identified in Catheter tip by Anaerobe culture | LOINC | TRUE |  | 0.866 | 0 |
| 1092431 | Bacteria # 3 identified in Catheter tip by Aerobe culture | LOINC | TRUE |  | 0.866 | 0 |
| 3034773 | Microscopic observation [Identifier] in Vaginal fluid by Non-gynecological cytology method | LOINC | TRUE |  | 0.866 | 0 |
| 3040595 | Microscopic observation [Identifier] in Vaginal fluid by Cyto stain.thin prep | LOINC | TRUE |  | 0.865 | 0 |
| 3053312 | Staphylococcus aureus Panton-Valentine leukocidin gene [Presence] in Isolate or Specimen by Molecular genetics method | LOINC | TRUE |  | 0.864 | 0 |
| 3009171 | Fungus identified in Blood by Culture | LOINC | TRUE |  | 0.863 | 8,250 |
| 3038738 | Fungus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.863 | 27,900 |
| 646935 | Zinc [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.862 | 0 |
| 3006425 | Neisseria gonorrhoeae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.862 | 0 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.861 | 3,361,380 |
| 40758434 | Fungus [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.859 | 48,660 |
| 3036272 | Microscopic observation [Identifier] in Genital fluid by Gram stain | LOINC | TRUE |  | 0.858 | 0 |
| 3019359 | Fungus identified in Hair by Culture | LOINC | TRUE |  | 0.858 | 0 |
| 3000448 | Bacteria # 2 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.858 | 0 |
| 3000372 | Fungus identified in Isolate by Culture | LOINC | TRUE |  | 0.856 | 10,330 |
| 3008771 | Zinc [Moles/volume] in Red Blood Cells | LOINC | TRUE | umol/L | 0.855 | 0 |
| 3012167 | Candida sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 3032383 | Salmonella enteritidis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 3040544 | Streptococcus agalactiae [Presence] in Anal by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 3012568 | Campylobacter sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.853 | 3,440 |
| 1091758 | Aeromonas sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 3000186 | Fungus identified in Aspirate by Culture | LOINC | TRUE |  | 0.852 | 17,260 |
| 3022562 | Streptococcus pyogenes [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.852 | 96,860 |
| 3002611 | Bacteria # 4 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.851 | 0 |
| 3000130 | Microscopic observation [Identifier] in Cervix by KOH preparation | LOINC | TRUE |  | 0.851 | 0 |
| 3012236 | Microscopic observation [Identifier] in Specimen by Wet preparation | LOINC | TRUE |  | 0.851 | 175,490 |
| 3020072 | Bacteria # 6 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.850 | 0 |
| 1259757 | Campylobacter and Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.850 | 0 |
| 1091122 | Band form neutrophils [Presence] in Blood | LOINC | TRUE |  | 0.850 | 0 |
| 1989444 | Band form neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.849 | 0 |
| 3009839 | Tritrichomonas foetus [Presence] in Genital fluid by Organism specific culture | LOINC | TRUE |  | 0.848 | 0 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.847 | 29,610 |
| 3001546 | Streptococcus agalactiae [Presence] in Genital lochia by Organism specific culture | LOINC | TRUE |  | 0.847 | 0 |
| 3046746 | Zinc [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.847 | 0 |
| 646779 | Sindbis virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.846 | 0 |
| 36304847 | Helicobacter pylori [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.846 | 0 |
| 3044223 | Zinc [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.846 | 0 |
| 3024522 | Salmonella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.845 | 0 |
| 3047455 | Cryptococcus neoformans [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.842 | 0 |
| 3013430 | Campylobacter sp identified in Body fluid by Organism specific culture | LOINC | TRUE |  | 0.841 | 0 |
| 3008193 | Fungus identified in Specimen by Fungus stain | LOINC | TRUE |  | 0.840 | 72,430 |
| 3050147 | Salmonella sp+Shigella sp+Escherichia coli enterotoxic identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.839 | 75,460 |
| 3028450 | Bacillus anthracis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.838 | 0 |
| 3036007 | Streptococcus agalactiae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.837 | 41,320 |
| 1176102 | Trichomonas vaginalis [Presence] in Vaginal fluid by Light microscopy | LOINC | TRUE |  | 0.836 | 0 |
| 3036814 | Helicobacter pylori [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.834 | 22,400 |
| 3003714 | Bacteria identified in Wound by Culture | LOINC | TRUE |  | 0.834 | 1,260,350 |
| 40758498 | Dengue virus Ab [Titer] in Serum by Hemagglutination inhibition | LOINC | TRUE | 1 | 0.833 | 0 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.833 | 61,170 |
| 21492393 | Bacteria identified in Implanted device by Culture | LOINC | TRUE |  | 0.833 | 0 |
| 36306097 | Fungus identified in Burn by Culture | LOINC | TRUE |  | 0.832 | 0 |
| 1091581 | Methicillin resistant Staphylococcus aureus [Presence] in Skin by Organism specific culture | LOINC | TRUE |  | 0.831 | 0 |
| 3025722 | Staphylococcus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.831 | 5,200 |
| 3006284 | Serpulina hyodysenteria [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.831 | 0 |
| 3032246 | Trichomonas vaginalis Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.829 | 11,020 |
| 3045527 | Zinc [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.828 | 0 |
| 3005214 | Streptococcus.beta-hemolytic [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.827 | 5,460 |
| 3029742 | Clostridium botulinum [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.827 | 0 |
| 3025633 | Candida sp identified in Saliva (oral fluid) by Organism specific culture | LOINC | TRUE |  | 0.826 | 0 |
| 3043968 | Chikungunya virus Ab [Titer] in Serum by Hemagglutination inhibition | LOINC | TRUE | 1 | 0.825 | 0 |
| 3034456 | Yeast [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.824 | 14,660 |
| 3018696 | Sindbis virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.824 | 0 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.822 | 324,020 |
| 46235760 | Methicillin resistant Staphylococcus aureus [Presence] in Pharynx by Organism specific culture | LOINC | TRUE |  | 0.819 | 0 |
| 3010991 | Clostridioides difficile [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.818 | 0 |
| 3025762 | Mycobacterium avium ss paratuberculosis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.816 | 0 |
| 1761571 | Yeast and Candida sp identification panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.815 | 0 |
| 3013059 | Manganese [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.814 | 0 |
| 3002156 | Zinc [Moles/volume] in Semen | LOINC | TRUE | umol/L | 0.814 | 0 |
| 36031541 | Sindbis virus neutralizing antibody [Titer] in Specimen by Neutralization test | LOINC | TRUE | 1 | 0.811 | 0 |
| 1617684 | Cryptococcus sp [Presence] in Isolate by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |
| 40758509 | West Nile virus Ab [Titer] in Serum by Hemagglutination inhibition | LOINC | TRUE | 1 | 0.806 | 0 |
| 3040635 | Semliki Forest virus Ab [Titer] in Serum by Hemagglutination inhibition | LOINC | TRUE | 1 | 0.804 | 0 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 0.804 | 49,285,820 |
| 3001186 | Copper [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.804 | 10,320 |
| 4304958 | Vancomycin resistant Enterococcus culture | SNOMED | TRUE |  | 0.803 | 0 |
| 1091400 | Fungus [Presence] in Tissue by KOH preparation | LOINC | TRUE |  | 0.803 | 0 |
| 4328024 | Vancomycin resistant Enterococcus isolated by culture | SNOMED | TRUE |  | 0.802 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 1091594 | Streptococcus.beta-hemolytic [Presence] in Specimen | LOINC | TRUE |  | 0.799 | 0 |
| 40758447 | Fungus [Presence] in Bronchial specimen by KOH preparation | LOINC | TRUE |  | 0.796 | 24,540 |
| 3012095 | Magnesium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.794 | 4,765,280 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 3001226 | Respiratory syncytial virus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 0.791 | 6,820 |
| 3022475 | Manganese [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.789 | 0 |
| 3026103 | Zinc [Presence] in Blood | LOINC | TRUE |  | 0.789 | 36,790 |
| 40758433 | Fungus [Presence] in Sputum by KOH preparation | LOINC | TRUE |  | 0.783 | 55,230 |
| 37021170 | Staphylococcus aureus DNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.783 | 3,190 |
| 3051339 | Copper [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.782 | 0 |
| 3045436 | Fungus identified in Body fluid by Fungus stain | LOINC | TRUE |  | 0.781 | 18,690 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 3022316 | Zinc [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.778 | 0 |
| 3011263 | Bordetella pertussis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.776 | 0 |
| 46235561 | Vancomycin resistance vanD gene [Presence] by Molecular method | LOINC | TRUE |  | 0.770 | 0 |
| 1091253 | Methicillin resistant Staphylococcus aureus [Presence] in Axilla by Organism specific culture | LOINC | TRUE |  | 0.769 | 0 |
| 40762271 | Insulin [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | pmol/L | 0.769 | 0 |
| 43055052 | Vancomycin resistance vanB gene [Presence] by Molecular method | LOINC | TRUE |  | 0.768 | 1,260 |
| 44816657 | Yeast [Presence] in Specimen by Gram stain | LOINC | TRUE |  | 0.768 | 46,540 |
| 36305005 | Neisseria meningitidis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.766 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3026966 | Neisseria gonorrhoeae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.764 | 4,500 |
| 3049841 | Bordetella pertussis [Presence] in Nasopharynx by Organism specific culture | LOINC | TRUE |  | 0.762 | 63,730 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.744 | 0 |
| 3037237 | Staphylococcus aureus toxic shock syndrome toxin 1 [Presence] in Specimen | LOINC | TRUE |  | 0.738 | 0 |
| 1092202 | Streptococcus pyogenes [Presence] in Specimen | LOINC | TRUE |  | 0.738 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3002054 | Staphylococcus aureus enterotoxin B [Presence] in Specimen | LOINC | TRUE |  | 0.723 | 0 |
| 1091649 | Staphylococcus aureus DNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.713 | 0 |
| 3007625 | Streptococcus pneumoniae Ag [Presence] in Specimen | LOINC | TRUE |  | 0.706 | 7,690 |
| 1091027 | Streptococcus pyogenes DNA [Presence] in Specimen | LOINC | TRUE |  | 0.702 | 0 |
| 36659989 | Staphylococcus aureus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.700 | 0 |
| 40764165 | Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.693 | 28,060 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4989 | -cand-vi |  |  | 285 | 184 | 100% | name | 100 |  |  | A[32] | POS 9%, NEG 27% |  |  |  | Culture | Candida sp [Presence] in Specimen by Organism specific culture |
| 4990 | -kat-vi |  |  | 205 | 163 | 100% | name | 100 |  |  | A[45] |  |  |  |  | Culture | Bacteria identified in Catheter tip by Culture |
| 4991 | -palovvi |  |  | 715 | 174 | 100% | name | 100 |  |  | N[199];A[89] |  |  |  |  |  | Bacteria identified in Burn by Culture |
| 4992 | -sien-vi |  |  | 164 | 144 | 100% | name | 100 |  |  |  |  |  |  |  | Culture | Fungus identified in Specimen by Culture |
| 4993 | -sien-vr |  |  | 181 | 161 | 100% | name | 100 |  |  | N[6] |  |  |  |  | Staining | Fungus [Presence] in Specimen by Stain |
| 4994 | -staupvl |  |  | 159 | 88 | 100% | name | 100 |  |  | N[43];A[6] |  |  |  |  |  | Staphylococcus aureus Panton-Valentine leukocidin [Presence] in Specimen |
| 4995 | -stauvi |  |  | 681 | 635 | 100% | name | 100 |  |  | A[123] | NEG 9% |  |  |  |  | Staphylococcus aureus [Presence] in Specimen by Organism specific culture |
| 4996 | b-zn | umol/l | umol/l | 488 | 408 | 99% | name+unit+values | 0.61 | [74, 80, 84, 87, 89, 92, 95, 100, 105] | AF[61,115] AM[61,115] | N[338] |  | B -Sinkki |  | Blood |  | Zinc [Moles/volume] in Blood |
| 4997 | ex-kolonvi |  |  | 2250 | 997 | 100% | name | 100 |  |  |  |  |  |  | Expectorate (sputum) |  | Bacteria identified in Sputum by Culture |
| 4998 | f-camp-vi |  |  | 167 | 145 | 100% | name | 100 |  |  |  |  |  |  | Feces | Culture | Campylobacter sp [Presence] in Stool by Organism specific culture |
| 4999 | f-cereuvi |  |  | 206 | 152 | 100% | name | 100 |  |  |  |  |  |  | Feces |  | Bacillus cereus [Presence] in Stool by Organism specific culture |
| 5000 | f-clpevi |  |  | 118 | 115 | 100% | name | 100 |  |  | A[12] |  |  |  | Feces |  | Clostridium perfringens [Presence] in Stool by Organism specific culture |
| 5001 | f-salm-vi |  |  | 607 | 410 | 100% | name | 100 |  |  |  | NEG 18% |  |  | Feces | Culture | Salmonella sp [Presence] in Stool by Organism specific culture |
| 5002 | f-stafvi |  |  | 107 | 105 | 100% | name | 100 |  |  | A[6] |  |  |  | Feces |  | Staphylococcus aureus [Presence] in Stool by Organism specific culture |
| 5003 | fl-natiivi |  |  | 146 | 133 | 100% | name | 100 |  |  |  |  |  |  | Vaginal discharge |  | Microscopic observation [Identifier] in Vaginal fluid by Wet mount |
| 5004 | fl-str-bvi |  |  | 130 | 117 | 100% | name | 100 |  |  |  |  |  |  | Vaginal discharge |  | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture |
| 5005 | fl-strb-vi |  |  | 112 | 96 | 100% | name | 100 |  |  |  | NEG 6% |  |  | Vaginal discharge | Culture | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture |
| 5006 | fl-trhi-vi |  |  | 264 | 150 | 100% | name | 100 |  |  |  | NEG 59% |  |  | Vaginal discharge | Culture | Trichomonas vaginalis [Presence] in Vaginal fluid by Organism specific culture |
| 5007 | fp-zn | umol/l | umol/l | 173 | 150 | 84% | name+unit+values | 0 | [8.7, 9.7, 10.4, 11, 11.9, 12.4, 13, 14.1, 15.9] |  | N[98];L[36] |  | fP-Sinkki |  | Fasting plasma |  | Zinc [Moles/volume] in Serum or Plasma --fasting |
| 5008 | l-sauv | % | % | 4062 | 1063 | 99% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 3, 6] | AF[0,5] AM[0,5] | A[464] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 5009 | l-sauva | % | % | 4828 | 1346 | 95% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 3.5, 6] | AF[1,6] AM[1,6] MM[1,5] | N[63];A[1648] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 5010 | l-sauva |  |  | 244 | 141 | 5% | name+values | 43.03 | [0, 0, 0, 0, 1, 1, 2, 2.5, 4] | AF[1,6] AM[1,6] | N[136];A[62] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 5011 | l-sauvat | % | % | 3143 | 1179 | 93% | name+unit+values | 0.03 | [0, 0, 0, 0, 1, 1, 2, 3, 4] | AF[1,6] AM[1,6] | A[1334] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 5012 | l-sauvat |  |  | 224 | 180 | 7% | name | 100 |  | AF[1,6] AM[1,6] |  |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 5013 | ns-staurvi |  |  | 1641 | 1211 | 100% | name | 100 |  |  | A[73] |  |  |  | Nasal secretion |  | Staphylococcus aureus [Presence] in Nose by Organism specific culture |
| 5014 | p-zn | umol/l | umol/l | 4140 | 2587 | 93% | name+unit+values | 0.19 | [8.6, 9.6, 10.3, 11, 11.7, 12.1, 13, 14, 15.8] | AF[9,22] AM[12,26] | N[1306];A[718];L[167];H[66] |  | P -Sinkki |  | Plasma |  | Zinc [Moles/volume] in Serum or Plasma |
| 5015 | p-zn |  |  | 296 | 244 | 7% | name+values | 32.43 | [7.5, 9, 10, 11, 11.6, 12, 12.5, 13, 14.1] | AF[9,22] AM[12,26] | N[35];A[52];L[6] |  | P -Sinkki |  | Plasma |  | Zinc [Moles/volume] in Serum or Plasma |
| 5016 | ps-str-vi |  |  | 2795 | 1824 | 100% | name | 100 |  |  | A[84] | POS <1%, NEG 3% |  |  | Pharyngeal secretion | Culture | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 5017 | s-sindhi |  |  | 255 | 220 | 100% | name | 100 |  |  | N[47] |  |  |  | Serum |  | Sindbis virus Ab [Titer] in Serum by Hemagglutination inhibition |
| 5018 | s-sinkki | umol/l | umol/l | 152 | 137 | 96% | name+unit+values | 0 | [9.5, 10.3, 10.8, 11.4, 12.1, 12.8, 13.5, 14, 15.1] | AF[9,18] AM[9,18] | N[106];L[8] |  |  |  | Serum |  | Zinc [Moles/volume] in Serum or Plasma |
| 5019 | s-zn | umol/l | umol/l | 586 | 461 | 84% | name+unit+values | 0 | [10, 10.6, 11, 11.9, 12, 13, 13, 14, 15] | AF[9,18] AM[9,18] | N[29];A[43] |  |  | Sinkki | Serum |  | Zinc [Moles/volume] in Serum or Plasma |
| 5020 | s-zn |  |  | 113 | 108 | 16% | name+values | 43.36 | [10, 10, 11, 12, 12, 12, 13, 13, 15] | AF[9,18] | N[8] |  |  | Sinkki | Serum |  | Zinc [Moles/volume] in Serum or Plasma |
| 5021 | sc-hygvi |  |  | 251 | 174 | 100% | name | 100 |  |  |  |  |  | -Hygienianäyte, viljely; Hygienianäyte, viljely (äidinmaito) |  |  | Bacteria identified in Specimen by Culture |
| 5022 | sien-vi |  |  | 281 | 250 | 100% | name | 100 |  |  |  |  |  |  |  | Culture | Fungus identified in Specimen by Culture |
| 5023 | sk-sien-vi |  |  | 381 | 318 | 100% | name | 100 |  |  | A[45] |  |  |  | Skin | Culture | Fungus identified in Skin by Culture |
| 5024 | sk-sienivi |  |  | 168 | 145 | 100% | name | 100 |  |  | N[145] | NEG 6% |  |  | Skin |  | Fungus identified in Skin by Culture |
| 5025 | u-stix-vt |  |  | 170 | 107 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 5026 | vre-vi |  |  | 1349 | 498 | 100% | name | 100 |  |  |  | NEG 1% |  |  |  | Culture | Enterococcus sp.vancomycin resistant [Presence] in Specimen by Organism specific culture |

