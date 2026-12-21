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
Here is group 28.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006093 | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,446,550 |
| 36659909 | DPYD gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 1.000 | 0 |
| 1001873 | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 0 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 1.000 | 361,155,380 |
| 40757578 | FLT3 gene targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 1.000 | 1,840 |
| 3025156 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 1.000 | 17,230 |
| 3035004 | Microscopic observation [Identifier] in Urine by Cyto stain | LOINC | TRUE |  | 1.000 | 12,620 |
| 3037060 | TPMT gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 9,200 |
| 3023328 | Complement C3d [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.990 | 0 |
| 1092096 | Chlamydia trachomatis L1 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.971 | 0 |
| 3024421 | Chlamydia trachomatis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.967 | 70,120 |
| 1091948 | Chlamydia trachomatis L3 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 3051893 | Chlamydia trachomatis L2 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 3025991 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain Narrative | LOINC | TRUE |  | 0.955 | 47,800 |
| 1002341 | TPMT gene and NUDT15 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.955 | 0 |
| 3029984 | BRCA1+BRCA2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.953 | 3,380 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.952 | 2,280,550 |
| 1259990 | TP53 gene full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.951 | 0 |
| 3034878 | Chlamydia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 14,480 |
| 3004275 | Chlamydia trachomatis DNA [Presence] in Conjunctival specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3049135 | FLT3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.940 | 1,200 |
| 40761064 | DPYD2A gene targeted mutation analysis [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.938 | 0 |
| 3020200 | Chlamydia trachomatis DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.931 | 206,130 |
| 42528716 | CALR gene exon 9 full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.929 | 0 |
| 3049703 | Chlamydia trachomatis DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 2,700 |
| 3018006 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep | LOINC | TRUE |  | 0.928 | 2,172,990 |
| 3036736 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 32,420 |
| 40758733 | Microscopic observation [Identifier] in Endometrium by Cyto stain | LOINC | TRUE |  | 0.918 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.918 | 49,040 |
| 3035330 | Microscopic observation [Identifier] in Cervix by Other stain | LOINC | TRUE |  | 0.914 | 17,760 |
| 3049840 | Microscopic observation [Identifier] in Endocervical brush by Cyto stain | LOINC | TRUE |  | 0.908 | 0 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.907 | 0 |
| 36660362 | BRCA1+BRCA2 gene deletion+duplication and full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.903 | 39,790 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.902 | 0 |
| 3035792 | Gene XXX targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.901 | 5,740 |
| 3044283 | MT-TK gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.901 | 0 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.899 | 0 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.899 | 0 |
| 3052926 | Gene mutations tested for [#] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.897 | 2,220 |
| 3012055 | Complement C4d [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.896 | 0 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.896 | 0 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.896 | 0 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.896 | 1,963,280 |
| 3001977 | Microscopic observation [Identifier] in Tissue by Hematoxylin-eosin-Mayers progressive stain | LOINC | TRUE |  | 0.895 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.891 | 0 |
| 21492350 | BRCA1 gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.891 | 0 |
| 21493201 | MYD88 gene p.Leu265Pro targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.891 | 0 |
| 3037855 | Complement C3 fragment [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.888 | 0 |
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.887 | 0 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.887 | 0 |
| 1091494 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep.computer assisted | LOINC | TRUE |  | 0.887 | 0 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.887 | 0 |
| 40758330 | KIT gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.885 | 1,340 |
| 3016825 | Microscopic observation [Identifier] in Body fluid by Cyto stain | LOINC | TRUE |  | 0.885 | 2,530 |
| 21492351 | BRCA2 gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.885 | 0 |
| 1176003 | Microscopic observation [Identifier] in Skin by Gram stain | LOINC | TRUE |  | 0.884 | 0 |
| 3036128 | AR gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.883 | 0 |
| 3002208 | Microscopic observation [Identifier] in Prostate fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.882 | 0 |
| 36660126 | TP53 gene deletion+duplication and full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.882 | 0 |
| 40766184 | TPMT gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.881 | 0 |
| 3001529 | Microscopic observation [Identifier] in Cervix by Gram stain | LOINC | TRUE |  | 0.881 | 179,440 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.881 | 0 |
| 3018559 | Microscopic observation [Identifier] in Buccal smear by Cyto stain | LOINC | TRUE |  | 0.880 | 0 |
| 3050931 | Microscopic observation [Identifier] in Endometrium by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.879 | 0 |
| 42528663 | IVD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.878 | 3,480 |
| 21494286 | MPI gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.877 | 0 |
| 36660327 | Microscopic observation [Identifier] in Skin by Acid fast stain | LOINC | TRUE |  | 0.875 | 0 |
| 3000130 | Microscopic observation [Identifier] in Cervix by KOH preparation | LOINC | TRUE |  | 0.875 | 0 |
| 3042486 | TH gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.874 | 0 |
| 3044197 | NEB gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.873 | 3,990 |
| 3025986 | Microscopic observation [Identifier] in Specimen by Cyto stain | LOINC | TRUE |  | 0.872 | 43,000 |
| 3012512 | Microscopic observation [Identifier] in Sputum by Cyto stain | LOINC | TRUE |  | 0.872 | 0 |
| 3037063 | GBA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.871 | 0 |
| 3019634 | Microscopic observation [Identifier] in Tissue by Wright stain | LOINC | TRUE |  | 0.870 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.870 | 0 |
| 3007738 | Microscopic observation [Identifier] in Breast fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.869 | 0 |
| 3052934 | PTEN gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.868 | 0 |
| 3030547 | TSC gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.868 | 0 |
| 36305844 | Microscopic observation [Identifier] in Cervix by Acid fast stain | LOINC | TRUE |  | 0.868 | 0 |
| 3019847 | Complement C3b-C4b receptor [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.866 | 0 |
| 1616323 | Hereditary breast and gynecologic cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.865 | 0 |
| 3016717 | Microscopic observation [Identifier] in Tissue by Steiner stain | LOINC | TRUE |  | 0.864 | 0 |
| 40763093 | PIK3CA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.864 | 0 |
| 1259496 | DPYD gene.c.2846A>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.863 | 0 |
| 21494281 | TPP1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.861 | 3,480 |
| 1616537 | Hereditary cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.860 | 0 |
| 3040034 | Microscopic observation [Identifier] in Urine by Wright stain | LOINC | TRUE |  | 0.860 | 0 |
| 3036449 | Gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.860 | 19,240 |
| 1761762 | PALB2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.858 | 0 |
| 3032512 | TPMT gene c.460G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.856 | 0 |
| 1091265 | DPYD gene.c.1236G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.855 | 0 |
| 3038224 | Microscopic observation [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.854 | 15,257,480 |
| 1259714 | DPYD gene.c.1679T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.853 | 0 |
| 3022001 | Microscopic observation [Identifier] in Skin by KOH preparation | LOINC | TRUE |  | 0.853 | 3,220 |
| 1259589 | DPYD gene.c.1905+1G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.853 | 0 |
| 3049410 | CYP2D6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.853 | 2,060 |
| 3033354 | Complement C3d [Entitic number] in Red Blood Cells | LOINC | TRUE |  | 0.853 | 0 |
| 3023360 | Microscopic observation [Identifier] in Stool by Trichrome stain | LOINC | TRUE |  | 0.851 | 81,430 |
| 36032206 | TERT gene promotor region targeted mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.851 | 0 |
| 42527977 | FLT3 gene internal tandem duplication [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.850 | 0 |
| 3966043 | MTTP gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.850 | 0 |
| 46234924 | PDHA1 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.849 | 0 |
| 3002832 | BRCA1 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.847 | 3,300 |
| 3003745 | Microscopic observation [Identifier] in Urine by Gram stain | LOINC | TRUE |  | 0.847 | 545,280 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.847 | 0 |
| 3035351 | Complement+Immunoglobulin [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.845 | 20,820 |
| 40762134 | BRCA1+BRCA2 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.845 | 3,200 |
| 3033015 | TPMT gene c.238G>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.844 | 0 |
| 3048514 | TGFBR1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.844 | 0 |
| 1092341 | POLE targeted gene mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.844 | 0 |
| 3020068 | Microscopic observation [Identifier] in Duodenal fluid by Trichrome stain | LOINC | TRUE |  | 0.843 | 0 |
| 3049254 | BRCA2 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.842 | 3,420 |
| 44786665 | CYP3A4 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.842 | 3,940 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.839 | 11,134,140 |
| 3051963 | DYS gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.839 | 0 |
| 3030112 | TPMT gene c.719A>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.838 | 0 |
| 3048498 | TGFBR2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.837 | 0 |
| 3047679 | PEO gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.836 | 0 |
| 40758729 | Microscopic observation [Identifier] in Peritoneal fluid by Cyto stain | LOINC | TRUE |  | 0.835 | 0 |
| 1091504 | H3C14 gene targeted mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.835 | 0 |
| 3029661 | DMD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.834 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.834 | 0 |
| 3032949 | MTM1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.834 | 0 |
| 645338 | Gene mutations present/reference genome sequence in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.834 | 0 |
| 3050912 | CILD2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.832 | 0 |
| 3026719 | Microscopic observation [Identifier] in Skin by Tzanck smear | LOINC | TRUE |  | 0.831 | 1,020 |
| 21493137 | IVD gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.830 | 0 |
| 21494669 | JAK2 gene exon 12 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.828 | 18,000 |
| 3037998 | Microscopic observation [Identifier] in Specimen by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.827 | 0 |
| 36660630 | DNM2 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.827 | 0 |
| 21494671 | JAK2 gene exon 14 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.825 | 0 |
| 3035461 | Microscopic observation [Identifier] in Duodenal fluid by Wet preparation | LOINC | TRUE |  | 0.824 | 0 |
| 21494303 | SLC17A5 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.824 | 3,480 |
| 645603 | Microscopic observation [Identifier] in Lymph node by Acid fast stain.Kinyoun modified | LOINC | FALSE |  | 0.823 | 0 |
| 45770652 | CALR (calreticulin) targeted genetic test | SNOMED | TRUE |  | 0.823 | 0 |
| 43533999 | Cancer related multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.823 | 2,080 |
| 36203728 | Whole exome sequence analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.822 | 0 |
| 40758429 | JAK2 gene exon 12 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.822 | 21,690 |
| 36660494 | NDRG1 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.821 | 0 |
| 3048870 | JAK2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.820 | 82,490 |
| 21494670 | JAK2 gene exon 14 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.820 | 0 |
| 3001952 | Microscopic observation [Identifier] in Stool by Wet preparation | LOINC | TRUE |  | 0.820 | 5,800 |
| 3035309 | COL3A1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.819 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.818 | 18,125,380 |
| 3017672 | Microscopic observation [Identifier] in Gastric fluid by Cyto stain | LOINC | TRUE |  | 0.818 | 0 |
| 36031976 | ABCD1 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.817 | 0 |
| 36660019 | SLC25A20 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.817 | 0 |
| 3001426 | Microscopic observation [Identifier] in Stool by Gram stain | LOINC | TRUE |  | 0.817 | 9,920 |
| 3018156 | Microscopic observation [Identifier] in Specimen by Trichrome stain | LOINC | TRUE |  | 0.816 | 0 |
| 40758430 | JAK2 gene exon 13 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.816 | 11,900 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.812 | 0 |
| 40758895 | Direct antiglobulin test.complement C3d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.811 | 2,280 |
| 3025056 | Microscopic observation [Identifier] in Gastric fluid by Acid fast stain | LOINC | TRUE |  | 0.811 | 0 |
| 40763545 | LCA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.811 | 0 |
| 21492353 | FLT3 gene internal tandem duplication [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.811 | 1,290 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.810 | 39,847,170 |
| 3011798 | Microscopic observation [Identifier] in Tissue by Mucicarmine stain | LOINC | TRUE |  | 0.808 | 0 |
| 46237016 | CALR gene exon 9 mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.806 | 20,670 |
| 3050276 | COL5A1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.806 | 0 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.806 | 0 |
| 3035975 | Microscopic observation [Identifier] in Neck mass fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.805 | 0 |
| 3006413 | Microscopic observation [Identifier] in Nipple discharge by Cyto stain | LOINC | TRUE |  | 0.804 | 0 |
| 3966084 | RTEL1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.804 | 0 |
| 40759592 | Direct antiglobulin test.complement C3c specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.803 | 0 |
| 3001939 | NB gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.802 | 0 |
| 3036801 | Microscopic observation [Identifier] in Tissue by Periodic acid-Schiff stain with diatase digestion | LOINC | TRUE |  | 0.801 | 0 |
| 3034502 | CBS gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.801 | 0 |
| 43055147 | FLT3 gene.p.Asp835+Ile836 mutations [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.800 | 0 |
| 1259855 | MET gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.800 | 0 |
| 3047891 | FGFR2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.800 | 0 |
| 3004993 | Microscopic observation [Identifier] in Superficial tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.798 | 0 |
| 40757581 | CYP2C9 and VKORC1 panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.798 | 0 |
| 3039049 | Pharmacogenetic DNA analysis panel | LOINC | TRUE |  | 0.798 | 1,650 |
| 40762049 | Direct antiglobulin test.complement C3b+C4d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.797 | 6,500 |
| 37019932 | FLT3 gene p.Asp835 mutations [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.797 | 0 |
| 36031843 | Gene XXX mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.796 | 0 |
| 3020521 | Microscopic observation [Identifier] in Tissue by Periodic acid-Schiff stain | LOINC | TRUE |  | 0.794 | 0 |
| 43534060 | CYP2D6 gene and CYP2C19 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.792 | 0 |
| 3025451 | HP gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.791 | 0 |
| 40757541 | Direct antiglobulin test.complement C3 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.790 | 18,900 |
| 1617545 | FLT3 gene.p.Asp835+Ile836 mutations/Normal in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.789 | 0 |
| 1259680 | KIT gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.787 | 0 |
| 19643394 | FLT3 gene rearrangement measurement | OMOP Genomic | FALSE |  | 0.786 | 0 |
| 37019966 | CSF3R gene exons 14 and 17 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.786 | 9,870 |
| 648345 | JAK2 gene.p.Val617Phe mutant/Normal in Specimen by Molecular genetics method | LOINC | FALSE |  | 0.784 | 0 |
| 21492686 | Pharmacogenomic analysis basic associated observations panel - Blood or Tissue | LOINC | TRUE |  | 0.783 | 0 |
| 21493868 | CYP3A4 and CYP3A5 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.782 | 0 |
| 3043405 | Microscopic observation [Identifier] in Specimen by Non-gynecological cytology method | LOINC | TRUE |  | 0.781 | 10,840 |
| 21493179 | Pharmacogenomics result panel | LOINC | TRUE |  | 0.780 | 0 |
| 3005580 | BRCA1 gene.c.185 del AG [presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.780 | 0 |
| 3038346 | JAK2 gene.p.Val617Phe mutant/Normal in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.779 | 9,670 |
| 40760960 | Microscopic observation [Identifier] in Urethra by Wet preparation | LOINC | TRUE |  | 0.778 | 0 |
| 3020271 | Microscopic observation [Identifier] in Pelvis fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.778 | 0 |
| 40766152 | JAK2 gene exon 12 mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.778 | 4,100 |
| 3017155 | Microscopic observation [Identifier] in Specimen by Iron hematoxylin stain | LOINC | TRUE |  | 0.777 | 0 |
| 1616848 | MYD88 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.776 | 0 |
| 36303968 | JAK2 gene.p.Val617Phe mutant/Normal in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.774 | 0 |
| 3051704 | Genechip kit panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.773 | 0 |
| 3023376 | Microscopic observation [Identifier] in Tissue by Hematoxylin-eosin-Harris regressive stain | LOINC | TRUE |  | 0.773 | 0 |
| 3000360 | BRCA1 gene c.5382insC [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.766 | 0 |
| 1002327 | Warfarin response genotype panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.765 | 0 |
| 46235747 | MBL2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.763 | 0 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.761 | 59,584,140 |
| 36659869 | Psychotropic medication pharmacogenomic analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.760 | 0 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.760 | 0 |
| 36203729 | Whole genome sequence analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.755 | 0 |
| 36659935 | BTD gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.753 | 0 |
| 40763549 | MAP2K1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.748 | 0 |
| 40763540 | MED12 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.748 | 0 |
| 36659712 | Whole mRNA transcriptome sequence analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.747 | 0 |
| 3034608 | Chronic lymphocytic leukemia gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.743 | 9,670 |
| 36659680 | SBF2 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.730 | 0 |
| 46236291 | ENG gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.725 | 0 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.721 | 2,795,540 |
| 36660470 | GBA gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.719 | 0 |
| 46235726 | HEXB gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.718 | 0 |
| 36304306 | HBA1 and HBA2 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.717 | 0 |
| 46235730 | HEXA gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.716 | 0 |
| 46236845 | TFB1M gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.714 | 0 |
| 46234908 | INS gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.712 | 0 |
| 36660050 | BPGM gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.711 | 0 |
| 1989558 | ASXL1 gene exon 13 full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.711 | 0 |
| 3965027 | Copy number variation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.710 | 0 |
| 46235075 | TYROBP gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.676 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1326 | -c3d |  |  | 313 | 259 | 100% | name | 89.14 |  |  |  | NEG 87% |  |  |  |  | Complement C3d [Presence] on Red Blood Cells |
| 1327 | -ctr-d |  |  | 115 | 69 | 100% | name | 100 |  |  |  |  |  |  |  | DNA test | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection |
| 1328 | -dpyd |  |  | 3129 | 3024 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 1329 | 4043ts-padgast |  |  | 1256 | 992 | 100% | name | 100 |  |  | A[30] |  |  |  |  |  | Microscopic observation [Identifier] in Stomach by Histology |
| 1330 | 4044pt-papa-1 |  |  | 1552 | 920 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 1331 | 4049ln-pad |  |  | 152 | 89 | 100% | name | 100 |  |  | A[56] |  |  |  |  |  | Microscopic observation [Identifier] in Lymph node by Histology |
| 1332 | 4054ts-pad-1 |  |  | 4581 | 2862 | 100% | name | 100 |  |  | A[663] |  |  |  |  |  | Microscopic observation [Identifier] in Tissue by Histology |
| 1333 | 4056ts-pad-3 |  |  | 1831 | 1269 | 100% | name | 100 |  |  | A[413] |  |  |  |  |  | Microscopic observation [Identifier] in Tissue by Histology |
| 1334 | 4078u-syto-1 |  |  | 796 | 340 | 100% | name | 100 |  |  | A[12] |  |  |  |  |  | Microscopic observation [Identifier] in Urine by Cyto stain |
| 1335 | 4184sk-padihot |  |  | 251 | 173 | 100% | name | 100 |  |  | A[9] |  |  |  |  |  | Microscopic observation [Identifier] in Skin by Histology |
| 1336 | 4191ts-pad-ih |  |  | 1212 | 851 | 100% | name | 100 |  |  | A[626] |  |  |  |  | Immunohistochemical | Microscopic observation [Identifier] in Tissue by Immune stain |
| 1337 | 4194ts-pad-4 |  |  | 386 | 299 | 100% | name | 100 |  |  | A[46] |  |  |  |  |  | Microscopic observation [Identifier] in Tissue by Histology |
| 1338 | 4763ts-padpros |  |  | 169 | 138 | 100% | name | 100 |  |  | A[116] |  |  |  |  |  | Microscopic observation [Identifier] in Prostate by Histology |
| 1339 | 4764ts-padcolo |  |  | 1519 | 1161 | 100% | name | 100 |  |  | A[49] |  |  |  |  |  | Microscopic observation [Identifier] in Colon by Histology |
| 1340 | 4765ln-padsent |  |  | 133 | 95 | 100% | name | 100 |  |  | A[28] |  |  |  |  |  | Microscopic observation [Identifier] in Sentinel lymph node by Histology |
| 1341 | 6144ts-padbrea |  |  | 133 | 89 | 100% | name | 100 |  |  | A[59] |  |  |  |  |  | Microscopic observation [Identifier] in Breast by Histology |
| 1342 | 6146br-pad-4 |  |  | 239 | 150 | 100% | name | 100 |  |  | A[129] |  |  |  |  |  | Microscopic observation [Identifier] in Breast by Histology |
| 1343 | 6147gi-pad-4 |  |  | 208 | 119 | 100% | name | 100 |  |  | A[124] |  |  |  |  |  | Microscopic observation [Identifier] in Gastrointestinal tract by Histology |
| 1344 | 6388ts-padkolp |  |  | 250 | 162 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Cervix by Histology |
| 1345 | 6389ts-padendo |  |  | 450 | 316 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Endometrium by Histology |
| 1346 | b-bo3-d |  |  | 1117 | 1109 | 100% | name | 100 |  |  | N[723] |  |  |  | Blood | DNA test | BRCA1 and BRCA2 and PALB2 gene panel - Blood by Molecular genetics method |
| 1347 | b-brcay-d |  |  | 562 | 554 | 100% | name | 100 |  |  | N[97] |  |  |  | Blood | DNA test | BRCA1 and BRCA2 gene analysis in Blood or Tissue by Molecular genetics method |
| 1348 | b-calr-d |  |  | 429 | 418 | 100% | name | 100 |  |  | N[10];A[7] |  |  |  | Blood | DNA test | CALR gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 1349 | b-dpyd-d | form | form | 211 | 210 | 6% | name+unit | 100 |  |  |  |  |  |  | Blood | DNA test | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 1350 | b-dpyd-d |  |  | 3117 | 3029 | 94% | name | 100 |  |  | N[804] |  |  |  | Blood | DNA test | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 1351 | b-dpydl-d |  |  | 101 | 97 | 100% | name | 100 |  |  |  |  |  |  | Blood | DNA test | DPYD gene full mutation analysis in Blood or Tissue by Sequencing |
| 1352 | b-exkon-d |  |  | 227 | 226 | 100% | name | 100 |  |  | N[91] |  |  |  | Blood | DNA test | Whole exome sequence analysis in Blood by Sequencing |
| 1353 | b-exseq-d |  |  | 105 | 103 | 100% | name | 100 |  |  | N[57] |  |  |  | Blood | DNA test | Whole exome sequence analysis in Blood by Sequencing |
| 1354 | b-extri-d |  |  | 151 | 150 | 100% | name | 100 |  |  | N[78] |  |  |  | Blood | DNA test | Whole exome trio sequence analysis in Blood by Sequencing |
| 1355 | b-mut-d |  |  | 262 | 257 | 100% | name | 100 |  |  |  |  |  |  | Blood | DNA test | Targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 1356 | b-ngs-d |  |  | 279 | 271 | 100% | name | 100 |  |  |  |  |  |  | Blood | DNA test | Gene mutations tested for in Blood by Molecular genetics method |
| 1357 | b-pgx-d |  |  | 3310 | 3203 | 100% | name | 100 |  |  | N[1448] |  |  |  | Blood | DNA test | Pharmacogenomics panel - Blood by Molecular genetics method |
| 1358 | b-sekvy-d |  |  | 1398 | 1383 | 96% | name | 100 |  |  | N[416] |  |  |  | Blood | DNA test | DNA sequence analysis in Blood by Sequencing |
| 1359 | b-tp53-d |  |  | 242 | 217 | 100% | name | 100 |  |  | N[110] |  |  |  | Blood | DNA test | TP53 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 1360 | b-tpmt-d |  |  | 616 | 588 | 95% | name | 100 |  |  | N[40] |  |  |  | Blood | DNA test | TPMT gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 1361 | bm-flt3-d |  |  | 140 | 135 | 94% | name | 100 |  |  | N[18] |  |  |  | Bone marrow | DNA test | FLT3 gene targeted mutation analysis in Bone marrow by Molecular genetics method |
| 1362 | bm-myd88-d |  |  | 101 | 100 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow | DNA test | MYD88 gene targeted mutation analysis in Bone marrow by Molecular genetics method |
| 1363 | cpd |  |  | 179 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1364 | e-rwd | % | % | 171 | 149 | 100% | name+unit+values | 0 | [12, 12, 12, 13, 13, 13, 13, 13, 14] |  | N[152];H[19] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 1365 | mpmut-d |  |  | 404 | 278 | 100% | name | 100 |  |  |  |  |  |  |  | DNA test | JAK2 and CALR and MPL gene mutation panel by Molecular genetics method |
| 1366 | ts-makon-d |  |  | 268 | 228 | 100% | name | 100 |  |  | N[98] |  |  |  | Tissue | DNA test | Targeted mutation analysis in Tissue by Molecular genetics method |
| 1367 | ts.pad-ih |  |  | 224 | 195 | 100% | name | 100 |  |  |  |  |  |  |  | Immunohistochemical | Microscopic observation [Identifier] in Tissue by Immune stain |
| 1368 | tspadbrea |  |  | 128 | 122 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Breast by Histology |

