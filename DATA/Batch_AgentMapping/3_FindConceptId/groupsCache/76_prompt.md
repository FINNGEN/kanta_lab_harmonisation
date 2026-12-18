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
Here is group 76.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 1.000 | 6,429,010 |
| 36304419 | Bacteria [Presence] in Urine | LOINC | TRUE |  | 1.000 | 560,830 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 12,736,890 |
| 3016914 | Bacteria identified in Cerebral spinal fluid by Culture | LOINC | TRUE |  | 1.000 | 87,480 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 1.000 | 1,859,200 |
| 3011298 | Bacteria identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 1.000 | 565,670 |
| 3023419 | Bacteria identified in Sputum by Culture | LOINC | TRUE |  | 1.000 | 992,120 |
| 3012475 | Bacteria identified in Throat by Culture | LOINC | TRUE |  | 1.000 | 765,930 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 3001886 | Microscopic observation [Identifier] in Cerebral spinal fluid by Gram stain | LOINC | TRUE |  | 1.000 | 712,310 |
| 3037167 | Microscopic observation [Identifier] in Specimen by Gram stain | LOINC | TRUE |  | 1.000 | 9,176,750 |
| 3002516 | Microscopic observation [Identifier] in Sputum by Gram stain | LOINC | TRUE |  | 1.000 | 3,097,840 |
| 3002389 | Microscopic observation [Identifier] in Synovial fluid by Gram stain | LOINC | TRUE |  | 1.000 | 31,840 |
| 3000855 | Microscopic observation [Identifier] in Vaginal fluid by Gram stain | LOINC | TRUE |  | 1.000 | 0 |
| 3025099 | Bacteria identified in Sputum by Respiratory culture | LOINC | TRUE |  | 0.945 | 835,070 |
| 3036272 | Microscopic observation [Identifier] in Genital fluid by Gram stain | LOINC | TRUE |  | 0.945 | 0 |
| 3011565 | Microscopic observation [Identifier] in Tissue by Gram stain | LOINC | TRUE |  | 0.938 | 20,150 |
| 36304856 | Microscopic observation [Identifier] in Cerebral spinal fluid by Giemsa stain | LOINC | TRUE |  | 0.938 | 0 |
| 3031354 | Microscopic observation [Identifier] in Cerebral spinal fluid by Cyto stain | LOINC | TRUE |  | 0.936 | 0 |
| 3001057 | Microscopic observation [Identifier] in Genital mucus by Gram stain | LOINC | TRUE |  | 0.934 | 0 |
| 1470002 | Bacteria identified in Abscess by Anaerobe culture | LOINC | TRUE |  | 0.930 | 0 |
| 36303831 | Microscopic observation [Identifier] in Synovial fluid by Giemsa stain | LOINC | TRUE |  | 0.929 | 0 |
| 3024447 | Bacteria identified in Specimen by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.927 | 125,120 |
| 3011797 | Bacteria identified in Abscess by Aerobe culture | LOINC | TRUE |  | 0.925 | 26,320 |
| 3025346 | Microscopic observation [Identifier] in Bronchial specimen by Gram stain | LOINC | TRUE |  | 0.925 | 931,410 |
| 3024461 | Microorganism identified in Specimen by Culture | LOINC | TRUE |  | 0.924 | 3,642,490 |
| 3025428 | Microscopic observation [Identifier] in Cerebral spinal fluid | LOINC | TRUE |  | 0.922 | 0 |
| 3025233 | Bacteria identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.921 | 29,730 |
| 36305614 | Microscopic observation [Identifier] in Lower respiratory specimen by Gram stain | LOINC | TRUE |  | 0.921 | 0 |
| 3001529 | Microscopic observation [Identifier] in Cervix by Gram stain | LOINC | TRUE |  | 0.919 | 179,440 |
| 36305203 | Microscopic observation [Identifier] in Blood by Gram stain | LOINC | TRUE |  | 0.919 | 416,560 |
| 3024135 | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.917 | 60,470 |
| 3044387 | Bacteria # 2 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.917 | 0 |
| 3012625 | Microscopic observation [Identifier] in Cerebral spinal fluid by Acid fast stain | LOINC | TRUE |  | 0.917 | 9,160 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3011588 | Microscopic observation [Identifier] in Sputum by Acid fast stain | LOINC | TRUE |  | 0.916 | 417,360 |
| 3048285 | Microscopic observation [Identifier] in Genital specimen by Gram stain | LOINC | TRUE |  | 0.914 | 0 |
| 3021466 | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.914 | 17,550 |
| 3000556 | Microscopic observation [Identifier] in Aspirate by Gram stain | LOINC | TRUE |  | 0.912 | 2,390 |
| 40758732 | Microscopic observation [Identifier] in Synovial fluid by Cyto stain | LOINC | TRUE |  | 0.912 | 0 |
| 3053009 | Bacteria # 3 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.911 | 0 |
| 37019773 | Bacteria identified in Genital specimen by Anaerobe culture | LOINC | TRUE |  | 0.910 | 0 |
| 36305247 | Microscopic observation [Identifier] in Isolate by Gram stain | LOINC | TRUE |  | 0.909 | 0 |
| 3048895 | Bacteria # 8 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.908 | 0 |
| 36305419 | Bacteria identified in Cerebral spinal fluid by Aerobe culture | LOINC | TRUE |  | 0.908 | 0 |
| 3043307 | Bacteria # 4 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.908 | 0 |
| 3045560 | Bacteria # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.907 | 191,810 |
| 3049818 | Bacteria # 7 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.906 | 0 |
| 3024740 | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.906 | 1,086,600 |
| 3035740 | Bacteria identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.905 | 316,740 |
| 3000455 | Bacteria identified in Stool by Anaerobe culture | LOINC | TRUE |  | 0.905 | 0 |
| 3010986 | Microscopic observation [Identifier] in Sputum by Silver stain | LOINC | TRUE |  | 0.904 | 0 |
| 3012512 | Microscopic observation [Identifier] in Sputum by Cyto stain | LOINC | TRUE |  | 0.904 | 0 |
| 3046547 | Bacteria # 3 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.903 | 0 |
| 3006673 | Bacteria identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.902 | 8,950 |
| 3019029 | Microscopic observation [Identifier] in Pus by Gram stain | LOINC | TRUE |  | 0.902 | 0 |
| 3046504 | Bacteria # 5 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.901 | 0 |
| 36305102 | Microscopic observation [Identifier] in Ocular fluid by Gram stain | LOINC | TRUE |  | 0.900 | 0 |
| 3033336 | Microscopic observation [Identifier] in Peritoneal fluid by Gram stain | LOINC | TRUE |  | 0.900 | 0 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 0.899 | 85,160 |
| 37021523 | Microscopic observation [Identifier] in Upper respiratory specimen by Gram stain | LOINC | TRUE |  | 0.899 | 0 |
| 3027003 | Microscopic observation [Identifier] in Body fluid by Gram stain | LOINC | TRUE |  | 0.899 | 72,150 |
| 1176092 | Bacteria identified in Lower respiratory specimen by Anaerobe culture | LOINC | TRUE |  | 0.898 | 0 |
| 3015532 | Bacteria identified in Bronchial specimen by Aerobe culture | LOINC | TRUE |  | 0.897 | 7,490 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 1091073 | Microscopic observation [Identifier] in Bronchoalveolar lavage by Gram stain | LOINC | TRUE |  | 0.896 | 0 |
| 3046647 | Bacteria # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.895 | 119,400 |
| 3018069 | Bacteria identified in Genital specimen by Aerobe culture | LOINC | TRUE |  | 0.894 | 957,190 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 3023764 | Bacteria identified in Specimen by Respiratory culture | LOINC | TRUE |  | 0.892 | 1,460,670 |
| 3002946 | Microscopic observation [Identifier] in Throat by Gram stain | LOINC | TRUE |  | 0.892 | 0 |
| 3005745 | Bacteria identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.891 | 69,300 |
| 3053320 | Bacteria # 2 identified in Blood by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3045058 | Bacteria # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 149,150 |
| 3043867 | Bacteria # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 46234833 | Bacteria identified in Abscess by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.888 | 0 |
| 3044420 | Bacteria # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.888 | 0 |
| 37020691 | Bacteria identified in Upper respiratory specimen by Aerobe culture | LOINC | TRUE |  | 0.888 | 0 |
| 43055039 | Microscopic observation [Identifier] in Anal by Gram stain | LOINC | TRUE |  | 0.887 | 0 |
| 40762536 | Microscopic observation [Identifier] in Cerebral spinal fluid by Acridine orange stain | LOINC | TRUE |  | 0.886 | 0 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 3003007 | Microscopic observation [Identifier] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.884 | 2,520 |
| 40762036 | Microscopic observation [Identifier] in Cerebral spinal fluid by Acid fast stain.Ziehl-Neelsen | LOINC | TRUE |  | 0.883 | 0 |
| 1092182 | Bacteria [Presence] in Urine sediment by Microscopy | LOINC | TRUE |  | 0.881 | 0 |
| 36304197 | Microscopic observation [Identifier] in Semen by Gram stain | LOINC | TRUE |  | 0.880 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 36303545 | Bacteria identified in Cerebral spinal fluid by Anaerobe culture | LOINC | TRUE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3038636 | Microscopic observation [Identifier] in Cerebral spinal fluid by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.879 | 0 |
| 1246791 | Identification of bacteria in sputum by culture | SNOMED | TRUE |  | 0.879 | 0 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 1092049 | Bacteria identified in Bronchial specimen by Culture | LOINC | TRUE |  | 0.877 | 0 |
| 3005384 | Microscopic observation [Identifier] in Pleural fluid by Gram stain | LOINC | TRUE |  | 0.876 | 0 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3045873 | Bacteria identified in Nasopharynx by Culture | LOINC | TRUE |  | 0.875 | 2,120 |
| 3040138 | Bacteria identified in Sputum tracheal aspirate by Culture | LOINC | TRUE |  | 0.875 | 0 |
| 36303710 | Microscopic observation [Identifier] in Pericardial fluid by Gram stain | LOINC | TRUE |  | 0.874 | 0 |
| 37019823 | Microscopic observation [Identifier] in Genital specimen by Giemsa stain | LOINC | TRUE |  | 0.872 | 0 |
| 3049876 | Bacteria # 3 identified in Blood by Culture | LOINC | TRUE |  | 0.872 | 0 |
| 1469525 | Bacteria identified in Pus by Culture | LOINC | TRUE |  | 0.868 | 0 |
| 3000686 | Virus identified in Throat by Culture | LOINC | TRUE |  | 0.864 | 0 |
| 3032172 | Bacteria [Presence] in Urine by Automated | LOINC | TRUE |  | 0.862 | 2,897,760 |
| 3002996 | Fungus identified in Cerebral spinal fluid by Culture | LOINC | TRUE |  | 0.859 | 6,910 |
| 3000448 | Bacteria # 2 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.858 | 0 |
| 3036266 | Bacteria # 2 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.854 | 0 |
| 3004562 | Bacteria [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.852 | 16,579,350 |
| 3002611 | Bacteria # 4 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.851 | 0 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 0.851 | 598,290 |
| 40770955 | Bacteria identified in Blood product unit by Culture | LOINC | TRUE |  | 0.850 | 3,860 |
| 3020072 | Bacteria # 6 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.850 | 0 |
| 3019101 | Bacteria # 6 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.849 | 0 |
| 3001248 | Bacteria # 5 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.849 | 0 |
| 3002416 | Bacteria # 4 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.847 | 0 |
| 3000088 | Virus identified in Cerebral spinal fluid by Culture | LOINC | TRUE |  | 0.847 | 2,970 |
| 3053028 | Streptococcus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.842 | 5,980 |
| 43533982 | Bacteria identified in Mouth by Culture | LOINC | TRUE |  | 0.842 | 58,690 |
| 3043614 | Bacteria identified in Aspirate by Culture | LOINC | TRUE |  | 0.840 | 55,840 |
| 3003509 | Bacteria # 3 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.839 | 0 |
| 46235131 | Bacteria identified in Cerebral spinal fluid by Latex agglutination | LOINC | TRUE |  | 0.835 | 0 |
| 3005214 | Streptococcus.beta-hemolytic [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.833 | 5,460 |
| 1469672 | Bacteria identified in Pus by Anaerobe culture | LOINC | TRUE |  | 0.832 | 0 |
| 3042736 | Bacteria [Presence] in Specimen | LOINC | TRUE |  | 0.829 | 0 |
| 645382 | Bacteria [Measurement] in Urine | LOINC | FALSE |  | 0.816 | 0 |
| 1092178 | Bacteria [Presence] in Urine by Computer assisted method | LOINC | TRUE |  | 0.815 | 0 |
| 3044495 | Bacteria identified in Tissue by Culture | LOINC | TRUE |  | 0.813 | 3,220,380 |
| 3015055 | Bacteria identified in Amniotic fluid by Culture | LOINC | TRUE |  | 0.811 | 0 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.809 | 0 |
| 3016298 | Mycobacterium sp identified in Cerebral spinal fluid by Organism specific culture | LOINC | TRUE |  | 0.809 | 7,880 |
| 3003714 | Bacteria identified in Wound by Culture | LOINC | TRUE |  | 0.808 | 1,260,350 |
| 1092302 | Bacteria identified in Surgical wound by Culture | LOINC | TRUE |  | 0.799 | 0 |
| 645850 | Bacteria identified in Fistula by Culture | LOINC | FALSE |  | 0.798 | 0 |
| 37020272 | Bordetella sp identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.796 | 0 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.791 | 3,361,380 |
| 1091594 | Streptococcus.beta-hemolytic [Presence] in Specimen | LOINC | TRUE |  | 0.791 | 0 |
| 3025722 | Staphylococcus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.788 | 5,200 |
| 3047233 | Neisseria sp identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.785 | 0 |
| 3013103 | Diphtheria identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.784 | 0 |
| 3010629 | Chlamydia sp identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.782 | 0 |
| 3011116 | Haemophilus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.773 | 0 |
| 648891 | Bacteria [Measurement] in Urine sediment | LOINC | FALSE |  | 0.771 | 0 |
| 3036007 | Streptococcus agalactiae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.769 | 41,320 |
| 1091309 | Bacteria [#/area] in Urine sediment | LOINC | TRUE | 10*6/L | 0.769 | 0 |
| 3042975 | Streptococcus sp identified in Isolate by Organism specific culture | LOINC | TRUE |  | 0.764 | 3,100 |
| 4047151 | Beta-hemolytic Streptococcus culture | SNOMED | TRUE |  | 0.756 | 25,440 |
| 40767123 | Mycobacterium sp [Presence] in Blood by Organism specific culture | LOINC | TRUE |  | 0.756 | 0 |
| 1761482 | Bacteria [#/volume] in Urine by Culture | LOINC | TRUE | 10*6/L | 0.750 | 0 |
| 46236183 | Bacillus cereus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.749 | 0 |
| 1092057 | Bacteria [#/volume] in Semen by Culture | LOINC | TRUE | 10*9/L | 0.745 | 0 |
| 3005169 | Diphtheria identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.735 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3502 | -bakteeri,viljely |  |  | 826 | 614 | 100% | name | 100 |  |  | A[55] |  |  |  |  |  | Bacteria identified in Specimen by Culture |
| 3503 | -bakteeri,värjäys |  |  | 1429 | 762 | 100% | name | 100 |  |  | A[53] |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Gram stain |
| 3504 | -bakteeriviljely,aerobi |  |  | 6373 | 2808 | 100% | name | 100 |  |  | N[119] | NEG 90% |  |  |  |  | Bacteria identified in Specimen by Aerobe culture |
| 3505 | -bakteeriviljely,anaerobi |  |  | 6364 | 2805 | 100% | name | 100 |  |  | N[130] | NEG 90% |  |  |  |  | Bacteria identified in Specimen by Anaerobe culture |
| 3506 | -baktvi |  |  | 1842 | 1440 | 100% | name | 100 |  |  | N[94] |  | -Bakteeri, viljely |  |  |  | Bacteria identified in Specimen by Culture |
| 3507 | -baktvr |  |  | 22911 | 13298 | 100% | name | 100 |  |  | N[1111];A[642] | POS <1%, NEG <1% | -Bakteeri, värjäys |  |  |  | Microscopic observation [Identifier] in Specimen by Gram stain |
| 3508 | -strjvi |  |  | 4358 | 3639 | 100% | name | 100 |  |  | N[1091];A[1346] | NEG 3% | -Streptococcus, jatkoviljely (seulottu näyte) |  |  |  | Streptococcus.beta-hemolytic identified in Specimen by Organism specific culture |
| 3509 | b-bakteeri,jatkoviljely |  |  | 1113 | 534 | 100% | name | 100 |  |  |  | NEG <1% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 3510 | b-bakteeri,jatkoviljely(verestä),seulottunäyte |  |  | 745 | 315 | 100% | name | 100 |  |  | A[513] |  |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 3511 | b-bakteeri,jatkoviljely,seulottunäyte |  |  | 1027 | 459 | 100% | name | 100 |  |  | N[97];A[854] | NEG 1% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 3512 | b-bakteeri,veriviljely |  |  | 3494 | 1791 | 100% | name | 100 |  |  | N[46] | NEG 16% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 3513 | b-bakteeri,veriviljely,seulonta |  |  | 753 | 327 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Bacteria [Presence] in Blood by Culture |
| 3514 | b-bakteeri,viljely |  |  | 4673 | 2272 | 100% | name | 100 |  |  | N[574];A[38] | POS 2%, NEG 36% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 3515 | b-bakteeri,viljely,seulonta |  |  | 7807 | 2297 | 100% | name | 100 |  |  |  | NEG 90% |  |  | Blood |  | Bacteria [Presence] in Blood by Culture |
| 3516 | b-bakteeri,viljelyverestä |  |  | 5977 | 2497 | 100% | name | 100 |  |  | N[38] | POS <1%, NEG 9% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 3517 | b-baktjvi |  |  | 31163 | 14815 | 100% | name | 100 |  |  | N[3461];A[7300] | NEG <1% | B -Bakteeri, jatkoviljely |  | Blood |  | Bacteria identified in Blood by Culture |
| 3518 | b-baktvi |  |  | 536752 | 126945 | 100% | name | 100 |  |  | N[95458];A[4115] | POS <1%, NEG 63% | B -Bakteeri, viljely |  | Blood |  | Bacteria identified in Blood by Culture |
| 3519 | bakteeri,jatkoviljelyvirtsasta |  |  | 5410 | 2089 | 100% | name | 100 |  |  |  | NEG 10% |  |  |  |  | Bacteria identified in Urine by Culture |
| 3520 | bakteeri,jatkoviljelyvirtsastakäytössä |  |  | 1253 | 551 | 100% | name | 100 |  |  | A[468] | NEG <1% |  |  |  |  | Bacteria identified in Urine by Culture |
| 3521 | bakteeri,maljaviljely,virtsasta |  |  | 1132 | 714 | 100% | name | 100 |  |  | A[172] | NEG <1% |  |  |  |  | Bacteria identified in Urine by Culture |
| 3522 | bakteeri,seulontajaviljely |  |  | 12989 | 4371 | 100% | name | 100 |  |  |  | NEG 10% |  |  |  |  | Bacteria identified in Specimen by Culture |
| 3523 | bakteeri,viljely(verestä) |  |  | 4372 | 1442 | 100% | name | 100 |  |  |  | NEG 63% |  |  |  |  | Bacteria identified in Blood by Culture |
| 3524 | bakteeri,viljely(virtsasta) |  |  | 11308 | 5206 | 100% | name | 100 |  |  |  | NEG 6% |  |  |  |  | Bacteria identified in Urine by Culture |
| 3525 | bakteeri,viljely,verestä |  |  | 7627 | 2441 | 100% | name | 100 |  |  |  | NEG <1% |  |  |  |  | Bacteria identified in Blood by Culture |
| 3526 | bakteeri,viljely,virtsasta |  |  | 3297 | 1305 | 100% | name | 100 |  |  | N[16] | NEG 3% |  |  |  |  | Bacteria identified in Urine by Culture |
| 3527 | bakteeri,viljelyvirtsasta |  |  | 12744 | 4291 | 100% | name | 100 |  |  | N[13] | NEG 27% |  |  |  |  | Bacteria identified in Urine by Culture |
| 3528 | bakteeri,värjäys |  |  | 1102 | 559 | 100% | name | 100 |  |  | A[24] |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Gram stain |
| 3529 | bakteerit,virtsa |  |  | 9687 | 3292 | 100% | name | 100 |  |  | N[34] | NEG 67% |  |  |  |  | Bacteria [Presence] in Urine |
| 3530 | bakteeritvirtsasta |  |  | 6814 | 5260 | 100% | name | 100 |  |  | A[673] | POS 18%, NEG 77% |  |  |  |  | Bacteria [Presence] in Urine |
| 3531 | bakteeriviljelyverestä |  |  | 752 | 406 | 100% | name | 100 |  |  |  | POS 1%, NEG 7% |  |  |  |  | Bacteria identified in Blood by Culture |
| 3532 | ex-baktvi |  |  | 15349 | 5822 | 100% | name | 100 |  |  | N[773];A[3006] | NEG <1% | Ex-Bakteeri, viljely |  | Expectorate (sputum) |  | Bacteria identified in Sputum by Culture |
| 3533 | ex-baktvr |  |  | 3217 | 1442 | 100% | name | 100 |  |  | N[28];A[51] |  |  | Bakteeri, värjäys; -Bakteeri, värjäys | Expectorate (sputum) |  | Microscopic observation [Identifier] in Sputum by Gram stain |
| 3534 | fl-bakteeri,värjäys(jorvinpyyntö) |  |  | 605 | 471 | 100% | name | 100 |  |  | A[195] |  |  |  | Vaginal discharge |  | Microscopic observation [Identifier] in Vaginal fluid by Gram stain |
| 3535 | fl-baktvr |  |  | 12518 | 7927 | 100% | name | 100 |  |  | N[2164];A[3113] |  | Fl-Bakteeri, värjäys |  | Vaginal discharge |  | Microscopic observation [Identifier] in Vaginal fluid by Gram stain |
| 3536 | li-baktvi |  |  | 7493 | 4953 | 100% | name | 100 |  |  | N[776];A[147] | NEG 11% | Li-Bakteeri, viljely |  | Cerebrospinal fluid |  | Bacteria identified in Cerebral spinal fluid by Culture |
| 3537 | li-baktvr |  |  | 3826 | 2441 | 100% | name | 100 |  |  | N[801] | NEG 31% | Li-Bakteeri, värjäys |  | Cerebrospinal fluid |  | Microscopic observation [Identifier] in Cerebral spinal fluid by Gram stain |
| 3538 | ps-baktvi |  |  | 4056 | 3708 | 100% | name | 100 |  |  | N[424];A[206] |  | Ps-Bakteeri, viljely |  | Pharyngeal secretion |  | Bacteria identified in Throat by Culture |
| 3539 | ps-strjvi |  |  | 8075 | 6309 | 100% | name | 100 |  |  | N[80];A[3297] | POS <1%, NEG 2% |  | -Streptococcus, jatkoviljely (seulottu näyte) | Pharyngeal secretion |  | Streptococcus.beta-hemolytic identified in Throat by Organism specific culture |
| 3540 | pu-bakteeri,viljely1 |  |  | 858 | 451 | 100% | name | 100 |  |  |  |  |  |  | Pus |  | Bacteria identified in Abscess by Culture |
| 3541 | sy-baktvr |  |  | 1233 | 955 | 100% | name | 100 |  |  |  | NEG 87% |  | Bakteeri, värjäys; -Bakteeri, värjäys | Synovial fluid |  | Microscopic observation [Identifier] in Synovial fluid by Gram stain |
| 3542 | u-baktalv |  |  | 2264 | 1606 | 100% | name | 99.43 |  |  | N[26];A[38] | NEG 11% | U -Bakteeri, aluslasiviljely |  | Urine |  | Bacteria identified in Urine by Culture |
| 3543 | u-bakteeri,jatkoviljely |  |  | 15912 | 7949 | 100% | name | 100 |  |  | N[252];A[5208] | NEG 2% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 3544 | u-bakteeri,jatkoviljely,herkkyydet |  |  | 557 | 296 | 100% | name | 100 |  |  |  | NEG 14% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 3545 | u-bakteeri,jatkoviljely,seulottunäyte |  |  | 10854 | 5348 | 100% | name | 100 |  |  | N[1908];A[6600] | POS <1%, NEG 7% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 3546 | u-bakteeri,jatkoviljelyseulottunäyte |  |  | 988 | 394 | 100% | name | 100 |  |  | A[229] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 3547 | u-bakteeri,viljely |  |  | 61500 | 27838 | 100% | name | 100 |  |  | N[5172];A[55] | POS 3%, NEG 13%, ABOVE <1%, BELOW <1% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 3548 | u-bakteeri,viljely(virtsa) |  |  | 1056 | 577 | 100% | name | 100 |  |  |  | NEG 5% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 3549 | u-bakteeri,viljelyvirtsasta |  |  | 5966 | 2111 | 100% | name | 100 |  |  | N[796] | POS 7%, NEG 34% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 3550 | u-bakteerijatkoviljely,seulottunäyte |  |  | 7315 | 3737 | 100% | name | 100 |  |  | N[283];A[269] | NEG <1% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 3551 | u-bakteerit,lausunt |  |  | 22902 | 9235 | 100% | name | 100 |  |  | N[14026] | NEG 62% |  |  | Urine |  | Bacteria [Presence] in Urine |
| 3552 | u-baktevi |  |  | 19430 | 7823 | 100% | name | 100 |  |  | N[1059];A[625] | NEG 4% | U -Bakteeri, erikoisviljely |  | Urine |  | Bacteria identified in Urine by Culture |
| 3553 | u-baktjvi |  |  | 421434 | 133768 | 100% | name | 100 |  |  | N[39824];A[100986] | POS <1%, NEG 6% | U -Bakteeri, jatkoviljely |  | Urine |  | Bacteria identified in Urine by Culture |
| 3554 | u-baktvi |  |  | 1406212 | 298630 | 100% | name | 100 |  |  | N[193752];A[19790] | POS 4%, NEG 28%, ABOVE <1%, BELOW <1% | U -Bakteeri, viljely |  | Urine |  | Bacteria identified in Urine by Culture |

