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
Here is group 1031.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3001186 | Copper [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 10,320 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3010726 | Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 38,510 |
| 3027231 | Wheat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 500,840 |
| 3017986 | Aspergillus versicolor IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 0 |
| 3033942 | Copper [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 1.000 | 0 |
| 3001448 | Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 12,220 |
| 3018006 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep | LOINC | TRUE |  | 1.000 | 2,172,990 |
| 3029511 | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.990 | 170,440 |
| 37019810 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.966 | 2,280,550 |
| 46236265 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.965 | 0 |
| 3026738 | Copper [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.963 | 0 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.961 | 0 |
| 3000685 | HIV 1 RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.961 | 72,400 |
| 3015137 | Wheat dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.960 | 0 |
| 3008733 | Herpes simplex virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.959 | 8,210 |
| 37019579 | Human papilloma virus DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.957 | 0 |
| 36031212 | Human papilloma virus 31 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 3023671 | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.955 | 12,870 |
| 3035633 | Horse hair+Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 8,200 |
| 3046896 | Herpes virus 6 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.955 | 1,200 |
| 40765218 | Herpes virus 6A DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 3026097 | Wheat IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 2,330 |
| 3007738 | Microscopic observation [Identifier] in Breast fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.951 | 0 |
| 1469726 | Herpes virus 7 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 1091494 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep.computer assisted | LOINC | TRUE |  | 0.950 | 0 |
| 42868635 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3004993 | Microscopic observation [Identifier] in Superficial tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.949 | 0 |
| 36203199 | HIV 1+2 RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 3033564 | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.949 | 12,340 |
| 3035118 | Cow hair+Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 8,100 |
| 3044763 | Cow epithelium+Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 0 |
| 40764157 | Human papilloma virus 56 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 40765219 | Herpes virus 6B DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 46236100 | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.947 | 1,887,370 |
| 40764136 | Human papilloma virus 31 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 648440 | Wheat IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.945 | 0 |
| 40764133 | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 332,100 |
| 3003145 | Aspergillus sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.944 | 2,990 |
| 3037245 | Aspergillus versicolor Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.943 | 0 |
| 3033735 | Hepatitis A and B and C 7a panel - Serum | LOINC | TRUE |  | 0.943 | 0 |
| 36032213 | Human papilloma virus 51 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 40764154 | Human papilloma virus 6 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 40764156 | Human papilloma virus 42 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 40764135 | Human papilloma virus 26 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 3002781 | Herpes simplex virus 1+2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.940 | 4,340 |
| 36031312 | Human papilloma virus 45 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 3002329 | Wheat smut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.940 | 3,060 |
| 36032296 | Human papilloma virus 52 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 40764139 | Human papilloma virus 39 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.938 | 0 |
| 40759577 | Horse dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.938 | 0 |
| 40764144 | Human papilloma virus 53 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 46236101 | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.936 | 1,887,060 |
| 40759574 | Cow dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.936 | 0 |
| 40762473 | Aspergillus versicolor IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.935 | 0 |
| 1617600 | Aspergillus repens IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.933 | 0 |
| 3016377 | Wheat Bran IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.933 | 6,220 |
| 21493356 | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.932 | 8,850 |
| 3027126 | Copper [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.932 | 302,810 |
| 36031325 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 3040612 | Horse dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.931 | 0 |
| 3042321 | Cow dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.931 | 0 |
| 3008853 | Microscopic observation [Identifier] in Thyroid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.930 | 0 |
| 3022101 | Horse epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.930 | 8,380 |
| 3037444 | Microscopic observation [Identifier] in Abdomen fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.929 | 0 |
| 3966146 | Soluble urokinase plasminogen activator receptor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.929 | 0 |
| 3040595 | Microscopic observation [Identifier] in Vaginal fluid by Cyto stain.thin prep | LOINC | TRUE |  | 0.928 | 0 |
| 36031294 | Aspergillus glaucus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.928 | 0 |
| 3025156 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 0.928 | 17,230 |
| 3011951 | Aspergillus fumigatus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 510,120 |
| 3027827 | Cultivated Wheat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 57,540 |
| 21493358 | Herpes virus 6 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.926 | 8,850 |
| 36032242 | HIV 1 and 2 RNA panel - Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 36032027 | Human papilloma virus 56+59+66 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 3023851 | Copper [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.924 | 15,780 |
| 3009522 | Microscopic observation [Identifier] in Parotid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.924 | 0 |
| 3045887 | Human papilloma virus DNA [Presence] in Cervix by Probe | LOINC | TRUE |  | 0.924 | 24,390 |
| 40759303 | Aspergillus versicolor IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.923 | 0 |
| 40771874 | HIV 2 RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.923 | 12,550 |
| 36031448 | Human papilloma virus 33+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 3036321 | Microscopic observation [Identifier] in Submandibular fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.919 | 0 |
| 3014739 | Microscopic observation [Identifier] in Lung fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.919 | 0 |
| 37021472 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 3052357 | HIV 1 proviral DNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.915 | 3,120 |
| 3035562 | Horse serum proteins IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 0 |
| 42868636 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 3002102 | Aspergillus sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.914 | 8,020 |
| 3049840 | Microscopic observation [Identifier] in Endocervical brush by Cyto stain | LOINC | TRUE |  | 0.913 | 0 |
| 21492985 | HIV 2 RNA panel - Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3017140 | Aspergillus terreus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.910 | 0 |
| 3025907 | HIV 1 RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.909 | 8,930 |
| 647451 | Wheat IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.908 | 0 |
| 36032033 | HIV 1 and 2 RNA [Identifier] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 3002580 | Cow epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 2,630 |
| 3039291 | Wheat IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.907 | 0 |
| 3965350 | Soluble urokinase plasminogen activator receptor [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.904 | 0 |
| 40764143 | Human papilloma virus 52 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 36203192 | HIV 1+2 RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.903 | 6,200 |
| 40765206 | HIV 1 RNA [Units/volume] (viral load) in Serum or Plasma by NAA with probe detection | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 16,710 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.903 | 0 |
| 3025991 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain Narrative | LOINC | TRUE |  | 0.902 | 47,800 |
| 42868547 | Human papilloma virus 16 and 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.901 | 5,960 |
| 3045281 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.901 | 48,860 |
| 3035330 | Microscopic observation [Identifier] in Cervix by Other stain | LOINC | TRUE |  | 0.901 | 17,760 |
| 3015440 | Wheat Stem Rust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 0 |
| 1988587 | Horse hair+Horse dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.899 | 0 |
| 649456 | Horse IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.898 | 0 |
| 3011777 | Horse meat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 0 |
| 42868637 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 40766734 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 354,370 |
| 3014947 | Horse Fly IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 3004849 | Copper [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.894 | 3,370 |
| 36031874 | Copper free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.894 | 0 |
| 42868638 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 37170895 | Cow dander specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.894 | 0 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3051339 | Copper [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.887 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3010737 | Cow whey IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 9,680 |
| 3001529 | Microscopic observation [Identifier] in Cervix by Gram stain | LOINC | TRUE |  | 0.885 | 179,440 |
| 646100 | Domestic cow IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.883 | 0 |
| 3045177 | Copper [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.882 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3002463 | Red top grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 38,150 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.874 | 17,650 |
| 3017165 | Sweet Vernal grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 66,120 |
| 3022675 | Perennial rye grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 93,370 |
| 3022260 | Johnson grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.871 | 269,630 |
| 3006420 | Alfalfa Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 0 |
| 3015731 | Bermuda grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.869 | 497,020 |
| 3017812 | Koehlers grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.863 | 0 |
| 3036605 | Salt grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.862 | 1,310 |
| 37169314 | Copper molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.862 | 0 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.861 | 247,690 |
| 3035728 | Oat pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.861 | 10,160 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3010301 | Wild rye grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.861 | 0 |
| 21494067 | Heparin unfractionated [Units/volume] in Blood by Heparin protamine titration | LOINC | TRUE | 10*3.[arb'U]/L | 0.860 | 204,200 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3050932 | Hepatitis A virus Ab panel - Serum | LOINC | TRUE |  | 0.855 | 6,280 |
| 46237023 | Hepatitis B virus core and surface Ab and surface Ag panel - Serum | LOINC | TRUE |  | 0.854 | 0 |
| 3048718 | Copper [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.854 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 36659717 | Hepatitis A virus IgM panel - Serum | LOINC | TRUE |  | 0.850 | 0 |
| 3021311 | Cobalt [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.850 | 0 |
| 3036347 | Cobalt [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.849 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3005389 | Copper [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.844 | 0 |
| 36031387 | Copper free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.839 | 2,360 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.830 | 0 |
| 648684 | Copper [Measurement] in Urine | LOINC | FALSE |  | 0.826 | 0 |
| 46235425 | Hepatitis B virus little e Ag and Ab panel - Serum | LOINC | TRUE |  | 0.825 | 0 |
| 36660125 | Hepatitis B virus surface Ag and Hepatitis B virus e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 37019903 | Hepatitis A and B and C virus immunity AndOr previous exposure panel - Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 3039936 | Copper/Creatinine [Molar ratio] in 24 hour Urine | LOINC | TRUE | /10*6 | 0.820 | 0 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.818 | 0 |
| 3044343 | Cobalt [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.816 | 0 |
| 40769146 | Heparin unfractionated [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.816 | 168,540 |
| 42869893 | Pathology report.section heading | LOINC | TRUE |  | 0.815 | 0 |
| 36660011 | Hepatitis B virus surface Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 36660589 | Hepatitis B virus core Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 36660732 | Hepatitis B virus DNA panel - Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 3038141 | Acute hepatitis 2000 panel - Serum | LOINC | TRUE |  | 0.811 | 0 |
| 3052047 | Heparin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.811 | 0 |
| 37020905 | Hepatitis B virus core Ab and surface and little e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.807 | 0 |
| 3045452 | LMW Heparin [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.807 | 75,490 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.803 | 57,870 |
| 46284888 | Plasma heparin assay | SNOMED | TRUE |  | 0.801 | 0 |
| 3025891 | Pathology report final diagnosis Narrative | LOINC | TRUE |  | 0.799 | 16,562,420 |
| 1091701 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Vagina by NAA with probe detection | LOINC | TRUE |  | 0.798 | 0 |
| 3966445 | Human papilloma virus cytology and high-risk genotypes panel - Cervix | LOINC | TRUE |  | 0.796 | 0 |
| 3012343 | Heparin anti Xa [Units/volume] in Nonbiological fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.795 | 270,690 |
| 40768793 | Breast Pathology biopsy report | LOINC | TRUE |  | 0.794 | 0 |
| 43533841 | Heparin induced platelet IgG Ab in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.792 | 11,420 |
| 3024856 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.791 | 149,080 |
| 3034856 | Hepatitis E virus Ab panel - Serum | LOINC | TRUE |  | 0.787 | 0 |
| 1617420 | DNA mismatch repair in Cancer specimen by Immune stain Narrative | LOINC | TRUE |  | 0.781 | 0 |
| 3007597 | Pathology report gross observation Narrative | LOINC | TRUE |  | 0.779 | 2,926,940 |
| 40768790 | Lung Pathology biopsy report | LOINC | TRUE |  | 0.778 | 0 |
| 3005983 | Pathology report Cancer Narrative | LOINC | TRUE |  | 0.776 | 16,470 |
| 3005941 | Pathology report relevant history Narrative | LOINC | TRUE |  | 0.775 | 11,390,660 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.775 | 0 |
| 3043870 | Heparin induced platelet Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.774 | 3,280 |
| 3007957 | LMW Heparin [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.774 | 39,720 |
| 3025684 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.772 | 759,030 |
| 37172745 | Heparin, unfractionated arbitrary concentration in plasma | SNOMED | TRUE |  | 0.768 | 0 |
| 36031181 | DNA mismatch repair protein Msh3 [Presence] in Cancer specimen by Immune stain | LOINC | TRUE |  | 0.767 | 0 |
| 36031552 | DNA mismatch repair protein Mlh3 [Presence] in Cancer specimen by Immune stain | LOINC | TRUE |  | 0.765 | 0 |
| 3965719 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.761 | 0 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.760 | 0 |
| 43533842 | Heparin induced platelet IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.757 | 3,710 |
| 4196180 | Heparin assay | SNOMED | TRUE |  | 0.754 | 1,552,960 |
| 40760871 | Heparin induced platelet Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.751 | 7,950 |
| 43055688 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen | LOINC | TRUE |  | 0.750 | 109,370 |
| 3000354 | Heparan sulfate [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.744 | 0 |
| 3039790 | Warfarin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.737 | 0 |
| 42528602 | Human papilloma virus 16 and 18+45 E6+E7 mRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.737 | 0 |
| 646654 | Melanoma-associated antigen 4 panel - Tissue by Immune stain | LOINC | FALSE |  | 0.737 | 0 |
| 3002252 | Warfarin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.736 | 7,750 |
| 3025608 | Heparin neutralization [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.736 | 1,220 |
| 3033110 | Human papilloma virus high and Low risk DNA panel - Cervix | LOINC | TRUE |  | 0.736 | 2,410 |
| 36031337 | Human papilloma virus high-risk genotypes panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.734 | 0 |
| 44816654 | Soluble fms-like tyrosine kinase-1 [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.733 | 0 |
| 40768443 | Skin Pathology biopsy report | LOINC | TRUE |  | 0.731 | 0 |
| 21495039 | Heparin dose response panel - Blood | LOINC | TRUE |  | 0.722 | 0 |
| 3015029 | Plasminogen activator urokinase type [Units/volume] in Urine | LOINC | TRUE | 10*3.[arb'U]/L | 0.717 | 0 |
| 46235736 | Interleukin 2 Receptor Soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.715 | 9,460 |
| 3031903 | MSH-2 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.706 | 3,600 |
| 46235360 | Tumor necrosis factor receptor superfamily member 1A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.704 | 17,690 |
| 3009101 | Plasminogen activator urokinase type [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.700 | 0 |
| 40759048 | Interleukin 1 receptor alpha chain soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.700 | 1,560 |
| 3015399 | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.697 | 26,540 |
| 40769419 | Heparin neutralization [Presence] in Blood by Thromboelastography | LOINC | TRUE |  | 0.696 | 0 |
| 4013586 | Urokinase type plasminogen activator assay | SNOMED | TRUE |  | 0.694 | 0 |
| 42870571 | ERCC1 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.694 | 0 |
| 3029042 | MSH-6 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.693 | 3,600 |
| 40765594 | Microsatellite instability [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.680 | 0 |
| 3031597 | MLH-1 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.679 | 3,650 |
| 4094895 | Heparin control test | SNOMED | TRUE |  | 0.673 | 0 |
| 37174395 | Presence of DNA mismatch repair protein Mlh1 in primary malignant neoplasm of colon by immunohistochemistry | SNOMED | TRUE |  | 0.664 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1338 | -hpvnh |  |  | 345 | 202 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papillomavirus DNA [Presence] in Specimen by NAA with probe detection |
| 1339 | -hpvrf |  |  | 313 | 307 | 100% | name | 100 |  |  |  | POS 13%, NEG 79% |  |  |  |  | Human papillomavirus high risk DNA [Presence] in Specimen by NAA with probe detection |
| 1340 | -tupa15 |  |  | 118 | 108 | 89% | name | 100 |  |  |  |  |  |  |  |  | Pathology report |
| 1341 | b-hemocue | g/l | g/l | 414 | 283 | 85% | name+unit+values | 0 | [100, 110, 116, 120, 127, 131, 136, 141, 150] |  |  |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 1342 | b-heparin |  |  | 110 | 30 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Heparin [Units/volume] in Blood |
| 1343 | du-cu | umol/24h | umol/24h | 133 | 107 | 34% | name+unit+values | 0.75 | [0.13, 0.16, 0.18, 0.21, 0.27, 0.34, 0.64, 3.09, 8.91] |  | N[13];A[37] |  | dU-Kupari |  | 24-hour urine |  | Copper [Moles/time] in 24 hour Urine |
| 1344 | du-cu |  |  | 167 | 133 | 42% | name | 90.42 |  |  | N[21] |  | dU-Kupari |  | 24-hour urine |  | Copper [Moles/time] in 24 hour Urine |
| 1345 | hevonee | u/ml | u/ml | 192 | 177 | 61% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.04, 0.12, 0.21, 0.33, 1.39] | AF[,0.35] | N[6];A[37] |  |  |  |  |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1346 | hevonee |  |  | 121 | 113 | 39% | name | 85.95 |  |  | A[9] | BELOW 84% |  |  |  |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1347 | hpvpapctgc |  |  | 116 | 113 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papillomavirus and Chlamydia trachomatis and Neisseria gonorrhoeae and Cervical cytology panel - Cervix |
| 1348 | hpvrefctgc |  |  | 135 | 134 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papillomavirus and Chlamydia trachomatis and Neisseria gonorrhoeae panel - Cervix |
| 1349 | hpvrefpapa |  |  | 392 | 392 | 100% | name | 100 |  |  |  | NEG 90% |  |  |  |  | Human papillomavirus DNA [Presence] in Cervix by NAA with probe detection |
| 1350 | li-hhvnh1 |  |  | 492 | 457 | 100% | name | 100 |  |  | N[116] |  |  |  | Cerebrospinal fluid |  | Human herpesvirus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 1351 | li-hhvnho |  |  | 181 | 163 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Human herpesvirus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 1352 | na-hepveri |  |  | 102 | 83 | 100% | name | 100 |  |  |  |  |  |  | Nail |  | Heparin in Blood |
| 1353 | p-cu | umol/l | umol/l | 376 | 339 | 82% | name+unit+values | 0.53 | [11.74, 13.1, 14.14, 15.26, 16.1, 16.71, 17.52, 19, 20.9] | AF[10.7,26.6] | N[65];A[32];L[8] |  | P -Kupari |  | Plasma |  | Copper [Moles/volume] in Serum or Plasma |
| 1354 | p-hepar10 |  |  | 200 | 93 | 100% | name | 100 |  |  | N[24] |  |  |  | Plasma |  | Heparin in Serum or Plasma |
| 1355 | p-hepar5 |  |  | 151 | 98 | 100% | name | 100 |  |  | N[63] |  |  |  | Plasma |  | Heparin in Serum or Plasma |
| 1356 | p-heparm |  |  | 342 | 169 | 100% | name | 100 |  |  | N[82] |  |  |  | Plasma |  | Heparin in Serum or Plasma |
| 1357 | p-hepg |  |  | 107 | 43 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Heparin in Serum or Plasma |
| 1358 | p-hepnäyt |  |  | 186 | 104 | 100% | name | 100 |  |  | N[31] |  |  |  | Plasma |  | Heparin in Serum or Plasma |
| 1359 | p-hivnhre |  |  | 215 | 132 | 100% | name | 100 |  |  | N[62] |  |  |  | Plasma |  | HIV 1 RNA in Serum or Plasma by NAA with probe detection |
| 1360 | p-supar | ug/l | ug/l | 351 | 287 | 96% | name+unit+values | 0 | [2.9, 3.3, 3.6, 3.9, 4.3, 4.7, 5.3, 6.3, 8.3] |  | H[28] |  |  |  | Plasma |  | Urokinase plasminogen activator surface receptor.soluble [Mass/volume] in Serum or Plasma |
| 1361 | pt-hpvlbc |  |  | 145 | 141 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Human papillomavirus DNA [Presence] in Cervix by NAA with probe detection |
| 1362 | pt-neunäyt |  |  | 114 | 64 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Microscopic observation [Identifier] in Fine needle aspirate by Cyto stain |
| 1363 | pt-papalbc |  |  | 273 | 266 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep |
| 1364 | s-aspvere | u/ml | u/ml | 106 | 106 | 52% | name+unit+values | 0 | [0, 0, 0, 0, 0.01, 0.01, 0.01, 0.01, 0.03] |  | N[9] |  |  |  | Serum |  | Aspergillus versicolor IgE Ab [Units/volume] in Serum |
| 1365 | s-cu | umol/l | umol/l | 1718 | 1300 | 92% | name+unit+values | 0 | [11.5, 13, 13.9, 14.9, 15.8, 16.76, 17.9, 19.4, 22] | AF[10.7,26.6] AM[11,24] | N[581];A[173];L[66];H[30] |  | S -Kupari |  | Serum |  | Copper [Moles/volume] in Serum or Plasma |
| 1366 | s-cu |  |  | 155 | 135 | 8% | name+values | 44.52 | [11.8, 13.3, 14.3, 16, 17, 18, 20.7, 22.8, 25.9] | AF[12.6,24.4] | A[22];H[8] |  | S -Kupari |  | Serum |  | Copper [Moles/volume] in Serum or Plasma |
| 1367 | s-heinäer | u/ml | u/ml | 176 | 175 | 83% | name+unit+values | 0 | [0.01, 0.02, 0.02, 0.02, 0.03, 0.04, 0.1, 0.66, 5.15] | AF[,0.35] AM[,0.35] MF[,0.35] | N[34];A[26];H[14] |  |  |  | Serum |  | Grass pollen IgE Ab [Units/volume] in Serum |
| 1368 | s-hepabc |  |  | 361 | 327 | 100% | name | 100 |  |  | N[83] |  |  |  | Serum |  | Hepatitis A and B and C panel - Serum |
| 1369 | s-hepbc |  |  | 329 | 298 | 100% | name | 100 |  |  | N[40] |  |  |  | Serum |  | Hepatitis B and C panel - Serum |
| 1370 | s-hevonhie | u/ml | u/ml | 128 | 127 | 57% | name+unit+values | 0 | [0, 0, 0.01, 0.02, 0.03, 0.07, 0.16, 0.33, 1.07] |  | A[25] |  |  |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1371 | s-lehmäe |  |  | 104 | 104 | 65% | name | 93.27 |  | AF[0,0.35] AM[,0.35] | N[29] | BELOW 48% |  |  | Serum |  | Cow dander IgE Ab [Units/volume] in Serum |
| 1372 | s-vehnjae | u/ml | u/ml | 480 | 439 | 56% | name+unit+values | 0 | [0.02, 0.03, 0.05, 0.09, 0.14, 0.28, 0.61, 1.2, 3.13] | AF[0,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[28];A[133];H[43] |  |  |  | Serum |  | Wheat IgE Ab [Units/volume] in Serum |
| 1373 | s-vehnjae |  |  | 372 | 366 | 44% | name | 84.95 |  | AF[0,0.35] AM[,0.35] | N[51];H[17] | BELOW 38% |  |  | Serum |  | Wheat IgE Ab [Units/volume] in Serum |
| 1374 | ts-hnpcc |  |  | 112 | 102 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | DNA mismatch repair protein panel - Tissue by Immune stain |
| 1375 | ts-tupa15 | form | form | 238 | 225 | 29% | name+unit | 100 |  |  |  |  |  |  | Tissue |  | Pathology report in Tissue |
| 1376 | ts-tupa15 |  |  | 583 | 526 | 71% | name | 100 |  |  |  |  |  |  | Tissue |  | Pathology report in Tissue |
| 1377 | u-omactgc |  |  | 483 | 258 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 1378 | vehnä,ruok |  |  | 144 | 143 | 77% | name | 90.28 |  |  | A[14] | BELOW 90% |  |  |  |  | Wheat IgE Ab [Units/volume] in Serum |

