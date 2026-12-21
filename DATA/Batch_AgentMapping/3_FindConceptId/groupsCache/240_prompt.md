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
Here is group 240.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3051296 | Copper [Moles/volume] in Red Blood Cells | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 1.000 | 361,155,380 |
| 3001501 | Glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 1.000 | 15,729,290 |
| 1091284 | Glucose [Moles/volume] in Interstitial fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3000788 | Lamellar bodies [#/volume] in Amniotic fluid | LOINC | TRUE | 10*9/L | 1.000 | 1,900 |
| 3025662 | Manual Differential panel - Blood | LOINC | TRUE |  | 1.000 | 3,594,510 |
| 3965092 | Nannizzia gypsea DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3032674 | Salmonella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,540 |
| 3965179 | Scopulariopsis brevicaulis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3004248 | Sex hormone binding globulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 843,460 |
| 3965975 | Dermatophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.992 | 0 |
| 1091300 | Yersinia enterocolitica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.964 | 0 |
| 40764131 | Salmonella enterica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 48,390 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.958 | 9,850 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.958 | 1,440 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.957 | 8,070 |
| 44786875 | Dabigatran [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | ug/L | 0.947 | 0 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.945 | 0 |
| 3050126 | Yersinia sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 87,540 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.944 | 0 |
| 1616933 | Salmonella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 1091454 | Yersinia pseudotuberculosis complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3965492 | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3017762 | Acid phosphatase tartrate resistant [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.929 | 0 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.924 | 4,080 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.924 | 2,410 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.922 | 3,649,880 |
| 1989265 | Glucose [Mass/volume] in Interstitial fluid | LOINC | TRUE | mg/L | 0.921 | 0 |
| 3005710 | Copper [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.920 | 11,370 |
| 3017703 | Fasting glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.919 | 0 |
| 3011099 | Sex hormone binding globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.918 | 151,630 |
| 3965727 | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 3965321 | Trichophyton mentagrophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 3964938 | Trichophyton interdigitale DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 3007217 | Salmonella pullorum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.910 | 0 |
| 3034962 | Glucose [Mass/volume] in Capillary blood by Glucometer | LOINC | TRUE | mg/L | 0.910 | 105,889,160 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 1001596 | Salmonella sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.908 | 0 |
| 37020818 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.908 | 10,630 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 3966223 | Trichophyton eriotrephon DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 3015220 | Salmonella gallinarum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 36305153 | Scedosporium apiospermum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 0 |
| 3029438 | Yersinia pestis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 43055459 | Dabigatran [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.900 | 0 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.899 | 52,460 |
| 3013894 | Acid phosphatase tartrate resistant [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.898 | 0 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.897 | 17,080 |
| 3966334 | Trichophyton quinckeanum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.896 | 1,963,280 |
| 1091218 | Scedosporium sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 3966496 | Trichophyton concentricum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 44786918 | Dabigatran [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ug/L | 0.893 | 0 |
| 36032369 | Salmonella sp DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.892 | 5,950 |
| 1469493 | Salmonella sp DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 1259661 | Salmonella paratyphi DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 36304480 | Scedosporium prolificans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 1091817 | Yersinia enterocolitica DNA [Presence] in Specimen | LOINC | TRUE |  | 0.888 | 0 |
| 1260098 | Salmonella typhi DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.884 | 0 |
| 3965567 | Nannizzia fulva DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.881 | 0 |
| 648169 | Glucose [Measurement] in Interstitial fluid | LOINC | FALSE |  | 0.879 | 0 |
| 3009305 | Lamellar bodies [Presence] in Amniotic fluid | LOINC | TRUE |  | 0.879 | 0 |
| 36303856 | Scedosporium apiospermum DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 3051339 | Copper [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.878 | 0 |
| 3029886 | Cobalt [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.876 | 0 |
| 21493470 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.873 | 69,620 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.873 | 0 |
| 3005313 | Copper [Mass/mass] in Red Blood Cells | LOINC | TRUE | /10*6 | 0.872 | 0 |
| 3965696 | Yersinia enterocolitica DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.868 | 0 |
| 646700 | Copper [Measurement] in Red Blood Cells | LOINC | FALSE |  | 0.868 | 0 |
| 1091162 | Fungus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.868 | 0 |
| 36304195 | Scedosporium prolificans DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.867 | 0 |
| 1092052 | Cladosporium sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.866 | 0 |
| 36306190 | Scedosporium apiospermum DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.865 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.865 | 0 |
| 3965940 | Nannizzia incurvata DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.865 | 0 |
| 3033218 | Yersinia pestis DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.861 | 0 |
| 1091485 | Nakaseomyces nivariensis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.861 | 0 |
| 40762874 | Glucose [Moles/volume] in Capillary blood by Glucometer --7 AM specimen | LOINC | TRUE | mmol/L | 0.858 | 0 |
| 647347 | Glucose [Measurement] in Capillary blood | LOINC | FALSE |  | 0.857 | 0 |
| 40768055 | Sex hormone binding globulin [Moles/volume] in Serum or Plasma --pre or post XXX challenge | LOINC | TRUE | nmol/L | 0.857 | 0 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.857 | 1,380 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.856 | 0 |
| 42529218 | HIV 1+2 Ab and HIV1 p24 Ag panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.856 | 0 |
| 3020233 | Acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.856 | 8,620 |
| 36661369 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.855 | 0 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.854 | 0 |
| 36659896 | Hepatitis C virus Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.854 | 0 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.851 | 2,160 |
| 37169900 | Dabigatran mass concentration in plasma | SNOMED | TRUE |  | 0.851 | 0 |
| 647699 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag [Identifier] in Nose by Rapid immunoassay | LOINC | FALSE |  | 0.848 | 0 |
| 3030296 | Molybdenum [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.848 | 0 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.847 | 0 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.845 | 3,940 |
| 21492987 | Influenza virus A and B Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.845 | 1,550 |
| 21492663 | Yersinia enterocolitica recN gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.845 | 54,340 |
| 36305393 | Pure tone threshold audiometry panel | LOINC | TRUE |  | 0.842 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.842 | 0 |
| 36660011 | Hepatitis B virus surface Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.840 | 0 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.839 | 11,134,140 |
| 3008493 | Amino acids [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.838 | 4,900 |
| 1761861 | Pure tone bone conduction threshold audiometry panel | LOINC | TRUE |  | 0.838 | 0 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.838 | 22,960 |
| 706180 | SARS-CoV-2 (COVID-19) IgM Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.838 | 0 |
| 706181 | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.838 | 39,930 |
| 42870513 | Dabigatran [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.837 | 0 |
| 36660589 | Hepatitis B virus core Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 36031335 | HIV 1 and 2 Ab panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.835 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.835 | 18,125,380 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.833 | 3,902,940 |
| 1091681 | Glucose [Moles/volume] in Reporting Period mean Interstitial fluid by calculation | LOINC | TRUE | mmol/L | 0.832 | 0 |
| 3035250 | Fasting glucose [Mass/volume] in Capillary blood by Glucometer | LOINC | TRUE | mg/L | 0.832 | 9,060 |
| 3008771 | Zinc [Moles/volume] in Red Blood Cells | LOINC | TRUE | umol/L | 0.831 | 0 |
| 43055143 | Glucose [Moles/volume] in Blood by Automated test strip | LOINC | TRUE | mmol/L | 0.830 | 14,810 |
| 3004077 | Glucose [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.829 | 14,238,870 |
| 3036566 | Thyroxine binding globulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.828 | 0 |
| 3006889 | Leucine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.826 | 30,650 |
| 1092005 | Glucose [Mass/volume] in Venous blood by Glucometer | LOINC | TRUE | mg/L | 0.824 | 0 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 42527815 | HIV 1 and 2 Ab and HIV 1 p24 Ag panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.820 | 2,160 |
| 3040783 | Silver [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.819 | 0 |
| 36660489 | Hepatitis B virus core IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 586515 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.816 | 132,670 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.816 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.816 | 0 |
| 3020044 | Glucose [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 0.815 | 7,120 |
| 36660732 | Hepatitis B virus DNA panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 3040806 | Glucose [Moles/volume] in Nonbiological fluid | LOINC | TRUE | mmol/L | 0.815 | 0 |
| 4120298 | Capillary blood glucose measurement | SNOMED | TRUE |  | 0.815 | 2,073,500 |
| 40484003 | Measurement of immunoglobulin A in serum specimen | SNOMED | TRUE |  | 0.815 | 97,720 |
| 3007430 | Valine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.815 | 30,650 |
| 43533728 | Pathology report preliminary diagnosis [Interpretation] in Specimen | LOINC | TRUE |  | 0.815 | 716,020 |
| 3051989 | Aluminum [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.814 | 0 |
| 706176 | SARS-CoV-2 (COVID-19) Ab panel - Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.813 | 0 |
| 3965603 | Nannizzia persicolor DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.812 | 0 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.810 | 39,847,170 |
| 1091312 | Glucose [Mass/volume] in Arterial blood by Glucometer | LOINC | TRUE | mg/L | 0.810 | 0 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.809 | 0 |
| 3012124 | IgA [Presence] in Serum by Immunoelectrophoresis | LOINC | TRUE |  | 0.808 | 1,690 |
| 4049641 | Esophageal manometry | SNOMED | TRUE |  | 0.805 | 28,870 |
| 3027992 | Acid phosphatase [Enzymatic activity/volume] in Blood by Tartrate inhibited | LOINC | TRUE | U/L | 0.805 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.804 | 0 |
| 3020508 | IgA [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.802 | 8,060 |
| 3047712 | IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.802 | 9,720 |
| 3023044 | Glucose [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.801 | 0 |
| 3045975 | IgA [Presence] in Serum | LOINC | TRUE |  | 0.801 | 4,580 |
| 4091113 | Methacholine challenge | SNOMED | TRUE |  | 0.801 | 1,100 |
| 35609594 | Blood glucose concentration using glucometer | SNOMED | TRUE |  | 0.800 | 0 |
| 4234288 | Anti-IgA assay | SNOMED | TRUE |  | 0.797 | 0 |
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.797 | 67,010 |
| 3007164 | IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.797 | 4,188,400 |
| 4229991 | Interstitial fluid glucose concentration | SNOMED | TRUE |  | 0.795 | 0 |
| 44792284 | Interstitial fluid glucose level | SNOMED | TRUE |  | 0.794 | 0 |
| 40765087 | Chromosome analysis.interphase panel - Amniotic fluid by FISH | LOINC | TRUE |  | 0.794 | 0 |
| 3044990 | Acid phosphatase tartrate resistant [Presence] in Blood | LOINC | TRUE |  | 0.791 | 0 |
| 3001197 | Acid phosphatase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.790 | 10,700 |
| 36660577 | Edoxaban [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.790 | 0 |
| 3009383 | Non prostatic acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.789 | 0 |
| 3017978 | Phospholipid IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.789 | 0 |
| 3009127 | IgA [Mass/volume] in Urine by Immunoassay | LOINC | TRUE | mg/L | 0.788 | 0 |
| 3036809 | Alpha aminobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.786 | 30,650 |
| 3052863 | Phosphatidate IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.786 | 0 |
| 42528613 | Edoxaban [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ug/L | 0.786 | 0 |
| 3030793 | Esophageal manometry study | LOINC | TRUE |  | 0.785 | 0 |
| 42868681 | Estrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.784 | 0 |
| 3032376 | Amino acids panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.782 | 47,690 |
| 3024359 | Beta aminoisobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.781 | 30,640 |
| 3023550 | FEV1 --post bronchodilation | LOINC | TRUE |  | 0.780 | 163,210 |
| 3035029 | Prostatic acid phosphatase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.778 | 5,740 |
| 3025283 | Somatotropin binding protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.778 | 0 |
| 40765089 | Chromosome analysis panel - Blood by G-banded | LOINC | TRUE |  | 0.777 | 9,650 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.777 | 233,686,740 |
| 44816763 | Rivaroxaban [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.776 | 0 |
| 1989376 | Emicizumab [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.775 | 0 |
| 4064734 | Bronchial provocation test | SNOMED | TRUE |  | 0.774 | 159,060 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.774 | 0 |
| 4069408 | Basic pure tone audiometry, air and bone | SNOMED | TRUE |  | 0.774 | 0 |
| 1091202 | Proteus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.774 | 0 |
| 3010934 | Leucine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.773 | 0 |
| 37169086 | SHBG (sex hormone binding globulin) molar concentration in serum | SNOMED | TRUE |  | 0.772 | 0 |
| 40765098 | Chromosome analysis overall interpretation Qualitative | LOINC | TRUE |  | 0.772 | 5,030 |
| 3004254 | Isoleucine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.772 | 30,650 |
| 3020924 | Thyroxine binding globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.771 | 29,680 |
| 3022813 | Phenylalanine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.770 | 584,740 |
| 3017085 | Methionine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.770 | 30,640 |
| 3027261 | Acid phosphatase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.770 | 0 |
| 3011424 | Glucose [Mass/volume] in Blood by Automated test strip | LOINC | TRUE | mg/L | 0.768 | 51,329,370 |
| 3030243 | Pathologist interpretation of Specimen tests | LOINC | TRUE |  | 0.767 | 80,820 |
| 21493621 | Subtelomere analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.767 | 0 |
| 3014053 | Glucose [Mass/volume] in Blood by Test strip manual | LOINC | TRUE | mg/L | 0.766 | 7,230,540 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.766 | 59,584,140 |
| 1091760 | Bivalirudin [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.766 | 0 |
| 3053279 | X and Y chromosome [Interpretation] in Blood or Marrow by FISH--post bone marrow transplant | LOINC | TRUE |  | 0.765 | 0 |
| 42868459 | FEV1/FVC --post bronchodilation | LOINC | TRUE |  | 0.765 | 148,800 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.764 | 3,340 |
| 4218282 | Glucose measurement, plasma | SNOMED | TRUE |  | 0.763 | 359,730 |
| 37175322 | SHBG (sex hormone binding globulin) molar concentration in plasma | SNOMED | TRUE |  | 0.761 | 0 |
| 46236024 | Chromosome analysis basic associated observations panel - Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.758 | 0 |
| 4040211 | Lamellar bodies count | SNOMED | TRUE |  | 0.757 | 11,610 |
| 40765106 | Diagnostic impression [Interpretation] in Specimen Narrative | LOINC | TRUE |  | 0.757 | 115,300 |
| 42528767 | Chromosome painting analysis in Blood or Tissue by FISH | LOINC | TRUE |  | 0.757 | 0 |
| 1091968 | Nakaseomyces bracarensis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.754 | 0 |
| 40765108 | Chromosome analysis panel by FISH | LOINC | TRUE |  | 0.753 | 86,190 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.753 | 237,200 |
| 4036125 | Inhalation bronchial challenge testing | SNOMED | TRUE |  | 0.752 | 0 |
| 3022830 | FEV1 Predicted --post bronchodilation | LOINC | TRUE |  | 0.750 | 8,650 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.748 | 3,700 |
| 3037799 | Differential panel - Body fluid | LOINC | TRUE |  | 0.747 | 33,030 |
| 3966320 | B-cell lymphoma chromosome analysis in Tissue by FISH | LOINC | TRUE |  | 0.747 | 0 |
| 36305809 | Naegleria fowleri DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.746 | 0 |
| 646017 | Liver fibrosis progression [Interpretation] in Serum or Blood by Calculated by FIB4 Narrative | LOINC | FALSE |  | 0.743 | 0 |
| 42868462 | FEF 25-75% --post bronchodilation | LOINC | TRUE |  | 0.741 | 37,150 |
| 1091186 | Pichia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.740 | 0 |
| 21493125 | Total lung capacity --post bronchodilation | LOINC | TRUE |  | 0.738 | 0 |
| 21493449 | Functional residual capacity --post bronchodilation | LOINC | TRUE |  | 0.738 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.734 | 684,850 |
| 1617169 | Average glucose [Mass/volume] in Interstitial fluid during Reporting Period | LOINC | TRUE | mg/L | 0.733 | 0 |
| 4091112 | Histamine challenge | SNOMED | TRUE |  | 0.733 | 0 |
| 1617160 | Diagnostic audiology results panel | LOINC | TRUE |  | 0.733 | 0 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.731 | 2,795,540 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.730 | 0 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.729 | 0 |
| 21493445 | Residual volume --post bronchodilation | LOINC | TRUE |  | 0.728 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.727 | 0 |
| 4091727 | Air conduction pure tone audiometry, manual with ear phones | SNOMED | TRUE |  | 0.725 | 0 |
| 4091728 | Bone conduction pure tone audiometry, manual | SNOMED | TRUE |  | 0.724 | 0 |
| 36304928 | Liver fibrosis interpretation in Serum Qualitative | LOINC | TRUE |  | 0.723 | 43,080 |
| 3039150 | Biopsy [Interpretation] in Specimen Narrative | LOINC | TRUE |  | 0.722 | 76,070 |
| 3010417 | Phosphatidylglycerol [Mass/volume] in Amniotic fluid | LOINC | TRUE | mg/L | 0.721 | 0 |
| 1616467 | Auditory brainstem response panel | LOINC | TRUE |  | 0.721 | 0 |
| 40758733 | Microscopic observation [Identifier] in Endometrium by Cyto stain | LOINC | TRUE |  | 0.720 | 0 |
| 3030494 | Manual differential performed [Presence] in Blood | LOINC | TRUE |  | 0.719 | 765,700 |
| 3013585 | Phosphatidylglycerol [Units/volume] in Amniotic fluid | LOINC | TRUE |  | 0.719 | 0 |
| 3017678 | Lecithin [Units/volume] in Amniotic fluid | LOINC | TRUE |  | 0.719 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.718 | 0 |
| 3027275 | Pathology report comments [Interpretation] Narrative | LOINC | TRUE |  | 0.717 | 10,175,810 |
| 36303801 | Heart rate --post bronchodilation | LOINC | TRUE |  | 0.715 | 0 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 0.713 | 3,040 |
| 40487879 | Exercise bronchial provocation test | SNOMED | TRUE |  | 0.710 | 0 |
| 3019210 | Glucose [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.710 | 12,745,780 |
| 3021223 | Hemogram without Platelets and with Manual Differential panel - Blood | LOINC | TRUE |  | 0.707 | 142,340 |
| 44787056 | Differential panel - Cord blood | LOINC | TRUE |  | 0.704 | 0 |
| 40762868 | Phosphatidylglycerol [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.702 | 0 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.701 | 0 |
| 4071702 | Audiometric test | SNOMED | TRUE |  | 0.697 | 511,750 |
| 36203172 | Pathology report reviewed [Identifier] in Specimen | LOINC | TRUE |  | 0.697 | 0 |
| 3965407 | Pathology report additional specified observation in Specimen Narrative | LOINC | TRUE |  | 0.696 | 0 |
| 645793 | Glucose [Measurement] in Body fluid | LOINC | FALSE |  | 0.696 | 0 |
| 3035904 | Lecithin/Sphingomyelin [Ratio] in Amniotic fluid | LOINC | TRUE | 1 | 0.695 | 1,740 |
| 40758900 | Erythrocytes [#/volume] in Amniotic fluid | LOINC | TRUE | 10*9/L | 0.695 | 0 |
| 3011305 | Lecithin/Sphingomyelin [Mass Ratio] in Amniotic fluid | LOINC | TRUE |  | 0.694 | 0 |
| 2314069 | Inhalation bronchial challenge testing (not including necessary pulmonary function tests), with histamine, methacholine, or similar compounds | CPT4 | TRUE |  | 0.691 | 203,970 |
| 4202350 | Basic comprehensive audiometry testing | SNOMED | TRUE |  | 0.688 | 0 |
| 4091608 | Inhalational provocation test | SNOMED | TRUE |  | 0.688 | 0 |
| 3002240 | Glucose [Mass/volume] in Peritoneal fluid | LOINC | TRUE | mg/L | 0.678 | 20,990 |
| 4105236 | Special audiometric function test | SNOMED | TRUE |  | 0.672 | 0 |
| 44789788 | Bronchial reaction studies | SNOMED | TRUE |  | 0.666 | 0 |
| 1617632 | Background endometrium findings in Endometrial cancer specimen | LOINC | TRUE |  | 0.660 | 0 |
| 3010057 | Respiratory rate --pre inhalation therapy | LOINC | TRUE |  | 0.659 | 1,960 |
| 3041250 | Core respiratory allergens panel - Serum | LOINC | TRUE |  | 0.659 | 0 |
| 3050409 | Respiratory allergen panel, US - Cascade Pacific northwest b - Serum | LOINC | TRUE |  | 0.659 | 0 |
| 3050931 | Microscopic observation [Identifier] in Endometrium by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.658 | 0 |
| 21490514 | Intraluminal [Pressure] Esophagus | LOINC | TRUE |  | 0.651 | 0 |
| 738874 | Bronchodilatation test | OMOP Extension | TRUE |  | 0.649 | 0 |
| 3049843 | Respiratory allergen panel, US - Cascade Pacific northwest a - Serum | LOINC | TRUE |  | 0.648 | 0 |
| 36031523 | Indoor respiratory allergen IgE panel - Serum | LOINC | TRUE |  | 0.647 | 0 |
| 3049228 | Respiratory allergen panel, US - Coastal California - Serum | LOINC | TRUE |  | 0.646 | 0 |
| 1617408 | Cancer pathology panel - Endometrial cancer specimen | LOINC | TRUE |  | 0.646 | 0 |
| 3049861 | Respiratory allergen panel, US - Southern coastal California - Serum | LOINC | TRUE |  | 0.645 | 0 |
| 40768796 | Uterus Pathology biopsy report | LOINC | TRUE |  | 0.644 | 0 |
| 44509522 | Other specified bronchial reaction studies | OPCS4 | TRUE |  | 0.643 | 0 |
| 3019610 | Respiratory rate --post inhalation therapy | LOINC | TRUE |  | 0.643 | 0 |
| 3025763 | Microscopic exam [Interpretation] of Tissue fine needle aspirate by Cytology | LOINC | TRUE |  | 0.640 | 2,660 |
| 3029194 | Respiratory therapy goal Respiratory therapy | LOINC | TRUE |  | 0.635 | 0 |
| 36770053 | Cirrhosis / fibrosis | Cancer Modifier | TRUE |  | 0.634 | 0 |
| 1617591 | Cyclic hormonal phase of endometrium [Type] in Endometrial cancer specimen | LOINC | TRUE |  | 0.634 | 0 |
| 36769074 | Endometrium | Cancer Modifier | TRUE |  | 0.633 | 0 |
| 36032200 | Hepatotocellular carcinoma risk [Score] GALAD | LOINC | TRUE | 1 | 0.626 | 0 |
| 3964908 | in Blood or Tissue by FISH | LOINC | TRUE |  | 0.624 | 0 |
| 1616617 | Liver fibrosis score panel by Calculated by FIB4 | LOINC | TRUE |  | 0.622 | 0 |
| 3050935 | Chemotherapy effectiveness panel [Identifier] - Blood or Tissue | LOINC | TRUE |  | 0.621 | 0 |
| 759437 | Liver disease, analysis of 3 biomarkers (hyaluronic acid [HA], procollagen III amino terminal peptide [PIIINP], tissue inhibitor of metalloproteinase 1 [TIMP-1]), using immunoassays, utilizing serum, prognostic algorithm reported as a risk... (Deprecated) | CPT4 | TRUE |  | 0.620 | 1,660 |
| 1616554 | Liver fibrosis score in Serum Calculated by FIB4 | LOINC | TRUE | 1 | 0.618 | 10,600 |
| 21494968 | Gastrointestinal assessment [Interpretation] | LOINC | TRUE |  | 0.616 | 0 |
| 1761575 | Hepatocellular carcinoma risk [Score] by GAAD | LOINC | TRUE | 1 | 0.614 | 0 |
| 36769529 | Fibrosis Score 5-6: Severe Fibrosis or Cirrhosis | Cancer Modifier | TRUE |  | 0.614 | 0 |
| 724763 | Liver disease, analysis of 3 biomarkers (hyaluronic acid [HA], procollagen III amino terminal peptide [PIIINP], tissue inhibitor of metalloproteinase 1 [TIMP-1]), using immunoassays, utilizing serum, prognostic algorithm reported as a risk score and ri... | CPT4 | TRUE |  | 0.607 | 0 |
| 1002226 | Nonalcoholic steatohepatitis interpretation in Serum or Plasma Qualitative | LOINC | TRUE |  | 0.605 | 4,050 |
| 36676223 | NAFLD (Non-Alcoholic Fatty Liver Disease) fibrosis score | SNOMED | TRUE |  | 0.601 | 0 |
| 36032381 | Probability of developing hepatocellular carcinoma [Likelihood] | LOINC | TRUE |  | 0.599 | 0 |
| 3048223 | HER2 [Interpretation] in Tissue | LOINC | TRUE |  | 0.598 | 11,770 |
| 1260080 | Fibroblast growth factor 23 [Presence] in Tissue by FISH | LOINC | TRUE |  | 0.597 | 0 |
| 46257497 | In situ hybridization (eg, FISH), per specimen; each multiplex probe stain procedure | CPT4 | TRUE |  | 0.594 | 27,410 |
| 4321858 | Esophagus acid reflux test with intraluminal pH electrode | SNOMED | TRUE |  | 0.593 | 6,930 |
| 40487877 | 24 hour esophageal pH study | SNOMED | TRUE |  | 0.592 | 0 |
| 46257710 | In situ hybridization (eg, FISH), per specimen; each additional single probe stain procedure (List separately in addition to code for primary procedure) | CPT4 | TRUE |  | 0.588 | 307,460 |
| 3035542 | Esophagoscopy Study observation | LOINC | TRUE |  | 0.588 | 0 |
| 3041241 | Referral lab test panel | LOINC | TRUE |  | 0.585 | 2,470 |
| 4101715 | General health panel | SNOMED | TRUE |  | 0.578 | 61,285,320 |
| 36305583 | Chemotherapy infusion start and stop date and time panel | LOINC | TRUE |  | 0.574 | 0 |
| 4182854 | Kidney panel | SNOMED | TRUE |  | 0.574 | 0 |
| 3014397 | Chemotherapy Cancer | LOINC | TRUE |  | 0.572 | 0 |
| 1001510 | Busulfan area under the curve panel - Plasma | LOINC | TRUE |  | 0.568 | 0 |
| 21492166 | IGH gene rearrangements [Interpretation] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.566 | 0 |
| 45889519 | Morphometric analysis, in situ hybridization (quantitative or semi-quantitative) each probe | CPT4 | FALSE |  | 0.565 | 0 |
| 4205487 | Holter monitor test interpretation | SNOMED | TRUE |  | 0.564 | 0 |
| 3007743 | Respiratory therapy service attachment | LOINC | TRUE |  | 0.564 | 0 |
| 1552126 | Hepatology (nonalcoholic fatty liver disease [NAFLD]), semiquantitative evaluation of 28 lipid markers by liquid chromatography with tandem mass spectrometry (LC-MS/MS), serum, reported as at-risk for nonalcoholic steatohepatitis (NASH) or not NASH | CPT4 | TRUE |  | 0.564 | 0 |
| 646363 | Findings Esophagus Endoscopy | LOINC | FALSE |  | 0.563 | 0 |
| 2213273 | Molecular cytogenetics; interphase in situ hybridization, analyze 100-300 cells | CPT4 | TRUE |  | 0.562 | 519,780 |
| 3024587 | Microscopic observation [Identifier] in Tissue by Acridine orange stain | LOINC | TRUE |  | 0.562 | 0 |
| 37017257 | Anorectal manometry | SNOMED | TRUE |  | 0.558 | 177,520 |
| 3003037 | Chemotherapy treatment Cancer | LOINC | TRUE |  | 0.557 | 0 |
| 3050452 | Leukogram panel - Blood | LOINC | TRUE |  | 0.556 | 0 |
| 3965814 | Lung cancer panel | LOINC | TRUE |  | 0.556 | 0 |
| 21494480 | Alcohol intake panel | LOINC | TRUE |  | 0.555 | 0 |
| 1001921 | Liver steatosis interpretation in Serum or Plasma Qualitative | LOINC | TRUE |  | 0.554 | 0 |
| 40491485 | Transcranial Doppler ultrasound velocimetry | SNOMED | TRUE |  | 0.524 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10310 | -cv19ag2 |  |  | 204 | 179 | 100% | name | 100 |  |  |  | NEG 78% | mariPOC SARS-CoV-2, ArcDia International Ltd |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen by Rapid immunoassay |
| 10311 | -cv19ag3 |  |  | 340 | 315 | 100% | name | 100 |  |  |  | NEG 94% | mariPOC Quick Flu+ , ArcDia International Ltd |  |  |  | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Specimen by Rapid immunoassay |
| 10312 | -hematologisenpotilaandiagnoosivaiheenfish-tutkimus |  |  | 156 | 145 | 100% | name | 100 |  |  | N[28] |  |  |  |  |  | Chromosome analysis.interphase [Interpretation] in Specimen by FISH |
| 10313 | -nannizziagypseanho |  |  | 505 | 460 | 100% | name | 100 |  |  | N[33] |  |  |  |  |  | Nannizzia gypsea DNA [Presence] in Specimen by NAA with probe detection |
| 10314 | -pan-dermatofyytit,nukl |  |  | 200 | 192 | 100% | name | 100 |  |  |  | POS 52% |  |  |  |  | Dermatophyte DNA [Presence] in Specimen by NAA with probe detection |
| 10315 | -pan-dermatofyyttinho |  |  | 513 | 459 | 100% | name | 100 |  |  | N[34] | POS 4%, NEG 48% |  |  |  |  | Dermatophyte DNA [Presence] in Specimen by NAA with probe detection |
| 10316 | -scopulariopsisbrevicaulisnho |  |  | 502 | 457 | 100% | name | 100 |  |  | N[33] |  |  |  |  |  | Scopulariopsis brevicaulis DNA [Presence] in Specimen by NAA with probe detection |
| 10317 | alkoholimaksasairausriski |  |  | 19120 | 17703 | 100% | name | 100 |  |  | N[5713];A[83] |  |  |  |  |  | Alcoholic liver disease risk [Interpretation] |
| 10318 | alkoholimaksasairausriski,vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | N[3723];A[251] |  |  |  |  |  | Alcoholic liver disease risk [Interpretation] |
| 10319 | am-lamel | e9/l | e9/l | 333 | 233 | 97% | name+unit+values | 0 | [8, 13, 17, 21, 28, 34, 41, 50, 62] |  | N[51] |  | Am-Lamellaarikappaleet |  | Amniotic fluid |  | Lamellar bodies [#/volume] in Amniotic fluid |
| 10320 | b-fishhem |  |  | 134 | 118 | 100% | name | 100 |  |  |  |  | B -Hematologinen fluoresenssi in situ hybridisaatio, veri |  | Blood |  | Chromosome analysis.interphase [Interpretation] in Blood by FISH |
| 10321 | b-hematologisenpotilaanperuskaryotyypinmääritys |  |  | 194 | 189 | 100% | name | 100 |  |  | N[38] |  |  |  | Blood |  | Chromosome analysis [Interpretation] in Blood |
| 10322 | bm-fish |  |  | 986 | 736 | 95% | name | 100 |  |  | N[241] |  |  | Fluoresenssi in situ hybridisaatiotutkimus, virtsan solut | Bone marrow |  | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH |
| 10323 | bm-fishhem |  |  | 430 | 347 | 98% | name | 100 |  |  |  |  | Bm-Hematologinen fluoresenssi in situ hybridisaatio, luuydin |  | Bone marrow |  | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH |
| 10324 | brdil |  |  | 428 | 374 | 100% | name | 100 |  |  | N[139] |  | Bronkodilaatiokoe, spirometria tai PEF |  |  |  | Pulmonary function test panel --post bronchodilation |
| 10325 | docratessytostaattirutiinit1 |  |  | 231 | 61 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chemotherapy routine laboratory panel |
| 10326 | e-redcelldistributionwidth | % | % | 5372 | 2061 | 100% | name+unit+values | 0 | [12.6, 13, 13, 13.3, 13.9, 14, 14.6, 15, 16.7] | AF[,15] | N[3907];A[1465] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 10327 | eso-pai |  |  | 1065 | 953 | 100% | name | 100 |  |  |  |  | Esofaguksen ja kardian painemittaus |  |  |  | Esophageal manometry [Interpretation] |
| 10328 | hengalp |  |  | 300 | 281 | 100% | name | 100 |  |  |  |  | Hengityksen allergeenialtistus (spirometria tai PEF) |  |  |  | Bronchial provocation allergen challenge panel |
| 10329 | histamp |  |  | 356 | 353 | 100% | name | 100 |  |  |  |  | Histamiinialtistuskoe, keuhkoputket |  |  |  | Bronchial provocation histamine challenge panel |
| 10330 | ilmajohtotarv.luujohto |  |  | 1009 | 970 | 100% | name | 100 |  |  |  |  |  |  |  |  | Audiometry air and bone conduction panel |
| 10331 | ilmajohtotarv.luujohto,kuulontutkija |  |  | 316 | 308 | 100% | name | 100 |  |  |  |  |  |  |  |  | Audiometry air and bone conduction panel |
| 10332 | kohdunlimakalvonhistologinentutkimus |  |  | 287 | 268 | 100% | name | 100 |  |  |  |  |  |  |  |  | Histology [Interpretation] in Endometrium |
| 10333 | kohdunlimakalvonhistologisenmateriaalintutkimus |  |  | 363 | 274 | 100% | name | 100 |  |  | N[9];A[10] |  |  |  |  |  | Histology [Interpretation] in Endometrium |
| 10334 | kohdunlimakalvonkudosnäyte |  |  | 105 | 72 | 100% | name | 100 |  |  |  |  |  |  |  |  | Histology [Interpretation] in Endometrium |
| 10335 | konsultaatiopyyntöerikoislääkärille |  |  | 404 | 193 | 100% | name | 91.34 |  |  |  |  |  |  |  |  |  |
| 10336 | kupari,punasolun | umol/l | umol/l | 312 | 250 | 100% | name+unit+values | 0 | [8.2, 8.6, 8.9, 9.2, 9.5, 9.8, 10, 10.4, 10.9] |  | N[312] |  |  |  |  |  | Copper [Moles/volume] in Red Blood Cells |
| 10337 | maksanfibroosijakirroosiriski |  |  | 18613 | 17271 | 100% | name | 100 |  |  | N[4331];A[1466] |  |  |  |  |  | Liver fibrosis and cirrhosis risk [Interpretation] |
| 10338 | metak-p |  |  | 1734 | 1612 | 100% | name | 100 |  |  |  |  | Metakoliinialtistuskoe, keuhkoputket |  |  | Upright (standing) | Bronchial provocation methacholine challenge panel |
| 10339 | mikroskooppidiffi |  |  | 180 | 129 | 100% | name | 100 |  |  | N[39] |  |  |  |  |  | Manual differential panel - Blood |
| 10340 | neulanpistopaketti(kohde) |  |  | 180 | 79 | 100% | name | 100 |  |  | N[180] |  |  |  |  |  | HIV 1+2 and Hepatitis B and Hepatitis C panel - Serum or Plasma |
| 10341 | neulanpistopaketti(kohde)pyydäerikseenp-alat |  |  | 437 | 175 | 100% | name | 100 |  |  | N[437] |  |  |  |  |  | HIV 1+2 and Hepatitis B and Hepatitis C panel - Serum or Plasma |
| 10342 | p-dabi-ta | ug/l | ug/l | 131 | 83 | 62% | name+unit+values | 0.76 | [35, 51, 58, 66, 79, 95, 110, 144, 231] |  | N[53] |  | P-Dabigatraani, funktionaalinen konsentraatio (estovaikutus trombiiniaikaan) |  | Plasma |  | Dabigatran [Mass/volume] in Plasma by Coagulation assay |
| 10343 | p-omagluk,,potilasmittaringlukoosi |  |  | 1376 | 808 | 100% | name | 100 |  |  | N[777] |  |  |  | Plasma |  | Glucose in Plasma by Glucometer |
| 10344 | p-shbg | nmol/l | nmol/l | 791 | 465 | 51% | name+unit+values | 0 | [18, 23, 27, 30, 34, 38, 43, 51, 64] | AM[18,54] | N[17];A[160] |  |  | Sukupuolihormoneja sitova globuliini | Plasma |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 10345 | p-shbg |  |  | 771 | 423 | 49% | name+values | 4.15 | [17, 22, 26, 31, 35, 41, 47, 56, 71] | AF[32,128] AM[21,77] | A[245] |  |  | Sukupuolihormoneja sitova globuliini | Plasma |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 10346 | p-sukupuolihormonejasitovaglobuliini | nmol/l | nmol/l | 178 | 152 | 91% | name+unit+values | 0 | [16, 22, 25, 29, 34, 40, 49, 63, 81] | AM[18,54] | N[93];A[56] |  |  |  | Plasma |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 10347 | potilasmittaringlukoosi,ihopisto | mmol/l | mmol/l | 807 | 517 | 52% | name+unit+values | 0 | [5.9, 6.3, 6.8, 7.2, 7.5, 7.8, 8.3, 8.8, 9.7] |  | N[443] |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood by Glucometer |
| 10348 | potilasmittaringlukoosi,ihopisto |  |  | 739 | 572 | 48% | name | 100 |  |  | N[309] |  |  |  |  |  | Glucose in Capillary blood by Glucometer |
| 10349 | potilasmittaringlukoosi,sensori | mmol/l | mmol/l | 277 | 143 | 30% | name+unit+values | 0 | [5.6, 6.6, 7.3, 7.8, 8.7, 9.5, 10.4, 11.9, 13.7] |  | N[75] |  |  |  |  |  | Glucose [Moles/volume] in Interstitial fluid |
| 10350 | potilasmittaringlukoosi,sensori |  |  | 654 | 528 | 70% | name | 100 |  |  | N[276] |  |  |  |  |  | Glucose in Interstitial fluid |
| 10351 | pt-brdil |  |  | 1175 | 846 | 100% | name | 100 |  |  | N[186] |  |  | Bronkodilaatiokoe, spirometria tai PEF | Patient |  | Pulmonary function test panel --post bronchodilation |
| 10352 | pt-konsultaatiopyyntökliinikolta,valmisnäyte |  |  | 137 | 116 | 100% | name | 100 |  |  | A[95] |  |  |  | Patient |  | Pathology consultation [Interpretation] in Specimen |
| 10353 | pt-magneettistimulaatiohoito |  |  | 156 | 61 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Transcranial magnetic stimulation |
| 10354 | pt-vaativainhalaatiohoito |  |  | 116 | 12 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Inhalation therapy |
| 10355 | redcelldistributionwidth | % | % | 3647 | 3268 | 99% | name+unit+values | 0 | [12, 12, 13, 13, 13, 13, 13, 14, 14] | AF[,15] AM[,14] | N[3311] |  |  |  |  |  | Erythrocyte distribution width [Ratio] |
| 10356 | s-haaraketjuistenaminohappojen(leusiini+isole | mmol/l | mmol/l | 266 | 244 | 100% | name+unit+values | 0 | [0.331, 0.352, 0.371, 0.391, 0.409, 0.429, 0.451, 0.491, 0.553] |  |  |  |  |  | Serum |  | Branched chain amino acids [Moles/volume] in Serum or Plasma |
| 10357 | s-hfostr | u/l | u/l | 948 | 352 | 97% | name+unit+values | 0.11 | [1.48, 1.7, 1.9, 2.1, 2.3, 2.51, 2.9, 3.4, 4.2] |  | N[148];A[24];L[10];H[25] |  | S -Hapan fosfataasi, tartraattiresistentti 5b |  | Serum |  | Acid phosphatase.tartrate resistant 5b [Enzymatic activity/volume] in Serum or Plasma |
| 10358 | s-neulanpisto,altistunut |  |  | 598 | 379 | 100% | name | 100 |  |  | N[432] |  |  |  | Serum |  | HIV 1+2 and Hepatitis B and Hepatitis C panel - Serum or Plasma |
| 10359 | s-shbg | nmol/l | nmol/l | 33706 | 18032 | 98% | name+unit+values | 0 | [17, 21, 25, 29, 33, 38, 44, 52, 65] | AF[26,128] AM[18,71] | N[10671];A[2163];L[1893];LL[16];H[1414] |  | S -Sukupuolihormoneja sitova globuliini |  | Serum |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 10360 | s-shbg |  |  | 755 | 542 | 2% | name | 100 |  | AM[11,48] | N[12];L[7] |  | S -Sukupuolihormoneja sitova globuliini |  | Serum |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 10361 | s-sukupuolihormonejasitovaglobuliini | nmol/l | nmol/l | 569 | 377 | 90% | name+unit+values | 0 | [16, 21, 26, 30, 33, 37, 43, 50, 65] | AF[26,110] AM[15,48] | N[280];A[37];L[18];H[55] |  |  |  | Serum |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 10362 | salmonellaakteerinho |  |  | 578 | 556 | 100% | name | 100 |  |  | A[9] | NEG 97% |  |  |  |  | Salmonella sp DNA [Presence] in Specimen by NAA with probe detection |
| 10363 | seeruminkokonais-iga-pitoisuusphadiaprimella |  |  | 3030 | 2847 | 100% | name | 100 |  |  | N[1087] |  |  |  |  |  | IgA in Serum by Immunoassay |
| 10364 | seeruminkokonaisiga-pitoisuusphadiaprimella |  |  | 120 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | IgA in Serum by Immunoassay |
| 10365 | sukupuolihormonejasitovaglobuliini | nmol/l | nmol/l | 179 | 109 | 100% | name+unit+values | 0 | [16, 22, 26, 30, 35, 38, 45, 50, 60] | AM[14,71] | N[165];A[14] |  |  |  |  |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 10366 | ts-fish |  |  | 339 | 319 | 98% | name | 100 |  |  | N[60] |  |  | Fluoresenssi in situ hybridisaatiotutkimus, virtsan solut | Tissue |  | Chromosome analysis.interphase [Interpretation] in Tissue by FISH |
| 10367 | ts-kohdunlimakalvonhistologisenmateriaalintutkimus |  |  | 320 | 251 | 100% | name | 100 |  |  | N[37] |  |  |  | Tissue |  | Histology [Interpretation] in Endometrium |
| 10368 | ts-pad-ish |  |  | 3756 | 3047 | 100% | name | 100 |  |  | N[195];A[17];AA[258] |  | Ts-Kudosnäyte, in situ-hybridisaatiotutkimus |  | Tissue | In situ hybridization | In situ hybridization [Interpretation] in Tissue |
| 10369 | ts-padendo | form | form | 1320 | 1064 | 9% | name+unit | 100 |  |  |  |  | Ts-Kohdun limakalvon histologisen materiaalin tutkimus |  | Tissue |  | Histology [Interpretation] in Endometrium |
| 10370 | ts-padendo |  |  | 12727 | 10353 | 91% | name | 100 |  |  | N[2139];A[21];AA[143] |  | Ts-Kohdun limakalvon histologisen materiaalin tutkimus |  | Tissue |  | Histology [Interpretation] in Endometrium |
| 10371 | yersiniabakteerinho |  |  | 579 | 557 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | Yersinia sp DNA [Presence] in Specimen by NAA with probe detection |

