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
Here is group 1094.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3964675 | Candida albicans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3966351 | Clostridioides difficile DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3051552 | Clostridioides difficile toxin genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 5,518,630 |
| 40763599 | Cryptosporidium sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,490 |
| 36305771 | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,220 |
| 42868766 | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,340 |
| 40763598 | Giardia lamblia DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,490 |
| 37020937 | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3007543 | Herpes simplex virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 6,550 |
| 3023671 | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 12,870 |
| 3033564 | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 12,340 |
| 3035069 | Herpes simplex virus 1 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 174,160 |
| 3019978 | Herpes simplex virus 2 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 174,040 |
| 3965193 | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3005156 | Respiratory syncytial virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 59,790 |
| 3044254 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 666,060 |
| 3000108 | Respiratory syncytial virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 59,780 |
| 42868426 | Gardnerella vaginalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 105,220 |
| 3965975 | Dermatophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.992 | 0 |
| 3008733 | Herpes simplex virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.989 | 8,210 |
| 37019628 | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.988 | 0 |
| 3029123 | Cryptosporidium parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.983 | 1,890 |
| 37020352 | Herpes simplex virus 2 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.982 | 4,590 |
| 3002781 | Herpes simplex virus 1+2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.981 | 4,340 |
| 36660536 | Herpes simplex virus 2 DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.979 | 0 |
| 1175392 | Giardia sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.978 | 0 |
| 21493357 | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.978 | 8,850 |
| 21493473 | Cryptosporidium sp DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.977 | 69,620 |
| 1175825 | Sexually transmitted pathogens panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.976 | 7,900 |
| 1175462 | Candida sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 2,710 |
| 37020278 | Cryptosporidium parvum+hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 36660681 | Herpes simplex virus 1 DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.974 | 0 |
| 3028369 | Herpes simplex virus 1+2 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 52,990 |
| 3020426 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.973 | 59,180 |
| 21493356 | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.972 | 8,850 |
| 1092373 | Respiratory syncytial virus B RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 21493476 | Giardia lamblia DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.971 | 69,620 |
| 648689 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.970 | 0 |
| 37020813 | Herpes simplex virus DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 37021152 | Respiratory syncytial virus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 1,529,540 |
| 3966646 | Respiratory syncytial virus B RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.965 | 0 |
| 3965617 | Respiratory syncytial virus A RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.965 | 0 |
| 36304133 | Respiratory syncytial virus B RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 1469830 | Clostridioides difficile toxin A DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 37019752 | Respiratory syncytial virus B RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 19,790 |
| 1091042 | Respiratory syncytial virus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 36203323 | Respiratory syncytial virus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 263,600 |
| 1091048 | Respiratory syncytial virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.961 | 0 |
| 37020750 | Herpes simplex virus 1 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 4,590 |
| 21493566 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 1469781 | Clostridioides difficile toxin B DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 37019510 | Respiratory syncytial virus A RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 3964758 | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 1469864 | Clostridioides difficile toxin A+B DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 1176171 | Respiratory syncytial virus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 36303588 | Respiratory syncytial virus A RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 40764128 | Clostridioides difficile DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 13,720 |
| 1469726 | Herpes virus 7 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 21492659 | Gastrointestinal pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.952 | 72,560 |
| 1469941 | Gardnerella vaginalis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 44816714 | Clostridioides difficile toxin B tcdB gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.949 | 303,690 |
| 3034322 | Cryptosporidium hominis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 40765218 | Herpes virus 6A DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 3046896 | Herpes virus 6 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.945 | 1,200 |
| 3965992 | Candida parapsilosis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3965981 | Microsporum ferrugineum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 3966151 | Candida krusei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 40765219 | Herpes virus 6B DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 46234983 | Respiratory syncytial virus B RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.938 | 24,090 |
| 43534011 | Herpes simplex virus DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 3965007 | Candida tropicalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 21493564 | Giardia lamblia 18S rRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.936 | 28,780 |
| 43534059 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Rapid immunoassay | LOINC | TRUE |  | 0.935 | 1,340 |
| 3965660 | Candida lusitaniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3964667 | Candida glabrata DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3964610 | Candida guilliermondii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 21493465 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 41,580 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.933 | 15,420 |
| 1988703 | Candida albicans DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.931 | 0 |
| 648025 | Respiratory syncytial virus Ag [Presence] in Nose by Rapid immunoassay | LOINC | FALSE |  | 0.930 | 0 |
| 3965492 | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 42868511 | Candida albicans DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.929 | 17,510 |
| 1176257 | Herpes simplex virus 1 DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 1176450 | Herpes simplex virus 2 DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 3966472 | Herpes simplex virus 2 DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 1469632 | Gardnerella vaginalis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 44816533 | Bacterial vaginosis DNA panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.924 | 2,620 |
| 3005444 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.923 | 459,470 |
| 36304170 | Clostridioides difficile BI-NAP1-027 strain DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.922 | 154,290 |
| 1469602 | Gardnerella vaginalis DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.919 | 0 |
| 36305591 | Cryptosporidium sp DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 3965727 | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 647875 | Respiratory pathogens DNA and RNA panel - Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.916 | 0 |
| 3965321 | Trichophyton mentagrophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 3964938 | Trichophyton interdigitale DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 37021212 | Respiratory pathogens DNA and RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 1616599 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 40771500 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.911 | 1,320 |
| 3032057 | Clostridioides difficile [Presence] in Stool | LOINC | TRUE |  | 0.911 | 64,100 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 3013754 | Clostridioides difficile [Presence] in Stool by Agglutination | LOINC | TRUE |  | 0.909 | 27,050 |
| 46235394 | Respiratory pathogens RNA 8 panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.905 | 0 |
| 40763620 | Respiratory pathogens DNA and RNA 12b panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.905 | 3,990 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 3023609 | Respiratory syncytial virus Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.904 | 0 |
| 3966223 | Trichophyton eriotrephon DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 1091403 | Cryptosporidium sp DNA [Presence] in Stool | LOINC | TRUE |  | 0.904 | 0 |
| 3029826 | Respiratory pathogens DNA and RNA 12a panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 40,080 |
| 706162 | Respiratory viral pathogens DNA and RNA panel - Respiratory system specimen Qualitative by NAA with probe detection | LOINC | TRUE |  | 0.901 | 15,350 |
| 36659876 | Respiratory viral pathogens DNA and RNA panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 36660039 | Respiratory pathogens DNA and RNA panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 21491816 | Respiratory pathogens DNA and RNA panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.899 | 1,550 |
| 3045634 | Herpes simplex virus identified in Specimen by Shell vial culture | LOINC | TRUE |  | 0.897 | 3,000 |
| 1092029 | Giardia lamblia DNA [Presence] in Stool | LOINC | TRUE |  | 0.897 | 0 |
| 3966334 | Trichophyton quinckeanum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 37020228 | Gardnerella vaginalis DNA [Presence] in Vaginal fluid by Probe | LOINC | TRUE |  | 0.896 | 164,300 |
| 21493361 | Gastrointestinal pathogens DNA and RNA panel - Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.894 | 2,480 |
| 3966496 | Trichophyton concentricum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 21493474 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.894 | 69,620 |
| 37019786 | Giardia sp DNA [Presence] in Duodenal fluid by NAA with probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 1091245 | Enteric bacteria panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 1092158 | Clostridioides difficile toxin genes [Presence] in Stool by Molecular genetics method | LOINC | TRUE |  | 0.891 | 0 |
| 1469606 | Gardnerella vaginalis DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 37021149 | Gastrointestinal parasitic pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 1092191 | Enteric pathogen panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.885 | 0 |
| 36304759 | Respiratory syncytial virus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.885 | 0 |
| 37021437 | Respiratory pathogens DNA and RNA panel - Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 37021229 | Gastrointestinal viral pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 21493562 | Cryptosporidium parvum+hominis oocyst wall protein COWP gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 1259863 | Entamoeba hartmanni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 3029077 | Cyclospora cayetanensis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 78,300 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.879 | 0 |
| 37020300 | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 42870570 | Bacterial vaginosis DNA and score panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 1259851 | Entamoeba coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 3043836 | Herpes virus identified in Specimen by Shell vial culture | LOINC | TRUE |  | 0.876 | 0 |
| 40757274 | Gardnerella vaginalis DNA [Presence] in Vaginal fluid by Probe with signal amplification | LOINC | TRUE |  | 0.872 | 96,040 |
| 3036500 | Entamoeba histolytica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.867 | 57,840 |
| 42868763 | Blastocystis hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.866 | 0 |
| 3032068 | Clostridioides difficile toxin A+B [Presence] in Stool | LOINC | TRUE |  | 0.863 | 4,120,010 |
| 42868451 | Respiratory syncytial virus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.863 | 0 |
| 46236091 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.863 | 0 |
| 3966170 | Clostridioides difficile toxin A+B DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 42868427 | Trichomonas vaginalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.862 | 144,770 |
| 37020294 | Giardia sp DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.860 | 0 |
| 1176256 | Atypical pneumonia pathogens panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.859 | 0 |
| 44816566 | Gardnerella vaginalis DNA [Log #/volume] in Vaginal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.858 | 161,600 |
| 37020939 | Streptococcus agalactiae DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.858 | 0 |
| 36305477 | Microsporidia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.858 | 0 |
| 21492668 | Gastrointestinal pathogens identified in Stool by NAA with probe detection | LOINC | TRUE |  | 0.857 | 0 |
| 21493475 | Entamoeba histolytica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.856 | 69,620 |
| 40757276 | Bacterial vaginosis and vaginitis DNA panel - Vaginal fluid by Probe with signal amplification | LOINC | TRUE |  | 0.853 | 18,320 |
| 3033136 | Entamoeba dispar DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.852 | 0 |
| 1616730 | Entamoeba moshkovskii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.849 | 0 |
| 3034012 | Cyclospora papionis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.848 | 0 |
| 3046846 | Cytomegalovirus [Presence] in Specimen by Shell vial culture | LOINC | TRUE |  | 0.847 | 4,110 |
| 3965977 | Trichophyton equinum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.846 | 0 |
| 37019758 | Vaginal pathogens panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.845 | 0 |
| 3023270 | Clostridioides difficile toxin B [Presence] in Stool | LOINC | TRUE |  | 0.845 | 264,680 |
| 3044936 | Clostridioides difficile toxin A+B [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.844 | 449,910 |
| 3965391 | Trichophyton erinacei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.843 | 0 |
| 3009004 | Clostridioides difficile toxin A [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.843 | 54,420 |
| 3001964 | Herpes simplex virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.841 | 2,150 |
| 3966760 | Trichophyton verrucosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.841 | 0 |
| 3017149 | Herpes simplex virus 1 [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.841 | 4,380 |
| 3051969 | Bacterial vaginosis and vaginitis rRNA panel - Vaginal fluid by Probe | LOINC | TRUE |  | 0.832 | 8,170 |
| 3027279 | Herpes simplex virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.829 | 2,390 |
| 3025899 | Herpes simplex virus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.829 | 0 |
| 36303358 | Gastrointestinal pathogens identified in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.829 | 0 |
| 3028787 | Enterocytozoon bieneusi DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.827 | 0 |
| 3047139 | Herpes simplex virus 2 [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.826 | 1,520 |
| 36031325 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.826 | 0 |
| 1091171 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool | LOINC | TRUE |  | 0.825 | 0 |
| 1091512 | Bacteroides fragilis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.825 | 0 |
| 3047313 | Herpes simplex virus identified in Cerebral spinal fluid by Shell vial culture | LOINC | TRUE |  | 0.825 | 0 |
| 42529411 | Gastrointestinal pathogens panel - Stool by Culture | LOINC | TRUE |  | 0.823 | 0 |
| 40758231 | Respiratory pathogens panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.822 | 63,970 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.818 | 60,350 |
| 21492321 | Clostridioides difficile glutamate dehydrogenase and toxins A+B [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.813 | 25,890 |
| 36031817 | Treponema pallidum and Haemophilus ducreyi and Herpes simplex virus DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.811 | 0 |
| 37021472 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.808 | 0 |
| 3965719 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.807 | 0 |
| 42870565 | Bacterial vaginosis associated bacterium 2 DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.798 | 586,020 |
| 37019810 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.795 | 0 |
| 1989494 | Urinary tract pathogens panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.779 | 0 |
| 36304167 | Respiratory pathogens panel - Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.775 | 0 |
| 46236265 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.772 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4118 | -candidaalbicans,nukleiinihappo |  |  | 130 | 113 | 100% | name | 100 |  |  | N[21] |  |  |  |  |  | Candida albicans DNA [Presence] in Specimen by NAA with probe detection |
| 4119 | -dermatofyytti(silsasieni),nukleiinihappo |  |  | 137 | 115 | 100% | name | 100 |  |  | N[21] |  |  |  |  |  | Dermatophyte DNA [Presence] in Specimen by NAA with probe detection |
| 4120 | -gardnerellavaginalis,nukleiinihappo |  |  | 270 | 241 | 100% | name | 100 |  |  | N[140];A[130] | NEG 52% |  |  |  |  | Gardnerella vaginalis DNA [Presence] in Specimen by NAA with probe detection |
| 4121 | -herpessimplex-virus1,nukleiinihappo |  |  | 191 | 172 | 100% | name | 100 |  |  | N[74];A[8] | NEG 86% |  |  |  |  | Herpes simplex virus 1 DNA [Presence] in Specimen by NAA with probe detection |
| 4122 | -herpessimplex2,nukleiinihappo |  |  | 191 | 172 | 100% | name | 100 |  |  | N[79] | NEG 95% |  |  |  |  | Herpes simplex virus 2 DNA [Presence] in Specimen by NAA with probe detection |
| 4123 | -herpessimplexvirus,nukleiinihappo(kval) |  |  | 211 | 193 | 100% | name | 100 |  |  | A[17] | POS 5%, NEG 7% |  |  |  |  | Herpes simplex virus DNA [Presence] in Specimen by NAA with probe detection |
| 4124 | -microsporumaudouinii,nukleiinihappo |  |  | 128 | 113 | 100% | name | 100 |  |  | N[21] | NEG 100% |  |  |  |  | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection |
| 4125 | -microsporumcanis/ferrugineum,nukleiinihappo |  |  | 128 | 113 | 100% | name | 100 |  |  | N[21] | NEG 100% |  |  |  |  | Microsporum canis+Microsporum ferrugineum DNA [Presence] in Specimen by NAA with probe detection |
| 4126 | -pan-dermatofyytit,nukl |  |  | 200 | 192 | 100% | name | 100 |  |  |  | POS 52% |  |  |  |  | Dermatophyte DNA [Presence] in Specimen by NAA with probe detection |
| 4127 | -respiratorysyncytialavirus,nukleiinihappo |  |  | 136 | 120 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Respiratory syncytial virus A RNA [Presence] in Specimen by NAA with probe detection |
| 4128 | -respiratorysyncytialbvirus,nukleiinihappo |  |  | 136 | 120 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Respiratory syncytial virus B RNA [Presence] in Specimen by NAA with probe detection |
| 4129 | -respiratorysyncytialvirus,antigeeni,vieritutkimus |  |  | 118 | 108 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory syncytial virus Ag [Presence] in Specimen by Rapid immunoassay |
| 4130 | bakteerivaginoosi,nukleiinihappo |  |  | 131 | 120 | 100% | name | 100 |  |  | N[122] |  |  |  |  |  | Bacterial vaginosis panel - Specimen by NAA with probe detection |
| 4131 | clostridiumdifficile,toksiinigeeni,nukleiinihappo(kval) |  |  | 477 | 379 | 100% | name | 100 |  |  | N[25];A[80] | POS 10%, NEG 38% |  |  |  |  | Clostridioides difficile toxin genes [Presence] in Specimen by NAA with probe detection |
| 4132 | clostridiumdifficile,toksiinigeeni,nukleiinihappo(kval),ulosteesta |  |  | 151 | 100 | 100% | name | 100 |  |  | A[13] | NEG 78% |  |  |  |  | Clostridioides difficile toxin genes [Presence] in Stool by NAA with probe detection |
| 4133 | cryptosporidiumspp.,nukleiinihappo-osoitus |  |  | 181 | 166 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cryptosporidium sp DNA [Presence] in Specimen by NAA with probe detection |
| 4134 | cryptosporidiumspp.nukleiinihappo(kval) |  |  | 129 | 114 | 100% | name | 100 |  |  | N[19] | NEG 82% |  |  |  |  | Cryptosporidium sp DNA [Presence] in Specimen by NAA with probe detection |
| 4135 | dermatofyytit,nukleiinihappo |  |  | 383 | 314 | 100% | name | 100 |  |  |  |  |  |  |  |  | Dermatophyte DNA [Presence] in Specimen by NAA with probe detection |
| 4136 | dermatofyytit,nukleiinihappo(kval) |  |  | 290 | 234 | 100% | name | 100 |  |  | N[12] |  |  |  |  |  | Dermatophyte DNA [Presence] in Specimen by NAA with probe detection |
| 4137 | dientamoebafragilis,nukleiinihappo-osoitus |  |  | 149 | 132 | 100% | name | 100 |  |  | N[13];A[7] | NEG 94% |  |  |  |  | Dientamoeba fragilis DNA [Presence] in Specimen by NAA with probe detection |
| 4138 | dientamoebafragilisnukleiinihappo(kval) |  |  | 131 | 114 | 100% | name | 100 |  |  | N[19];A[8] | POS 7%, NEG 73% |  |  |  |  | Dientamoeba fragilis DNA [Presence] in Specimen by NAA with probe detection |
| 4139 | f-bakteeripatogeenit,nukleiinihappo |  |  | 124 | 119 | 100% | name | 100 |  |  |  |  |  |  | Feces |  | Gastrointestinal bacterial pathogen panel - Stool by NAA with probe detection |
| 4140 | f-cldiag |  |  | 444 | 354 | 100% | name | 100 |  |  |  | NEG 85% | F -Clostridium difficile, antigeeni |  | Feces |  | Clostridioides difficile Ag [Presence] in Stool |
| 4141 | f-clostridiumdifficile,nukleiinihappo(kval),kiireellisenä |  |  | 166 | 145 | 100% | name | 100 |  |  | A[16] | NEG 84% |  |  | Feces |  | Clostridioides difficile DNA [Presence] in Stool by NAA with probe detection |
| 4142 | f-clostridiumdifficile,toksiinigeeni,nu.h(kval |  |  | 406 | 348 | 100% | name | 100 |  |  | A[38] | POS 3%, NEG 84% |  |  | Feces |  | Clostridioides difficile toxin genes [Presence] in Stool by NAA with probe detection |
| 4143 | f-cryptosporidium(c.parvumjac.hominis),nukleiinihappo-osoitus |  |  | 314 | 259 | 100% | name | 100 |  |  | N[52] |  |  |  | Feces |  | Cryptosporidium parvum+Cryptosporidium hominis DNA [Presence] in Stool by NAA with probe detection |
| 4144 | f-cryptosporidiumparvum/c.hominis,nukl.happo |  |  | 379 | 355 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Feces |  | Cryptosporidium parvum+Cryptosporidium hominis DNA [Presence] in Stool by NAA with probe detection |
| 4145 | f-cryptosporidiumspp.(c.parvum/c.hominis)nukl.hapososoitus |  |  | 361 | 312 | 100% | name | 100 |  |  | A[10] | POS 3%, NEG 95% |  |  | Feces |  | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection |
| 4146 | f-cryptosporidiumspp.nukleiinihappo(kval) |  |  | 183 | 159 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Feces |  | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection |
| 4147 | f-dientamoebafragilis,nukleiinihappo |  |  | 232 | 206 | 100% | name | 100 |  |  | N[13];A[19] | POS 4%, NEG 77% |  |  | Feces |  | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection |
| 4148 | f-dientamoebafragilisnukleiinihappo(kval) |  |  | 177 | 152 | 100% | name | 100 |  |  | A[11] | POS 10%, NEG 85% |  |  | Feces |  | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection |
| 4149 | f-giardialamblia,nukleiinihappo |  |  | 403 | 374 | 100% | name | 100 |  |  | N[23] | NEG 98% |  |  | Feces |  | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection |
| 4150 | f-giardialamblia,nukleiinihappo-osoitus |  |  | 337 | 281 | 100% | name | 100 |  |  | N[62] |  |  |  | Feces |  | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection |
| 4151 | f-giardialamblianuk.hapososoitus |  |  | 361 | 312 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Feces |  | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection |
| 4152 | f-giardialamblianukleiinihappo |  |  | 217 | 178 | 100% | name | 100 |  |  | N[143] |  |  |  | Feces |  | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection |
| 4153 | f-giardialamblianukleiinihappo(kval) |  |  | 194 | 169 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Feces |  | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection |
| 4154 | giardialamblia,nukleiinihappo-osoitus |  |  | 249 | 227 | 100% | name | 100 |  |  | N[14] |  |  |  |  |  | Giardia lamblia DNA [Presence] in Specimen by NAA with probe detection |
| 4155 | giardialamblianukleiinihappo(kval) |  |  | 146 | 126 | 100% | name | 100 |  |  | N[36] | NEG 83% |  |  |  |  | Giardia lamblia DNA [Presence] in Specimen by NAA with probe detection |
| 4156 | herpessimplex-virus,nhosoitus |  |  | 102 | 93 | 100% | name | 100 |  |  | A[20] | NEG 10% |  |  |  |  | Herpes simplex virus DNA [Presence] in Specimen by NAA with probe detection |
| 4157 | hsvnho |  |  | 119 | 118 | 100% | name | 100 |  |  | A[22] | NEG 54% |  | -Herpes simplex -virus, nukleiinihappo (kval); Herpes simplex -virus, nukleiinihappo (kval) |  |  | Herpes simplex virus DNA [Presence] in Specimen by NAA with probe detection |
| 4158 | hsvpvi |  |  | 246 | 239 | 100% | name | 100 |  |  |  |  |  | -Herpes simplex -virus, pikaviljely |  |  | Herpes simplex virus [Presence] in Specimen by Shell vial culture |
| 4159 | li-herpessimplex1,nukl.haponos. |  |  | 176 | 147 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4160 | li-herpessimplex2,nukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 4161 | respiratorisetbakteerit,nukleiinihappo(kval) |  |  | 235 | 208 | 100% | name | 100 |  |  | N[45] |  |  |  |  |  | Respiratory bacterial pathogen panel - Specimen by NAA with probe detection |
| 4162 | respiratorisetmikrobit,nukle |  |  | 138 | 127 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory pathogen panel - Specimen by NAA with probe detection |
| 4163 | respiratorisetvirukset,nukle |  |  | 489 | 406 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory viral pathogen panel - Specimen by NAA with probe detection |
| 4164 | respiratorisetvirukset,nukleiinihappo(kval) |  |  | 199 | 175 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory viral pathogen panel - Specimen by NAA with probe detection |
| 4165 | respiratorisetviruksetjabakteerit,nukleiinihaponosoitus |  |  | 387 | 321 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory viral and bacterial pathogen panel - Specimen by NAA with probe detection |
| 4166 | respiratoristenbakteereidennukleiinihaponosoitus |  |  | 133 | 123 | 100% | name | 100 |  |  |  | NEG 38% |  |  |  |  | Respiratory bacterial pathogen panel - Specimen by NAA with probe detection |
| 4167 | respiratoristenmikrobientutkimus |  |  | 122 | 120 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory pathogen panel - Specimen |
| 4168 | respiratorysyncytialvirus,nukleiinihaponosoitu |  |  | 249 | 203 | 100% | name | 100 |  |  | N[215] | NEG 96% |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 4169 | respiratorysyncytialvirus,nukleiinihaponosoitusosatutkimus |  |  | 378 | 256 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 4170 | seksivälitteisetmikrobit,nukleiinihappo(kval) |  |  | 300 | 218 | 100% | name | 100 |  |  | N[48] | NEG 2% |  |  |  |  | Sexually transmitted pathogen panel - Specimen by NAA with probe detection |
| 4171 | ulosteenbakteeripatogeenit,nukleiinihaponosoitus |  |  | 103 | 100 | 100% | name | 100 |  |  | N[16] | NEG 19% |  |  |  |  | Gastrointestinal bacterial pathogen panel - Stool by NAA with probe detection |

