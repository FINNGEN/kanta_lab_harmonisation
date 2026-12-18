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
Here is group 1120.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1761492 | Campylobacter sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 1.000 | 0 |
| 1175680 | Candida auris [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 0 |
| 3011298 | Bacteria identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.981 | 565,670 |
| 3039355 | Methicillin resistant Staphylococcus aureus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 0.980 | 44,330 |
| 3000494 | Fungus identified in Specimen by Culture | LOINC | TRUE |  | 0.969 | 543,550 |
| 3019902 | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.965 | 5,977,360 |
| 3009171 | Fungus identified in Blood by Culture | LOINC | TRUE |  | 0.962 | 8,250 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.950 | 3,361,380 |
| 3051608 | Shigella sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.944 | 0 |
| 3023601 | Vancomycin resistant enterococcus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.943 | 68,020 |
| 42529408 | Campylobacter sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.943 | 0 |
| 42529406 | Shigella sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.937 | 0 |
| 46235760 | Methicillin resistant Staphylococcus aureus [Presence] in Pharynx by Organism specific culture | LOINC | TRUE |  | 0.935 | 0 |
| 1616369 | Campylobacter sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.931 | 0 |
| 3014765 | Yersinia sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.928 | 11,640 |
| 3013978 | Campylobacter sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.924 | 670,600 |
| 3026389 | Candida sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.922 | 42,010 |
| 3022562 | Streptococcus pyogenes [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.921 | 96,860 |
| 3020356 | Listeria sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.917 | 0 |
| 3024447 | Bacteria identified in Specimen by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.916 | 125,120 |
| 3036007 | Streptococcus agalactiae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.914 | 41,320 |
| 36305818 | Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.908 | 0 |
| 3044387 | Bacteria # 2 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.907 | 0 |
| 3013607 | Fungus # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.902 | 152,390 |
| 37019773 | Bacteria identified in Genital specimen by Anaerobe culture | LOINC | TRUE |  | 0.900 | 0 |
| 1761558 | Vancomycin resistant enterococcus [Identifier] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.899 | 0 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.898 | 0 |
| 40762244 | Vancomycin resistant enterococcus [Presence] in Urine by Organism specific culture | LOINC | TRUE |  | 0.896 | 0 |
| 3046547 | Bacteria # 3 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.896 | 0 |
| 3043307 | Bacteria # 4 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.895 | 0 |
| 3020560 | Listeria sp [Presence] in Milk by Organism specific culture | LOINC | TRUE |  | 0.895 | 0 |
| 3014948 | Fungus # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.895 | 151,960 |
| 3053028 | Streptococcus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.894 | 5,980 |
| 3000455 | Bacteria identified in Stool by Anaerobe culture | LOINC | TRUE |  | 0.892 | 0 |
| 3034456 | Yeast [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.892 | 14,660 |
| 1091581 | Methicillin resistant Staphylococcus aureus [Presence] in Skin by Organism specific culture | LOINC | TRUE |  | 0.892 | 0 |
| 3012966 | Bacteria identified in Tissue by Anaerobe culture | LOINC | TRUE |  | 0.892 | 17,250 |
| 3011033 | Fungus # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 151,950 |
| 3046138 | Fungus # 5 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 1470017 | Fungus # 2 identified in Blood by Culture | LOINC | TRUE |  | 0.890 | 0 |
| 3027244 | Fungus identified in Specimen by Environmental culture | LOINC | TRUE |  | 0.889 | 7,540 |
| 3046504 | Bacteria # 5 identified in Specimen by Anaerobe culture | LOINC | TRUE |  | 0.888 | 0 |
| 3009504 | Listeria sp [Presence] in Cheese by Organism specific culture | LOINC | TRUE |  | 0.888 | 0 |
| 3052845 | Fungus # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.888 | 0 |
| 3016437 | Bacteria identified in Aspirate by Anaerobe culture | LOINC | TRUE |  | 0.887 | 5,930 |
| 1469621 | Fungus # 3 identified in Blood by Culture | LOINC | TRUE |  | 0.884 | 0 |
| 40762243 | Vancomycin resistant enterococcus [Presence] in Anal by Organism specific culture | LOINC | TRUE |  | 0.884 | 0 |
| 3034171 | Yeast [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.884 | 2,560,900 |
| 3029977 | Fungus # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.883 | 0 |
| 3049736 | Fungus # 7 identified in Specimen by Culture | LOINC | TRUE |  | 0.881 | 0 |
| 3050898 | Methicillin resistant Staphylococcus aureus [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.880 | 0 |
| 3033427 | Fungus identified in Specimen | LOINC | TRUE |  | 0.879 | 3,560 |
| 1091341 | Vancomycin resistant enterococcus [Presence] in Specimen | LOINC | TRUE |  | 0.878 | 0 |
| 3024135 | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.876 | 60,470 |
| 645112 | Stenotrophomonas maltophilia.multidrug resistant [Presence] in Specimen by Organism specific culture | LOINC | FALSE |  | 0.871 | 0 |
| 1469485 | Fungus identified in Pus by Culture | LOINC | TRUE |  | 0.870 | 0 |
| 3000186 | Fungus identified in Aspirate by Culture | LOINC | TRUE |  | 0.870 | 17,260 |
| 3026966 | Neisseria gonorrhoeae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.867 | 4,500 |
| 3036000 | Streptococcus agalactiae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.866 | 196,250 |
| 40766210 | Pseudomonas aeruginosa.multidrug resistant isolate [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.866 | 0 |
| 36305005 | Neisseria meningitidis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.866 | 0 |
| 3038738 | Fungus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.863 | 27,900 |
| 3025468 | Yersinia sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.861 | 9,020 |
| 3019439 | Fungus identified in Tissue by Culture | LOINC | TRUE |  | 0.859 | 8,120 |
| 3012167 | Candida sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 3015592 | Fungus identified in Body fluid by Culture | LOINC | TRUE |  | 0.853 | 12,980 |
| 3012568 | Campylobacter sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.853 | 3,440 |
| 3011263 | Bordetella pertussis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 1259757 | Campylobacter and Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.850 | 0 |
| 3030526 | Mycobacterium sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.849 | 162,980 |
| 3014940 | Shigella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.849 | 0 |
| 42529404 | Yersinia enterocolitica [Presence] in Specimen by Culture | LOINC | TRUE |  | 0.847 | 0 |
| 37020877 | Listeria sp identified in Isolate by Organism specific culture | LOINC | TRUE |  | 0.847 | 0 |
| 3021697 | Fungus identified in Bone marrow by Culture | LOINC | TRUE |  | 0.846 | 0 |
| 1091758 | Aeromonas sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.846 | 0 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.845 | 60,350 |
| 3047455 | Cryptococcus neoformans [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.843 | 0 |
| 1616908 | Candida auris DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.843 | 0 |
| 3042645 | Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.842 | 547,870 |
| 3013430 | Campylobacter sp identified in Body fluid by Organism specific culture | LOINC | TRUE |  | 0.841 | 0 |
| 1091253 | Methicillin resistant Staphylococcus aureus [Presence] in Axilla by Organism specific culture | LOINC | TRUE |  | 0.841 | 0 |
| 42529410 | Plesiomonas shigelloides [Presence] in Stool by Culture | LOINC | TRUE |  | 0.840 | 0 |
| 1175201 | Chlamydia trachomatis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.839 | 0 |
| 1176352 | Trichomonas vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.839 | 0 |
| 36304847 | Helicobacter pylori [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.839 | 0 |
| 3046492 | Brucella sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.837 | 0 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.836 | 29,610 |
| 3002951 | Fungus identified in Skin by Culture | LOINC | TRUE |  | 0.836 | 159,350 |
| 3043075 | Burkholderia sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.836 | 0 |
| 1260070 | Yersinia enterocolitica biotype [Presence] in Stool | LOINC | TRUE |  | 0.835 | 0 |
| 37020248 | Candida auris DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.835 | 6,150 |
| 3030343 | Yersinia pestis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.833 | 0 |
| 3047233 | Neisseria sp identified in Throat by Organism specific culture | LOINC | TRUE |  | 0.832 | 0 |
| 3029742 | Clostridium botulinum [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.832 | 0 |
| 647359 | Yeast [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.832 | 0 |
| 36304350 | Candida auris ITS2 gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.832 | 0 |
| 40758442 | Yeast [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.830 | 7,100 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.830 | 15,520 |
| 3025633 | Candida sp identified in Saliva (oral fluid) by Organism specific culture | LOINC | TRUE |  | 0.826 | 0 |
| 1176136 | Gardnerella vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.826 | 0 |
| 36031871 | Candida auris DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.826 | 5,810 |
| 36031763 | Candida auris DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.825 | 0 |
| 3045581 | Herpes simplex virus 1 [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.824 | 0 |
| 4252860 | Bone marrow culture | SNOMED | TRUE |  | 0.822 | 0 |
| 3042263 | Yeast identified in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.821 | 0 |
| 3006425 | Neisseria gonorrhoeae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.818 | 0 |
| 46236183 | Bacillus cereus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.818 | 0 |
| 3023461 | Yersinia sp identified in Dairy product by Organism specific culture | LOINC | TRUE |  | 0.817 | 0 |
| 3035133 | Fungus identified in Wound by Culture | LOINC | TRUE |  | 0.816 | 11,950 |
| 1761571 | Yeast and Candida sp identification panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.815 | 0 |
| 43534061 | Staphylococcus aureus methicillin resistance SCCmec [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.814 | 51,210 |
| 3006863 | Aeromonas sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.812 | 80,560 |
| 3030926 | Yersinia pestis [Presence] in Isolate by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |
| 1617684 | Cryptococcus sp [Presence] in Isolate by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |
| 1260126 | Yersinia enterocolitica O:5 Ab [Presence] in Stool | LOINC | TRUE |  | 0.810 | 0 |
| 3020321 | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.808 | 216,800 |
| 1470002 | Bacteria identified in Abscess by Anaerobe culture | LOINC | TRUE |  | 0.808 | 0 |
| 40763313 | Bacteria identified in Bone marrow by Culture | LOINC | TRUE |  | 0.804 | 0 |
| 4304958 | Vancomycin resistant Enterococcus culture | SNOMED | TRUE |  | 0.803 | 0 |
| 4328024 | Vancomycin resistant Enterococcus isolated by culture | SNOMED | TRUE |  | 0.802 | 0 |
| 645405 | Fungus identified in Wound deep by Culture | LOINC | FALSE |  | 0.800 | 0 |
| 1175793 | Methicillin resistant Staphylococcus aureus (MRSA) DNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.799 | 28,090 |
| 3038950 | Acinetobacter sp multidrug resistant identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.797 | 0 |
| 21491103 | Multiple drug resistant gram negative organism [Identifier] in Specimen by Culture | LOINC | TRUE |  | 0.795 | 15,120 |
| 36305217 | Fungus identified in Pleural fluid by Culture | LOINC | TRUE |  | 0.793 | 12,100 |
| 46236372 | Staphylococcus aureus methicillin resistance SCCmec+orfX junction [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.785 | 1,750 |
| 46235561 | Vancomycin resistance vanD gene [Presence] by Molecular method | LOINC | TRUE |  | 0.770 | 0 |
| 43055052 | Vancomycin resistance vanB gene [Presence] by Molecular method | LOINC | TRUE |  | 0.768 | 1,260 |
| 37021285 | Candida sp and Gardnerella vaginalis and Trichomonas vaginalis DNA panel - Vaginal fluid by Probe | LOINC | TRUE |  | 0.751 | 0 |
| 1761484 | Gram negative bacteria.colistin resistant identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.749 | 0 |
| 36659824 | Bacteria.carbapenem resistant identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.749 | 0 |
| 46236285 | Enterobacteriaceae.carbapenem resistant [Presence] in Anorectal or stool specimen by Organism specific culture | LOINC | TRUE |  | 0.749 | 55,400 |
| 21492856 | Neisseria gonorrhoeae [Presence] in Anorectal by Organism specific culture | LOINC | TRUE |  | 0.736 | 0 |
| 4045337 | Trichomonas culture | SNOMED | TRUE |  | 0.736 | 10,010 |
| 3032246 | Trichomonas vaginalis Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.719 | 11,020 |
| 37019758 | Vaginal pathogens panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.716 | 0 |
| 1469798 | Fungus identified in Vaginal fluid by Culture | LOINC | TRUE |  | 0.716 | 0 |
| 4045153 | Trichomonas vaginalis detection | SNOMED | TRUE |  | 0.714 | 0 |
| 3035949 | Bacteria identified in Bone marrow by Aerobe culture | LOINC | TRUE |  | 0.702 | 0 |
| 3045749 | Viable cells/cells in Bone marrow | LOINC | TRUE | % | 0.701 | 0 |
| 3050675 | Wet mount panel - Vaginal fluid | LOINC | TRUE |  | 0.698 | 4,990 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.696 | 61,170 |
| 3039938 | Macroblasts/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.691 | 0 |
| 1091264 | Cells.recipient derived/cells in Bone marrow by Molecular genetics method --post stem cell transplant | LOINC | TRUE | % | 0.684 | 0 |
| 3039404 | Other cells/cells in Bone marrow | LOINC | TRUE | % | 0.678 | 4,590 |
| 3029330 | CD61 cells/cells in Bone marrow | LOINC | TRUE | % | 0.675 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5453 | -anaerobibakteeriviljely |  |  | 204 | 186 | 100% | name | 100 |  |  | A[6] |  |  |  |  |  | Bacteria identified in Specimen by Anaerobic culture |
| 5454 | -candida,viljely |  |  | 157 | 149 | 100% | name | 100 |  |  | N[9];A[51] |  |  |  |  |  | Candida sp [Presence] in Specimen by Organism specific culture |
| 5455 | -candidaauris,viljely |  |  | 168 | 40 | 100% | name | 100 |  |  |  | NEG 8% |  |  |  |  | Candida auris [Presence] in Specimen by Organism specific culture |
| 5456 | -listvi |  |  | 423 | 370 | 100% | name | 100 |  |  | N[85];A[7] | NEG 3% | -Listeria, viljely |  |  |  | Listeria sp [Presence] in Specimen by Organism specific culture |
| 5457 | -mdrsjvi |  |  | 253 | 166 | 100% | name | 100 |  |  | A[13] |  | -Moniresistentit gramnegatiiviset sauvat, jatkoviljely |  |  |  | Gram negative bacteria.multidrug resistant [Presence] in Specimen by Organism specific culture |
| 5458 | -metisilliiniresistentinstaphylococcusaureus(mrsa),viljely |  |  | 268 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Specimen by Organism specific culture |
| 5459 | -moniresistentitgram-negatiivisetsauvat,viljely |  |  | 220 | 79 | 100% | name | 100 |  |  |  |  |  |  |  |  | Gram negative bacteria.multidrug resistant [Presence] in Specimen by Organism specific culture |
| 5460 | -moniresistentitgramnegatiivisetsauvat,viljely |  |  | 361 | 161 | 100% | name | 100 |  |  |  | NEG 19% |  |  |  |  | Gram negative bacteria.multidrug resistant [Presence] in Specimen by Organism specific culture |
| 5461 | -resistentitgramnegatiivisetsauvat,viljely |  |  | 476 | 220 | 100% | name | 100 |  |  | N[24] | NEG 39% |  |  |  |  | Gram negative bacteria.multidrug resistant [Presence] in Specimen by Organism specific culture |
| 5462 | -streptokokki,viljely |  |  | 235 | 191 | 100% | name | 100 |  |  | A[8] | NEG 88% |  |  |  |  | Streptococcus sp [Presence] in Specimen by Organism specific culture |
| 5463 | b-sienvi |  |  | 479 | 330 | 100% | name | 100 |  |  | N[29] | NEG 37% | B -Sieni, viljely |  | Blood |  | Fungi identified in Blood by Culture |
| 5464 | bm-soluvi |  |  | 105 | 96 | 100% | name | 100 |  |  | A[6] |  | Bm-Soluviljely |  | Bone marrow |  | Cells identified in Bone marrow by Culture |
| 5465 | candidaauris,viljely |  |  | 174 | 39 | 100% | name | 100 |  |  |  | NEG 22% |  |  |  |  | Candida auris [Presence] in Specimen by Organism specific culture |
| 5466 | f-campylobacter,viljely |  |  | 171 | 167 | 100% | name | 100 |  |  |  | NEG 6% |  |  | Feces |  | Campylobacter sp [Presence] in Stool by Organism specific culture |
| 5467 | f-campylobakteeri,viljely |  |  | 139 | 129 | 100% | name | 100 |  |  | N[118];A[10] | NEG 10% |  |  | Feces |  | Campylobacter sp [Presence] in Stool by Organism specific culture |
| 5468 | f-shigella,viljely |  |  | 309 | 295 | 100% | name | 100 |  |  | N[300] | NEG 7% |  |  | Feces |  | Shigella sp [Presence] in Stool by Organism specific culture |
| 5469 | f-yersinia,viljely |  |  | 311 | 297 | 100% | name | 100 |  |  | N[295] | NEG 7% |  |  | Feces |  | Yersinia sp [Presence] in Stool by Organism specific culture |
| 5470 | fl-hiivaviljely |  |  | 155 | 128 | 100% | name | 100 |  |  | N[8];A[11] | NEG 28% |  |  | Vaginal discharge |  | Yeast [Presence] in Vaginal fluid by Organism specific culture |
| 5471 | fl-trihivi |  |  | 325 | 195 | 100% | name | 100 |  |  | N[293] |  | Fl-Trichomonas ja hiiva, viljely |  | Vaginal discharge |  | Trichomonas vaginalis and Yeast culture panel - Vaginal fluid |
| 5472 | metisilliiniresistentinstaphylococcusaureus(mrs |  |  | 166 | 65 | 100% | name | 100 |  |  | N[104] | NEG 77% |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Specimen by Organism specific culture |
| 5473 | metisilliiniresistenttistaph.aureus,viljelyne |  |  | 294 | 144 | 100% | name | 100 |  |  | N[122] |  |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Nose by Organism specific culture |
| 5474 | metisilliiniresistenttistaph.aureus,viljelyni |  |  | 295 | 144 | 100% | name | 100 |  |  | N[122] |  |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Throat by Organism specific culture |
| 5475 | metisilliiniresistenttistaph.aureus,viljelype |  |  | 296 | 144 | 100% | name | 100 |  |  | N[123] | NEG 96% |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Perineum by Organism specific culture |
| 5476 | metisilliiniresistenttistaphylococcusaureus(mrsa),seulontaviljely |  |  | 146 | 63 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Specimen by Organism specific culture |
| 5477 | moniresistentitgramnegatiivis |  |  | 164 | 75 | 100% | name | 100 |  |  |  | NEG 77% |  |  |  |  | Gram negative bacteria.multidrug resistant [Presence] in Specimen by Organism specific culture |
| 5478 | moniresistentitgramnegatiivisetsauvat,viljely |  |  | 371 | 148 | 100% | name | 100 |  |  |  | NEG 49% |  |  |  |  | Gram negative bacteria.multidrug resistant [Presence] in Specimen by Organism specific culture |
| 5479 | ps-streptokokki,viljely,nielu |  |  | 448 | 392 | 100% | name | 100 |  |  | A[59] | NEG 50% |  |  | Pharyngeal secretion |  | Streptococcus sp [Presence] in Throat by Organism specific culture |
| 5480 | pu-sieni,viljely |  |  | 313 | 261 | 100% | name | 100 |  |  | A[49] | NEG 2% |  |  | Pus |  | Fungi identified in Abscess by Culture |
| 5481 | resistentitgramnegatiivisetsauvat,viljely |  |  | 455 | 224 | 100% | name | 100 |  |  | N[162] | NEG 20% |  |  |  |  | Gram negative bacteria.multidrug resistant [Presence] in Specimen by Organism specific culture |
| 5482 | sieni,viljely |  |  | 414 | 357 | 100% | name | 100 |  |  | N[180];A[31] |  |  |  |  |  | Fungi identified in Specimen by Culture |
| 5483 | vankomysiiniresistenttienterokokki,viljely |  |  | 210 | 55 | 100% | name | 100 |  |  |  | NEG 44% |  |  |  |  | Enterococcus sp.vancomycin resistant [Presence] in Specimen by Organism specific culture |

