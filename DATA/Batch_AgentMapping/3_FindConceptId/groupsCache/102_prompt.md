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
Here is group 102.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020485 | Acetaminophen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,340 |
| 3001526 | Acetaminophen [Presence] in Urine | LOINC | TRUE |  | 1.000 | 337,490 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 1.000 | 1,859,200 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 3964675 | Candida albicans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3965992 | Candida parapsilosis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3023323 | Follitropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 1.000 | 2,568,390 |
| 3001501 | Glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 1.000 | 15,729,290 |
| 1091284 | Glucose [Moles/volume] in Interstitial fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3009214 | Lutropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 1.000 | 2,042,340 |
| 3047826 | Mullerian inhibiting substance [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 221,180 |
| 3027653 | Mycophenolate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 102,300 |
| 3965092 | Nannizzia gypsea DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3032674 | Salmonella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,540 |
| 1616933 | Salmonella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 2,410 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 4147583 | Specific gravity of urine | SNOMED | TRUE |  | 1.000 | 0 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 3965975 | Dermatophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.992 | 0 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.983 | 7,160 |
| 3028110 | Bile acid [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.981 | 231,370 |
| 1175462 | Candida sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 2,710 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.971 | 17,080 |
| 42529220 | Lutropin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.970 | 25,920 |
| 3966289 | Campylobacter jejuni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.969 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 3034274 | Bile acid [Moles/volume] in Serum --fasting | LOINC | TRUE | umol/L | 0.966 | 2,110 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 40764131 | Salmonella enterica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 48,390 |
| 3965358 | Campylobacter coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 42529221 | Mullerian inhibiting substance [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.956 | 12,120 |
| 42529215 | Follitropin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.953 | 58,900 |
| 1469856 | Bacteria identified in Mother's milk by Culture | LOINC | TRUE |  | 0.951 | 0 |
| 1616367 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3049799 | Mullerian inhibiting substance [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.947 | 0 |
| 42868513 | Candida parapsilosis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.947 | 19,020 |
| 1469649 | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 3000067 | Parathyrin.intact [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.945 | 4,824,320 |
| 1175440 | Candida parapsilosis DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 3027753 | Salmonella sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.945 | 0 |
| 40758927 | Mycophenolate [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | mg/L | 0.942 | 7,560 |
| 3023709 | Somatotropin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.941 | 815,480 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.940 | 3,649,880 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.939 | 4,420 |
| 3966151 | Candida krusei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 3965660 | Candida lusitaniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 37020785 | Candida parapsilosis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.937 | 0 |
| 3965007 | Candida tropicalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 3035798 | Bile acid.dihydroxy [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.937 | 0 |
| 3966398 | Candida parapsilosis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 3964610 | Candida guilliermondii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 3025119 | Lutropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | [iU]/L | 0.935 | 0 |
| 3964667 | Candida glabrata DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3033973 | Parathyrin.intact [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.934 | 2,330 |
| 645118 | Mullerian inhibiting substance [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.934 | 0 |
| 3004675 | Lutropin [Units/volume] in Serum or Plasma by 1st IRP | LOINC | TRUE | [iU]/L | 0.931 | 0 |
| 1988703 | Candida albicans DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.931 | 0 |
| 42868685 | Mycophenolate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.930 | 0 |
| 3965492 | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 43055501 | Mycophenolate [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.929 | 0 |
| 42868511 | Candida albicans DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.929 | 17,510 |
| 21493362 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 69,640 |
| 3036078 | Lutropin [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.927 | 150,640 |
| 3014157 | Somatotropin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.927 | 3,820 |
| 3026031 | Bacteria identified in Urethra by Aerobe culture | LOINC | TRUE |  | 0.927 | 1,720 |
| 3024447 | Bacteria identified in Specimen by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.927 | 125,120 |
| 647582 | Lutropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.926 | 0 |
| 3002617 | Acetaminophen [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 3,430,940 |
| 3001796 | Lutropin [Units/volume] in Urine | LOINC | TRUE | 10*3.[iU]/L | 0.925 | 0 |
| 21493467 | Salmonella enterica+bongori DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.924 | 75,190 |
| 42870368 | Campylobacter sp DNA.diarrheagenic [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.923 | 88,320 |
| 4077508 | Acetaminophen in urine | SNOMED | TRUE |  | 0.922 | 0 |
| 21492661 | Salmonella sp rpoD gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.921 | 3,320 |
| 3050084 | Parathyrin [Mass/volume] in Serum or Plasma --pre dose calcium | LOINC | TRUE | ng/L | 0.921 | 0 |
| 1989265 | Glucose [Mass/volume] in Interstitial fluid | LOINC | TRUE | mg/L | 0.921 | 0 |
| 40760102 | Somatotropin [Mass/volume] in Serum or Plasma --1 hour post resting | LOINC | TRUE | ug/L | 0.921 | 0 |
| 3966784 | Somatotropin [Mass/volume] in Serum or Plasma --Fasting post dose insulin IV | LOINC | TRUE | mg/L | 0.920 | 0 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 42529222 | Mullerian inhibiting substance [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.920 | 0 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.919 | 52,460 |
| 3017703 | Fasting glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.919 | 0 |
| 3004198 | Follitropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | [iU]/L | 0.917 | 33,880 |
| 40764129 | Campylobacter jejuni DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 1,550 |
| 3965727 | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3034882 | Bile acid.trihydroxy [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.916 | 0 |
| 3029681 | Lutropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | [iU]/L | 0.916 | 0 |
| 3965321 | Trichophyton mentagrophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 40760100 | Somatotropin [Mass/volume] in Serum or Plasma --30 minutes post resting | LOINC | TRUE | ug/L | 0.914 | 0 |
| 40760101 | Somatotropin [Mass/volume] in Serum or Plasma --90 minutes post resting | LOINC | TRUE | ug/L | 0.913 | 0 |
| 3964938 | Trichophyton interdigitale DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 3966224 | Campylobacter upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.912 | 0 |
| 3033544 | Somatotropin [Mass/volume] in Serum or Plasma --pre 1 g/kg glucose PO | LOINC | TRUE | ug/L | 0.912 | 0 |
| 21493559 | Salmonella sp invA+fliC genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3053322 | Second trimester quad maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.911 | 4,920 |
| 647169 | Follitropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.911 | 0 |
| 3013870 | Mycophenolate glucuronide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.911 | 27,280 |
| 3053009 | Bacteria # 3 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.911 | 0 |
| 3007217 | Salmonella pullorum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3030754 | Lutropin [Units/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | [iU]/L | 0.911 | 0 |
| 21493565 | Campylobacter coli+jejuni+lari 16S rRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.910 | 0 |
| 21492660 | Campylobacter coli+jejuni+lari fusA gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.910 | 3,520 |
| 3034962 | Glucose [Mass/volume] in Capillary blood by Glucometer | LOINC | TRUE | mg/L | 0.910 | 105,889,160 |
| 3041144 | Somatotropin [Mass/volume] in Serum or Plasma --pre or post dose glucose | LOINC | TRUE | ug/L | 0.910 | 0 |
| 40758636 | Somatotropin [Mass/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | ug/L | 0.910 | 0 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 3029044 | Parathyrin.intact [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ng/L | 0.910 | 0 |
| 40758637 | Somatotropin [Mass/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | ug/L | 0.909 | 0 |
| 1175563 | Parathyrin.1-84 [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.909 | 0 |
| 3006361 | Follitropin [Units/volume] in Serum or Plasma by 2nd IRP | LOINC | TRUE | [iU]/L | 0.909 | 106,020 |
| 1001596 | Salmonella sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.908 | 0 |
| 3048895 | Bacteria # 8 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.908 | 0 |
| 3029641 | Lutropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | [iU]/L | 0.908 | 0 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.908 | 1,300 |
| 21493883 | Salmonella sp spaO gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.908 | 53,660 |
| 3024418 | Acetaminophen [Presence] in Specimen | LOINC | TRUE |  | 0.906 | 22,730 |
| 3049818 | Bacteria # 7 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.906 | 0 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 3966223 | Trichophyton eriotrephon DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 3053259 | Parathyrin [Mass/volume] in Serum or Plasma --2 hours post dose calcium | LOINC | TRUE | ng/L | 0.904 | 0 |
| 3015220 | Salmonella gallinarum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 43533705 | Mycophenolate [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.902 | 0 |
| 3028961 | Parathyrin.intact [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ng/L | 0.901 | 0 |
| 647800 | Salmonella sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.901 | 0 |
| 3031604 | Parathyrin.intact [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ng/L | 0.901 | 0 |
| 3010566 | Parathyrin.intact [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.901 | 116,490 |
| 3036071 | Salmonella sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.900 | 0 |
| 3001019 | Free T4 and TSH panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 926,070 |
| 1175942 | Bovine Mullerian inhibiting substance [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.899 | 0 |
| 40762475 | Acetaminophen [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.898 | 460,700 |
| 40761952 | Parathyrin.intact [Mass/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | ng/L | 0.898 | 0 |
| 3015532 | Bacteria identified in Bronchial specimen by Aerobe culture | LOINC | TRUE |  | 0.897 | 7,490 |
| 3966163 | Shigella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 3008076 | Acetaminophen [Presence] in Body fluid | LOINC | TRUE |  | 0.896 | 0 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 3966334 | Trichophyton quinckeanum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 3031028 | Follitropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | [iU]/L | 0.896 | 0 |
| 42868672 | Acetaminophen [Moles/volume] in Serum or Plasma by Screen method | LOINC | TRUE | umol/L | 0.896 | 0 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 0.895 | 12,736,890 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 3018069 | Bacteria identified in Genital specimen by Aerobe culture | LOINC | TRUE |  | 0.894 | 957,190 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3966496 | Trichophyton concentricum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.894 | 192,550 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 21493666 | Mycophenolate acyl-glucuronide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.893 | 4,260 |
| 3044002 | Follitropin and Lutropin panel [Units/volume] - Serum or Plasma | LOINC | TRUE |  | 0.892 | 1,700 |
| 36032369 | Salmonella sp DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.892 | 5,950 |
| 3029896 | Follitropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | [iU]/L | 0.892 | 0 |
| 1469493 | Salmonella sp DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 3005745 | Bacteria identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.891 | 69,300 |
| 1259661 | Salmonella paratyphi DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 37208814 | Mycophenolate mass concentration in serum | SNOMED | TRUE |  | 0.888 | 0 |
| 648623 | Mycophenolate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 42868767 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.888 | 80,210 |
| 37020691 | Bacteria identified in Upper respiratory specimen by Aerobe culture | LOINC | TRUE |  | 0.888 | 0 |
| 1260098 | Salmonella typhi DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 3020846 | Acetaminophen [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.886 | 0 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 3036188 | Follitropin.beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.885 | 104,110 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 3030705 | Follitropin [Units/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | [iU]/L | 0.884 | 0 |
| 3965567 | Nannizzia fulva DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 648390 | Acetaminophen [Measurement] in Urine | LOINC | FALSE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.878 | 15,852,820 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 3026217 | Bile acid [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.877 | 1,310 |
| 3014708 | Salmonella sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 1175363 | Bacteria identified in Semen by Aerobe culture | LOINC | TRUE |  | 0.877 | 0 |
| 3033670 | Parathyrin related protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.876 | 75,230 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.876 | 880,220 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.874 | 3,902,940 |
| 37208813 | Mycophenolate mass concentration in plasma | SNOMED | TRUE |  | 0.873 | 0 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3034504 | Parathyrin.C-terminal [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.872 | 0 |
| 3026870 | Bacteria identified in Penis by Aerobe culture | LOINC | TRUE |  | 0.872 | 0 |
| 3001693 | Parathyrin.N-terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.871 | 5,420 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3003709 | Acetaminophen [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.868 | 10,750 |
| 3037534 | Parathyrin related protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.867 | 32,160 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 43055143 | Glucose [Moles/volume] in Blood by Automated test strip | LOINC | TRUE | mmol/L | 0.866 | 14,810 |
| 648931 | Acetaminophen [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.866 | 0 |
| 3028269 | Bacteria identified in Vaginal fluid by Aerobe culture | LOINC | TRUE |  | 0.865 | 115,580 |
| 3010366 | Acetaminophen [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.865 | 20,510 |
| 3024182 | Parathyrin.mid molecule [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.865 | 0 |
| 3965940 | Nannizzia incurvata DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.865 | 0 |
| 3024473 | Bile acid.dihydroxy [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.864 | 0 |
| 3002863 | Parathyrin.mid molecule [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.864 | 0 |
| 3052240 | Parathyrin.intact [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | pmol/L | 0.863 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3016114 | Bacteria identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.863 | 63,050 |
| 40758694 | Phenacetin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.862 | 0 |
| 1175464 | Levothyroxine absorption panel - Serum or Plasma | LOINC | TRUE |  | 0.862 | 0 |
| 3002048 | Salmonella typhimurium Ab [Presence] in Serum | LOINC | TRUE |  | 0.862 | 0 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3005063 | Parathyrin.C-terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.860 | 16,820 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.858 | 118,510 |
| 40762874 | Glucose [Moles/volume] in Capillary blood by Glucometer --7 AM specimen | LOINC | TRUE | mmol/L | 0.858 | 0 |
| 3006046 | Bile acid [Moles/volume] in Serum --2 hours post meal | LOINC | TRUE | umol/L | 0.858 | 0 |
| 3029954 | Bile acid [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.858 | 0 |
| 3040624 | Acetaminophen [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.857 | 0 |
| 648169 | Glucose [Measurement] in Interstitial fluid | LOINC | FALSE |  | 0.857 | 0 |
| 36305197 | Thyroglobulin and thyroperoxidase Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 40761544 | Other cells [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.855 | 8,500 |
| 3024944 | Large unstained cells [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.855 | 162,330 |
| 3021819 | Acetaminophen [Units/volume] in Urine | LOINC | TRUE |  | 0.854 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 3031879 | Bile acid fractions panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.852 | 0 |
| 1091245 | Enteric bacteria panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.852 | 0 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3001432 | Salmonella paratyphi A O Ab [Presence] in Serum | LOINC | TRUE |  | 0.852 | 0 |
| 3026138 | Bile acid.trihydroxy [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.850 | 0 |
| 43533747 | Bile acid [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.849 | 0 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.847 | 544,340 |
| 3032376 | Amino acids panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.847 | 47,690 |
| 40760890 | Thyroglobulin and Thyroglobulin Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.846 | 45,150 |
| 3042856 | Acetaminophen+Phenacetin [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.846 | 0 |
| 1175900 | Thyroxine and Thyroxine.free panel - Serum or Plasma | LOINC | TRUE |  | 0.845 | 0 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.844 | 2,453,870 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.843 | 0 |
| 3024040 | Parathyrin [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.842 | 1,850 |
| 3023334 | Salmonella sp Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.841 | 0 |
| 1176221 | Bacteria identified in Catheter tip by Aerobe culture | LOINC | TRUE |  | 0.841 | 0 |
| 36304879 | Salmonella sp Ab/Positive control in Serum by Immunoassay | LOINC | TRUE | 1 | 0.841 | 0 |
| 21494219 | Acetaminophen free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.841 | 0 |
| 1092200 | Salmonella enterica+bongori DNA [Presence] in Specimen | LOINC | TRUE |  | 0.838 | 0 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.838 | 22,960 |
| 1092005 | Glucose [Mass/volume] in Venous blood by Glucometer | LOINC | TRUE | mg/L | 0.838 | 0 |
| 42529407 | Salmonella sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.837 | 11,640 |
| 3032383 | Salmonella enteritidis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.835 | 0 |
| 36031453 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.835 | 0 |
| 3003751 | Salmonella paratyphi B O Ab [Presence] in Serum | LOINC | TRUE |  | 0.835 | 0 |
| 1091312 | Glucose [Mass/volume] in Arterial blood by Glucometer | LOINC | TRUE | mg/L | 0.833 | 0 |
| 1091681 | Glucose [Moles/volume] in Reporting Period mean Interstitial fluid by calculation | LOINC | TRUE | mmol/L | 0.832 | 0 |
| 40758651 | Acetazolamide [Moles/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.832 | 0 |
| 3035250 | Fasting glucose [Mass/volume] in Capillary blood by Glucometer | LOINC | TRUE | mg/L | 0.832 | 9,060 |
| 37173045 | PTH-RP (parathyroid hormone-related protein) molar concentration in serum | SNOMED | TRUE |  | 0.832 | 0 |
| 36031886 | Parathyrin.1-84 [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.830 | 0 |
| 3965594 | SARS-CoV-2 Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.830 | 0 |
| 3004077 | Glucose [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.829 | 14,238,870 |
| 3003550 | Salmonella paratyphi A H Ab [Presence] in Serum | LOINC | TRUE |  | 0.829 | 1,040 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.824 | 0 |
| 3034076 | Specific gravity of 24 hour Urine | LOINC | TRUE |  | 0.823 | 8,130 |
| 36305393 | Pure tone threshold audiometry panel | LOINC | TRUE |  | 0.822 | 0 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.822 | 0 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.820 | 76,920 |
| 35609595 | Urine specific gravity | SNOMED | TRUE |  | 0.820 | 0 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.819 | 3,768,370 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.818 | 0 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.818 | 127,870 |
| 3047123 | Acylcarnitine panel - Serum or Plasma | LOINC | TRUE |  | 0.817 | 104,100 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.816 | 44,370 |
| 3020044 | Glucose [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 0.815 | 7,120 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 3040806 | Glucose [Moles/volume] in Nonbiological fluid | LOINC | TRUE | mmol/L | 0.815 | 0 |
| 1761427 | Amino Acids Urea Cycle Panel - Serum or Plasma by LC/MS/MS | LOINC | TRUE |  | 0.814 | 0 |
| 3006210 | Bacteria identified in Milk by Aerobe culture | LOINC | TRUE |  | 0.814 | 0 |
| 3965603 | Nannizzia persicolor DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.812 | 0 |
| 1092191 | Enteric pathogen panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.810 | 0 |
| 3966130 | Salmonella serogroup D1 [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.808 | 0 |
| 3966724 | Phenylalanine and Tyrosine panel - Serum or Plasma | LOINC | TRUE |  | 0.808 | 0 |
| 1617160 | Diagnostic audiology results panel | LOINC | TRUE |  | 0.806 | 0 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.805 | 213,920,280 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.802 | 220,404,730 |
| 3023044 | Glucose [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.801 | 0 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.801 | 125,016,930 |
| 4175470 | Specific gravity | SNOMED | TRUE |  | 0.801 | 108,390 |
| 3012620 | Inhibin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.800 | 2,850 |
| 3041806 | Other cells [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.800 | 13,490 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.799 | 158,057,640 |
| 3007238 | Nucleated erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.798 | 20,005,040 |
| 37172540 | PTHrP (parathyroid hormone related peptide) molar concentration in plasma | SNOMED | TRUE |  | 0.795 | 0 |
| 3045781 | Inhibin B [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.794 | 14,490 |
| 3964968 | Salmonella sp Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.794 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.793 | 0 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.793 | 0 |
| 36031577 | Platelets Large [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.792 | 0 |
| 3003823 | Parathyrin.intact and Calcium panel - Serum or Plasma | LOINC | TRUE |  | 0.792 | 23,980 |
| 40761510 | Other cells/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.789 | 4,060 |
| 42869447 | Nucleated cells [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.787 | 45,300 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.787 | 137,788,160 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.786 | 0 |
| 3024522 | Salmonella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.786 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.786 | 0 |
| 3036689 | Organic acids panel - Serum or Plasma | LOINC | TRUE |  | 0.784 | 0 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.783 | 0 |
| 3032641 | Amino acids panel - Urine | LOINC | TRUE |  | 0.782 | 0 |
| 21491330 | Purine and Pyrimidine panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 3015055 | Bacteria identified in Amniotic fluid by Culture | LOINC | TRUE |  | 0.782 | 0 |
| 3018595 | Inhibin A [Mass/volume] in Serum or Plasma | LOINC | TRUE | pg/L | 0.779 | 219,340 |
| 3019415 | Bacteria identified in Food by Culture | LOINC | TRUE |  | 0.778 | 0 |
| 1091485 | Nakaseomyces nivariensis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.777 | 0 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.775 | 130,388,900 |
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 0.775 | 6,429,010 |
| 3009949 | Aeromonas salmonicida [Presence] in Specimen | LOINC | TRUE |  | 0.774 | 0 |
| 1091202 | Proteus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.774 | 0 |
| 3041543 | Other cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.773 | 4,215,980 |
| 3025941 | Bacteria identified in Stool by Culture | LOINC | TRUE |  | 0.773 | 307,380 |
| 3046619 | Specific gravity of Specimen | LOINC | TRUE |  | 0.771 | 396,160 |
| 1761861 | Pure tone bone conduction threshold audiometry panel | LOINC | TRUE |  | 0.769 | 0 |
| 44789299 | Parathyroid hormone related peptide measurement | SNOMED | TRUE |  | 0.767 | 0 |
| 3038590 | Bacteria identified in Semen by Culture | LOINC | TRUE |  | 0.767 | 0 |
| 37208840 | PTH (parathyroid hormone) mass concentration in serum | SNOMED | TRUE |  | 0.766 | 0 |
| 43533982 | Bacteria identified in Mouth by Culture | LOINC | TRUE |  | 0.765 | 58,690 |
| 4071702 | Audiometric test | SNOMED | TRUE |  | 0.764 | 511,750 |
| 43054946 | Parathyrin.intact intraoperative panel - Serum or Plasma | LOINC | TRUE |  | 0.764 | 13,940 |
| 42529411 | Gastrointestinal pathogens panel - Stool by Culture | LOINC | TRUE |  | 0.764 | 0 |
| 3037850 | Specific gravity of Body fluid | LOINC | TRUE |  | 0.763 | 217,740 |
| 4295025 | Plasma parathyroid hormone related peptide measurement | SNOMED | TRUE |  | 0.762 | 0 |
| 40760059 | Inhibin B [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.761 | 1,380 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 0.760 | 598,290 |
| 3018840 | Calcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.760 | 0 |
| 3039047 | Heavy metals panel - Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 3042053 | Myelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.757 | 235,110 |
| 3018229 | Myelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.756 | 1,870,090 |
| 1091162 | Fungus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.755 | 0 |
| 3049557 | Second trimester penta maternal screen [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.755 | 7,280 |
| 1091968 | Nakaseomyces bracarensis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.754 | 0 |
| 3032802 | Second trimester triple maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.752 | 9,020 |
| 3045129 | Metamyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.752 | 227,620 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 1616467 | Auditory brainstem response panel | LOINC | TRUE |  | 0.750 | 0 |
| 3000666 | Metamyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.748 | 2,192,280 |
| 3048886 | First and Second trimester integrated maternal screen panel | LOINC | TRUE |  | 0.748 | 0 |
| 36305809 | Naegleria fowleri DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.746 | 0 |
| 3043643 | Myeloid cells/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.744 | 1,670 |
| 3022545 | Myelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.743 | 12,600 |
| 3031004 | Mononuclear cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.742 | 1,488,010 |
| 3037373 | Myeloid cells/cells in Specimen | LOINC | TRUE | % | 0.741 | 0 |
| 1091186 | Pichia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.740 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.740 | 0 |
| 3050402 | First trimester maternal screen with nuchal translucency panel | LOINC | TRUE |  | 0.740 | 0 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.738 | 4,910 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.736 | 83,500 |
| 37019628 | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.735 | 0 |
| 4202350 | Basic comprehensive audiometry testing | SNOMED | TRUE |  | 0.735 | 0 |
| 1092353 | Enteric parasite panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.726 | 0 |
| 3050943 | Newborn hearing screening panel | LOINC | TRUE |  | 0.725 | 0 |
| 4192408 | Enteric culture screening test | SNOMED | TRUE |  | 0.714 | 0 |
| 21492659 | Gastrointestinal pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.707 | 72,560 |
| 36305146 | Escherichia coli enterotoxigenic gene panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.701 | 0 |
| 40760905 | Fecal hydrolysis panel - Stool | LOINC | TRUE |  | 0.700 | 0 |
| 4091138 | Speech audiometry | SNOMED | TRUE |  | 0.696 | 239,540 |
| 4105236 | Special audiometric function test | SNOMED | TRUE |  | 0.694 | 0 |
| 43533765 | Newborn hearing screen panel of Ear - left | LOINC | TRUE |  | 0.694 | 0 |
| 1761887 | Enterobacteriaceae.carbapenem resistance panel - Anal by Organism specific culture | LOINC | TRUE |  | 0.682 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4567 | -candidaalbicansnho |  |  | 706 | 628 | 100% | name | 100 |  |  | N[70] | NEG 97% |  |  |  |  | Candida albicans DNA [Presence] in Specimen by NAA with probe detection |
| 4568 | -candidaparapsilosisnho |  |  | 504 | 459 | 100% | name | 100 |  |  | N[32] |  |  |  |  |  | Candida parapsilosis DNA [Presence] in Specimen by NAA with probe detection |
| 4569 | -cv19ag0 |  |  | 3846 | 3279 | 100% | name | 100 |  |  | N[6];POS[462];NEG[3361] | NEG 88% | Panbio COVID-19 Ag Rapid Test, Abbott Rapid Diagnostics |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay |
| 4570 | -cv19ag1 |  |  | 504 | 433 | 100% | name | 100 |  |  |  | POS 1%, NEG 99% | Flowflex SARS-CoV-2 Antigen rapid test, ACON Laboratories, Inc |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay |
| 4571 | -cv19ag4 |  |  | 20911 | 11884 | 100% | name | 100 |  |  | N[65];A[14];POS[9];NEG[9] | POS 18%, NEG 81% | STANDARD Q COVID-19 Ag, SD BIONSENSOR Inc |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay |
| 4572 | -cv19ag5 |  |  | 15536 | 9267 | 100% | name | 100 |  |  | N[753];A[241] | POS 12%, NEG 87% | SARS-CoV-2 Antigen Rapid Test, Roche (SD BIOSENSOR) |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay |
| 4573 | -nannizziagypseanho |  |  | 505 | 460 | 100% | name | 100 |  |  | N[33] |  |  |  |  |  | Nannizzia gypsea DNA [Presence] in Specimen by NAA with probe detection |
| 4574 | -pan-dermatofyyttinho |  |  | 513 | 459 | 100% | name | 100 |  |  | N[34] | POS 4%, NEG 48% |  |  |  |  | Dermatophyte DNA [Presence] in Specimen by NAA with probe detection |
| 4575 | bakteeriulosteviljelyjanho |  |  | 856 | 812 | 100% | name | 100 |  |  | N[372];A[163] | NEG 60% |  |  |  |  | Enteric bacteria panel - Stool |
| 4576 | baktlm |  |  | 897 | 357 | 100% | name | 100 |  |  |  |  |  | -Bakteeri, aerobinen lajimääritys |  |  | Bacteria identified in Specimen by Aerobe culture |
| 4577 | biopankkinäyte,veri,helsinginbiobankki |  |  | 700 | 692 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 4578 | f-bakt.viljelyjanho |  |  | 587 | 564 | 100% | name | 100 |  |  |  | NEG 1% |  |  | Feces |  | Enteric bacteria panel - Stool |
| 4579 | f-campylobacterspp.(jejuni&coli)nukl.haponos |  |  | 607 | 473 | 100% | name | 100 |  |  |  | NEG 96% |  |  | Feces |  | Campylobacter jejuni and Campylobacter coli DNA [Presence] in Stool by NAA with probe detection |
| 4580 | f-salmonellaspp.nukl.haponos |  |  | 607 | 473 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Feces |  | Salmonella sp DNA [Presence] in Stool by NAA with probe detection |
| 4581 | fp-parathormoni | ng/l | ng/l | 4358 | 2110 | 74% | name+unit+values | 0 | [40.1, 54, 66, 78, 94, 113, 140, 191, 314] | AF[18,80] AM[18,80] MM[18,80] | N[378];A[2468];H[307] |  |  |  | Fasting plasma |  | Parathyrin [Mass/volume] in Serum or Plasma --fasting |
| 4582 | fp-parathormoni | pmol/l | pmol/l | 1214 | 525 | 21% | name+unit+values | 0 | [4.1, 5.5, 7.2, 8.8, 11, 14.4, 18.4, 24.2, 42.2] | AF[1.6,6.9] AM[1.6,6.9] | N[8];A[878] |  |  |  | Fasting plasma |  | Parathyrin [Moles/volume] in Serum or Plasma --fasting |
| 4583 | fp-parathormoni,intakti | ng/l | ng/l | 718 | 529 | 65% | name+unit+values | 0 | [41, 53, 65, 77, 87, 101, 116, 138, 193] |  | A[418] |  |  |  | Fasting plasma |  | Parathyrin.intact [Mass/volume] in Serum or Plasma --fasting |
| 4584 | fp-pth | ng/l | ng/l | 143203 | 34759 | 79% | name+unit+values | 0 | [32, 48, 64, 80, 100, 128, 169, 239, 390] | AF[15,70] AM[15,70] MF[18,80] MM[18,80] | N[17267];A[61404];L[1304];H[34211];HH[50] |  | fP-Parathormoni |  | Fasting plasma |  | Parathyrin [Mass/volume] in Serum or Plasma --fasting |
| 4585 | fp-pth | pmol/l | pmol/l | 33183 | 9376 | 18% | name+unit+values | 0.24 | [3.7, 5, 6.5, 8.2, 10.5, 13.6, 18.6, 27.1, 44] | AF[1.6,6.9] AM[1.6,6.9] MF[1.6,6.9] MM[1.6,6.9] | N[1714];A[16851];L[135];H[5364] |  | fP-Parathormoni |  | Fasting plasma |  | Parathyrin [Moles/volume] in Serum or Plasma --fasting |
| 4586 | fp-pth |  |  | 4086 | 2302 | 2% | name | 100 |  | AF[18,80] AM[18,80] MF[18,80] MM[18,80] | N[95];A[1316];L[469] | BELOW 28% | fP-Parathormoni |  | Fasting plasma |  | Parathyrin [Mass/volume] in Serum or Plasma --fasting |
| 4587 | fs-gh | ug/l | ug/l | 4555 | 1662 | 85% | name+unit+values | 1.45 | [0.1, 0.19, 0.32, 0.51, 0.76, 1.17, 1.75, 2.86, 5.01] | AF[0.13,9.9] AM[0.05,2.5] | N[721];A[235];L[12];H[46] |  | fS-Kasvuhormoni |  | Fasting serum |  | Somatotropin [Mass/volume] in Serum or Plasma --fasting |
| 4588 | fs-gh |  |  | 536 | 421 | 10% | name+values | 84.33 | [0.12, 0.19, 0.32, 0.48, 0.72, 1.06, 1.85, 3.1, 5.2] | AF[0,8] AM[0,3] | N[53];A[90];L[11] | BELOW 73% | fS-Kasvuhormoni |  | Fasting serum |  | Somatotropin [Mass/volume] in Serum or Plasma --fasting |
| 4589 | fs-pth | ng/l | ng/l | 1065 | 588 | 69% | name+unit+values | 0 | [30, 42, 54, 65, 88, 116, 157, 232, 408] | AF[15,65] AM[15,65] | N[13];A[595];H[43] |  | fS-Parathormoni |  | Fasting serum |  | Parathyrin [Mass/volume] in Serum or Plasma --fasting |
| 4590 | fs-sappih | umol/l | umol/l | 5440 | 3291 | 88% | name+unit+values | 0.04 | [1.7, 2, 2.6, 3, 4, 5, 6, 8, 13] | AF[,6] AM[,6] | N[320];A[1175];H[368] |  |  | Sappihapot | Fasting serum |  | Bile acids [Moles/volume] in Serum or Plasma --fasting |
| 4591 | fs-sappih |  |  | 716 | 550 | 12% | name | 100 |  | AF[,6] | N[9];A[53] | BELOW 58% |  | Sappihapot | Fasting serum |  | Bile acids [Moles/volume] in Serum or Plasma --fasting |
| 4592 | ilmajohtotarv.luujohto |  |  | 1009 | 970 | 100% | name | 100 |  |  |  |  |  |  |  |  | Audiometry panel |
| 4593 | mm-hygvi |  |  | 732 | 110 | 100% | name | 100 |  |  | A[130] |  | Mm-Hygienianäyte, viljely (äidinmaito) |  | Maternal milk |  | Bacteria identified in Breast milk by Culture |
| 4594 | p-aminoh |  |  | 534 | 197 | 97% | name | 100 |  |  | N[70] |  | P -Aminohapot |  | Plasma |  | Amino acids panel - Serum or Plasma |
| 4595 | p-follikkeliastimuloivahormoni | u/l | u/l | 671 | 574 | 100% | name+unit+values | 0 | [2.9, 4.4, 5.5, 7, 9, 13.9, 29.2, 51.7, 70.9] |  | N[215] |  |  |  | Plasma |  | Follitropin [Units/volume] in Serum or Plasma |
| 4596 | p-fsh | u/l | u/l | 10687 | 7906 | 98% | name+unit+values | 0 | [3.4, 4.8, 5.9, 7.1, 9.1, 14.3, 28.7, 50, 73] | AF[26,135] AM[1.5,12.4] | N[912];A[878] |  | P -Follikkelia stimuloiva hormoni |  | Plasma |  | Follitropin [Units/volume] in Serum or Plasma |
| 4597 | p-lh | u/l | u/l | 4926 | 3708 | 81% | name+unit+values | 0 | [2.7, 4, 5, 6, 7.2, 8.7, 11.1, 17, 31] | AF[7.7,59] AM[1.7,8.6] | N[418];A[734];L[15];H[54] |  | P -Luteinisoiva hormoni |  | Plasma |  | Lutropin [Units/volume] in Serum or Plasma |
| 4598 | p-lh |  |  | 1128 | 918 | 19% | name+values | 19.15 | [2.8, 4, 5, 6, 7.1, 8.8, 11, 16, 27] | AF[7.7,59] AM[1.7,8.6] | N[25];A[315];L[10];H[8] | BELOW 15% | P -Luteinisoiva hormoni |  | Plasma |  | Lutropin [Units/volume] in Serum or Plasma |
| 4599 | p-mypa | mg/l | mg/l | 1749 | 385 | 88% | name+unit+values | 0.06 | [0.63, 1, 1.34, 1.71, 2.14, 2.67, 3.41, 4.42, 6.29] |  | N[402];A[12] |  | P -Mykofenolihappo |  | Plasma |  | Mycophenolate [Mass/volume] in Serum or Plasma |
| 4600 | p-omagluk,,potilasmittaringlukoosi |  |  | 1376 | 808 | 100% | name | 100 |  |  | N[777] |  |  |  | Plasma |  | Glucose [Moles/volume] in Blood by Glucometer |
| 4601 | p-pthrp |  |  | 788 | 720 | 86% | name | 97.46 |  | AF[0,1.3] AM[,1.3] | N[109];A[8] | BELOW 90% | P -Parathormonin kaltainen peptidi |  | Plasma |  | Parathyroid hormone-related protein [Moles/volume] in Serum or Plasma |
| 4602 | plasmankalium(k) | mmol/l | mmol/l | 3107 | 849 | 99% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.8, 3.9, 4, 4.2, 4.3, 4.5] | AF[3.3,4.9] AM[3.3,4.9] | N[2810];L[180];H[90] |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 4603 | plasmankreatiniini(k) | umol/l | umol/l | 3139 | 848 | 100% | name+unit+values | 0 | [47, 55, 61, 68, 76, 85, 97, 116, 152] | AF[50,90] AM[60,100] | N[1602];H[980] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4604 | plasmannatrium(k) | mmol/l | mmol/l | 3126 | 849 | 100% | name+unit+values | 0 | [131, 135, 136, 138, 139, 139, 140, 142, 143] | AF[137,145] AM[137,145] | N[1925];L[1123] |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 4605 | potilasmittaringlukoosi,ihopisto | mmol/l | mmol/l | 807 | 517 | 52% | name+unit+values | 0 | [5.9, 6.3, 6.8, 7.2, 7.5, 7.8, 8.3, 8.8, 9.7] |  | N[443] |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood by Glucometer |
| 4606 | potilasmittaringlukoosi,ihopisto |  |  | 739 | 572 | 48% | name | 100 |  |  | N[309] |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood by Glucometer |
| 4607 | potilasmittaringlukoosi,sensori |  |  | 654 | 528 | 70% | name | 100 |  |  | N[276] |  |  |  |  |  | Glucose [Moles/volume] in Interstitial fluid |
| 4608 | s-amh | ug/l | ug/l | 10355 | 7851 | 87% | name+unit+values | 0.4 | [0.42, 0.86, 1.3, 1.75, 2.23, 2.86, 3.62, 4.73, 7.06] | AF[0.58,8.1] | N[3443];A[424];L[224];H[251] |  | S -Anti-Muller hormoni |  | Serum |  | Mullerian inhibiting substance [Mass/volume] in Serum or Plasma |
| 4609 | s-amh |  |  | 1490 | 893 | 13% | name+values | 93.56 | [0.71, 1.1, 1.6, 2.1, 2.7, 3.46, 4.28, 5.21, 6.65] | AF[0.1,7.5] | N[320];A[108];L[95] | BELOW 83% | S -Anti-Muller hormoni |  | Serum |  | Mullerian inhibiting substance [Mass/volume] in Serum or Plasma |
| 4610 | s-follikkeliastimuloivahormoni | iu/l | iu/l | 659 | 573 | 81% | name+unit+values | 0 | [3.3, 4.7, 5.9, 7.5, 10.7, 18.7, 33.4, 54.3, 76] |  | N[8];A[23] |  |  |  | Serum |  | Follitropin [Units/volume] in Serum or Plasma |
| 4611 | s-fsh | iu/l | iu/l | 22329 | 16326 | 57% | name+unit+values | 0 | [3.2, 4.6, 5.9, 7.3, 9.5, 15, 29.1, 49, 71.2] | AF[0.2,8] AM[1,12] MF[0.2,8] | N[5419];A[513];L[54];H[608] |  | S -Follikkelia stimuloiva hormoni |  | Serum |  | Follitropin [Units/volume] in Serum or Plasma |
| 4612 | s-fsh | u/l | u/l | 15568 | 12032 | 40% | name+unit+values | 0.57 | [3.4, 4.9, 6.1, 7.3, 9.1, 13, 25, 46.9, 72.1] | AM[1.5,12.4] | N[1796];A[261];L[43];H[107] |  | S -Follikkelia stimuloiva hormoni |  | Serum |  | Follitropin [Units/volume] in Serum or Plasma |
| 4613 | s-fsh |  |  | 1279 | 1052 | 3% | name | 100 |  | AM[1,12] | N[84];A[53];L[201] | BELOW 53% | S -Follikkelia stimuloiva hormoni |  | Serum |  | Follitropin [Units/volume] in Serum or Plasma |
| 4614 | s-kilpirauhashormonit |  |  | 1727 | 1255 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Thyroid panel - Serum or Plasma |
| 4615 | s-lh | iu/l | iu/l | 9111 | 6481 | 47% | name+unit+values | 0 | [1.4, 2.23, 2.9, 3.65, 4.4, 5.4, 6.9, 10, 19.8] | AF[0.5,9] AM[0.6,12.1] | N[3103];A[388];L[295];H[341] |  | S -Luteinisoiva hormoni |  | Serum |  | Lutropin [Units/volume] in Serum or Plasma |
| 4616 | s-lh | u/l | u/l | 7843 | 5840 | 41% | name+unit+values | 1.71 | [2.1, 3.2, 4, 4.8, 5.7, 6.8, 8.3, 11.2, 20.4] | AM[1.5,9] | N[712];A[274];L[49];H[153] |  | S -Luteinisoiva hormoni |  | Serum |  | Lutropin [Units/volume] in Serum or Plasma |
| 4617 | s-lh |  |  | 2285 | 1717 | 12% | name+values | 68.49 | [1.9, 3, 3.9, 4.9, 6, 7.7, 9.8, 15.1, 24.1] | AM[0.6,12.1] | N[184];A[295];L[463];H[17] | BELOW 55% | S -Luteinisoiva hormoni |  | Serum |  | Lutropin [Units/volume] in Serum or Plasma |
| 4618 | s-paras | umol/l | umol/l | 2942 | 1337 | 52% | name+unit+values | 2.82 | [16, 28, 44, 66, 102, 159, 269, 485, 858] | AF[65,165] AM[65,165] | N[552];A[344];L[11];H[22] |  | S -Parasetamoli |  | Serum |  | Acetaminophen [Moles/volume] in Serum or Plasma |
| 4619 | s-paras |  |  | 2723 | 1786 | 48% | name | 99.3 |  |  | N[342];A[363];L[71] | BELOW 96% | S -Parasetamoli |  | Serum |  | Acetaminophen [Moles/volume] in Serum or Plasma |
| 4620 | s-salmab |  |  | 1703 | 1555 | 99% | name | 97.53 |  |  | N[364] | POS 2%, NEG 17%, BELOW <1% | S -Salmonella, vasta-aineet |  | Serum |  | Salmonella sp Ab in Serum |
| 4621 | s-sappih | umol/l | umol/l | 11054 | 4472 | 90% | name+unit+values | 0.3 | [2, 3, 3.3, 4.1, 5.6, 7, 10, 15.4, 30] | AF[0,6] AM[0,6] MF[,6] MM[,6] | N[2249];A[3131];H[1681] |  | S -Sappihapot |  | Serum |  | Bile acids [Moles/volume] in Serum or Plasma |
| 4622 | s-sappih |  |  | 1168 | 902 | 10% | name | 100 |  | AF[0,6] AM[0,6] MF[,6] MM[,6] | N[184] | ABOVE <1%, BELOW 73% | S -Sappihapot |  | Serum |  | Bile acids [Moles/volume] in Serum or Plasma |
| 4623 | s-tr1horm |  |  | 10502 | 6190 | 100% | name | 100 |  |  | N[54] |  |  |  | Serum |  | First trimester maternal screening panel - Serum or Plasma |
| 4624 | salmonellaakteerinho |  |  | 578 | 556 | 100% | name | 100 |  |  | A[9] | NEG 97% |  |  |  |  | Salmonella sp DNA [Presence] in Specimen by NAA with probe detection |
| 4625 | salmonellaspp. |  |  | 1279 | 1026 | 100% | name | 100 |  |  | N[416] | NEG 99% |  |  |  |  | Salmonella sp [Presence] in Specimen |
| 4626 | u-bakteeri,partikkelilask.jatko |  |  | 7613 | 2522 | 100% | name | 100 |  |  | A[2861] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 4627 | u-baktlm |  |  | 1437 | 559 | 100% | name | 100 |  |  |  |  |  | -Bakteeri, aerobinen lajimääritys | Urine |  | Bacteria identified in Urine by Aerobe culture |
| 4628 | u-ominaispaino |  |  | 50834 | 22254 | 100% | name+values | 82.85 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.025, 1.025] |  | N[10388] | ABOVE 2%, BELOW <1% |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 4629 | u-ominp-h |  |  | 13503 | 5153 | 100% | name+values | 3.5 | [1.005, 1.007, 1.01, 1.012, 1.015, 1.017, 1.02, 1.022, 1.026] |  | N[3961] | ABOVE <1%, BELOW <1% |  |  | Urine |  | Specific gravity of Urine |
| 4630 | u-paras-o |  |  | 629 | 242 | 100% | name | 100 |  |  |  | POS 8%, NEG 72% | U -Parasetamoli (kval) |  | Urine | Qualitative test (also semi-quantitative) | Acetaminophen [Presence] in Urine |
| 4631 | wbc-largecellcount | e9/l | e9/l | 737 | 41 | 100% | name+unit | 0 |  |  | A[42] |  |  |  |  |  | Large cells [#/volume] in Blood by Automated count |
| 4632 | wbc-middlecellratio | % | % | 737 | 41 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Mid cells/100 leukocytes in Blood by Automated count |

