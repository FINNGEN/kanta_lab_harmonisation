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
Here is group 30.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,355,120 |
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 252,300 |
| 3002020 | Barbiturates [Presence] in Urine | LOINC | TRUE |  | 1.000 | 4,373,540 |
| 3000764 | Benzodiazepines [Presence] in Urine | LOINC | TRUE |  | 1.000 | 3,467,410 |
| 3035732 | Benzodiazepines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 645,360 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 1.000 | 38,093,470 |
| 3007463 | Buprenorphine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 3,135,670 |
| 3014603 | Buprenorphine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 745,350 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 14,571,980 |
| 3035132 | Ketones [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 233,350 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 1.000 | 11,820,360 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 23,396,520 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,729,720 |
| 3021082 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 20,860 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 1.000 | 8,603,460 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,972,810 |
| 3000068 | oxyCODONE [Presence] in Urine | LOINC | TRUE |  | 1.000 | 4,962,540 |
| 3045284 | traMADol [Presence] in Urine | LOINC | TRUE |  | 1.000 | 23,580 |
| 3046684 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.968 | 6,540 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.963 | 9,018,420 |
| 3010521 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.951 | 102,470 |
| 3035420 | Mycoplasma pneumoniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 5,340 |
| 3016357 | Mycoplasma pneumoniae IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 0 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.945 | 3,680,570 |
| 21491928 | Buprenorphine [Presence] in Blood by Confirmatory method | LOINC | TRUE |  | 0.942 | 0 |
| 40761802 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.939 | 0 |
| 3050238 | Crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.938 | 29,520 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.938 | 0 |
| 3052141 | Buprenorphine+Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.937 | 132,200 |
| 3030988 | Plasmodium sp Ag [Presence] in Blood | LOINC | TRUE |  | 0.935 | 0 |
| 1988963 | Designer benzodiazepines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.931 | 0 |
| 3008236 | Barbiturates [Presence] in Specimen | LOINC | TRUE |  | 0.930 | 29,850 |
| 3013542 | traMADol [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.930 | 223,770 |
| 3007534 | oxyCODONE [Presence] in Specimen | LOINC | TRUE |  | 0.927 | 34,800 |
| 3009272 | traMADol [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.925 | 728,920 |
| 3045068 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.923 | 4,630 |
| 3015116 | Methadone [Presence] in Specimen | LOINC | TRUE |  | 0.922 | 253,490 |
| 3039550 | Methamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.921 | 26,740 |
| 1260020 | traMADol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.920 | 0 |
| 3038458 | Plasmodium sp [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.918 | 0 |
| 3021016 | oxyCODONE [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.918 | 3,753,820 |
| 3045942 | Benzodiazepines [Presence] in Specimen | LOINC | TRUE |  | 0.918 | 55,450 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.917 | 634,720 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 59,780 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.915 | 16,700 |
| 4076931 | Amphetamine in urine | SNOMED | TRUE |  | 0.915 | 0 |
| 3017558 | Chlamydophila pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.913 | 1,100 |
| 1001926 | Buprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.911 | 30,570 |
| 3021477 | Benzodiazepines [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.911 | 109,910 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.911 | 102,610 |
| 3013437 | Mycoplasma pneumoniae IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 0 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 124,044,480 |
| 3023022 | Amphetaminil [Presence] in Urine | LOINC | TRUE |  | 0.909 | 0 |
| 647106 | Designer benzodiazepines [Presence] in Urine | LOINC | FALSE |  | 0.908 | 0 |
| 46235087 | Buprenorphine [Presence] in Saliva (oral fluid) by Confirmatory method | LOINC | TRUE |  | 0.907 | 10,370 |
| 3032729 | Buprenorphine [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.907 | 247,260 |
| 647732 | Ketones [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.906 | 0 |
| 3000144 | Amphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.904 | 3,980,010 |
| 3011402 | Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.904 | 246,110 |
| 3014028 | Methamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.903 | 155,360 |
| 3051227 | Blood [Presence] in Urine by Visual | LOINC | TRUE |  | 0.903 | 772,800 |
| 3005058 | Barbiturates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.903 | 17,278,110 |
| 3050201 | Ketones [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.902 | 0 |
| 3049958 | Benzodiazepines [Presence] in Meconium by Confirmatory method | LOINC | TRUE |  | 0.901 | 0 |
| 3007682 | Benzodiazepines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.901 | 22,087,550 |
| 40761463 | Norbuprenorphine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.899 | 121,850 |
| 1247077 | Benzodiazepine in urine by confirmatory technique | SNOMED | TRUE |  | 0.898 | 0 |
| 3027545 | Mycoplasma pneumoniae Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.898 | 0 |
| 3003017 | Amphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 159,220 |
| 3016856 | Barbiturates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 565,450 |
| 3005639 | oxyCODONE [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.896 | 817,620 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.896 | 535,060 |
| 3003132 | Barbiturates [Presence] in Serum, Plasma or Blood | LOINC | TRUE |  | 0.895 | 67,080 |
| 3007771 | Amphetamines [Presence] in Specimen | LOINC | TRUE |  | 0.895 | 51,190 |
| 3034789 | Benzodiazepines positive [Identifier] in Urine by Confirmatory method | LOINC | TRUE |  | 0.894 | 0 |
| 43055087 | Benzodiazepines [Presence] in Saliva (oral fluid) by Confirmatory method | LOINC | TRUE |  | 0.893 | 15,500 |
| 3013830 | Methadone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.892 | 770,660 |
| 3040639 | Cocaine [Presence] in Specimen | LOINC | TRUE |  | 0.892 | 35,110 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.892 | 25,430,930 |
| 3012868 | oxyCODONE [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.891 | 6,670 |
| 645740 | traMADol [Measurement] in Urine | LOINC | FALSE |  | 0.890 | 0 |
| 40761460 | Buprenorphine+Norbuprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.890 | 19,000 |
| 3031951 | Benzodiazepines [Presence] in Blood | LOINC | TRUE |  | 0.889 | 35,930 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.889 | 5,203,540 |
| 648306 | Methamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.888 | 0 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.887 | 6,580,830 |
| 647935 | Buprenorphine [Measurement] in Urine | LOINC | FALSE |  | 0.887 | 0 |
| 648501 | Amphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 3012728 | Benzodiazepines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.886 | 192,410 |
| 3011341 | Barbiturates [Presence] in Stool | LOINC | TRUE |  | 0.886 | 0 |
| 3019121 | Opiates [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.885 | 0 |
| 46235084 | Buprenorphine+Norbuprenorphine [Presence] in Saliva (oral fluid) by Confirmatory method | LOINC | TRUE |  | 0.885 | 0 |
| 3035722 | Cocaine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.884 | 617,240 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.884 | 3,676,940 |
| 3023539 | Ketones [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.884 | 123,481,110 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.884 | 0 |
| 3008524 | Methamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 5,360 |
| 3023562 | Opiates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.883 | 1,023,680 |
| 1175388 | Benzodiazepines panel - Urine by Confirmatory method | LOINC | TRUE |  | 0.883 | 0 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.883 | 73,560,830 |
| 3008116 | Ketones [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.882 | 1,444,360 |
| 3025767 | Methamphetamine [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.882 | 0 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 62,320 |
| 3026895 | Opiates [Presence] in Stool | LOINC | TRUE |  | 0.879 | 0 |
| 21492215 | traMADol [Presence] in Blood by Confirmatory method | LOINC | TRUE |  | 0.879 | 2,480 |
| 3046325 | Ketones [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.879 | 8,670 |
| 3027641 | Methadone [Presence] in Stool | LOINC | TRUE |  | 0.876 | 0 |
| 3034832 | Methadone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.876 | 114,070 |
| 647235 | Benzodiazepines [Measurement] in Urine | LOINC | FALSE |  | 0.875 | 0 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.874 | 0 |
| 3020144 | Enterobius vermicularis [Presence] in Anal by Pinworm exam | LOINC | TRUE |  | 0.872 | 0 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.871 | 0 |
| 3008437 | Enterobius vermicularis [Presence] in Specimen by Pinworm exam | LOINC | TRUE |  | 0.870 | 22,360 |
| 1092378 | Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.869 | 0 |
| 3043798 | Albumin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 15,160 |
| 647067 | Opiates [Measurement] in Urine | LOINC | FALSE |  | 0.869 | 0 |
| 42529510 | Buprenorphine [Presence] in Specimen by Screen method | LOINC | TRUE |  | 0.869 | 39,530 |
| 3034223 | HYDROcodone [Presence] in Urine | LOINC | TRUE |  | 0.868 | 178,920 |
| 21492216 | traMADol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.868 | 21,860 |
| 40766103 | Ketones [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.868 | 0 |
| 648045 | Methadone [Measurement] in Urine | LOINC | FALSE |  | 0.867 | 0 |
| 647898 | Barbiturates [Measurement] in Urine | LOINC | FALSE |  | 0.866 | 0 |
| 3001791 | Acetoacetate [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 1,740 |
| 3044250 | Barbiturates [Presence] in Meconium | LOINC | TRUE |  | 0.865 | 1,970 |
| 648307 | Cocaine [Measurement] in Urine | LOINC | FALSE |  | 0.865 | 0 |
| 3046816 | Methadone [Presence] in Meconium | LOINC | TRUE |  | 0.865 | 8,470 |
| 3026879 | Butabarbital [Presence] in Urine | LOINC | TRUE |  | 0.864 | 5,140 |
| 648044 | oxyCODONE [Measurement] in Urine | LOINC | FALSE |  | 0.864 | 0 |
| 3041499 | Barbiturates [Presence] in Hair | LOINC | TRUE |  | 0.864 | 0 |
| 1469855 | Buprenorphine [Presence] in Hair | LOINC | TRUE |  | 0.863 | 0 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.863 | 2,313,390 |
| 1001641 | Benzodiazepines panel [Presence] - Urine by Screen method | LOINC | TRUE |  | 0.863 | 0 |
| 40761531 | oxyCODONE+oxyMORphone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.862 | 354,240 |
| 3034662 | Methadone+Metabolite [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.860 | 7,670 |
| 3001858 | Opiates [Presence] in Meconium | LOINC | TRUE |  | 0.859 | 5,960 |
| 647477 | Ketones [Measurement] in Urine | LOINC | FALSE |  | 0.858 | 0 |
| 3015271 | Benzodiazepines [Presence] in Stool | LOINC | TRUE |  | 0.857 | 0 |
| 3030814 | Protein [Interpretation] in Urine | LOINC | TRUE |  | 0.856 | 7,230 |
| 3022859 | Acetone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 169,680 |
| 3013632 | Cocaine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 25,400 |
| 1001608 | traMADol [Presence] in Meconium by Screen method | LOINC | TRUE |  | 0.853 | 2,330 |
| 40766104 | Ketones [Presence] in Urine by Test strip --3 hours post dose glucose | LOINC | TRUE |  | 0.853 | 0 |
| 40763958 | oxyCODONE+oxyMORphone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.852 | 0 |
| 3001272 | Opiates [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.852 | 0 |
| 3003556 | Acetoacetate [Presence] in Urine | LOINC | TRUE |  | 0.852 | 0 |
| 3022890 | Cocaine [Presence] in Blood | LOINC | TRUE |  | 0.852 | 21,010 |
| 1175818 | Buprenorphine-3-glucuronide [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.851 | 3,480 |
| 3012516 | Albumin [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.851 | 18,841,060 |
| 647761 | Protein [Measurement] in Urine | LOINC | FALSE |  | 0.851 | 0 |
| 3039364 | Plasmodium sp lactate dehydrogenase [Presence] in Blood | LOINC | TRUE |  | 0.849 | 0 |
| 40766105 | Ketones [Presence] in Urine by Test strip --4 hours post dose glucose | LOINC | TRUE |  | 0.849 | 6,950 |
| 3009803 | traMADol [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.849 | 630,690 |
| 3025644 | oxyMORphone [Presence] in Urine | LOINC | TRUE |  | 0.849 | 26,370 |
| 44786767 | traMADol [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.849 | 44,600 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.847 | 3,715,660 |
| 3022683 | Crystals [type] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.846 | 158,900 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.843 | 19,218,720 |
| 3047319 | Plasmodium sp Ag [Presence] in Blood by Immunoassay | LOINC | TRUE |  | 0.841 | 0 |
| 3043006 | Beta hydroxybutyrate [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.840 | 5,420 |
| 37168531 | Presence of blood in urine | SNOMED | TRUE |  | 0.834 | 0 |
| 3036634 | Albumin [Presence] in 24 hour Urine by Electrophoresis | LOINC | TRUE |  | 0.833 | 29,280 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.833 | 1,410 |
| 3019518 | Acetone [Presence] in Urine | LOINC | TRUE |  | 0.833 | 39,870 |
| 3039153 | Plasmodium sp Ag [Identifier] in Blood | LOINC | TRUE |  | 0.833 | 1,200 |
| 3032459 | Ketones [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.831 | 3,753,420 |
| 3018019 | Cocaine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.830 | 798,810 |
| 3017756 | Protein [Units/volume] in Urine | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 999,130 |
| 3039801 | Cocaine [Presence] in Meconium | LOINC | TRUE |  | 0.827 | 7,480 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.826 | 18,259,490 |
| 3023858 | Phenylketones [Presence] in Urine | LOINC | TRUE |  | 0.822 | 0 |
| 3044221 | Cocaine [Presence] in Hair | LOINC | TRUE |  | 0.820 | 0 |
| 3038906 | Protein [Presence] in Urine by SSA method | LOINC | TRUE |  | 0.815 | 899,490 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.811 | 10,082,680 |
| 36303858 | Crystals [Presence] in Urine | LOINC | TRUE |  | 0.809 | 1,940 |
| 3019631 | Plasmodium sp identified in Blood by Thick film | LOINC | TRUE |  | 0.806 | 3,400 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.804 | 15,320 |
| 3007268 | Ketones [Moles/volume] in Serum or Plasma by Test strip | LOINC | TRUE | mmol/L | 0.804 | 17,930 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.803 | 6,760,160 |
| 3050655 | Plasmodium sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.803 | 0 |
| 3005020 | Calcium carbonate crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.800 | 0 |
| 46236051 | Enterobius vermicularis [Presence] in Anal by Pinworm exam --3rd specimen | LOINC | TRUE |  | 0.800 | 0 |
| 3008960 | Albumin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.798 | 25,290 |
| 3004446 | Plasmodium sp identified in Blood by Light microscopy | LOINC | TRUE |  | 0.798 | 6,780 |
| 4198267 | Nitrite not detected in urine | SNOMED | TRUE |  | 0.796 | 0 |
| 3024291 | Alpha 1 globulin [Presence] in Urine | LOINC | TRUE |  | 0.796 | 24,700 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.795 | 11,072,790 |
| 3036363 | Urate crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.792 | 24,490 |
| 46236050 | Enterobius vermicularis [Presence] in Anal by Pinworm exam --2nd specimen | LOINC | TRUE |  | 0.791 | 0 |
| 3966798 | Plasmodium sp DNA [Presence] in Blood by NAA with non-probe detection | LOINC | TRUE |  | 0.791 | 0 |
| 3002978 | Plasmodium sp identified in Blood by Thin film | LOINC | TRUE |  | 0.790 | 0 |
| 3000430 | Pyrophosphate crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.788 | 11,990 |
| 4326400 | Crystal identification of synovial fluid | SNOMED | TRUE |  | 0.787 | 10,540 |
| 37173623 | Albumin mass concentration in urine | SNOMED | TRUE |  | 0.784 | 0 |
| 3020389 | Ova and parasites identified in Stool by Concentration | LOINC | TRUE |  | 0.775 | 1,962,380 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.774 | 45,060 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.773 | 0 |
| 3031587 | Crystals [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.772 | 76,000 |
| 3005518 | Ova and parasites identified in Stool by Immune stain | LOINC | TRUE |  | 0.772 | 0 |
| 3001298 | Ova and parasites identified in Stool by McMaster concentration | LOINC | TRUE |  | 0.771 | 0 |
| 3002388 | Ova and parasites identified in Stool by Parasite sedimentation | LOINC | TRUE |  | 0.770 | 1,320 |
| 3003327 | Ova and parasites identified in Stool by Light microscopy | LOINC | TRUE |  | 0.769 | 197,340 |
| 3019733 | Toxoplasma gondii [Presence] in Stool | LOINC | TRUE |  | 0.769 | 0 |
| 3005448 | Ova and parasites identified in Stool by Iron hematoxylin stain | LOINC | TRUE |  | 0.764 | 0 |
| 3004361 | Ova and parasites identified in Stool by Kinyoun iron hematoxylin stain | LOINC | TRUE |  | 0.759 | 0 |
| 646197 | Enterobius vermicularis DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.757 | 0 |
| 3019383 | Ova and parasites identified in Stool by Baermann concentration | LOINC | TRUE |  | 0.757 | 0 |
| 1091149 | Ova and parasites identified in Specimen | LOINC | TRUE |  | 0.756 | 0 |
| 3019347 | Crystals [type] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.749 | 58,630 |
| 3023894 | Epithelial cells [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.744 | 0 |
| 3051445 | Crystals [type] in Peritoneal fluid by Light microscopy | LOINC | TRUE |  | 0.738 | 0 |
| 3014875 | Echinococcus sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.738 | 0 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.734 | 0 |
| 3042694 | Eosinophils [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.733 | 80,410 |
| 3050138 | Taenia solium Ag [Presence] in Stool | LOINC | TRUE |  | 0.727 | 0 |
| 3025088 | Taenia sp eggs [Presence] in Stool by Probe | LOINC | TRUE |  | 0.723 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1329 | albumiini(kval) | estimate | estimate | 1812 | 1151 | 89% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[551] |  |  |  |  |  | Albumin [Presence] in Urine |
| 1330 | amfetamiini(kval) |  |  | 965 | 442 | 100% | name | 100 |  |  |  | POS 7%, NEG 87% |  |  |  |  | Amphetamine [Presence] in Urine |
| 1331 | asetoniaineet(kval) | estimate | estimate | 1990 | 1215 | 88% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[594] |  |  |  |  |  | Ketones [Presence] in Urine |
| 1332 | b-plas-o |  |  | 1417 | 588 | 95% | name | 100 |  |  | N[132] | NEG 6% | B -Plasmodium (kval) |  | Blood | Qualitative test (also semi-quantitative) | Plasmodium sp [Presence] in Blood |
| 1333 | bentsodiatsepiinit(kval) |  |  | 975 | 442 | 100% | name | 100 |  |  |  | POS 22%, NEG 71% |  |  |  |  | Benzodiazepines [Presence] in Urine |
| 1334 | buprenorfiini(kval) |  |  | 1063 | 510 | 100% | name | 100 |  |  | N[45] | POS 14%, NEG 78% |  |  |  |  | Buprenorphine [Presence] in Urine |
| 1335 | e-plas-o |  |  | 815 | 413 | 100% | name | 100 |  |  | N[37] | NEG 78% | E -Plasmodium (kval) |  | Erythrocyte | Qualitative test (also semi-quantitative) | Plasmodium sp [Presence] in Blood |
| 1336 | f-enve-o |  |  | 1227 | 792 | 100% | name | 100 |  |  | N[188];A[14] | NEG 24% | F -Enterobius vermicularis (kval) |  | Feces | Qualitative test (also semi-quantitative) | Enterobius vermicularis [Presence] in Stool |
| 1337 | f-para-o |  |  | 17041 | 9382 | 100% | name | 100 |  |  | N[2300];A[415] | POS <1%, NEG 5% | F -Parasiitit (kval) |  | Feces | Qualitative test (also semi-quantitative) | Ova and parasites [Presence] in Stool |
| 1338 | kokaiini(kval) |  |  | 993 | 478 | 100% | name | 100 |  |  | N[45] | POS <1%, NEG 94% |  |  |  |  | Cocaine [Presence] in Urine |
| 1339 | metadoni(kval) |  |  | 998 | 480 | 100% | name | 100 |  |  | N[47] | POS 4%, NEG 91% |  |  |  |  | Methadone [Presence] in Urine |
| 1340 | nitriitti(kval) | estimate | estimate | 2489 | 1697 | 78% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[1325] |  |  |  |  |  | Nitrite [Presence] in Urine |
| 1341 | nitriitti(kval) |  |  | 692 | 444 | 22% | name | 96.1 |  |  | N[262] | POS 58%, NEG 27% |  |  |  |  | Nitrite [Presence] in Urine |
| 1342 | opiaatit(kval) |  |  | 1373 | 544 | 100% | name | 100 |  |  | N[35] | POS 3%, NEG 92% |  |  |  |  | Opiates [Presence] in Urine |
| 1343 | s-keto-o |  |  | 840 | 557 | 100% | name | 97.86 |  |  | N[27];A[37] | POS 6%, NEG 66% | S -Asetoniaineet (kval) |  | Serum | Qualitative test (also semi-quantitative) | Ketones [Presence] in Serum or Plasma |
| 1344 | s-mycoplasmapnigm,kval |  |  | 1615 | 1507 | 100% | name | 100 |  |  |  | POS 4%, NEG 96% |  |  | Serum |  | Mycoplasma pneumoniae IgM Ab [Presence] in Serum |
| 1345 | sy-kide-o | estimate | estimate | 549 | 407 | 3% | name+unit | 100 |  |  |  |  | Sy-Kiteet (kval) |  | Synovial fluid | Qualitative test (also semi-quantitative) | Crystals [Presence] in Synovial fluid |
| 1346 | sy-kide-o |  |  | 18233 | 12428 | 97% | name | 100 |  |  | N[2193];A[521] | POS 8%, NEG 57% | Sy-Kiteet (kval) |  | Synovial fluid | Qualitative test (also semi-quantitative) | Crystals [Presence] in Synovial fluid |
| 1347 | sy-kiteet(kval) |  |  | 1158 | 842 | 100% | name | 100 |  |  | N[61];A[24] | POS 12%, NEG 55% |  |  | Synovial fluid |  | Crystals [Presence] in Synovial fluid |
| 1348 | u-alb-o | estimate | estimate | 185667 | 53392 | 38% | name+unit+values | 2.57 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[8181];A[204] | POS 9% | U -Albumiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Albumin [Presence] in Urine |
| 1349 | u-alb-o |  |  | 304328 | 75586 | 62% | name | 100 |  | AF[0,0] AM[0,0] MM[0,0] | N[24247];A[39393] | POS 17%, NEG 80%, BELOW <1% | U -Albumiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Albumin [Presence] in Urine |
| 1350 | u-albumiini(kval) | estimate | estimate | 18984 | 9709 | 23% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[188] |  |  |  | Urine |  | Albumin [Presence] in Urine |
| 1351 | u-albumiini(kval) |  |  | 62383 | 25980 | 77% | name+values | 93.83 | [1, 1, 1, 1, 1, 1, 2, 2, 2] |  | N[10272];A[2473] | POS 23%, NEG 75% |  |  | Urine |  | Albumin [Presence] in Urine |
| 1352 | u-albumiini,kval |  |  | 1481 | 771 | 100% | name | 100 |  |  | A[185] | POS 13%, NEG 86% |  |  | Urine |  | Albumin [Presence] in Urine |
| 1353 | u-amfet-o |  |  | 52734 | 25828 | 100% | name | 100 |  |  | N[7901];A[616] | POS 4%, NEG 93% | U -Amfetamiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Amphetamine [Presence] in Urine |
| 1354 | u-amfetamiini(kval) |  |  | 2193 | 1730 | 100% | name | 100 |  |  | N[1359];A[11] | POS 2%, NEG 92% |  |  | Urine |  | Amphetamine [Presence] in Urine |
| 1355 | u-asetoniaineet(kval) | estimate | estimate | 27972 | 13250 | 28% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[132] |  |  |  | Urine |  | Ketones [Presence] in Urine |
| 1356 | u-asetoniaineet(kval) |  |  | 70937 | 31449 | 72% | name+values | 98.94 | [1, 1, 1, 1, 1, 1, 2, 2, 2] |  | N[11519];A[1318] | POS 10%, NEG 89% |  |  | Urine |  | Ketones [Presence] in Urine |
| 1357 | u-asetoniaineet,kval |  |  | 1479 | 771 | 100% | name | 100 |  |  | A[41] | POS 3%, NEG 96% |  |  | Urine |  | Ketones [Presence] in Urine |
| 1358 | u-barb-o |  |  | 1817 | 1012 | 100% | name | 100 |  |  | N[78] | NEG 91% | U -Barbituraatit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Barbiturates [Presence] in Urine |
| 1359 | u-bendi-o |  |  | 55702 | 26034 | 100% | name | 100 |  |  | N[7986];A[2747] | POS 16%, NEG 80% | U -Bentsodiatsepiinit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Benzodiazepines [Presence] in Urine |
| 1360 | u-bendict |  |  | 2141 | 740 | 99% | name | 100 |  |  | N[78];A[129] | POS 16%, NEG 9% | U -Bentsodiatsepiinit, varmistus |  | Urine |  | Benzodiazepines [Presence] in Urine by Confirmatory method |
| 1361 | u-bentsodiatsepiinit(kval) |  |  | 2209 | 1716 | 100% | name | 100 |  |  | N[1299];A[59] | POS 7%, NEG 85% |  |  | Urine |  | Benzodiazepines [Presence] in Urine |
| 1362 | u-bupre-o |  |  | 46676 | 20725 | 100% | name | 100 |  |  | N[6922];A[2949] | POS 16%, NEG 80% | U -Buprenorfiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Buprenorphine [Presence] in Urine |
| 1363 | u-buprect |  |  | 1905 | 250 | 100% | name | 100 |  |  | N[100];A[82] | POS 15%, NEG 2% | U -Buprenorfiini, varmistus |  | Urine |  | Buprenorphine [Presence] in Urine by Confirmatory method |
| 1364 | u-buprenorfiini(kval) |  |  | 1940 | 1574 | 100% | name | 100 |  |  | N[1401];A[51] | POS 3%, NEG 92% |  |  | Urine |  | Buprenorphine [Presence] in Urine |
| 1365 | u-keto-o | estimate | estimate | 201062 | 57975 | 22% | name+unit+values | 0.67 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[12047];A[3617] | POS 4% | U -Asetoniaineet (kval) |  | Urine | Qualitative test (also semi-quantitative) | Ketones [Presence] in Urine |
| 1366 | u-keto-o | l | estimate | 6642 | 1502 | 1% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[6642] |  | U -Asetoniaineet (kval) |  | Urine | Qualitative test (also semi-quantitative) | Ketones [Presence] in Urine |
| 1367 | u-keto-o | form | form | 971 | 613 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AM[0,0] | N[915] |  | U -Asetoniaineet (kval) |  | Urine | Qualitative test (also semi-quantitative) | Ketones [Presence] in Urine |
| 1368 | u-keto-o |  |  | 700383 | 196386 | 77% | name | 100 |  |  | N[154077];A[16556] | POS 4%, NEG 93% | U -Asetoniaineet (kval) |  | Urine | Qualitative test (also semi-quantitative) | Ketones [Presence] in Urine |
| 1369 | u-ketoniaineetstix |  |  | 1521 | 1016 | 100% | name | 97.63 |  |  | N[1060] | POS 11%, NEG 54% |  |  | Urine |  | Ketones [Presence] in Urine by Test strip |
| 1370 | u-koka-o |  |  | 52986 | 24404 | 100% | name | 100 |  |  | N[7867];A[21] | POS <1%, NEG 97% | U -Kokaiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Cocaine [Presence] in Urine |
| 1371 | u-kokaiini(kval) |  |  | 2232 | 1771 | 100% | name | 100 |  |  | N[1360] | NEG 94% |  |  | Urine |  | Cocaine [Presence] in Urine |
| 1372 | u-metadoni(kval) |  |  | 746 | 560 | 100% | name | 100 |  |  | N[45] | POS 1%, NEG 94% |  |  | Urine |  | Methadone [Presence] in Urine |
| 1373 | u-metam-o |  |  | 6558 | 2640 | 100% | name | 100 |  |  | N[1682];A[46] | POS 2%, NEG 94% | U -Metamfetamiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Methamphetamine [Presence] in Urine |
| 1374 | u-nitr-o | estimate | estimate | 187610 | 53396 | 21% | name+unit+values | 0.99 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[14855];A[588] | POS 3% | U -Nitriitti (kval) |  | Urine | Qualitative test (also semi-quantitative) | Nitrite [Presence] in Urine |
| 1375 | u-nitr-o | form | form | 835 | 576 | 0% | name+unit+values | 0.12 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AM[0,0] | N[790] |  | U -Nitriitti (kval) |  | Urine | Qualitative test (also semi-quantitative) | Nitrite [Presence] in Urine |
| 1376 | u-nitr-o |  |  | 711532 | 200465 | 79% | name | 100 |  | AF[0,0] AM[0,0] MM[0,0] | N[162606];A[40642] | POS 12%, NEG 86% | U -Nitriitti (kval) |  | Urine | Qualitative test (also semi-quantitative) | Nitrite [Presence] in Urine |
| 1377 | u-nitriitti(kval) | estimate | estimate | 24624 | 12556 | 27% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[229] |  |  |  | Urine |  | Nitrite [Presence] in Urine |
| 1378 | u-nitriitti(kval) |  |  | 66827 | 28646 | 73% | name+values | 99.72 | [0, 0, 1, 1, 1, 1, 1, 1, 1] |  | N[11305];A[2783] | POS 16%, NEG 83% |  |  | Urine |  | Nitrite [Presence] in Urine |
| 1379 | u-nitriitti,kval |  |  | 1478 | 771 | 100% | name | 100 |  |  | A[208] | POS 14%, NEG 85% |  |  | Urine |  | Nitrite [Presence] in Urine |
| 1380 | u-oksik-o |  |  | 4127 | 1817 | 100% | name | 100 |  |  | N[1407];A[19] | POS 2%, NEG 95% | U -Oksikodoni (kval) |  | Urine | Qualitative test (also semi-quantitative) | Oxycodone [Presence] in Urine |
| 1381 | u-opiaatit(kval) |  |  | 2225 | 1756 | 100% | name | 100 |  |  | N[1354];A[13] | POS <1%, NEG 93% |  |  | Urine |  | Opiates [Presence] in Urine |
| 1382 | u-prot-o | form | form | 936 | 575 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AM[0,0] | N[878] |  | U -Proteiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Protein [Presence] in Urine |
| 1383 | u-prot-o |  |  | 409494 | 139744 | 100% | name+values | 91.69 | [0, 0, 1, 1, 1, 1, 1, 2, 2] |  | N[147130];A[21776] | POS 18%, NEG 77% | U -Proteiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Protein [Presence] in Urine |
| 1384 | u-proteiini(kval) |  |  | 11145 | 6595 | 100% | name+values | 90.47 | [1, 1, 1, 1, 1, 2, 2, 2, 2] |  | N[976];A[1103] | POS 10%, NEG 89% |  |  | Urine |  | Protein [Presence] in Urine |
| 1385 | u-trama-o |  |  | 5275 | 2257 | 100% | name | 100 |  |  | N[1475];A[113] | POS 6%, NEG 91% | U -Tramadoli (kval) |  | Urine | Qualitative test (also semi-quantitative) | Tramadol [Presence] in Urine |
| 1386 | u-veri(kval) | estimate | estimate | 6926 | 3741 | 63% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Urine |  | Blood [Presence] in Urine |
| 1387 | u-veri(kval) |  |  | 4051 | 2153 | 37% | name+values | 7.28 | [1, 1, 1, 1, 2, 2, 3, 3, 3] |  | N[119];A[58] | POS 94%, NEG 3% |  |  | Urine |  | Blood [Presence] in Urine |
| 1388 | u-veri-o | form | estimate | 4609 | 1397 | 11% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 3] |  | N[3856];A[495] | POS 45% | U -Veri (kval) |  | Urine | Qualitative test (also semi-quantitative) | Blood [Presence] in Urine |
| 1389 | u-veri-o |  |  | 36612 | 10993 | 89% | name | 100 |  |  | N[8429];A[7586] | POS 23%, NEG 67% | U -Veri (kval) |  | Urine | Qualitative test (also semi-quantitative) | Blood [Presence] in Urine |

