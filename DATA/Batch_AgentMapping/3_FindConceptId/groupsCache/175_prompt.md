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
Here is group 175.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 36304745 | Adenovirus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,220 |
| 37020445 | Astrovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,360 |
| 42868763 | Blastocystis hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 37020300 | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1616599 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3037875 | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 49,960 |
| 3012477 | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 171,820 |
| 42868766 | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,340 |
| 42868426 | Gardnerella vaginalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 105,220 |
| 37019628 | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3965975 | Dermatophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.992 | 0 |
| 1469897 | Bordetella parapertussis DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.977 | 0 |
| 21493474 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.976 | 69,620 |
| 1469600 | Bordetella pertussis DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 0 |
| 21493475 | Entamoeba histolytica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.971 | 69,620 |
| 21492659 | Gastrointestinal pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.967 | 72,560 |
| 44816533 | Bacterial vaginosis DNA panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.963 | 2,620 |
| 37021229 | Gastrointestinal viral pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 37019602 | Bordetella parapertussis DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 1,450 |
| 37021247 | Adenovirus 40+41 DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.955 | 10,430 |
| 1259863 | Entamoeba hartmanni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 37021179 | Bordetella parapertussis DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 37021149 | Gastrointestinal parasitic pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 1092353 | Enteric parasite panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 42869862 | Sapovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 87,490 |
| 37020862 | Bordetella pertussis DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 1,440 |
| 40766162 | Bordetella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 6,000 |
| 1469941 | Gardnerella vaginalis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3034972 | Bordetella parapertussis DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.951 | 996,720 |
| 37020160 | Bordetella pertussis DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 0 |
| 42868428 | Astrovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 87,490 |
| 3965131 | Sapovirus genogroup V RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 1091764 | Bordetella parapertussis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 36659767 | Bordetella pertussis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 1259851 | Entamoeba coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3036500 | Entamoeba histolytica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 57,840 |
| 37021002 | Bordetella parapertussis DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 3047117 | Bordetella pertussis DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.942 | 691,100 |
| 3029077 | Cyclospora cayetanensis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 78,300 |
| 37020168 | Bordetella pertussis DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 21493477 | Adenovirus 40+41 DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.930 | 69,620 |
| 3964934 | Sapovirus genogroups I+II+IV RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3965492 | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 21493563 | Entamoeba histolytica 18S rRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.929 | 28,780 |
| 1469632 | Gardnerella vaginalis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 42870570 | Bacterial vaginosis DNA and score panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 37020957 | Sapovirus genogroups I+II+IV+V RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 3023352 | Astrovirus RNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 37020039 | Entamoeba histolytica DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 1469602 | Gardnerella vaginalis DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.919 | 0 |
| 3041623 | Adenovirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 722,170 |
| 3965727 | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 3965321 | Trichophyton mentagrophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 3964938 | Trichophyton interdigitale DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 36305771 | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.911 | 3,220 |
| 21493555 | Adenovirus 40+41 fiber protein gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 21493481 | Sapovirus genogroups I+II+IV+V RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.910 | 69,620 |
| 1091854 | Cyclospora cayetanensis DNA [Presence] in Stool | LOINC | TRUE |  | 0.910 | 0 |
| 36203756 | Adenovirus DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 21493361 | Gastrointestinal pathogens DNA and RNA panel - Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.905 | 2,480 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 3966223 | Trichophyton eriotrephon DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 3008909 | Norovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.902 | 87,530 |
| 46235749 | Adenovirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.901 | 33,360 |
| 645310 | Adenovirus DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.900 | 0 |
| 21493478 | Astrovirus subtypes 1-8 RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.900 | 69,620 |
| 36203754 | Adenovirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 3034012 | Cyclospora papionis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 37019758 | Vaginal pathogens panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 3966334 | Trichophyton quinckeanum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 37020228 | Gardnerella vaginalis DNA [Presence] in Vaginal fluid by Probe | LOINC | TRUE |  | 0.896 | 164,300 |
| 1091245 | Enteric bacteria panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 3035296 | Cyclospora colobi DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 1092159 | Adenovirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 3966496 | Trichophyton concentricum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 3034348 | Cyclospora carcopitheci DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 1469606 | Gardnerella vaginalis DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 40757276 | Bacterial vaginosis and vaginitis DNA panel - Vaginal fluid by Probe with signal amplification | LOINC | TRUE |  | 0.890 | 18,320 |
| 36304443 | Parechovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 1092191 | Enteric pathogen panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.889 | 0 |
| 21493473 | Cryptosporidium sp DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.889 | 69,620 |
| 1092180 | Entamoeba histolytica DNA [Presence] in Stool | LOINC | TRUE |  | 0.889 | 0 |
| 1616730 | Entamoeba moshkovskii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 37020058 | Rotavirus A RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 647461 | Rotavirus RNA [Presence] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.883 | 0 |
| 36305477 | Microsporidia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 3051969 | Bacterial vaginosis and vaginitis rRNA panel - Vaginal fluid by Probe | LOINC | TRUE |  | 0.882 | 8,170 |
| 1175348 | Hepatitis A virus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 21492668 | Gastrointestinal pathogens identified in Stool by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 40757274 | Gardnerella vaginalis DNA [Presence] in Vaginal fluid by Probe with signal amplification | LOINC | TRUE |  | 0.872 | 96,040 |
| 3009161 | Rotavirus dsRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.872 | 75,520 |
| 1175359 | Enterovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.871 | 0 |
| 36305767 | Norovirus genogroups I and II RNA panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 37020278 | Cryptosporidium parvum+hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.868 | 0 |
| 37020937 | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.867 | 0 |
| 42868427 | Trichomonas vaginalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.862 | 144,770 |
| 44816566 | Gardnerella vaginalis DNA [Log #/volume] in Vaginal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.858 | 161,600 |
| 37020939 | Streptococcus agalactiae DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.858 | 0 |
| 1175392 | Giardia sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.857 | 0 |
| 36303358 | Gastrointestinal pathogens identified in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.847 | 0 |
| 42870563 | Bacterial vaginosis score in Vaginal fluid Qualitative by NAA with probe detection | LOINC | TRUE |  | 0.846 | 124,210 |
| 42868638 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.836 | 0 |
| 42529411 | Gastrointestinal pathogens panel - Stool by Culture | LOINC | TRUE |  | 0.826 | 0 |
| 42870565 | Bacterial vaginosis associated bacterium 2 DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.820 | 586,020 |
| 1091701 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Vagina by NAA with probe detection | LOINC | TRUE |  | 0.813 | 0 |
| 43055108 | Candida sp 6 panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.807 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7618 | -bopenho |  |  | 13165 | 9384 | 100% | name | 100 |  |  | N[194];A[36] | POS <1%, NEG 80% | -Bordetella pertussis, nukleiinihappo (kval) |  |  |  | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7619 | -bordetellaparapertussis,nukleiinihappo |  |  | 785 | 596 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7620 | -bordetellapertussis,nukleiinihappo(kval) |  |  | 495 | 412 | 100% | name | 100 |  |  | N[12];A[10] | NEG 63% |  |  |  |  | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7621 | -bordetellapertussis,nukleiinihappo(kval),osatutkimus |  |  | 343 | 275 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7622 | -dermatofyytti(silsasieni),nukleiinihappo |  |  | 137 | 115 | 100% | name | 100 |  |  | N[21] |  |  |  |  |  | Dermatophyte DNA [Presence] in Specimen by NAA with probe detection |
| 7623 | -gardnerellavaginalis,nukleiinihappo |  |  | 270 | 241 | 100% | name | 100 |  |  | N[140];A[130] | NEG 52% |  |  |  |  | Gardnerella vaginalis DNA [Presence] in Specimen by NAA with probe detection |
| 7624 | bakteerivaginoosi,nukleiinihappo |  |  | 131 | 120 | 100% | name | 100 |  |  | N[122] |  |  |  |  |  | Bacterial vaginosis panel - Vaginal fluid by NAA with probe detection |
| 7625 | blastocystishominis,nukleiinihappo |  |  | 508 | 448 | 100% | name | 100 |  |  | N[241];A[63] | POS 11%, NEG 78% |  |  |  |  | Blastocystis hominis DNA [Presence] in Stool by NAA with probe detection |
| 7626 | bopenho |  |  | 608 | 495 | 100% | name | 100 |  |  |  |  |  | -Bordetella pertussis, nukleiinihappo (kval) |  |  | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7627 | bordetellaparapertussis,nukleiinihappo(kval) |  |  | 549 | 462 | 100% | name | 100 |  |  | N[42] | NEG 98% |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7628 | bordetellaparapertussis,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7629 | bordetellaparapertussisnukle |  |  | 652 | 519 | 100% | name | 100 |  |  |  | NEG 74% |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7630 | bordetellaparapertussisnukleiinihappo(kval) |  |  | 617 | 481 | 100% | name | 100 |  |  |  | NEG 35% |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7631 | bordetellapertussis,nukleiin |  |  | 139 | 127 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7632 | bordetellapertussis,nukleiinihaponos.,osatutk.8358 |  |  | 109 | 91 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7633 | bordetellapertussis,nukleiinihaponosoit.(kval) |  |  | 416 | 331 | 100% | name | 100 |  |  |  | NEG 35% |  |  |  |  | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7634 | bordetellapertussis,nukleiinihappo,(kval) |  |  | 379 | 337 | 100% | name | 100 |  |  |  | NEG 77% |  |  |  |  | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7635 | bordetellapertussis,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection |
| 7636 | cyclosporacayetanensis,nukleiinihappo |  |  | 508 | 448 | 100% | name | 100 |  |  | N[304] |  |  |  |  |  | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection |
| 7637 | cyclosporacayetanensis,nukleiinihappo(kval)osatutk.8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection |
| 7638 | dientamoebafragilis,nukleiinihappo |  |  | 508 | 448 | 100% | name | 100 |  |  | N[264];A[40] | POS 7%, NEG 85% |  |  |  |  | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection |
| 7639 | dientamoebafragilis,nukleiinihappo-osoitus |  |  | 149 | 132 | 100% | name | 100 |  |  | N[13];A[7] | NEG 94% |  |  |  |  | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection |
| 7640 | dientamoebafragilisnukleiinihappo(kval) |  |  | 131 | 114 | 100% | name | 100 |  |  | N[19];A[8] | POS 7%, NEG 73% |  |  |  |  | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection |
| 7641 | entamoebahistolytica,nukleiinihappo |  |  | 508 | 448 | 100% | name | 100 |  |  | N[304] |  |  |  |  |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 7642 | entamoebahistolytica,nukleiinihappo-osoitus |  |  | 149 | 132 | 100% | name | 100 |  |  | N[14] |  |  |  |  |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 7643 | entamoebahistolyticanukl.haponos.osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 7644 | entamoebahistolyticanukleiinihappo(kval) |  |  | 129 | 114 | 100% | name | 100 |  |  | N[19] | NEG 82% |  |  |  |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 7645 | f-bakteeripatogeenit,nukleiinihaponosoitus(pcr) |  |  | 690 | 543 | 100% | name | 100 |  |  | N[13];A[16] | NEG 91% |  |  | Feces |  | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection |
| 7646 | f-bakteeripatogeenit,nukleiinihappo |  |  | 124 | 119 | 100% | name | 100 |  |  |  |  |  |  | Feces |  | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection |
| 7647 | f-cyclosporacayetanensis,nukleiinihappo(kval) |  |  | 1187 | 852 | 100% | name | 100 |  |  | N[45] | NEG 98% |  |  | Feces |  | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection |
| 7648 | f-dientamoebafragilis,nukleiinihappo |  |  | 232 | 206 | 100% | name | 100 |  |  | N[13];A[19] | POS 4%, NEG 77% |  |  | Feces |  | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection |
| 7649 | f-dientamoebafragilisnukleiinihappo(kval) |  |  | 177 | 152 | 100% | name | 100 |  |  | A[11] | POS 10%, NEG 85% |  |  | Feces |  | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection |
| 7650 | f-entamoebahistolytica,nukleiinihappo |  |  | 490 | 445 | 100% | name | 100 |  |  | N[36] | NEG 99% |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 7651 | f-entamoebahistolytica,nukleiinihappo(kval) |  |  | 1027 | 732 | 100% | name | 100 |  |  | N[20] | NEG 99% |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 7652 | f-entamoebahistolytica,nukleiinihappo-osoitus |  |  | 337 | 281 | 100% | name | 100 |  |  | N[62] |  |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 7653 | f-entamoebahistolyticanukl.haponos. |  |  | 139 | 116 | 100% | name | 100 |  |  | N[50] |  |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 7654 | f-entamoebahistolyticanukl.haponosoitus |  |  | 361 | 312 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 7655 | f-entamoebahistolyticanukleiinihappo(kval) |  |  | 192 | 167 | 100% | name | 100 |  |  |  |  |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 7656 | f-ulosteenbakteeripatogeenit,nukleiinihaponosoitus |  |  | 1260 | 1022 | 100% | name | 100 |  |  | N[20];A[73] | NEG 45% |  |  | Feces |  | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection |
| 7657 | f-ulosteenparasiitit,nukleiinihappo(kval) |  |  | 558 | 469 | 100% | name | 100 |  |  |  | NEG 50% |  |  | Feces |  | Gastrointestinal parasites panel - Stool by NAA with probe detection |
| 7658 | ulosteenadenovirus,nukleiinihappo |  |  | 924 | 741 | 100% | name | 100 |  |  | N[291] |  |  |  |  |  | Adenovirus DNA [Presence] in Stool by NAA with probe detection |
| 7659 | ulosteenastrovirus,nukleiinihappo |  |  | 924 | 741 | 100% | name | 100 |  |  | N[290] | NEG 98% |  |  |  |  | Astrovirus RNA [Presence] in Stool by NAA with probe detection |
| 7660 | ulosteenbakteeripatogeenit,nukleiinihaponosoitus |  |  | 103 | 100 | 100% | name | 100 |  |  | N[16] | NEG 19% |  |  |  |  | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection |
| 7661 | ulosteenbakteeripatogeenit,nukleiinihaponosoitus(pcr) |  |  | 3870 | 3142 | 100% | name | 100 |  |  | N[502];A[19] | NEG 10% |  |  |  |  | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection |
| 7662 | ulosteenparasiitit,nukleiinihappo(kval) |  |  | 256 | 227 | 100% | name | 100 |  |  | N[17] |  |  |  |  |  | Gastrointestinal parasites panel - Stool by NAA with probe detection |
| 7663 | ulosteenparasiitit,nukleiinihappo-osoitus |  |  | 555 | 481 | 100% | name | 100 |  |  | N[109] |  |  |  |  |  | Gastrointestinal parasites panel - Stool by NAA with probe detection |
| 7664 | ulosteenripulivirukset,nukle |  |  | 142 | 121 | 100% | name | 100 |  |  |  |  |  |  |  |  | Gastrointestinal viruses panel - Stool by NAA with probe detection |
| 7665 | ulosteenripulivirukset,nukleiinihaponosoittaminen(kval) |  |  | 640 | 275 | 100% | name | 100 |  |  | A[7] | NEG 51% |  |  |  |  | Gastrointestinal viruses panel - Stool by NAA with probe detection |
| 7666 | ulosteenripulivirukset,nukleiinihappo(kval) |  |  | 176 | 162 | 100% | name | 100 |  |  | N[12] |  |  |  |  |  | Gastrointestinal viruses panel - Stool by NAA with probe detection |
| 7667 | ulosteenripulivirukset,nukleiinihappo-osoitus(kval) |  |  | 1613 | 1255 | 100% | name | 100 |  |  | N[325];A[17] |  |  |  |  |  | Gastrointestinal viruses panel - Stool by NAA with probe detection |
| 7668 | ulosteensapovirus,nukleiinihappo |  |  | 911 | 730 | 100% | name | 100 |  |  | N[279] | NEG 98% |  |  |  |  | Sapovirus RNA [Presence] in Stool by NAA with probe detection |

