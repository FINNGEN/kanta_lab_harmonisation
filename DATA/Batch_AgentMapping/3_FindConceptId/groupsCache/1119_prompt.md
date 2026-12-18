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
Here is group 1119.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 1.000 | 6,429,010 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 12,736,890 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 1.000 | 598,290 |
| 3043614 | Bacteria identified in Aspirate by Culture | LOINC | TRUE |  | 1.000 | 55,840 |
| 3016914 | Bacteria identified in Cerebral spinal fluid by Culture | LOINC | TRUE |  | 1.000 | 87,480 |
| 3023419 | Bacteria identified in Sputum by Culture | LOINC | TRUE |  | 1.000 | 992,120 |
| 3025941 | Bacteria identified in Stool by Culture | LOINC | TRUE |  | 1.000 | 307,380 |
| 3012475 | Bacteria identified in Throat by Culture | LOINC | TRUE |  | 1.000 | 765,930 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 3001886 | Microscopic observation [Identifier] in Cerebral spinal fluid by Gram stain | LOINC | TRUE |  | 1.000 | 712,310 |
| 3037167 | Microscopic observation [Identifier] in Specimen by Gram stain | LOINC | TRUE |  | 1.000 | 9,176,750 |
| 3002389 | Microscopic observation [Identifier] in Synovial fluid by Gram stain | LOINC | TRUE |  | 1.000 | 31,840 |
| 3033336 | Microscopic observation [Identifier] in Peritoneal fluid by Gram stain | LOINC | TRUE |  | 1.000 | 0 |
| 3005384 | Microscopic observation [Identifier] in Pleural fluid by Gram stain | LOINC | TRUE |  | 1.000 | 0 |
| 3000855 | Microscopic observation [Identifier] in Vaginal fluid by Gram stain | LOINC | TRUE |  | 1.000 | 0 |
| 3005702 | Mycobacterium sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 492,150 |
| 3024135 | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 1.000 | 60,470 |
| 46234833 | Bacteria identified in Abscess by Anaerobe+Aerobe culture | LOINC | TRUE |  | 1.000 | 0 |
| 1092251 | Bacteria identified in Bronchoalveolar lavage by Culture | LOINC | TRUE |  | 1.000 | 0 |
| 3013146 | Bacteria identified in Wound by Aerobe culture | LOINC | TRUE |  | 1.000 | 91,620 |
| 1259619 | Campylobacter and Salmonella and Shigella and Yersinia sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.972 | 0 |
| 3018368 | Bacteria identified in Wound deep by Aerobe culture | LOINC | TRUE |  | 0.957 | 18,870 |
| 3014137 | Bacteria identified in Wound shallow by Aerobe culture | LOINC | TRUE |  | 0.948 | 26,470 |
| 1259916 | Salmonella and Shigella and Campylobacter and E. coli sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.947 | 0 |
| 3025099 | Bacteria identified in Sputum by Respiratory culture | LOINC | TRUE |  | 0.945 | 835,070 |
| 3036272 | Microscopic observation [Identifier] in Genital fluid by Gram stain | LOINC | TRUE |  | 0.945 | 0 |
| 1259757 | Campylobacter and Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.942 | 0 |
| 1176175 | Microscopic observation [Identifier] in Peritoneal fluid by Giemsa stain | LOINC | TRUE |  | 0.940 | 0 |
| 36305744 | Microscopic observation [Identifier] in Peritoneal dialysis fluid by Gram stain | LOINC | TRUE |  | 0.940 | 0 |
| 3011565 | Microscopic observation [Identifier] in Tissue by Gram stain | LOINC | TRUE |  | 0.938 | 20,150 |
| 3045360 | Bacteria identified in Bronchoalveolar lavage by Aerobe culture | LOINC | TRUE |  | 0.938 | 4,790 |
| 36304856 | Microscopic observation [Identifier] in Cerebral spinal fluid by Giemsa stain | LOINC | TRUE |  | 0.938 | 0 |
| 3043183 | Mycobacterium sp # 2 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.936 | 0 |
| 3031354 | Microscopic observation [Identifier] in Cerebral spinal fluid by Cyto stain | LOINC | TRUE |  | 0.936 | 0 |
| 3001057 | Microscopic observation [Identifier] in Genital mucus by Gram stain | LOINC | TRUE |  | 0.934 | 0 |
| 3011797 | Bacteria identified in Abscess by Aerobe culture | LOINC | TRUE |  | 0.933 | 26,320 |
| 40758729 | Microscopic observation [Identifier] in Peritoneal fluid by Cyto stain | LOINC | TRUE |  | 0.933 | 0 |
| 36659777 | Mycobacterial stain and culture panel - Specimen | LOINC | TRUE |  | 0.931 | 0 |
| 1470002 | Bacteria identified in Abscess by Anaerobe culture | LOINC | TRUE |  | 0.930 | 0 |
| 3044978 | Mycobacterium sp # 5 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.930 | 0 |
| 36303831 | Microscopic observation [Identifier] in Synovial fluid by Giemsa stain | LOINC | TRUE |  | 0.929 | 0 |
| 3008582 | Bacteria identified in Aspirate by Aerobe culture | LOINC | TRUE |  | 0.928 | 6,600 |
| 3039355 | Methicillin resistant Staphylococcus aureus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 0.928 | 44,330 |
| 3045340 | Mycobacterium sp # 4 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.926 | 0 |
| 40758731 | Microscopic observation [Identifier] in Pleural fluid by Cyto stain | LOINC | TRUE |  | 0.925 | 0 |
| 3047316 | Mycobacterium sp # 3 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.925 | 0 |
| 3024461 | Microorganism identified in Specimen by Culture | LOINC | TRUE |  | 0.924 | 3,642,490 |
| 36303718 | Microscopic observation [Identifier] in Pleural fluid by Giemsa stain | LOINC | TRUE |  | 0.924 | 0 |
| 3024901 | Mycobacterium sp identified in Bronchial specimen by Organism specific culture | LOINC | TRUE |  | 0.923 | 51,520 |
| 3025428 | Microscopic observation [Identifier] in Cerebral spinal fluid | LOINC | TRUE |  | 0.922 | 0 |
| 3025233 | Bacteria identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.921 | 29,730 |
| 3042645 | Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.920 | 547,870 |
| 3001529 | Microscopic observation [Identifier] in Cervix by Gram stain | LOINC | TRUE |  | 0.919 | 179,440 |
| 36305203 | Microscopic observation [Identifier] in Blood by Gram stain | LOINC | TRUE |  | 0.919 | 416,560 |
| 3012625 | Microscopic observation [Identifier] in Cerebral spinal fluid by Acid fast stain | LOINC | TRUE |  | 0.917 | 9,160 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3027544 | Mycobacterium sp identified in Sputum by Organism specific culture | LOINC | TRUE |  | 0.915 | 513,680 |
| 3048285 | Microscopic observation [Identifier] in Genital specimen by Gram stain | LOINC | TRUE |  | 0.914 | 0 |
| 3021466 | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.914 | 17,550 |
| 3016649 | Mycobacterium sp identified in Tissue by Organism specific culture | LOINC | TRUE |  | 0.914 | 12,170 |
| 3023470 | Bacteria # 2 identified in Stool by Culture | LOINC | TRUE |  | 0.913 | 0 |
| 3000556 | Microscopic observation [Identifier] in Aspirate by Gram stain | LOINC | TRUE |  | 0.912 | 2,390 |
| 40758732 | Microscopic observation [Identifier] in Synovial fluid by Cyto stain | LOINC | TRUE |  | 0.912 | 0 |
| 40763313 | Bacteria identified in Bone marrow by Culture | LOINC | TRUE |  | 0.912 | 0 |
| 3027969 | Bacteria identified in Wound by Anaerobe culture | LOINC | TRUE |  | 0.911 | 10,420 |
| 36305247 | Microscopic observation [Identifier] in Isolate by Gram stain | LOINC | TRUE |  | 0.909 | 0 |
| 3014398 | Bacteria identified in Bone by Aerobe culture | LOINC | TRUE |  | 0.909 | 60,660 |
| 3030526 | Mycobacterium sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.908 | 162,980 |
| 36305419 | Bacteria identified in Cerebral spinal fluid by Aerobe culture | LOINC | TRUE |  | 0.908 | 0 |
| 3003714 | Bacteria identified in Wound by Culture | LOINC | TRUE |  | 0.908 | 1,260,350 |
| 3045560 | Bacteria # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.907 | 191,810 |
| 3042631 | Mycobacterium sp identified in Specimen | LOINC | TRUE |  | 0.907 | 2,450 |
| 3035740 | Bacteria identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.905 | 316,740 |
| 36303710 | Microscopic observation [Identifier] in Pericardial fluid by Gram stain | LOINC | TRUE |  | 0.904 | 0 |
| 3024740 | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.903 | 1,086,600 |
| 3019029 | Microscopic observation [Identifier] in Pus by Gram stain | LOINC | TRUE |  | 0.902 | 0 |
| 3016114 | Bacteria identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.901 | 63,050 |
| 36305102 | Microscopic observation [Identifier] in Ocular fluid by Gram stain | LOINC | TRUE |  | 0.900 | 0 |
| 3035734 | Bacteria # 2 identified in Wound deep by Aerobe culture | LOINC | TRUE |  | 0.900 | 0 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 0.899 | 85,160 |
| 3003776 | Bacteria # 4 identified in Stool by Culture | LOINC | TRUE |  | 0.899 | 0 |
| 3027003 | Microscopic observation [Identifier] in Body fluid by Gram stain | LOINC | TRUE |  | 0.899 | 72,150 |
| 3036465 | Bacteria # 4 identified in Wound deep by Aerobe culture | LOINC | TRUE |  | 0.898 | 0 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 3000521 | Bacteria # 3 identified in Stool by Culture | LOINC | TRUE |  | 0.896 | 0 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.895 | 1,859,200 |
| 3046647 | Bacteria # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.895 | 119,400 |
| 3000455 | Bacteria identified in Stool by Anaerobe culture | LOINC | TRUE |  | 0.894 | 0 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 3002687 | Bacteria # 5 identified in Stool by Culture | LOINC | TRUE |  | 0.893 | 0 |
| 3036247 | Bacteria # 3 identified in Wound deep by Aerobe culture | LOINC | TRUE |  | 0.893 | 0 |
| 3025346 | Microscopic observation [Identifier] in Bronchial specimen by Gram stain | LOINC | TRUE |  | 0.893 | 931,410 |
| 3023050 | Bacteria # 5 identified in Wound deep by Aerobe culture | LOINC | TRUE |  | 0.892 | 0 |
| 36305563 | Microscopic observation [Identifier] in Peritoneal fluid by Acid fast stain | LOINC | TRUE |  | 0.892 | 11,870 |
| 3023764 | Bacteria identified in Specimen by Respiratory culture | LOINC | TRUE |  | 0.892 | 1,460,670 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.892 | 0 |
| 3016437 | Bacteria identified in Aspirate by Anaerobe culture | LOINC | TRUE |  | 0.892 | 5,930 |
| 3001028 | Bacteria # 6 identified in Stool by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3016043 | Bacteria # 4 identified in Wound shallow by Aerobe culture | LOINC | TRUE |  | 0.891 | 0 |
| 3053320 | Bacteria # 2 identified in Blood by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 3045058 | Bacteria # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 149,150 |
| 3043867 | Bacteria # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 1092049 | Bacteria identified in Bronchial specimen by Culture | LOINC | TRUE |  | 0.889 | 0 |
| 1091706 | Campylobacter and Salmonella and Shigella sp # 3 identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.888 | 0 |
| 3044420 | Bacteria # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.888 | 0 |
| 43055039 | Microscopic observation [Identifier] in Anal by Gram stain | LOINC | TRUE |  | 0.887 | 0 |
| 40762536 | Microscopic observation [Identifier] in Cerebral spinal fluid by Acridine orange stain | LOINC | TRUE |  | 0.886 | 0 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 3003007 | Microscopic observation [Identifier] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.884 | 2,520 |
| 1091073 | Microscopic observation [Identifier] in Bronchoalveolar lavage by Gram stain | LOINC | TRUE |  | 0.884 | 0 |
| 46234834 | Bacteria identified in Bone by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.884 | 62,530 |
| 40762036 | Microscopic observation [Identifier] in Cerebral spinal fluid by Acid fast stain.Ziehl-Neelsen | LOINC | TRUE |  | 0.883 | 0 |
| 36304197 | Microscopic observation [Identifier] in Semen by Gram stain | LOINC | TRUE |  | 0.880 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 36303545 | Bacteria identified in Cerebral spinal fluid by Anaerobe culture | LOINC | TRUE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3038636 | Microscopic observation [Identifier] in Cerebral spinal fluid by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.879 | 0 |
| 1246791 | Identification of bacteria in sputum by culture | SNOMED | TRUE |  | 0.879 | 0 |
| 1091673 | Campylobacter and Salmonella and Shigella sp # 2 identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.879 | 0 |
| 3014990 | Bacteria identified in Specimen by Sterile body fluid culture | LOINC | TRUE |  | 0.878 | 19,430 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3019001 | Bacteria identified in Body fluid by Anaerobe culture | LOINC | TRUE |  | 0.877 | 58,330 |
| 3002516 | Microscopic observation [Identifier] in Sputum by Gram stain | LOINC | TRUE |  | 0.877 | 3,097,840 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 3005745 | Bacteria identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.876 | 69,300 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3024226 | Microscopic observation [Identifier] in Specimen by Other stain | LOINC | TRUE |  | 0.876 | 2,881,070 |
| 3045873 | Bacteria identified in Nasopharynx by Culture | LOINC | TRUE |  | 0.875 | 2,120 |
| 3040138 | Bacteria identified in Sputum tracheal aspirate by Culture | LOINC | TRUE |  | 0.875 | 0 |
| 36304569 | Bacteria identified in Bronchoalveolar lavage by Anaerobe culture | LOINC | TRUE |  | 0.875 | 0 |
| 3004716 | Salmonella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.873 | 0 |
| 37019823 | Microscopic observation [Identifier] in Genital specimen by Giemsa stain | LOINC | TRUE |  | 0.872 | 0 |
| 3049876 | Bacteria # 3 identified in Blood by Culture | LOINC | TRUE |  | 0.872 | 0 |
| 36303914 | Fungus identified in Bronchoalveolar lavage by Culture | LOINC | TRUE |  | 0.868 | 23,380 |
| 3032530 | Salmonella and Shigella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.868 | 0 |
| 3018156 | Microscopic observation [Identifier] in Specimen by Trichrome stain | LOINC | TRUE |  | 0.867 | 0 |
| 3027744 | Microscopic observation [Identifier] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.867 | 123,230 |
| 3012809 | Bacteria # 2 identified in Bone by Aerobe culture | LOINC | TRUE |  | 0.867 | 0 |
| 3000686 | Virus identified in Throat by Culture | LOINC | TRUE |  | 0.864 | 0 |
| 1469525 | Bacteria identified in Pus by Culture | LOINC | TRUE |  | 0.863 | 0 |
| 3013301 | Bacteria # 4 identified in Bone by Aerobe culture | LOINC | TRUE |  | 0.862 | 0 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.861 | 3,361,380 |
| 3002996 | Fungus identified in Cerebral spinal fluid by Culture | LOINC | TRUE |  | 0.859 | 6,910 |
| 3000448 | Bacteria # 2 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.858 | 0 |
| 3027326 | Bacteria # 3 identified in Bone by Aerobe culture | LOINC | TRUE |  | 0.857 | 0 |
| 3003905 | Microscopic observation [Identifier] in Specimen by Smear | LOINC | TRUE |  | 0.857 | 10,540 |
| 3008648 | Microscopic observation [Identifier] in Specimen by Macchiavello stain | LOINC | TRUE |  | 0.856 | 0 |
| 3037418 | Microscopic observation [Identifier] in Specimen by Carbol-fuchsin stain | LOINC | TRUE |  | 0.856 | 0 |
| 1469672 | Bacteria identified in Pus by Anaerobe culture | LOINC | TRUE |  | 0.856 | 0 |
| 3036924 | Microscopic observation [Identifier] in Specimen by Gimenez stain | LOINC | TRUE |  | 0.855 | 0 |
| 3014365 | Bacteria # 6 identified in Bone by Aerobe culture | LOINC | TRUE |  | 0.855 | 0 |
| 3036266 | Bacteria # 2 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.854 | 0 |
| 3020963 | Microscopic observation [Identifier] in Specimen by Giemsa stain | LOINC | TRUE |  | 0.854 | 0 |
| 3015360 | Microscopic observation [Identifier] in Specimen by M'Fadyean stain | LOINC | TRUE |  | 0.853 | 0 |
| 3010729 | Bacteria # 5 identified in Bone by Aerobe culture | LOINC | TRUE |  | 0.853 | 0 |
| 3019415 | Bacteria identified in Food by Culture | LOINC | TRUE |  | 0.853 | 0 |
| 3002611 | Bacteria # 4 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.851 | 0 |
| 3010897 | Bacteria # 2 identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.851 | 0 |
| 40770955 | Bacteria identified in Blood product unit by Culture | LOINC | TRUE |  | 0.850 | 3,860 |
| 3020072 | Bacteria # 6 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.850 | 0 |
| 3035949 | Bacteria identified in Bone marrow by Aerobe culture | LOINC | TRUE |  | 0.850 | 0 |
| 3019101 | Bacteria # 6 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.849 | 0 |
| 3001248 | Bacteria # 5 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.849 | 0 |
| 3038131 | Microscopic observation [Identifier] in Specimen by Methenamine silver nitrate stain | LOINC | TRUE |  | 0.848 | 0 |
| 3009602 | Bacteria # 4 identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.848 | 0 |
| 3002416 | Bacteria # 4 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.847 | 0 |
| 3000088 | Virus identified in Cerebral spinal fluid by Culture | LOINC | TRUE |  | 0.847 | 2,970 |
| 3024447 | Bacteria identified in Specimen by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.846 | 125,120 |
| 3044495 | Bacteria identified in Tissue by Culture | LOINC | TRUE |  | 0.846 | 3,220,380 |
| 36305818 | Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.845 | 0 |
| 43533982 | Bacteria identified in Mouth by Culture | LOINC | TRUE |  | 0.842 | 58,690 |
| 3006673 | Bacteria identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.842 | 8,950 |
| 3027689 | Bacteria # 3 identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.842 | 0 |
| 3015532 | Bacteria identified in Bronchial specimen by Aerobe culture | LOINC | TRUE |  | 0.841 | 7,490 |
| 1092021 | Bacteria [#/volume] in Bronchoalveolar lavage by Culture | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 3010121 | Bacteria # 5 identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.840 | 0 |
| 3029151 | Bacteria identified in Bronchial specimen | LOINC | TRUE |  | 0.840 | 81,610 |
| 3003509 | Bacteria # 3 identified in Throat by Aerobe culture | LOINC | TRUE |  | 0.839 | 0 |
| 3040827 | Bacteria identified in Anal by Culture | LOINC | TRUE |  | 0.839 | 32,680 |
| 3039448 | Bacteria identified in Bile fluid by Culture | LOINC | TRUE |  | 0.837 | 33,310 |
| 3024194 | Bacteria identified in Pleural fluid by Culture | LOINC | TRUE |  | 0.837 | 59,260 |
| 46235131 | Bacteria identified in Cerebral spinal fluid by Latex agglutination | LOINC | TRUE |  | 0.835 | 0 |
| 3014765 | Yersinia sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.835 | 11,640 |
| 3036007 | Streptococcus agalactiae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.834 | 41,320 |
| 46234835 | Bacteria identified in Bone marrow by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.829 | 0 |
| 3012966 | Bacteria identified in Tissue by Anaerobe culture | LOINC | TRUE |  | 0.827 | 17,250 |
| 3005214 | Streptococcus.beta-hemolytic [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.827 | 5,460 |
| 3000186 | Fungus identified in Aspirate by Culture | LOINC | TRUE |  | 0.823 | 17,260 |
| 46235760 | Methicillin resistant Staphylococcus aureus [Presence] in Pharynx by Organism specific culture | LOINC | TRUE |  | 0.819 | 0 |
| 3042936 | Bacteria identified in Isolate by Culture | LOINC | TRUE |  | 0.816 | 2,444,890 |
| 1091581 | Methicillin resistant Staphylococcus aureus [Presence] in Skin by Organism specific culture | LOINC | TRUE |  | 0.814 | 0 |
| 3015055 | Bacteria identified in Amniotic fluid by Culture | LOINC | TRUE |  | 0.811 | 0 |
| 3016298 | Mycobacterium sp identified in Cerebral spinal fluid by Organism specific culture | LOINC | TRUE |  | 0.809 | 7,880 |
| 3019902 | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.807 | 5,977,360 |
| 4015191 | Sputum culture for mycobacterium | SNOMED | TRUE |  | 0.803 | 0 |
| 1091594 | Streptococcus.beta-hemolytic [Presence] in Specimen | LOINC | TRUE |  | 0.799 | 0 |
| 3035133 | Fungus identified in Wound by Culture | LOINC | TRUE |  | 0.793 | 11,950 |
| 3001226 | Respiratory syncytial virus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 0.791 | 6,820 |
| 37021170 | Staphylococcus aureus DNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.783 | 3,190 |
| 4015189 | Microbial culture of sputum | SNOMED | TRUE |  | 0.781 | 8,660 |
| 3022562 | Streptococcus pyogenes [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.780 | 96,860 |
| 3011263 | Bordetella pertussis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.776 | 0 |
| 1091253 | Methicillin resistant Staphylococcus aureus [Presence] in Axilla by Organism specific culture | LOINC | TRUE |  | 0.769 | 0 |
| 36305005 | Neisseria meningitidis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.766 | 0 |
| 648072 | Fungus identified in Wound shallow by Culture | LOINC | FALSE |  | 0.766 | 0 |
| 3026966 | Neisseria gonorrhoeae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.764 | 4,500 |
| 3049841 | Bordetella pertussis [Presence] in Nasopharynx by Organism specific culture | LOINC | TRUE |  | 0.762 | 63,730 |
| 4264337 | Mycobacteria culture | SNOMED | TRUE |  | 0.754 | 451,430 |
| 645405 | Fungus identified in Wound deep by Culture | LOINC | FALSE |  | 0.752 | 0 |
| 36659890 | Mycobacterial identification panel - Specimen by Molecular genetics method | LOINC | TRUE |  | 0.743 | 0 |
| 21492788 | Serial sputum smears for diagnosing pulmonary tuberculosis panel - by Acid fast stain | LOINC | TRUE |  | 0.739 | 0 |
| 1175890 | Mycobacterium preliminary growth [Presence] in Sputum by Organism specific culture | LOINC | TRUE |  | 0.733 | 0 |
| 3037952 | Mycoplasma sp and Ureaplasma sp panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.733 | 0 |
| 4267581 | Microbial wet smear for fungus | SNOMED | TRUE |  | 0.723 | 0 |
| 43055688 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen | LOINC | TRUE |  | 0.722 | 109,370 |
| 4270018 | Mycobacteria microscopy, culture and sensitivities | SNOMED | TRUE |  | 0.720 | 0 |
| 43531251 | Microscopic examination of bacterial smear of sputum specimen | SNOMED | TRUE |  | 0.720 | 0 |
| 4231942 | Mycobacterium tuberculosis culture | SNOMED | TRUE |  | 0.718 | 78,690 |
| 40763620 | Respiratory pathogens DNA and RNA 12b panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.718 | 3,990 |
| 1617182 | Acanthamoeba sp and Naegleria fowleri and Balamuthia mandrillaris DNA panel - Specimen | LOINC | TRUE |  | 0.715 | 0 |
| 3018821 | Respiratory Mycoplasma identified in Sputum by Organism specific culture | LOINC | TRUE |  | 0.714 | 0 |
| 1091634 | Fungus [Presence] in Specimen | LOINC | TRUE |  | 0.710 | 0 |
| 36305444 | Trichomonas vaginalis and Mycoplasma genitalium DNA panel - Specimen | LOINC | TRUE |  | 0.709 | 0 |
| 3000494 | Fungus identified in Specimen by Culture | LOINC | TRUE |  | 0.709 | 543,550 |
| 3002951 | Fungus identified in Skin by Culture | LOINC | TRUE |  | 0.708 | 159,350 |
| 36306120 | Microbiology CNAMTS panel - Sputum | LOINC | TRUE |  | 0.708 | 0 |
| 1469485 | Fungus identified in Pus by Culture | LOINC | TRUE |  | 0.707 | 0 |
| 36031450 | Fungal pathogens panel - Tissue by NAA with probe detection | LOINC | TRUE |  | 0.704 | 0 |
| 3019439 | Fungus identified in Tissue by Culture | LOINC | TRUE |  | 0.704 | 8,120 |
| 1761571 | Yeast and Candida sp identification panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.704 | 0 |
| 1092116 | Bacteria DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.704 | 0 |
| 1001706 | Mumps virus RNA and N gene panel - Specimen | LOINC | TRUE |  | 0.703 | 0 |
| 4015310 | Fungal culture, skin, with isolation | SNOMED | TRUE |  | 0.702 | 1,450 |
| 3038738 | Fungus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.701 | 27,900 |
| 40765163 | Bordetella sp DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.699 | 113,860 |
| 44792847 | Tuberculosis culture | SNOMED | TRUE |  | 0.698 | 0 |
| 3029826 | Respiratory pathogens DNA and RNA 12a panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.693 | 40,080 |
| 3032534 | Bordetella pertussis and Bordetella parapertussis DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.693 | 3,580 |
| 3014948 | Fungus # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.691 | 151,960 |
| 3015592 | Fungus identified in Body fluid by Culture | LOINC | TRUE |  | 0.691 | 12,980 |
| 3013607 | Fungus # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.684 | 152,390 |
| 4006847 | Fungal blood culture | SNOMED | TRUE |  | 0.684 | 0 |
| 3029977 | Fungus # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.684 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5395 | -s.aureus-viljely,nenästä |  |  | 233 | 216 | 100% | name | 100 |  |  |  |  |  |  |  |  | Staphylococcus aureus [Presence] in Nose by Organism specific culture |
| 5396 | -tuberkuloosibakteeri,viljely(sisältääainamyös |  |  | 148 | 65 | 100% | name | 100 |  |  | A[49] |  |  |  |  |  | Mycobacterium sp identified in Specimen by Organism specific culture |
| 5397 | -tuberkuloosibakteeri,värjäysjaviljely |  |  | 166 | 141 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mycobacterium sp smear and culture panel - Specimen |
| 5398 | af-baktvi |  |  | 262 | 180 | 100% | name | 100 |  |  | A[55] |  |  | Bakteeri, viljely; -Bakteeri, viljely; Bakteeri, viljely suonikanyylista; Bakteeri, viljely peritoneaalidialyysinesteestä | Aspiration fluid |  | Bacteria identified in Aspirate by Culture |
| 5399 | as-baktvr |  |  | 252 | 145 | 100% | name | 100 |  |  |  |  |  | Bakteeri, värjäys; -Bakteeri, värjäys | Ascitic fluid |  | Microscopic observation [Identifier] in Peritoneal fluid by Gram stain |
| 5400 | bakteeri,jatkoviljely |  |  | 165 | 87 | 100% | name | 100 |  |  | N[25];A[30] | NEG 5% |  |  |  |  | Bacteria identified in Specimen by Culture |
| 5401 | bakteeri,jatkoviljely,veriviljelynäytteestä |  |  | 110 | 40 | 100% | name | 100 |  |  | A[47] |  |  |  |  |  | Bacteria identified in Blood by Culture |
| 5402 | bakteeri,seulontaviljely,steriilitnestemäisetnäytteet |  |  | 141 | 67 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Body fluid by Culture |
| 5403 | bakteeri,viljely |  |  | 101 | 94 | 100% | name | 100 |  |  | N[67];A[9] | NEG 44% |  |  |  |  | Bacteria identified in Specimen by Culture |
| 5404 | bakteeri,viljely(1:aerobitjaanaerobitsyvänäytteestä),märkäeritteestä |  |  | 338 | 153 | 100% | name | 100 |  |  | A[155] |  |  |  |  |  | Bacteria identified in Abscess by Anaerobe+Aerobe culture |
| 5405 | bakteeri,viljely(aerobiviljely,pintamärkä) |  |  | 143 | 101 | 100% | name | 100 |  |  | A[59] |  |  |  |  |  | Bacteria identified in Wound by Aerobe culture |
| 5406 | bakteeri,viljely(ysköksestä,sisältäävärjäyksen) |  |  | 177 | 91 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria smear and culture panel - Sputum |
| 5407 | bakteeri,viljely,ysköksestä |  |  | 252 | 122 | 100% | name | 100 |  |  | A[108] |  |  |  |  |  | Bacteria identified in Sputum by Culture |
| 5408 | bakteeri,viljely1(salmonella,shigella,yersinia,campylobacter) |  |  | 135 | 123 | 100% | name | 100 |  |  | N[11] | NEG 65% |  |  |  |  | Salmonella and Shigella and Yersinia and Campylobacter identified in Stool by Organism specific culture |
| 5409 | bakteeri,viljelyjanuk |  |  | 133 | 129 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria culture and nucleic acid amplification panel - Specimen |
| 5410 | bakteeri,värjäyslikvorista |  |  | 104 | 75 | 100% | name | 100 |  |  | N[12] |  |  |  |  |  | Microscopic observation [Identifier] in Cerebral spinal fluid by Gram stain |
| 5411 | bakteerit,jatkoviljely,uloste |  |  | 116 | 91 | 100% | name | 100 |  |  | N[8] | NEG 16% |  |  |  |  | Bacteria identified in Stool by Culture |
| 5412 | bakteeriviljely,virtsasta |  |  | 463 | 242 | 100% | name | 100 |  |  |  | NEG 34% |  |  |  |  | Bacteria identified in Urine by Culture |
| 5413 | baktvr |  |  | 339 | 248 | 100% | name | 100 |  |  | A[12] |  |  | Bakteeri, värjäys; -Bakteeri, värjäys |  |  | Microscopic observation [Identifier] in Specimen by Gram stain |
| 5414 | bl-bakteeri,viljely,bal-näyte |  |  | 124 | 110 | 100% | name | 100 |  |  | A[14] |  |  |  | Bronchoalveolar lavage |  | Bacteria identified in Bronchoalveolar lavage by Culture |
| 5415 | bl-baktvi |  |  | 307 | 272 | 100% | name | 100 |  |  |  |  |  | Bakteeri, viljely; -Bakteeri, viljely; Bakteeri, viljely suonikanyylista; Bakteeri, viljely peritoneaalidialyysinesteestä | Bronchoalveolar lavage |  | Bacteria identified in Bronchoalveolar lavage by Culture |
| 5416 | bo-baktvi |  |  | 314 | 251 | 100% | name | 100 |  |  |  |  |  | Bakteeri, viljely; -Bakteeri, viljely; Bakteeri, viljely suonikanyylista; Bakteeri, viljely peritoneaalidialyysinesteestä | Bone |  | Bacteria identified in Bone by Culture |
| 5417 | ex-bakteeri,viljely |  |  | 297 | 190 | 100% | name | 100 |  |  | A[172] |  |  |  | Expectorate (sputum) |  | Bacteria identified in Sputum by Culture |
| 5418 | ex-bakteeri,viljely(ysköksestä,sisältäävärjäyksen) |  |  | 173 | 104 | 100% | name | 100 |  |  |  |  |  |  | Expectorate (sputum) |  | Bacteria smear and culture panel - Sputum |
| 5419 | ex-bakteeri,viljelyysköksestä |  |  | 107 | 52 | 100% | name | 100 |  |  | A[40] |  |  |  | Expectorate (sputum) |  | Bacteria identified in Sputum by Culture |
| 5420 | ex-tuberkuloosibakteeri,värjäysjaviljely |  |  | 225 | 112 | 100% | name | 100 |  |  | A[18] | NEG 67% |  |  | Expectorate (sputum) |  | Mycobacterium sp smear and culture panel - Sputum |
| 5421 | f-baktjvi |  |  | 299 | 279 | 100% | name | 100 |  |  | N[19];A[20] | NEG 6% |  | Bakteeri, jatkoviljely | Feces |  | Bacteria identified in Stool by Culture |
| 5422 | fl-bakteeri,värjäys |  |  | 166 | 144 | 100% | name | 100 |  |  | A[81] |  |  |  | Vaginal discharge |  | Microscopic observation [Identifier] in Vaginal fluid by Gram stain |
| 5423 | fl-bakteerivärjäys |  |  | 167 | 145 | 100% | name | 100 |  |  |  |  |  |  | Vaginal discharge |  | Microscopic observation [Identifier] in Vaginal fluid by Gram stain |
| 5424 | li-bakteeri,viljely |  |  | 139 | 130 | 100% | name | 100 |  |  | N[12] | NEG 15% |  |  | Cerebrospinal fluid |  | Bacteria identified in Cerebral spinal fluid by Culture |
| 5425 | pf-baktvr |  |  | 258 | 230 | 100% | name | 100 |  |  |  | NEG 95% |  | Bakteeri, värjäys; -Bakteeri, värjäys | Pleural fluid |  | Microscopic observation [Identifier] in Pleural fluid by Gram stain |
| 5426 | ps-bakteeri,viljely |  |  | 279 | 265 | 100% | name | 100 |  |  | N[15];A[46] |  |  |  | Pharyngeal secretion |  | Bacteria identified in Throat by Culture |
| 5427 | ps-streptokokki,jatkoviljely(seulottunäyte) |  |  | 182 | 158 | 100% | name | 100 |  |  | A[143] | NEG 21% |  |  | Pharyngeal secretion |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 5428 | pu-bakteeri,märkäviljely2,(aerobinen,pinnallisetmärkänäytteet) |  |  | 109 | 61 | 100% | name | 100 |  |  | A[43] |  |  |  | Pus |  | Bacteria identified in Wound by Aerobe culture |
| 5429 | pu-bakteeri,viljely(aerobiviljely,pintamärkä) |  |  | 319 | 238 | 100% | name | 100 |  |  |  |  |  |  | Pus |  | Bacteria identified in Wound by Aerobe culture |
| 5430 | pu-bakteeri,viljely1(aerobitjaanaerobitsyvän |  |  | 225 | 186 | 100% | name | 100 |  |  | A[126] |  |  |  | Pus |  | Bacteria identified in Abscess by Anaerobe+Aerobe culture |
| 5431 | pu-bakteeri,viljely1(punktio-,kudos-,syvänäyt |  |  | 199 | 169 | 100% | name | 100 |  |  | A[114] |  |  |  | Pus |  | Bacteria identified in Abscess by Anaerobe+Aerobe culture |
| 5432 | pu-bakteeri,viljely1anaerobi+aerobi(syvämärkä, |  |  | 214 | 119 | 100% | name | 100 |  |  | A[56] |  |  |  | Pus |  | Bacteria identified in Abscess by Anaerobe+Aerobe culture |
| 5433 | pu-bakteeri,viljely2(aerobitpintamärästä) |  |  | 341 | 282 | 100% | name | 100 |  |  | A[210] |  |  |  | Pus |  | Bacteria identified in Wound by Aerobe culture |
| 5434 | pu-bakteeri,viljely2(pintamärkä,ihoyms.) |  |  | 495 | 353 | 100% | name | 100 |  |  | A[340] |  |  |  | Pus |  | Bacteria identified in Wound by Aerobe culture |
| 5435 | pu-bakteeri,viljely2aerobiviljely(pintamärkä, |  |  | 159 | 101 | 100% | name | 100 |  |  | A[49] |  |  |  | Pus |  | Bacteria identified in Wound by Aerobe culture |
| 5436 | pu-sieni,viljely(syväsieniviljely,sisältäävärjäyksen) |  |  | 121 | 104 | 100% | name | 100 |  |  |  |  |  |  | Pus |  | Fungus smear and culture panel - Wound |
| 5437 | sieni,viljely(syväsieniviljely,sisältääväräjyksen) |  |  | 128 | 99 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fungus smear and culture panel - Specimen |
| 5438 | sienvi,viljely(pintasieniviljely,sisältäävärjäyksen) |  |  | 473 | 386 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fungus smear and culture panel - Specimen |
| 5439 | sienvr |  |  | 174 | 146 | 100% | name | 100 |  |  |  |  |  | -Sieni, värjäys |  |  | Microscopic observation [Identifier] in Specimen by Fungal stain |
| 5440 | sy-bakteeri,värjäys |  |  | 375 | 310 | 100% | name | 100 |  |  | N[69] | NEG 87% |  |  | Synovial fluid |  | Microscopic observation [Identifier] in Synovial fluid by Gram stain |
| 5441 | tuberkuloosibakteeri,värjäysjaviljely,muunäyte |  |  | 263 | 169 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mycobacterium sp smear and culture panel - Specimen |
| 5442 | tuberkuloosibakteeri,värjäysjaviljely,ysköksestä |  |  | 316 | 103 | 100% | name | 100 |  |  | A[16] |  |  |  |  |  | Mycobacterium sp smear and culture panel - Sputum |
| 5443 | u-bakteeri,erikoisviljely |  |  | 125 | 81 | 100% | name | 100 |  |  | A[34] | NEG 12% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 5444 | u-bakteeri,jatkoviljely,seulottun{yt |  |  | 175 | 113 | 100% | name | 100 |  |  | N[108] | NEG 13% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 5445 | u-bakteeri,jatkoviljely,seulottunäyt |  |  | 117 | 76 | 100% | name | 100 |  |  | A[102] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 5446 | u-bakteeri,jatkoviljelyseulottunäyte(ko) |  |  | 103 | 65 | 100% | name | 100 |  |  | N[95];A[8] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 5447 | u-bakteeri,viljely,seulottupositiivinen |  |  | 108 | 71 | 100% | name | 100 |  |  |  | NEG 8% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 5448 | u-bakteeri,viljely,virtsa |  |  | 379 | 211 | 100% | name | 100 |  |  | N[379] | POS 16%, NEG 44% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 5449 | u-bakteerijatkoviljely |  |  | 265 | 136 | 100% | name | 100 |  |  |  | NEG 28% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 5450 | u-bakteeriviljely |  |  | 254 | 157 | 100% | name | 100 |  |  | N[50] | NEG 64% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 5451 | u-baktvi2 |  |  | 283 | 241 | 100% | name | 100 |  |  |  |  |  | Bakteeri, viljely 2 (Clostridium difficile, Staphylococcus aureus, candida); Bakteeri, viljely 2 (aerobiviljely, pintamärkä) | Urine |  | Bacteria identified in Urine by Culture |
| 5452 | virtsanjatkoviljely,seulottunäyte |  |  | 183 | 106 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Urine by Culture |

