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
Here is group 162.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3032207 | Adenovirus DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 1.000 | 22,580 |
| 3036522 | Adenovirus DNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 1.000 | 5,040 |
| 3041623 | Adenovirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 722,170 |
| 36304745 | Adenovirus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,220 |
| 37020445 | Astrovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,360 |
| 647461 | Rotavirus RNA [Presence] in Stool by NAA with probe detection | LOINC | FALSE |  | 1.000 | 0 |
| 3008909 | Norovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,530 |
| 3002433 | Enterovirus RNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 5,000 |
| 3016881 | Enterovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 28,480 |
| 40765161 | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 59,790 |
| 40759867 | Norovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 4,160 |
| 3025023 | Rhinovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 139,720 |
| 3044254 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 666,060 |
| 36204305 | Parechovirus A RNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.993 | 0 |
| 37020058 | Rotavirus A RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.987 | 0 |
| 3005156 | Respiratory syncytial virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.984 | 59,790 |
| 3015822 | Parvovirus B19 DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.980 | 2,590 |
| 40769383 | Adenovirus DNA [Log #/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.976 | 3,920 |
| 21493360 | Enterovirus RNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.975 | 8,850 |
| 3009161 | Rotavirus dsRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.973 | 75,520 |
| 3966123 | Rotavirus B RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.971 | 0 |
| 648689 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.970 | 0 |
| 1469975 | Adenovirus DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.969 | 0 |
| 645310 | Adenovirus DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.969 | 0 |
| 1002451 | Enterovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.969 | 0 |
| 37021152 | Respiratory syncytial virus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 1,529,540 |
| 649474 | Adenovirus DNA [log units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | FALSE |  | 0.964 | 0 |
| 21493359 | Parechovirus A RNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.964 | 8,850 |
| 3000108 | Respiratory syncytial virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 59,780 |
| 3965728 | Rotavirus C RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 37019747 | Rhinovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 1091042 | Respiratory syncytial virus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 36203323 | Respiratory syncytial virus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 263,600 |
| 36203958 | Adenovirus E(4) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 21493480 | Rotavirus A RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.959 | 159,770 |
| 1176171 | Respiratory syncytial virus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 36031829 | Adenovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 37021247 | Adenovirus 40+41 DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.955 | 10,430 |
| 3028979 | Adenovirus DNA [#/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.953 | 1,030 |
| 3032435 | Parvovirus B19 DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 37020003 | Rhinovirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 42869862 | Sapovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 87,490 |
| 36303484 | Enterovirus G RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 0 |
| 36305655 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 19,790 |
| 1091557 | Rhinovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 42868428 | Astrovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 87,490 |
| 3965131 | Sapovirus genogroup V RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 3965617 | Respiratory syncytial virus A RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3041890 | Norovirus RNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.948 | 0 |
| 37020093 | Adenovirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 1091683 | Adenovirus DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 1091048 | Respiratory syncytial virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 40765591 | Rotavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 88,320 |
| 36204249 | Human bocavirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 36032114 | Adenovirus DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 1,270 |
| 40769385 | Adenovirus DNA [Log #/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.940 | 0 |
| 46236735 | Rhinovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.940 | 6,100 |
| 706170 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 4,132,310 |
| 40765593 | Enterovirus 71 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 40758035 | Norovirus genogroup I RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.939 | 10,430 |
| 36203953 | Adenovirus B(21) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 3040684 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 721,700 |
| 1092357 | Rhinovirus RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 3032682 | Adenovirus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.938 | 30,470 |
| 1092440 | Enterovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 42869457 | Rotavirus RNA [Identifier] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.937 | 3,530 |
| 37021047 | Adenovirus B+E DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 40758036 | Norovirus genogroup II RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.937 | 10,430 |
| 1469496 | Human bocavirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 36203959 | Adenovirus B(3) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1259587 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1092055 | Human bocavirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 40769381 | Adenovirus DNA [#/volume] (viral load) in Body fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.936 | 0 |
| 36303776 | Human bocavirus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36203755 | Adenovirus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.934 | 2,690 |
| 3031852 | SARS coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 109,410 |
| 3009121 | Parvovirus B19 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 3,060 |
| 1616677 | Norovirus genogroup I RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 37019702 | Norovirus genogroup I+II RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 3014083 | Enterovirus RNA [Presence] in Cerebral spinal fluid by Probe | LOINC | TRUE |  | 0.931 | 0 |
| 21493477 | Adenovirus 40+41 DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.930 | 69,620 |
| 3964934 | Sapovirus genogroups I+II+IV RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 36204411 | Rotavirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.929 | 10,360 |
| 3033255 | Adenovirus DNA [#/volume] (viral load) in Tissue by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.929 | 0 |
| 3042596 | Human coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 1,730 |
| 46235751 | Enterovirus D68 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 1175203 | Rhinovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 1616915 | Norovirus genogroup II RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 37020086 | Enterovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 3023950 | Parvovirus B19 RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 40763482 | Norovirus RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 40766755 | Adenovirus DNA [Log #/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.926 | 4,360 |
| 1175359 | Enterovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 40763328 | Rotavirus RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.925 | 1,370 |
| 723472 | SARS-related coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 3040406 | Rhinovirus RNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.923 | 43,060 |
| 37020957 | Sapovirus genogroups I+II+IV+V RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 1176001 | Norovirus RNA [Presence] in Vomitus by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 1176234 | Enterovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 3031302 | Enterovirus RNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 3023352 | Astrovirus RNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 21493479 | Norovirus genogroup I+II RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.919 | 69,620 |
| 649026 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.919 | 0 |
| 3029274 | Parvovirus B19 DNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 40765200 | Enterovirus RNA [#/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.913 | 0 |
| 649402 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.913 | 0 |
| 1091185 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 21493555 | Adenovirus 40+41 fiber protein gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 21493481 | Sapovirus genogroups I+II+IV+V RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.910 | 69,620 |
| 36203756 | Adenovirus DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 37021321 | Human bocavirus 1+2+3 DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 46235156 | Parvovirus B19 DNA [Presence] in Plasma from Donor by NAA with probe detection | LOINC | TRUE |  | 0.909 | 0 |
| 3028977 | Parvovirus B19 DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 36305547 | Enterovirus RNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 3025310 | Parvovirus B19 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 0 |
| 46235749 | Adenovirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.901 | 33,360 |
| 21493478 | Astrovirus subtypes 1-8 RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.900 | 69,620 |
| 36203754 | Adenovirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 44787063 | Parvovirus B19 DNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.899 | 0 |
| 3031287 | JC virus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.896 | 0 |
| 3029559 | Parvovirus B19 DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.894 | 11,890 |
| 1092159 | Adenovirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 36660358 | Enterovirus RNA [Presence] in Amniotic fluid by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 40763579 | Parechovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 21492666 | Norovirus genogroup I+II orf1-orf2 junction region [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.892 | 7,540 |
| 36204304 | Parechovirus A RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 3043396 | SARS coronavirus Urbani RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3041258 | Parechovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3032390 | JC virus DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.890 | 0 |
| 36304443 | Parechovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 36304215 | Adenovirus DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.886 | 16,821,960 |
| 3035468 | Enterovirus RNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 36304988 | Human coronavirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.885 | 0 |
| 46235753 | Enterovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.884 | 0 |
| 706173 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 706175 | SARS-CoV-2 (COVID-19) N gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.880 | 10,470 |
| 36304665 | Parechovirus RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 1175348 | Hepatitis A virus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 3032962 | Cytomegalovirus DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.879 | 13,260 |
| 1092086 | Parechovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 1092075 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 3033230 | Cytomegalovirus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.871 | 237,200 |
| 3050099 | BK virus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.870 | 42,540 |
| 3031613 | Papova virus SV 40 DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.870 | 0 |
| 3034629 | BK virus DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*6/L | 0.870 | 23,960 |
| 3032179 | Herpes virus 6 DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.868 | 0 |
| 3049223 | Adenovirus DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.868 | 1,840 |
| 3030415 | Papova virus SV 40 DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.866 | 0 |
| 3028958 | Herpes virus 8 DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.865 | 0 |
| 3047596 | Herpes virus 6 DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.859 | 56,160 |
| 1761690 | JC virus DNA [Log #/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.858 | 0 |
| 3030407 | Herpes virus 8 DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.855 | 0 |
| 3965572 | JC virus DNA [Units/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 3028937 | Parvovirus B19 DNA [#/volume] (viral load) in Urine by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.853 | 0 |
| 3033278 | JC virus DNA [#/volume] (viral load) in Blood by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.844 | 0 |
| 3029227 | Varicella zoster virus DNA [#/volume] (viral load) in Specimen by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.842 | 17,420 |
| 3032185 | JC virus DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.841 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7185 | -adennho |  |  | 20754 | 12765 | 100% | name | 100 |  |  | N[1272];A[118] | POS <1%, NEG 91% | -Adenovirus, nukleiinihappo (kval) |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 7186 | -adenovirus,nukleiinihappo(kval) |  |  | 348 | 279 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 7187 | -bokanho |  |  | 13458 | 8002 | 100% | name | 100 |  |  | N[796];A[36] | POS <1%, NEG 88% | -Bokavirus, nukleiinihappo (kval) |  |  |  | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection |
| 7188 | -evirnho |  |  | 8177 | 4846 | 100% | name | 100 |  |  | N[824];A[29] | POS <1%, NEG 97% | -Enterovirus, nukleiinihappo (kval) |  |  |  | Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7189 | -koronavirus,nukleiinihappo(kval) |  |  | 346 | 278 | 100% | name | 100 |  |  | A[9] | NEG 97% |  |  |  |  | Coronavirus RNA [Presence] in Specimen by NAA with probe detection |
| 7190 | -piconho |  |  | 5740 | 3838 | 100% | name | 100 |  |  | N[24];A[26] | POS 6%, NEG 68% | -Pikornavirus, nukleiinihappo (kval) |  |  |  | Picornavirus RNA [Presence] in Specimen by NAA with probe detection |
| 7191 | -polyomavirus,nukleiinihappo(kvant) |  |  | 293 | 88 | 100% | name | 100 |  |  | N[58] |  |  |  |  |  | Polyomavirus DNA [#/volume] (viral load) in Specimen by NAA with probe detection |
| 7192 | -povnh |  |  | 1656 | 360 | 94% | name | 100 |  |  | A[73] | POS 7%, NEG 16% |  |  |  |  | Polyomavirus DNA [#/volume] (viral load) in Specimen by NAA with probe detection |
| 7193 | -rinonho |  |  | 7670 | 4441 | 100% | name | 100 |  |  | N[792];A[573] | POS 9%, NEG 90% | -Rinovirus, nukleiinihappo (kval) |  |  |  | Rhinovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7194 | -rsvnho |  |  | 108524 | 58232 | 100% | name | 100 |  |  | N[30459];A[1737] | POS 2%, NEG 94% | -RS-virus, nukleiinihappo (kval) |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 7195 | adennho |  |  | 772 | 643 | 100% | name | 100 |  |  |  | NEG 98% |  | -Adenovirus, nukleiinihappo (kval); Adenovirus, nukleiinihappo (kval) |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 7196 | adenovirus,nukeliinihappo(kval) |  |  | 407 | 332 | 100% | name | 100 |  |  |  | NEG 33% |  |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 7197 | adenovirus,nukleiinihappo(kv |  |  | 632 | 509 | 100% | name | 100 |  |  |  | POS 1%, NEG 93% |  |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 7198 | adenovirus,nukleiinihappo(kval) |  |  | 644 | 546 | 100% | name | 100 |  |  | N[7] | POS 1%, NEG 84% |  |  |  |  | Adenovirus DNA [Presence] in Specimen by NAA with probe detection |
| 7199 | bokanho |  |  | 224 | 210 | 100% | name | 100 |  |  |  |  |  | -Bokavirus, nukleiinihappo (kval) |  |  | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection |
| 7200 | bokavirus,nukleiinihappo(kva |  |  | 139 | 127 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection |
| 7201 | bokavirus,nukleiinihappo(kval) |  |  | 470 | 420 | 100% | name | 100 |  |  |  | NEG 72% |  |  |  |  | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection |
| 7202 | evirnho |  |  | 315 | 296 | 100% | name | 100 |  |  |  |  |  | -Enterovirus, nukleiinihappo (kval); Enterovirus, nukleiinihappo (kval) |  |  | Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7203 | f-adennho |  |  | 2795 | 2106 | 100% | name | 100 |  |  | N[30];A[6] | POS <1%, NEG 97% | F -Adenovirus, nukleiinihappo (kval) |  | Feces |  | Adenovirus DNA [Presence] in Stool by NAA with probe detection |
| 7204 | f-adenovirus,nukleiinihappo(kval) |  |  | 1258 | 958 | 100% | name | 100 |  |  | N[20] | NEG 98% |  |  | Feces |  | Adenovirus DNA [Presence] in Stool by NAA with probe detection |
| 7205 | f-astrnho |  |  | 5450 | 3624 | 100% | name | 100 |  |  | N[98];A[19] | POS <1%, NEG 98% | F -Astrovirus, nukleiinihappo (kval) |  | Feces |  | Astrovirus RNA [Presence] in Stool by NAA with probe detection |
| 7206 | f-astrovirus,nukleiinihappo(kval) |  |  | 155 | 122 | 100% | name | 100 |  |  | N[12] |  |  |  | Feces |  | Astrovirus RNA [Presence] in Stool by NAA with probe detection |
| 7207 | f-noronho |  |  | 18665 | 14272 | 100% | name | 100 |  |  | N[2265];A[1350] | POS 12%, NEG 75% | F -Norovirus, nukleiinihappo (kval) |  | Feces |  | Norovirus RNA [Presence] in Stool by NAA with probe detection |
| 7208 | f-norovirus,nukleiinihappo(kval) |  |  | 3050 | 2298 | 100% | name | 100 |  |  | N[72];A[351] | POS 8%, NEG 75% |  |  | Feces |  | Norovirus RNA [Presence] in Stool by NAA with probe detection |
| 7209 | f-rotanho |  |  | 5610 | 4069 | 100% | name | 100 |  |  | N[68];A[48] | POS 1%, NEG 97% | F -Rotavirus, nukleiinihappo (kval) |  | Feces |  | Rotavirus RNA [Presence] in Stool by NAA with probe detection |
| 7210 | f-rotavirus,nukleiinihappo(kval) |  |  | 1258 | 955 | 100% | name | 100 |  |  | N[15];A[11] | POS <1%, NEG 97% |  |  | Feces |  | Rotavirus RNA [Presence] in Stool by NAA with probe detection |
| 7211 | f-saponho |  |  | 5558 | 4026 | 100% | name | 100 |  |  | N[67];A[43] | POS <1%, NEG 97% | F -Sapovirus, nukleiinihappo (kval) |  | Feces |  | Sapovirus RNA [Presence] in Stool by NAA with probe detection |
| 7212 | f-sapovirus,nukleiinihappo(kval) |  |  | 1256 | 955 | 100% | name | 100 |  |  | N[16] | NEG 98% |  |  | Feces |  | Sapovirus RNA [Presence] in Stool by NAA with probe detection |
| 7213 | koronavirus,nukleiinihappo(kval) |  |  | 457 | 399 | 100% | name | 100 |  |  | A[7] | POS 2%, NEG 78% |  |  |  |  | Coronavirus RNA [Presence] in Specimen by NAA with probe detection |
| 7214 | li-evirnho |  |  | 1369 | 1211 | 100% | name | 100 |  |  | N[59] | POS <1%, NEG 98% | Li-Enterovirus, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Enterovirus RNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7215 | li-parenho |  |  | 1191 | 1038 | 100% | name | 100 |  |  | N[6] | NEG 99% | Li-Parechovirus, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Parechovirus RNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7216 | norovirus,nukleiinihappo(kval) |  |  | 375 | 303 | 100% | name | 100 |  |  | A[44] | POS 4%, NEG 71% |  |  |  |  | Norovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7217 | p-adennh |  |  | 205 | 39 | 100% | name | 100 |  |  | N[113] | BELOW 92% | P -Adenovirus, nukleiinihappo (kvant) |  | Plasma |  | Adenovirus DNA [#/volume] (viral load) in Serum or Plasma by NAA with probe detection |
| 7218 | p-adennho |  |  | 234 | 70 | 100% | name | 100 |  |  | N[39] |  | P -Adenovirus, nukleiinihappo (kval) |  | Plasma |  | Adenovirus DNA [Presence] in Serum or Plasma by NAA with probe detection |
| 7219 | pikornavirus,nukleiinihappo(kval) |  |  | 502 | 422 | 100% | name | 100 |  |  | A[26] | POS 6%, NEG 75% |  |  |  |  | Picornavirus RNA [Presence] in Specimen by NAA with probe detection |
| 7220 | polyomavirus,nukleiinihappo(kvant) |  |  | 307 | 37 | 100% | name | 100 |  |  |  |  |  |  |  |  | Polyomavirus DNA [#/volume] (viral load) in Specimen by NAA with probe detection |
| 7221 | povnh |  |  | 1238 | 240 | 100% | name | 100 |  |  | A[224] | POS 12%, NEG 32% |  | Polyoomavirus, nukleiinihappo (kvant) |  |  | Polyomavirus DNA [#/volume] (viral load) in Specimen by NAA with probe detection |
| 7222 | rinonho |  |  | 248 | 233 | 100% | name | 100 |  |  | A[25] | NEG 88% |  | Rinovirus, nukleiinihappo (kval); -Rinovirus, nukleiinihappo (kval) |  |  | Rhinovirus RNA [Presence] in Specimen by NAA with probe detection |
| 7223 | rsvnho |  |  | 30325 | 16002 | 100% | name | 100 |  |  | A[367] | POS 2%, NEG 98% |  | -RS-virus, nukleiinihappo (kval) |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 7224 | s-parvnho |  |  | 223 | 199 | 100% | name | 100 |  |  | N[54] | POS 7%, NEG 83% | S -Parvovirus, nukleiinihappo (kval) |  | Serum |  | Parvovirus B19 DNA [Presence] in Serum or Plasma by NAA with probe detection |
| 7225 | u-povnh |  |  | 1014 | 227 | 100% | name | 100 |  |  | N[336] |  | U -Polyoomavirus, nukleiinihappo (kvant) |  | Urine |  | Polyomavirus DNA [#/volume] (viral load) in Urine by NAA with probe detection |

