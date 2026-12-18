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
Here is group 81.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 1175680 | Candida auris [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 0 |
| 3034171 | Yeast [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 2,560,900 |
| 3002951 | Fungus identified in Skin by Culture | LOINC | TRUE |  | 1.000 | 159,350 |
| 3000494 | Fungus identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 543,550 |
| 3001355 | Fungus identified in Sputum by Culture | LOINC | TRUE |  | 1.000 | 82,020 |
| 3020321 | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 1.000 | 216,800 |
| 3007625 | Streptococcus pneumoniae Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 7,690 |
| 3011363 | Streptococcus pneumoniae Ag [Presence] in Urine | LOINC | TRUE |  | 1.000 | 153,240 |
| 3008051 | Streptococcus pyogenes Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 33,370 |
| 3032699 | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,640 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 993,040 |
| 3024740 | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 1,086,600 |
| 3024135 | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 1.000 | 60,470 |
| 3028433 | Virus identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 57,060 |
| 3039355 | Methicillin resistant Staphylococcus aureus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 0.980 | 44,330 |
| 3019902 | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.965 | 5,977,360 |
| 37020998 | Streptococcus pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 1470022 | Streptococcus pneumoniae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 36659904 | Streptococcus pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 0 |
| 3051608 | Shigella sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.944 | 0 |
| 42529406 | Shigella sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.937 | 0 |
| 46235760 | Methicillin resistant Staphylococcus aureus [Presence] in Pharynx by Organism specific culture | LOINC | TRUE |  | 0.935 | 0 |
| 1091086 | Streptococcus pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3038874 | Streptococcus pneumoniae DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.934 | 17,690 |
| 3017906 | Streptococcus pyogenes Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.932 | 5,070 |
| 3003930 | Fungus identified in Sputum tracheal aspirate by Culture | LOINC | TRUE |  | 0.929 | 0 |
| 3013607 | Fungus # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.929 | 152,390 |
| 3014765 | Yersinia sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.928 | 11,640 |
| 3027190 | Salmonella enteritidis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.927 | 0 |
| 42529407 | Salmonella sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.926 | 11,640 |
| 3046983 | Nocardia sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.920 | 33,290 |
| 3004484 | Streptococcus pneumoniae Ag [Presence] in Sputum | LOINC | TRUE |  | 0.920 | 0 |
| 1092209 | Streptococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 1092202 | Streptococcus pyogenes [Presence] in Specimen | LOINC | TRUE |  | 0.919 | 0 |
| 3004716 | Salmonella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.919 | 0 |
| 3014948 | Fungus # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.918 | 151,960 |
| 3009873 | Streptococcus pneumoniae Ag [Presence] in Specimen by Latex agglutination | LOINC | TRUE |  | 0.917 | 4,590 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3028371 | Actinomyces sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.916 | 13,720 |
| 3018121 | Streptococcus pyogenes Ag [Presence] in Serum | LOINC | TRUE |  | 0.916 | 0 |
| 3007023 | Streptococcus pneumoniae Ag [Presence] in Serum | LOINC | TRUE |  | 0.915 | 17,890 |
| 3027244 | Fungus identified in Specimen by Environmental culture | LOINC | TRUE |  | 0.914 | 7,540 |
| 3034456 | Yeast [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.914 | 14,660 |
| 3046138 | Fungus # 5 identified in Specimen by Culture | LOINC | TRUE |  | 0.914 | 0 |
| 3037692 | Legionella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.914 | 85,800 |
| 46236341 | Streptococcus pneumoniae Ag [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.913 | 4,040 |
| 3052845 | Fungus # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.912 | 0 |
| 37020488 | Streptococcus pneumoniae DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.912 | 2,590 |
| 3011033 | Fungus # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.911 | 151,950 |
| 3018201 | Streptococcus pyogenes Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.910 | 73,410 |
| 3029977 | Fungus # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.910 | 0 |
| 1092348 | Streptococcus pneumoniae DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 3029140 | Streptococcus pneumoniae 23 serotypes IgG panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.909 | 0 |
| 3049736 | Fungus # 7 identified in Specimen by Culture | LOINC | TRUE |  | 0.908 | 0 |
| 36305818 | Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.908 | 0 |
| 3031128 | Streptococcus pneumoniae 12 serotypes IgG panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.907 | 0 |
| 3020635 | Virus # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.906 | 0 |
| 3033427 | Fungus identified in Specimen | LOINC | TRUE |  | 0.906 | 3,560 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 0.904 | 174,950 |
| 1469485 | Fungus identified in Pus by Culture | LOINC | TRUE |  | 0.904 | 0 |
| 1988899 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 3003736 | Streptococcus agalactiae [Presence] in Cervix by Organism specific culture | LOINC | TRUE |  | 0.902 | 0 |
| 3015683 | Streptococcus pneumoniae Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.901 | 0 |
| 3024212 | Fungus identified in Bronchial specimen by Culture | LOINC | TRUE |  | 0.899 | 14,760 |
| 1091594 | Streptococcus.beta-hemolytic [Presence] in Specimen | LOINC | TRUE |  | 0.899 | 0 |
| 3031974 | Streptococcus pneumoniae 14 serotypes IgG panel B [Mass/volume] - Serum | LOINC | TRUE |  | 0.899 | 0 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.898 | 0 |
| 3036000 | Streptococcus agalactiae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.898 | 196,250 |
| 3037634 | Streptococcus pneumoniae 6 serotypes IgG panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.897 | 0 |
| 3005214 | Streptococcus.beta-hemolytic [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.897 | 5,460 |
| 3031278 | Streptococcus pneumoniae 14 serotypes IgG panel A [Mass/volume] - Serum | LOINC | TRUE |  | 0.897 | 0 |
| 3031967 | Streptococcus pneumoniae 4 serotypes IgG panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.897 | 0 |
| 3019439 | Fungus identified in Tissue by Culture | LOINC | TRUE |  | 0.896 | 8,120 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 3002638 | Streptococcus agalactiae [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.896 | 182,970 |
| 1176112 | Fungus identified in Lower respiratory specimen by Culture | LOINC | TRUE |  | 0.894 | 0 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 1091581 | Methicillin resistant Staphylococcus aureus [Presence] in Skin by Organism specific culture | LOINC | TRUE |  | 0.892 | 0 |
| 3038154 | Virus identified in Tissue by Culture | LOINC | TRUE |  | 0.890 | 0 |
| 3014536 | Streptococcus agalactiae Ag [Presence] in Throat | LOINC | TRUE |  | 0.890 | 4,300 |
| 3002949 | Streptococcus pyogenes Ag [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.889 | 0 |
| 3032806 | Streptococcus pneumoniae 7 serotypes IgG panel A [Mass/volume] - Serum | LOINC | TRUE |  | 0.889 | 0 |
| 3036675 | Virus # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.888 | 0 |
| 3028851 | Streptococcus pneumoniae 7 serotypes IgG panel B [Mass/volume] - Serum | LOINC | TRUE |  | 0.888 | 0 |
| 3001098 | Virus identified in Isolate by Culture | LOINC | TRUE |  | 0.887 | 0 |
| 43055441 | Streptococcus agalactiae [Presence] in Vag+Rectum by Organism specific culture | LOINC | TRUE |  | 0.886 | 195,930 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.886 | 4,280 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 37021217 | Fungus identified in Upper respiratory specimen by Culture | LOINC | TRUE |  | 0.885 | 1,840 |
| 36304527 | Legionella sp identified in Water by Organism specific culture | LOINC | TRUE |  | 0.882 | 0 |
| 3050898 | Methicillin resistant Staphylococcus aureus [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.880 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3044537 | Virus identified in Genital specimen by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.878 | 0 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 1091027 | Streptococcus pyogenes DNA [Presence] in Specimen | LOINC | TRUE |  | 0.877 | 0 |
| 36305181 | Actinomyces sp identified in Tissue by Organism specific culture | LOINC | TRUE |  | 0.876 | 0 |
| 36305217 | Fungus identified in Pleural fluid by Culture | LOINC | TRUE |  | 0.876 | 12,100 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3005074 | Virus identified in Blood by Culture | LOINC | TRUE |  | 0.875 | 1,320 |
| 3005433 | Fungus identified in Nail by Culture | LOINC | TRUE |  | 0.874 | 5,760 |
| 3042645 | Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.874 | 547,870 |
| 3030526 | Mycobacterium sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.874 | 162,980 |
| 3035133 | Fungus identified in Wound by Culture | LOINC | TRUE |  | 0.871 | 11,950 |
| 3042206 | Streptococcus agalactiae Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.871 | 0 |
| 36303914 | Fungus identified in Bronchoalveolar lavage by Culture | LOINC | TRUE |  | 0.870 | 23,380 |
| 3010385 | Legionella sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.868 | 6,800 |
| 1761492 | Campylobacter sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.867 | 0 |
| 3015409 | Nocardia sp identified in Isolate by Organism specific culture | LOINC | TRUE |  | 0.867 | 0 |
| 3038738 | Fungus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.867 | 27,900 |
| 1091932 | Fungus identified in Throat by Culture | LOINC | TRUE |  | 0.867 | 0 |
| 3013807 | Legionella sp identified in Bronchial specimen by Organism specific culture | LOINC | TRUE |  | 0.866 | 0 |
| 3047726 | Legionella sp identified in Urine by Organism specific culture | LOINC | TRUE |  | 0.865 | 0 |
| 1469789 | Legionella sp identified in Aspirate by Organism specific culture | LOINC | TRUE |  | 0.865 | 0 |
| 36304786 | Virus identified in Lower respiratory specimen by Culture | LOINC | TRUE |  | 0.865 | 0 |
| 3028793 | Virus identified in Specimen | LOINC | TRUE |  | 0.864 | 2,360 |
| 3014286 | Streptococcus pneumoniae Ag [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.864 | 5,680 |
| 3009171 | Fungus identified in Blood by Culture | LOINC | TRUE |  | 0.863 | 8,250 |
| 3000186 | Fungus identified in Aspirate by Culture | LOINC | TRUE |  | 0.862 | 17,260 |
| 1176155 | Actinomyces sp identified in Aspirate by Organism specific culture | LOINC | TRUE |  | 0.862 | 0 |
| 3022008 | Streptococcus agalactiae Ag [Presence] in Specimen | LOINC | TRUE |  | 0.861 | 46,680 |
| 3025468 | Yersinia sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.861 | 9,020 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.861 | 3,361,380 |
| 37020053 | Nocardia sp identified in Aspirate by Organism specific culture | LOINC | TRUE |  | 0.860 | 0 |
| 3019359 | Fungus identified in Hair by Culture | LOINC | TRUE |  | 0.858 | 0 |
| 36304774 | Legionella sp identified in Lower respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.857 | 0 |
| 3000372 | Fungus identified in Isolate by Culture | LOINC | TRUE |  | 0.856 | 10,330 |
| 3020672 | Legionella sp identified in Sputum by Organism specific culture | LOINC | TRUE |  | 0.856 | 0 |
| 3032175 | Virus identified in Specimen by Shell vial culture | LOINC | TRUE |  | 0.855 | 960,700 |
| 3012734 | Streptococcus pneumoniae Ag [Presence] in Sputum by Immunofluorescence | LOINC | TRUE |  | 0.854 | 0 |
| 3032383 | Salmonella enteritidis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 3040544 | Streptococcus agalactiae [Presence] in Anal by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 1091758 | Aeromonas sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 1176136 | Gardnerella vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.852 | 0 |
| 43533710 | Streptococcus pneumoniae Ag [Presence] in Isolate by Latex agglutination | LOINC | TRUE |  | 0.851 | 0 |
| 3047425 | Legionella sp identified in Pleural fluid by Organism specific culture | LOINC | TRUE |  | 0.849 | 0 |
| 1176258 | Nocardia sp identified in Lower respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.849 | 0 |
| 3014940 | Shigella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.849 | 0 |
| 42529404 | Yersinia enterocolitica [Presence] in Specimen by Culture | LOINC | TRUE |  | 0.847 | 0 |
| 3001546 | Streptococcus agalactiae [Presence] in Genital lochia by Organism specific culture | LOINC | TRUE |  | 0.847 | 0 |
| 3003733 | Legionella pneumophila Ag [Presence] in Specimen | LOINC | TRUE |  | 0.846 | 0 |
| 3024522 | Salmonella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.845 | 0 |
| 1259757 | Campylobacter and Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.845 | 0 |
| 3047455 | Cryptococcus neoformans [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.843 | 0 |
| 1616908 | Candida auris DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.843 | 0 |
| 1091253 | Methicillin resistant Staphylococcus aureus [Presence] in Axilla by Organism specific culture | LOINC | TRUE |  | 0.841 | 0 |
| 42529410 | Plesiomonas shigelloides [Presence] in Stool by Culture | LOINC | TRUE |  | 0.840 | 0 |
| 1176352 | Trichomonas vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.839 | 0 |
| 3050147 | Salmonella sp+Shigella sp+Escherichia coli enterotoxic identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.839 | 75,460 |
| 3036007 | Streptococcus agalactiae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.837 | 41,320 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.836 | 29,610 |
| 1176383 | Actinomyces sp identified in Lower respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.836 | 0 |
| 1260070 | Yersinia enterocolitica biotype [Presence] in Stool | LOINC | TRUE |  | 0.835 | 0 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.835 | 60,350 |
| 37020248 | Candida auris DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.835 | 6,150 |
| 645405 | Fungus identified in Wound deep by Culture | LOINC | FALSE |  | 0.834 | 0 |
| 3030343 | Yersinia pestis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.833 | 0 |
| 647359 | Yeast [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.832 | 0 |
| 36304350 | Candida auris ITS2 gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.832 | 0 |
| 3015969 | Actinobacillus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.831 | 0 |
| 40758442 | Yeast [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.830 | 7,100 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.830 | 15,520 |
| 3026389 | Candida sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.827 | 42,010 |
| 1175708 | Actinomyces sp identified in Implanted device by Organism specific culture | LOINC | TRUE |  | 0.827 | 0 |
| 36031871 | Candida auris DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.826 | 5,810 |
| 1246792 | Detection of Streptococcus pneumoniae antigen in urine | SNOMED | TRUE |  | 0.826 | 0 |
| 36031763 | Candida auris DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.825 | 0 |
| 645112 | Stenotrophomonas maltophilia.multidrug resistant [Presence] in Specimen by Organism specific culture | LOINC | FALSE |  | 0.825 | 0 |
| 3021697 | Fungus identified in Bone marrow by Culture | LOINC | TRUE |  | 0.825 | 0 |
| 3042263 | Yeast identified in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.823 | 0 |
| 3038101 | Streptococcus agalactiae Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.823 | 1,560 |
| 3012927 | Fungus identified in Stool by Culture | LOINC | TRUE |  | 0.822 | 0 |
| 36305005 | Neisseria meningitidis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.820 | 0 |
| 3043075 | Burkholderia sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.819 | 0 |
| 3006425 | Neisseria gonorrhoeae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.818 | 0 |
| 3023461 | Yersinia sp identified in Dairy product by Organism specific culture | LOINC | TRUE |  | 0.817 | 0 |
| 648072 | Fungus identified in Wound shallow by Culture | LOINC | FALSE |  | 0.816 | 0 |
| 43534061 | Staphylococcus aureus methicillin resistance SCCmec [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.814 | 51,210 |
| 3051262 | Streptococcus pneumoniae 14 serotypes and Corynebacterium diphtheriae toxin and Clostridium tetani toxin Ab.IgG panel - Serum | LOINC | TRUE |  | 0.813 | 0 |
| 745754 | Streptococcus pneumoniae antibody (IgG), serotypes, multiplex immunoassay, quantitative | CPT4 | TRUE |  | 0.812 | 0 |
| 1176346 | Nocardia sp identified in Implanted device by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |
| 3030926 | Yersinia pestis [Presence] in Isolate by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |
| 1260126 | Yersinia enterocolitica O:5 Ab [Presence] in Stool | LOINC | TRUE |  | 0.810 | 0 |
| 3028450 | Bacillus anthracis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.809 | 0 |
| 3050757 | Neorickettsia sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.809 | 0 |
| 3022562 | Streptococcus pyogenes [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.806 | 96,860 |
| 645286 | Nocardia and actinomyces sp [Identifier] in Lower respiratory specimen by Organism specific culture | LOINC | FALSE |  | 0.805 | 0 |
| 1761571 | Yeast and Candida sp identification panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.803 | 0 |
| 37020517 | Yeast identified in Upper respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.803 | 0 |
| 44816657 | Yeast [Presence] in Specimen by Gram stain | LOINC | TRUE |  | 0.801 | 46,540 |
| 1175793 | Methicillin resistant Staphylococcus aureus (MRSA) DNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.799 | 28,090 |
| 40766210 | Pseudomonas aeruginosa.multidrug resistant isolate [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.794 | 0 |
| 3023601 | Vancomycin resistant enterococcus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.793 | 68,020 |
| 46236372 | Staphylococcus aureus methicillin resistance SCCmec+orfX junction [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.785 | 1,750 |
| 40762244 | Vancomycin resistant enterococcus [Presence] in Urine by Organism specific culture | LOINC | TRUE |  | 0.777 | 0 |
| 3011263 | Bordetella pertussis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.776 | 0 |
| 4047151 | Beta-hemolytic Streptococcus culture | SNOMED | TRUE |  | 0.767 | 25,440 |
| 3026966 | Neisseria gonorrhoeae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.764 | 4,500 |
| 46236183 | Bacillus cereus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.751 | 0 |
| 4046599 | Methicillin resistant Staphylococcus aureus culture | SNOMED | TRUE |  | 0.744 | 22,040 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3721 | -activi |  |  | 531 | 474 | 100% | name | 100 |  |  | A[61] | NEG 8% | -Actinomyces, viljely |  |  |  | Actinomyces sp [Presence] in Specimen by Organism specific culture |
| 3722 | -caauvi |  |  | 583 | 178 | 100% | name | 100 |  |  | N[257] | NEG 4% | -Candida auris, viljely |  |  |  | Candida auris [Presence] in Specimen by Organism specific culture |
| 3723 | -candvi |  |  | 10027 | 7455 | 100% | name | 100 |  |  | N[1074];A[1177] | POS <1%, NEG 14% | -Hiiva, viljely |  |  |  | Yeast [Presence] in Specimen by Organism specific culture |
| 3724 | -hiiva,viljely |  |  | 547 | 471 | 100% | name | 100 |  |  | N[43] | NEG 2% |  |  |  |  | Yeast [Presence] in Specimen by Organism specific culture |
| 3725 | -legivi |  |  | 2162 | 1504 | 100% | name | 100 |  |  | N[16] | NEG 7% | -Legionella, viljely |  |  |  | Legionella sp [Presence] in Specimen by Organism specific culture |
| 3726 | -mrsavi |  |  | 153003 | 44058 | 100% | name | 100 |  |  | N[7808];A[188] | NEG 65% | -Staphylococcus aureus, metisilliiniresistenssi viljely |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Specimen by Organism specific culture |
| 3727 | -nocavi |  |  | 2379 | 1594 | 100% | name | 100 |  |  | N[158];A[9] | NEG 3% | -Nokardia, viljely |  |  |  | Nocardia sp [Presence] in Specimen by Organism specific culture |
| 3728 | -sienvi |  |  | 11565 | 7571 | 100% | name | 100 |  |  | N[1572];A[129] | NEG <1% | -Sieni, viljely |  |  |  | Fungus identified in Specimen by Culture |
| 3729 | -staphylococcusaureus,metilliiniresist.viljely |  |  | 582 | 176 | 100% | name | 100 |  |  |  | NEG 9% |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Specimen by Organism specific culture |
| 3730 | -staphylococcusaureus,metisilliiniresistentti,v |  |  | 715 | 277 | 100% | name | 100 |  |  | N[48] | NEG 27% |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Specimen by Organism specific culture |
| 3731 | -stpnag |  |  | 4316 | 3720 | 100% | name | 100 |  |  | N[116];A[124] | POS 4%, NEG 81% | -Streptococcus pneumoniae, antigeeni |  |  |  | Streptococcus pneumoniae Ag [Presence] in Specimen |
| 3732 | -strvi |  |  | 1012 | 643 | 100% | name | 100 |  |  | A[117] | NEG 6% |  |  |  |  | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture |
| 3733 | -virvi |  |  | 1654 | 1412 | 100% | name | 100 |  |  | N[32];A[9] |  | -Virus, viljely |  |  |  | Virus identified in Specimen by Culture |
| 3734 | candvi |  |  | 507 | 433 | 100% | name | 100 |  |  | A[30] |  |  | -Hiiva, viljely |  |  | Yeast [Presence] in Specimen by Organism specific culture |
| 3735 | ex-sienvi |  |  | 1427 | 632 | 100% | name | 100 |  |  | A[27] |  |  | Sieni, viljely; -Sieni, viljely | Expectorate (sputum) |  | Fungus identified in Sputum by Culture |
| 3736 | f-salmonella,viljely |  |  | 588 | 440 | 100% | name | 100 |  |  | N[397] | NEG 19% |  |  | Feces |  | Salmonella sp [Presence] in Stool by Organism specific culture |
| 3737 | f-salmvi |  |  | 33830 | 24009 | 100% | name | 99.95 |  | AF[0,0] AM[0,0] | N[3852];A[357] | NEG 11% | F -Salmonella, viljely |  | Feces |  | Salmonella sp [Presence] in Stool by Organism specific culture |
| 3738 | f-shigvi |  |  | 14878 | 12667 | 100% | name | 100 |  |  | N[465];A[17] | NEG 5% | F -Shigella, viljely |  | Feces |  | Shigella sp [Presence] in Stool by Organism specific culture |
| 3739 | f-yersvi |  |  | 14747 | 12636 | 100% | name | 100 |  |  | N[464];A[110] | NEG 5% | F -Yersinia, viljely |  | Feces |  | Yersinia sp [Presence] in Stool by Organism specific culture |
| 3740 | fl-candvi |  |  | 787 | 633 | 100% | name | 100 |  |  | A[232] |  |  | -Hiiva, viljely | Vaginal discharge |  | Yeast [Presence] in Vaginal fluid by Organism specific culture |
| 3741 | fl-hiiva,viljely |  |  | 534 | 365 | 100% | name | 100 |  |  | A[119] | NEG 6% |  |  | Vaginal discharge |  | Yeast [Presence] in Vaginal fluid by Organism specific culture |
| 3742 | fl-strbvi |  |  | 23255 | 14058 | 100% | name | 100 |  |  | N[184];A[543] | NEG 32% | Fl-Streptococcus agalactiae (B), viljely |  | Vaginal discharge |  | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture |
| 3743 | fl-streptococcusagalactiae(b),viljely |  |  | 556 | 518 | 100% | name | 100 |  |  | N[35];A[10] | NEG 31% |  |  | Vaginal discharge |  | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture |
| 3744 | mrsavi |  |  | 880 | 448 | 100% | name | 100 |  |  | N[27] | NEG 34% |  | -Staphylococcus aureus, metisilliiniresistenssi viljely |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Specimen by Organism specific culture |
| 3745 | ns-mrsavi |  |  | 697 | 419 | 100% | name | 100 |  |  |  |  |  | -Staphylococcus aureus, metisilliiniresistenssi viljely | Nasal secretion |  | Staphylococcus aureus.methicillin resistant [Presence] in Nose by Organism specific culture |
| 3746 | ps-mrsavi |  |  | 694 | 419 | 100% | name | 100 |  |  |  |  |  | -Staphylococcus aureus, metisilliiniresistenssi viljely | Pharyngeal secretion |  | Staphylococcus aureus.methicillin resistant [Presence] in Throat by Organism specific culture |
| 3747 | ps-straag |  |  | 92279 | 60227 | 100% | name | 99.96 |  |  | N[5167];A[1814];POS[11];NEG[30] | POS 11%, NEG 87%, BELOW <1% | Ps-Streptococcus pyogenes (A), antigeeni |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 3748 | ps-streptococcus,viljely |  |  | 807 | 687 | 100% | name | 100 |  |  |  | NEG 77% |  |  | Pharyngeal secretion |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 3749 | ps-streptococcus,viljely(hemolyytt.streptokokitnielusta) |  |  | 625 | 553 | 100% | name | 100 |  |  |  | NEG 25% |  |  | Pharyngeal secretion |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 3750 | ps-streptococcuspyogenes(a),antigeeni |  |  | 958 | 845 | 100% | name | 100 |  |  | N[84];A[106] | POS 12%, NEG 86% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 3751 | ps-strvi |  |  | 165979 | 98863 | 100% | name | 100 |  |  | N[28358];A[3551] | POS 2%, NEG 46% | Ps-Streptococcus, viljely (hemolyyttiset streptokokit) |  | Pharyngeal secretion |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 3752 | pu-sienvi |  |  | 21673 | 11801 | 100% | name | 100 |  |  | N[2715];A[2171] | NEG 10% | Pu-Sieni, viljely |  | Pus |  | Fungus identified in Abscess by Culture |
| 3753 | s-spnabvt |  |  | 1146 | 670 | 100% | name | 100 |  |  | N[175] |  | S -Streptococcus pneumoniae, (1, 4, 5, 6B, 7F, 9V, 14, 18C, 19F ja 23F) IgG vasta-aineet |  | Serum |  | Streptococcus pneumoniae serotype IgG panel - Serum |
| 3754 | sienvi |  |  | 5591 | 4454 | 100% | name | 100 |  |  | A[391] |  |  | Sieni, viljely; -Sieni, viljely |  |  | Fungus identified in Specimen by Culture |
| 3755 | sk-sieni,viljely |  |  | 1734 | 1481 | 100% | name | 100 |  |  | N[13];A[377] | NEG 2% |  |  | Skin |  | Fungus identified in Skin by Culture |
| 3756 | sk-sienvi |  |  | 49674 | 37814 | 100% | name | 100 |  |  | N[6760];A[9729] | POS <1%, NEG 8% | Sk-Sieni, viljely |  | Skin |  | Fungus identified in Skin by Culture |
| 3757 | staphylococcusaureus,metisilliiniresistentti(mrsa),viljely |  |  | 747 | 200 | 100% | name | 100 |  |  |  | NEG 6% |  |  |  |  | Staphylococcus aureus.methicillin resistant [Presence] in Specimen by Organism specific culture |
| 3758 | straag |  |  | 524 | 358 | 100% | name | 100 |  |  |  | NEG 87% |  | Streptococcus pyogenes (A), antigeeni |  |  | Streptococcus pyogenes Ag [Presence] in Specimen |
| 3759 | straag-o |  |  | 628 | 579 | 100% | name | 100 |  |  | A[57] | POS 9%, NEG 89% |  |  |  | Qualitative test (also semi-quantitative) | Streptococcus pyogenes Ag [Presence] in Specimen |
| 3760 | streptococcuspneumoniaenukle |  |  | 515 | 416 | 100% | name | 100 |  |  |  | POS 3%, NEG 91% |  |  |  |  | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3761 | streptokokki,viljely,nielueritteestä |  |  | 705 | 586 | 100% | name | 100 |  |  | A[66] | NEG 4% |  |  |  |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 3762 | streptokokkiviljelynielusta |  |  | 827 | 720 | 100% | name | 100 |  |  |  |  |  |  |  |  | Streptococcus.beta-hemolytic [Presence] in Throat by Organism specific culture |
| 3763 | u-jatkoviljely |  |  | 2048 | 1686 | 100% | name | 100 |  |  | A[826] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 3764 | u-mrsavi |  |  | 3765 | 2170 | 100% | name | 100 |  |  |  | NEG 74% |  | -Staphylococcus aureus, metisilliiniresistenssi viljely | Urine |  | Staphylococcus aureus.methicillin resistant [Presence] in Urine by Organism specific culture |
| 3765 | u-stpnag |  |  | 2746 | 2562 | 100% | name | 100 |  |  | N[848];A[86] | POS 4%, NEG 88% | U -Streptococcus pneumoniae, antigeeni |  | Urine |  | Streptococcus pneumoniae Ag [Presence] in Urine |

