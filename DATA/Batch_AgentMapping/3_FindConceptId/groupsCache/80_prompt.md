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
Here is group 80.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1761492 | Campylobacter sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 1.000 | 0 |
| 1092359 | Campylobacter sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3013139 | Helicobacter pylori Ag [Presence] in Stool | LOINC | TRUE |  | 1.000 | 78,460 |
| 36306090 | Helicobacter pylori [Presence] in Tissue by Organism specific culture | LOINC | TRUE |  | 1.000 | 16,300 |
| 3018195 | Helicobacter pylori IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 90,710 |
| 3004806 | Helicobacter pylori IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 45,800 |
| 3015479 | Mycobacterium sp identified in Blood by Organism specific culture | LOINC | TRUE |  | 1.000 | 18,300 |
| 3005702 | Mycobacterium sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 492,150 |
| 40764129 | Campylobacter jejuni DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 1,550 |
| 3016410 | Helicobacter pylori IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.953 | 68,040 |
| 3027491 | Helicobacter pylori IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.946 | 385,060 |
| 3045304 | Campylobacter jejuni IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.945 | 0 |
| 3017895 | Helicobacter pylori Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.945 | 29,460 |
| 3007894 | Helicobacter pylori IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.944 | 166,590 |
| 3042731 | Campylobacter jejuni IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.943 | 0 |
| 42529011 | Campylobacter jejuni IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.943 | 0 |
| 42529408 | Campylobacter sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.943 | 0 |
| 3011630 | Helicobacter pylori [Presence] in Stomach by urea breath test | LOINC | TRUE |  | 0.940 | 557,400 |
| 1469649 | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 3016100 | Helicobacter pylori Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.938 | 263,890 |
| 3029221 | Campylobacter sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 28,400 |
| 3030526 | Mycobacterium sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.937 | 162,980 |
| 3043183 | Mycobacterium sp # 2 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.936 | 0 |
| 3005462 | Campylobacter sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.933 | 10,200 |
| 1616369 | Campylobacter sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.931 | 0 |
| 3044978 | Mycobacterium sp # 5 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.930 | 0 |
| 40767123 | Mycobacterium sp [Presence] in Blood by Organism specific culture | LOINC | TRUE |  | 0.928 | 0 |
| 3045340 | Mycobacterium sp # 4 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.926 | 0 |
| 3047316 | Mycobacterium sp # 3 identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.925 | 0 |
| 3013978 | Campylobacter sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.924 | 670,600 |
| 3024901 | Mycobacterium sp identified in Bronchial specimen by Organism specific culture | LOINC | TRUE |  | 0.923 | 51,520 |
| 3038177 | Helicobacter pylori Ab [Presence] in Serum | LOINC | TRUE |  | 0.922 | 349,210 |
| 21492861 | Helicobacter pylori Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.921 | 1,420 |
| 42870368 | Campylobacter sp DNA.diarrheagenic [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.920 | 88,320 |
| 3027544 | Mycobacterium sp identified in Sputum by Organism specific culture | LOINC | TRUE |  | 0.915 | 513,680 |
| 3016649 | Mycobacterium sp identified in Tissue by Organism specific culture | LOINC | TRUE |  | 0.914 | 12,170 |
| 3040454 | Campylobacter sp IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.911 | 0 |
| 3021457 | Helicobacter pylori Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.910 | 27,120 |
| 3010921 | Helicobacter pylori IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.909 | 16,270 |
| 3036814 | Helicobacter pylori [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.909 | 22,400 |
| 1617249 | Fungus and Mycobacterium sp identified in Blood by Organism specific culture | LOINC | TRUE |  | 0.909 | 0 |
| 3042631 | Mycobacterium sp identified in Specimen | LOINC | TRUE |  | 0.907 | 2,450 |
| 1988374 | Campylobacter sp Ab panel - Serum | LOINC | TRUE |  | 0.907 | 0 |
| 3966289 | Campylobacter jejuni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.906 | 0 |
| 3037650 | Campylobacter sp IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.904 | 0 |
| 646872 | Helicobacter pylori IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.901 | 0 |
| 1092255 | Campylobacter sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.901 | 0 |
| 40761882 | Campylobacter jejuni IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.900 | 0 |
| 3008258 | Mycobacterium sp identified in Body fluid by Organism specific culture | LOINC | TRUE |  | 0.900 | 11,000 |
| 3965358 | Campylobacter coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 40761883 | Campylobacter jejuni IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.897 | 0 |
| 1175890 | Mycobacterium preliminary growth [Presence] in Sputum by Organism specific culture | LOINC | TRUE |  | 0.897 | 0 |
| 3007161 | Mycobacterium sp identified in Bone marrow by Organism specific culture | LOINC | TRUE |  | 0.896 | 0 |
| 649355 | Helicobacter pylori IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.895 | 0 |
| 3041465 | Campylobacter sp IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.894 | 0 |
| 3043654 | Campylobacter sp IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.891 | 0 |
| 3966224 | Campylobacter upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.889 | 0 |
| 3027696 | Helicobacter pylori Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.887 | 0 |
| 37158668 | Presence of Helicobacter pylori in stool | SNOMED | TRUE |  | 0.884 | 0 |
| 645126 | Helicobacter pylori Ab [Measurement] in Serum | LOINC | FALSE |  | 0.883 | 0 |
| 3047331 | Helicobacter pylori [Presence] in Gastric fluid by Organism specific culture | LOINC | TRUE |  | 0.883 | 0 |
| 3006750 | Campylobacter jejuni Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.882 | 0 |
| 3038846 | Helicobacter pylori IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.881 | 0 |
| 3004178 | Mycobacterium sp identified in Urine by Organism specific culture | LOINC | TRUE |  | 0.881 | 4,180 |
| 3015241 | Mycobacterium sp identified in Aspirate by Organism specific culture | LOINC | TRUE |  | 0.881 | 4,080 |
| 648272 | Helicobacter pylori Ag [Measurement] in Stool | LOINC | FALSE |  | 0.879 | 0 |
| 3005425 | Helicobacter pylori Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.879 | 0 |
| 37172206 | Campylobacter jejuni IgG antibody titre in serum | SNOMED | TRUE |  | 0.876 | 0 |
| 1616367 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.876 | 0 |
| 1988597 | Helicobacter pylori Ab panel - Serum | LOINC | TRUE |  | 0.874 | 0 |
| 648468 | Mycobacterium preliminary growth [Presence] in Specimen by Organism specific culture | LOINC | FALSE |  | 0.872 | 0 |
| 3013058 | Helicobacter pylori IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.870 | 135,490 |
| 36304847 | Helicobacter pylori [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.869 | 0 |
| 3016966 | Campylobacter fetus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.861 | 0 |
| 3026193 | Helicobacter pylori Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.859 | 4,800 |
| 3012568 | Campylobacter sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.853 | 3,440 |
| 1259757 | Campylobacter and Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.850 | 0 |
| 3028450 | Bacillus anthracis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.848 | 0 |
| 42870575 | Campylobacter fetus Ab [Presence] in Serum | LOINC | TRUE |  | 0.847 | 0 |
| 43054991 | Microscopic observation [Presence] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.846 | 39,460 |
| 1091758 | Aeromonas sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.846 | 0 |
| 3035587 | Mycobacterium avium ss paratuberculosis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.845 | 0 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.845 | 60,350 |
| 3022474 | Helicobacter pylori IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.844 | 9,400 |
| 3035653 | Mycoplasma pneumoniae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.844 | 9,960 |
| 3011945 | Helicobacter pylori IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.842 | 4,720 |
| 3013430 | Campylobacter sp identified in Body fluid by Organism specific culture | LOINC | TRUE |  | 0.841 | 0 |
| 3028499 | Campylobacter fetus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.840 | 1,150 |
| 40763578 | Helicobacter pylori IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.835 | 0 |
| 1175949 | Helicobacter pylori DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.835 | 0 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.834 | 0 |
| 1175779 | Mycobacterium preliminary growth [Presence] in Tissue by Organism specific culture | LOINC | TRUE |  | 0.830 | 0 |
| 42870574 | Campylobacter jejuni Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.824 | 0 |
| 3053301 | Helicobacter pylori DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.818 | 6,860 |
| 37021489 | Mycobacterium preliminary growth [Presence] in Body fluid by Organism specific culture | LOINC | TRUE |  | 0.817 | 0 |
| 3043367 | Bordetella pertussis [Presence] in Sputum by Organism specific culture | LOINC | TRUE |  | 0.816 | 0 |
| 3016829 | Helicobacter pylori [Quantitative] in Stomach by urea breath test | LOINC | TRUE |  | 0.813 | 1,260 |
| 3024329 | Campylobacter sp rRNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.812 | 0 |
| 1246418 | Detection of Helicobacter pylori antigen in stool | SNOMED | TRUE |  | 0.809 | 0 |
| 646264 | Mycobacterium preliminary growth [Presence] in Pleural fluid by Organism specific culture | LOINC | FALSE |  | 0.808 | 0 |
| 3034361 | Cryptosporidium sp [Presence] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.805 | 0 |
| 3041463 | Helicobacter pylori IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.799 | 0 |
| 3011878 | Mycoplasma sp+Ureaplasma sp [Presence] in Tissue by Organism specific culture | LOINC | TRUE |  | 0.794 | 0 |
| 3018182 | Toxoplasma gondii [Presence] in Tissue by Organism specific culture | LOINC | TRUE |  | 0.793 | 0 |
| 3018239 | Cytomegalovirus [Presence] in Tissue by Organism specific culture | LOINC | TRUE |  | 0.792 | 0 |
| 4057320 | Helicobacter detected by breath test | SNOMED | TRUE |  | 0.792 | 0 |
| 3011588 | Microscopic observation [Identifier] in Sputum by Acid fast stain | LOINC | TRUE |  | 0.792 | 417,360 |
| 36660725 | Microscopic observation [Presence] in Sputum by Acid fast stain --3rd specimen | LOINC | TRUE |  | 0.788 | 0 |
| 3015729 | Leptospira sp [Presence] in Tissue by Organism specific culture | LOINC | TRUE |  | 0.786 | 0 |
| 36304271 | Microscopic observation [Presence] in Lower respiratory specimen by Acid fast stain.Kinyoun | LOINC | TRUE |  | 0.781 | 0 |
| 36303760 | Microscopic observation [Presence] in Pleural fluid by Acid fast stain | LOINC | TRUE |  | 0.780 | 0 |
| 3032502 | Helicobacter pylori Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.780 | 1,880 |
| 40484957 | Helicobacter pylori isolated in gastric fluid by organism specific culture | SNOMED | TRUE |  | 0.779 | 0 |
| 3005910 | Mycobacterium avium ss paratuberculosis [Presence] in Stool by Acid fast stain.Ziehl-Neelsen | LOINC | TRUE |  | 0.777 | 0 |
| 36659990 | Microscopic observation [Presence] in Sputum by Acid fast stain --2nd specimen | LOINC | TRUE |  | 0.776 | 0 |
| 3000450 | Mycobacterium avium ss paratuberculosis [Presence] in Tissue by Acid fast stain.Ziehl-Neelsen | LOINC | TRUE |  | 0.774 | 0 |
| 443363 | Acid-fast bacilli in sputum | SNOMED | TRUE |  | 0.771 | 0 |
| 36304858 | Microscopic observation [Presence] in Isolate by Acid fast stain | LOINC | TRUE |  | 0.770 | 0 |
| 3027744 | Microscopic observation [Identifier] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.767 | 123,230 |
| 4145898 | Helicobacter pylori breath test finding | SNOMED | TRUE |  | 0.766 | 0 |
| 3035662 | Isoniazid [Susceptibility] | LOINC | TRUE |  | 0.750 | 0 |
| 4064762 | Helicobacter pylori breath test | SNOMED | TRUE |  | 0.748 | 23,830 |
| 3003862 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.745 | 0 |
| 3007039 | Tobramycin [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.744 | 0 |
| 37392839 | Helicobacter breath test | SNOMED | TRUE |  | 0.736 | 7,290 |
| 44790227 | Urea breath test | SNOMED | TRUE |  | 0.735 | 26,420 |
| 3010213 | Para aminosalicylate [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.735 | 0 |
| 3022242 | Isoniazid [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.735 | 3,840 |
| 3015950 | Clofazimine [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.733 | 0 |
| 3009916 | Ampicillin+Sulbactam [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.731 | 0 |
| 1989363 | Rifapentine [Susceptibility] | LOINC | TRUE |  | 0.730 | 0 |
| 3029356 | Cefotaxime [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.730 | 0 |
| 3011071 | Ethambutol [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.727 | 3,840 |
| 44790165 | C14 urea helicobacter pylori breath test | SNOMED | TRUE |  | 0.701 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3690 | -mycobacteriumtuberculossis,värjäys |  |  | 551 | 273 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mycobacterium tuberculosis [Presence] in Specimen by Acid fast stain |
| 3691 | -tbevi |  |  | 4581 | 3302 | 100% | name | 100 |  |  | A[12] | NEG 67% | -Mycobacterium, erikoisviljely |  |  |  | Mycobacterium sp identified in Specimen by Organism specific culture |
| 3692 | -tbvi |  |  | 27084 | 9562 | 100% | name | 100 |  |  | N[186];A[511] | NEG 6% | -Mycobacterium tuberculosis, viljely |  |  |  | Mycobacterium tuberculosis [Presence] in Specimen by Organism specific culture |
| 3693 | -tbvr |  |  | 15205 | 5687 | 100% | name | 100 |  |  | N[43] |  | -Mycobacterium tuberculosis, värjäys |  |  |  | Mycobacterium tuberculosis [Presence] in Specimen by Acid fast stain |
| 3694 | b-tbevi |  |  | 1142 | 725 | 100% | name | 100 |  |  | N[115] | NEG 25% | B -Mycobacterium, erikoisviljely |  | Blood |  | Mycobacterium sp identified in Blood by Organism specific culture |
| 3695 | campylobacter |  |  | 1334 | 1077 | 100% | name | 100 |  |  | N[423];A[31] | NEG 97% |  |  |  |  | Campylobacter sp [Presence] in Specimen |
| 3696 | campylobakteerinho |  |  | 579 | 557 | 100% | name | 100 |  |  | A[22] | NEG 91% |  |  |  |  | Campylobacter sp DNA [Presence] in Specimen by NAA with probe detection |
| 3697 | ex-tbvi |  |  | 8395 | 2069 | 100% | name | 100 |  |  | N[26] | NEG 61% | Ex-Mycobacterium tuberculosis, viljely |  | Expectorate (sputum) |  | Mycobacterium tuberculosis [Presence] in Sputum by Organism specific culture |
| 3698 | ex-tbvr |  |  | 853 | 265 | 100% | name | 100 |  |  |  |  |  | -Mycobacterium tuberculosis, värjäys | Expectorate (sputum) |  | Mycobacterium tuberculosis [Presence] in Sputum by Acid fast stain |
| 3699 | f-campvi |  |  | 14685 | 12588 | 100% | name | 100 |  |  | N[447];A[448] | NEG 5% | F -Campylobacter, viljely |  | Feces |  | Campylobacter sp [Presence] in Stool by Organism specific culture |
| 3700 | f-helicobacterpylori,antigeeni |  |  | 2832 | 2495 | 100% | name | 100 |  |  | N[181];A[180] | POS 8%, NEG 65% |  |  | Feces |  | Helicobacter pylori Ag [Presence] in Stool |
| 3701 | f-hepyag |  |  | 42181 | 33717 | 100% | name | 100 |  |  | N[7629];A[1857] | POS 10%, NEG 77% | F -Helicobacter pylori, antigeeni |  | Feces |  | Helicobacter pylori Ag [Presence] in Stool |
| 3702 | helicobacterpylori,antigeeni |  |  | 595 | 495 | 100% | name | 100 |  |  | N[34];A[11] | POS 12%, NEG 65% |  |  |  |  | Helicobacter pylori Ag [Presence] in Specimen |
| 3703 | mycobakteriumtuberculosis-her |  |  | 873 | 326 | 98% | name | 100 |  |  | N[131] | BELOW 74% |  |  |  |  | Mycobacterium tuberculosis [Susceptibility] in Isolate |
| 3704 | pt-hepy-r |  |  | 1062 | 964 | 98% | name | 96.14 |  |  | N[32];A[12] | POS 10%, NEG 72% | Pt-Helicobacter pylori, ureakoe |  | Patient | Exercise / functional test | Helicobacter pylori [Presence] in Breath by Urea breath test |
| 3705 | s-campab |  |  | 1826 | 1651 | 100% | name | 100 |  |  | N[372] |  | S -Campylobacter, vasta-aineet |  | Serum |  | Campylobacter sp Ab in Serum |
| 3706 | s-campaba |  |  | 1146 | 1078 | 66% | name+values | 94.59 | [410, 500, 590, 670, 770, 900, 1100, 1300, 1900] | AF[0,2000] AM[,2000] | N[345];A[6] | NEG 11%, BELOW 79% | S -Campylobacter, IgA-vasta-aineet |  | Serum |  | Campylobacter sp IgA Ab [Titer] in Serum |
| 3707 | s-campabg |  |  | 1205 | 1139 | 68% | name | 95.6 |  | AF[0,9000] AM[,9000] | N[339] | POS <1%, NEG 11%, BELOW 81% | S -Campylobacter, IgG-vasta-aineet |  | Serum |  | Campylobacter sp IgG Ab [Titer] in Serum |
| 3708 | s-campabm | titre | titre | 555 | 518 | 42% | name+unit+values | 0 | [580, 750, 990, 1200, 1500, 1800, 2400, 3000, 4500] | AF[,4000] AM[,4000] | N[8];A[59];H[15] |  | S -Campylobacter, IgM-vasta-aineet |  | Serum |  | Campylobacter sp IgM Ab [Titer] in Serum |
| 3709 | s-campabm |  |  | 761 | 716 | 58% | name+values | 90.54 | [470, 660, 840, 1100, 1400, 1800, 2100, 2800, 4200] | AF[,4000] AM[,4000] | N[190];H[8] | POS 2%, NEG 11%, BELOW 74% | S -Campylobacter, IgM-vasta-aineet |  | Serum |  | Campylobacter sp IgM Ab [Titer] in Serum |
| 3710 | s-helicobacterpylori,iggvasta-aineet |  |  | 551 | 539 | 81% | name | 100 |  | AF[0,0.8] AM[,0.8] | N[124];A[10] | NEG 15%, BELOW 39% |  |  | Serum |  | Helicobacter pylori IgG Ab [Units/volume] in Serum |
| 3711 | s-hepyab |  |  | 9938 | 8292 | 100% | name | 100 |  |  | N[1485] | NEG 3%, BELOW <1% | S -Helicobacter pylori, vasta-aineet |  | Serum |  | Helicobacter pylori Ab in Serum |
| 3712 | s-hepyaba | u/ml | u/ml | 4518 | 4265 | 43% | name+unit+values | 0 | [0.1, 3.6, 10, 10.5, 11, 12, 13.7, 18, 33.8] | AF[,18] AM[,18] | N[1141];A[437];H[686] |  | S -Helicobacter pylori, IgA-vasta-aineet |  | Serum |  | Helicobacter pylori IgA Ab [Units/volume] in Serum |
| 3713 | s-hepyaba |  |  | 5906 | 5590 | 56% | name+values | 91.23 | [10.1, 11, 12, 13.4, 16.6, 22, 30, 47, 72] | AF[,10] AM[,10] | N[520];A[214];H[250] | POS 1%, NEG 15%, ABOVE 1%, BELOW 73% | S -Helicobacter pylori, IgA-vasta-aineet |  | Serum |  | Helicobacter pylori IgA Ab [Units/volume] in Serum |
| 3714 | s-hepyabg | index | index | 1202 | 1087 | 5% | name+unit+values | 16.14 | [0.9, 1.05, 1.3, 1.6, 2.1, 2.8, 4.1, 5.3, 6.94] | AF[0,0.8] AM[0,0.8] | A[439];H[562] |  | S -Helicobacter pylori, IgG-vasta-aineet |  | Serum |  | Helicobacter pylori IgG Ab [Ratio] in Serum |
| 3715 | s-hepyabg | u/ml | u/ml | 5761 | 5297 | 26% | name+unit+values | 0 | [0.1, 0.1, 0.7, 10, 11, 12.4, 17.6, 56, 168] | AF[,18] AM[,18] | N[1191];A[1435];H[861] |  | S -Helicobacter pylori, IgG-vasta-aineet |  | Serum |  | Helicobacter pylori IgG Ab [Units/volume] in Serum |
| 3716 | s-hepyabg |  |  | 14646 | 13591 | 67% | name | 100 |  | AF[0,0.8] AM[0,0.8] MF[,10] | N[3456];A[134];H[45] | POS <1%, NEG 29%, ABOVE 2%, BELOW 66% | S -Helicobacter pylori, IgG-vasta-aineet |  | Serum |  | Helicobacter pylori IgG Ab [Units/volume] in Serum |
| 3717 | tbvi |  |  | 1012 | 545 | 100% | name | 100 |  |  |  |  |  | -Mycobacterium tuberculosis, viljely; Mycobacterium tuberculosis, viljely |  |  | Mycobacterium tuberculosis [Presence] in Specimen by Organism specific culture |
| 3718 | tbvr |  |  | 863 | 481 | 100% | name | 100 |  |  |  |  |  | -Mycobacterium tuberculosis, värjäys |  |  | Mycobacterium tuberculosis [Presence] in Specimen by Acid fast stain |
| 3719 | ts-hepyvi |  |  | 1910 | 1811 | 100% | name | 100 |  |  | N[345];A[238] | NEG 2% | Ts-Helicobacter pylori, viljely |  | Tissue |  | Helicobacter pylori [Presence] in Tissue by Organism specific culture |
| 3720 | u-tbvi |  |  | 582 | 258 | 100% | name | 100 |  |  | N[155] |  |  | -Mycobacterium tuberculosis, viljely; Mycobacterium tuberculosis, viljely | Urine |  | Mycobacterium tuberculosis [Presence] in Urine by Organism specific culture |

