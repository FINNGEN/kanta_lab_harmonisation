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
Here is group 96.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3965492 | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3965727 | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1616645 | Escherichia coli enteroaggregative DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1616308 | Escherichia coli enteropathogenic DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1617228 | Escherichia coli enterotoxigenic DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3028334 | Neisseria gonorrhoeae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 10,740 |
| 3011371 | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 565,760 |
| 3003510 | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,186,050 |
| 3965812 | Trichophyton benhamiae (yellow) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3966760 | Trichophyton verrucosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3964786 | Trichophyton violaceum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3964938 | Trichophyton interdigitale DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.976 | 0 |
| 3050361 | Neisseria gonorrhoeae DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 50,650 |
| 3966285 | Trichophyton benhamiae (Afr.) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.970 | 0 |
| 3008871 | Neisseria gonorrhoeae [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.959 | 14,240 |
| 3000866 | Neisseria gonorrhoeae DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.959 | 42,370 |
| 3965321 | Trichophyton mentagrophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3966743 | Escherichia coli enteroinvasive DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3966334 | Trichophyton quinckeanum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 42868429 | Trichophyton rubrum DNA [Presence] in Nail by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 1617150 | Escherichia coli O157 DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 40764159 | Escherichia coli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 231,800 |
| 40763311 | Neisseria gonorrhoeae rRNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.936 | 418,720 |
| 3040868 | Escherichia coli O157:H7 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 87,480 |
| 21492842 | Escherichia coli enteropathogenic eae gene [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.932 | 72,300 |
| 3965975 | Dermatophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 1469822 | Escherichia coli shiga-like toxin DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 40760299 | Neisseria gonorrhoeae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 1469633 | Shigella species+EIEC DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 3027809 | Neisseria gonorrhoeae [Presence] in Urethra by Organism specific culture | LOINC | TRUE |  | 0.927 | 2,200 |
| 3966223 | Trichophyton eriotrephon DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 21493558 | Escherichia coli enterotoxigenic eltA+estB genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.925 | 22,580 |
| 3966163 | Shigella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 3033270 | Neisseria gonorrhoeae DNA [Presence] in Specimen from Donor by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 3036119 | Neisseria gonorrhoeae DNA [Presence] in Conjunctival specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 36032175 | Neisseria gonorrhoeae DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.924 | 165,820 |
| 3042761 | Neisseria gonorrhoeae DNA [Presence] in Specimen by Probe with signal amplification | LOINC | TRUE |  | 0.923 | 44,690 |
| 3045028 | Neisseria gonorrhoeae rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 3,986,310 |
| 3965357 | Trichophyton bullosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 3966496 | Trichophyton concentricum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 3965977 | Trichophyton equinum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 36303825 | Escherichia coli eaeA gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 21493472 | Escherichia coli O157 DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.912 | 39,620 |
| 3023276 | Neisseria gonorrhoeae [Presence] in Semen by Organism specific culture | LOINC | TRUE |  | 0.909 | 0 |
| 1469653 | Neisseria gonorrhoeae DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 3006425 | Neisseria gonorrhoeae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.902 | 0 |
| 3046574 | Neisseria gonorrhoeae DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.902 | 166,990 |
| 37020456 | Neisseria gonorrhoeae [Presence] in Aspirate by Organism specific culture | LOINC | TRUE |  | 0.901 | 0 |
| 21492843 | Escherichia coli enteroaggregative pAA plasmid aggR+aatA genes [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.900 | 69,620 |
| 36303809 | Escherichia coli enterotoxigenic heat-labile toxin DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 3022389 | Neisseria gonorrhoeae [Presence] in Cervix by Organism specific culture | LOINC | TRUE |  | 0.898 | 0 |
| 1091777 | Neisseria gonorrhoeae DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 3009000 | Neisseria gonorrhoeae [Presence] in Conjunctival specimen by Organism specific culture | LOINC | TRUE |  | 0.897 | 0 |
| 21492845 | Escherichia coli enterotoxigenic ltA+st1a+st1b genes [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.892 | 69,620 |
| 1259851 | Entamoeba coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3003110 | Neisseria gonorrhoeae [Presence] in Anal by Organism specific culture | LOINC | TRUE |  | 0.885 | 2,750 |
| 3026966 | Neisseria gonorrhoeae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.884 | 4,500 |
| 42868767 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.881 | 80,210 |
| 3966221 | Escherichia coli enterotoxigenic DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 40766154 | Escherichia coli eaeA gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 3043572 | Escherichia coli O157:H7 DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.878 | 3,220 |
| 3048762 | Shigella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.878 | 87,540 |
| 42868716 | Shigella species+EIEC invasion plasmid antigen H ipaH gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.874 | 53,660 |
| 36305146 | Escherichia coli enterotoxigenic gene panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.870 | 0 |
| 3047320 | Escherichia coli O157 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.858 | 0 |
| 3012394 | Escherichia coli verotoxin [Presence] in Specimen | LOINC | TRUE |  | 0.846 | 0 |
| 3038330 | Escherichia coli enteroinvasive [Presence] in Isolate | LOINC | TRUE |  | 0.829 | 6,570 |
| 3000679 | Escherichia coli labile toxin [Presence] in Specimen | LOINC | TRUE |  | 0.827 | 0 |
| 3046567 | Escherichia coli O157:H7 Ag [Presence] in Stool | LOINC | TRUE |  | 0.823 | 0 |
| 3002054 | Staphylococcus aureus enterotoxin B [Presence] in Specimen | LOINC | TRUE |  | 0.820 | 0 |
| 1091029 | Shigella species+EIEC invasion plasmid antigen H ipaH gene [Presence] in Specimen | LOINC | TRUE |  | 0.800 | 0 |
| 1091127 | Escherichia coli enterotoxigenic ltA+st1a+st1b genes [Presence] in Stool | LOINC | TRUE |  | 0.795 | 0 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.785 | 19,566,170 |
| 3051608 | Shigella sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.785 | 0 |
| 42529409 | Escherichia coli O157 [Presence] in Stool by Culture | LOINC | TRUE |  | 0.777 | 0 |
| 1091634 | Fungus [Presence] in Specimen | LOINC | TRUE |  | 0.776 | 0 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.771 | 29,610 |
| 3006574 | Escherichia coli verotoxin 1 [Presence] in Stool | LOINC | TRUE |  | 0.764 | 0 |
| 3025564 | Escherichia coli verotoxin 2 [Presence] in Stool | LOINC | TRUE |  | 0.764 | 0 |
| 3007577 | Escherichia coli [Presence] in Specimen by Culture FDA method | LOINC | TRUE |  | 0.763 | 0 |
| 1989259 | Nerve conduction study panel Nerve | LOINC | TRUE |  | 0.760 | 0 |
| 42529406 | Shigella sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.759 | 0 |
| 645178 | Escherichia coli O157:H7 Ag [Presence] in Stool by Rapid immunoassay | LOINC | FALSE |  | 0.757 | 0 |
| 3038617 | Escherichia coli shiga-like toxin identified in Specimen | LOINC | TRUE |  | 0.757 | 3,420 |
| 40758434 | Fungus [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.751 | 48,660 |
| 1091690 | Plesiomonas shigelloides DNA [Presence] in Specimen | LOINC | TRUE |  | 0.750 | 0 |
| 4304960 | Escherichia coli enteroinvasive culture | SNOMED | TRUE |  | 0.747 | 0 |
| 40758432 | Fungus [Presence] in Skin by KOH preparation | LOINC | TRUE |  | 0.746 | 0 |
| 1091817 | Yersinia enterocolitica DNA [Presence] in Specimen | LOINC | TRUE |  | 0.738 | 0 |
| 3032857 | Shigella dysenteriae Ag [Presence] in Isolate | LOINC | TRUE |  | 0.738 | 0 |
| 46235082 | Evoked potential study | LOINC | TRUE |  | 0.730 | 0 |
| 40758435 | Fungus [Presence] in Nail by KOH preparation | LOINC | TRUE |  | 0.722 | 0 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.720 | 0 |
| 4047616 | Electroencephalogram awake and asleep with stimulation | SNOMED | TRUE |  | 0.718 | 0 |
| 1989483 | Motor nerve conduction panel Nerve | LOINC | TRUE |  | 0.690 | 0 |
| 1989499 | Sensory nerve conduction panel Nerve | LOINC | TRUE |  | 0.684 | 0 |
| 3009544 | EKG Study overall | LOINC | TRUE |  | 0.681 | 0 |
| 4211253 | Portable electroencephalogram awake and asleep with stimulation | SNOMED | TRUE |  | 0.657 | 0 |
| 4099366 | Electrodiagnostic test | SNOMED | TRUE |  | 0.652 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.638 | 0 |
| 1988596 | Sensory nerve conduction velocity Nerve | LOINC | TRUE |  | 0.636 | 0 |
| 1988393 | Motor nerve conduction panel Right tibial nerve | LOINC | TRUE |  | 0.632 | 0 |
| 1988279 | Repetitive motor nerve stimulation panel Nerve | LOINC | TRUE |  | 0.632 | 0 |
| 1988219 | F-wave motor nerve conduction panel Nerve | LOINC | TRUE |  | 0.632 | 0 |
| 1989309 | Motor nerve conduction panel Left tibial nerve | LOINC | TRUE |  | 0.629 | 0 |
| 1989481 | Motor nerve conduction panel Right median nerve | LOINC | TRUE |  | 0.627 | 0 |
| 1989011 | Motor nerve conduction panel Right ulnar nerve | LOINC | TRUE |  | 0.626 | 0 |
| 3006054 | Nystagmogram study | LOINC | TRUE |  | 0.624 | 0 |
| 4162669 | Electro-oculogram examination | SNOMED | TRUE |  | 0.623 | 0 |
| 46235180 | Neurology study | LOINC | TRUE |  | 0.619 | 0 |
| 4142216 | Electrocorticogram with photic stimulation | SNOMED | TRUE |  | 0.616 | 0 |
| 1989174 | Motor nerve conduction panel Left ulnar nerve | LOINC | TRUE |  | 0.603 | 0 |
| 1259717 | Patient state index Cerebral cortex Electroencephalogram (EEG) | LOINC | TRUE |  | 0.587 | 0 |
| 4175460 | Evoked response audiometry with EEG | SNOMED | TRUE |  | 0.575 | 0 |
| 21490714 | Electrical potential Cerebral cortex Electroencephalogram (EEG) | LOINC | TRUE |  | 0.573 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4333 | -epidermophytonfloccosumnho |  |  | 702 | 628 | 100% | name | 100 |  |  | N[70] | NEG 99% |  |  |  |  | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection |
| 4334 | -gcnho |  |  | 83346 | 37032 | 100% | name | 100 |  |  | N[23749];A[619] | POS <1%, NEG 93% | -Neisseria gonorrhoeae, nukleiinihappo (kval) |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4335 | -gcvi |  |  | 2237 | 1087 | 100% | name | 100 |  |  | N[293];A[151];AA[149] | NEG 3% | -Neisseria gonorrhoeae, viljely |  |  |  | Neisseria gonorrhoeae [Presence] in Specimen by Organism specific culture |
| 4336 | -neisseriagonnorrhoeae,nukleiinihappo(kval) |  |  | 1520 | 1005 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4337 | -neisseriagonorrhoeae(gonokokki),nukleiiihapp |  |  | 841 | 467 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4338 | -neisseriagonorrhoeae,nukleiinihaponosoittaminen |  |  | 898 | 517 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4339 | -neisseriagonorrhoeae,nukleiinihappo(kval) |  |  | 3583 | 2308 | 100% | name | 100 |  |  | N[42] | NEG 53% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4340 | -neisseriagonorrhoeae,nukleiinihappo/kauklahti |  |  | 1878 | 964 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4341 | -neisseriagonorrhoeae,nukleiinihappokotona(kval) |  |  | 4817 | 2703 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4342 | -trichophytonbenhamiaenho |  |  | 703 | 629 | 100% | name | 100 |  |  | N[71] |  |  |  |  |  | Trichophyton benhamiae DNA [Presence] in Specimen by NAA with probe detection |
| 4343 | -trichophytoninterdigitale/mentagrophytesnho |  |  | 504 | 458 | 100% | name | 100 |  |  | N[30] | POS 3%, NEG 95% |  |  |  |  | Trichophyton interdigitale and Trichophyton mentagrophytes DNA [Presence] in Specimen by NAA with probe detection |
| 4344 | -trichophytonrubrumnho |  |  | 724 | 628 | 100% | name | 100 |  |  | N[67];A[42] | POS 40%, NEG 57% |  |  |  |  | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection |
| 4345 | -trichophytonschoenleinii/quinckeanumnho |  |  | 503 | 458 | 100% | name | 100 |  |  | N[34] |  |  |  |  |  | Trichophyton schoenleinii and Trichophyton quinckeanum DNA [Presence] in Specimen by NAA with probe detection |
| 4346 | -trichophytontonsuransnho |  |  | 696 | 622 | 100% | name | 100 |  |  | N[64] |  |  |  |  |  | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection |
| 4347 | -trichophytonverrucosumnho |  |  | 666 | 593 | 100% | name | 100 |  |  | N[34] |  |  |  |  |  | Trichophyton verrucosum DNA [Presence] in Specimen by NAA with probe detection |
| 4348 | -trichophytonviolaceumnho |  |  | 703 | 629 | 100% | name | 100 |  |  | N[71] |  |  |  |  |  | Trichophyton violaceum DNA [Presence] in Specimen by NAA with probe detection |
| 4349 | ehec(enterohemorraaginene.coli) |  |  | 1334 | 1077 | 100% | name | 100 |  |  | N[428] | NEG 99% |  |  |  |  | Escherichia coli enterohemorrhagic [Presence] in Specimen |
| 4350 | enterohemorraginene.colinho |  |  | 579 | 557 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Escherichia coli enterohemorrhagic DNA [Presence] in Specimen by NAA with probe detection |
| 4351 | enterotoksigeeninene.colinho |  |  | 579 | 557 | 100% | name | 100 |  |  | A[6] | NEG 97% |  |  |  |  | Escherichia coli enterotoxigenic DNA [Presence] in Specimen by NAA with probe detection |
| 4352 | epidermophytonfloccosum |  |  | 761 | 719 | 100% | name | 100 |  |  | N[489] | NEG 99% |  |  |  |  | Epidermophyton floccosum [Presence] in Specimen |
| 4353 | etec(enterotoksigeeninene.coli) |  |  | 1334 | 1077 | 100% | name | 100 |  |  | N[429] | NEG 99% |  |  |  |  | Escherichia coli enterotoxigenic [Presence] in Specimen |
| 4354 | f-eaec(enteroaggregatiivinene.coli),nukleiinihappo(kval) |  |  | 1207 | 862 | 100% | name | 100 |  |  | N[69];A[10] | POS <1%, NEG 98% |  |  | Feces |  | Escherichia coli enteroaggregative DNA [Presence] in Stool by NAA with probe detection |
| 4355 | f-ehec(enterohemorraaginene.coli)nukl.haponos |  |  | 607 | 473 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Feces |  | Escherichia coli enterohemorrhagic DNA [Presence] in Stool by NAA with probe detection |
| 4356 | f-epec(enteropatogeeninene.coli),nukleiinihappo(kval) |  |  | 1161 | 822 | 100% | name | 100 |  |  | N[18];A[47] | POS 4%, NEG 93% |  |  | Feces |  | Escherichia coli enteropathogenic DNA [Presence] in Stool by NAA with probe detection |
| 4357 | f-etec(enterotoksigeeninene.coli)nukl.haponos |  |  | 607 | 473 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Feces |  | Escherichia coli enterotoxigenic DNA [Presence] in Stool by NAA with probe detection |
| 4358 | f-shigellaspp./eiec(enteroinvasiivinene.coli)nukl.haponos |  |  | 617 | 482 | 100% | name | 100 |  |  | N[13] | NEG 97% |  |  | Feces |  | Shigella sp and Escherichia coli enteroinvasive DNA [Presence] in Stool by NAA with probe detection |
| 4359 | gcnho |  |  | 3619 | 2545 | 100% | name | 100 |  |  | A[10] | POS <1%, NEG 96% |  | -Neisseria gonorrhoeae, nukleiinihappo (kval); Neisseria gonorrhoeae, nukleiinihappo (kval) |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4360 | neisseriagonorrhoeae,nho |  |  | 681 | 489 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4361 | neisseriagonorrhoeae,nukleiinihappo(kval) |  |  | 1551 | 1192 | 100% | name | 100 |  |  | N[88] | NEG 97% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 4362 | pt-eeg-3 |  |  | 1957 | 1434 | 100% | name | 100 |  |  | N[126] |  | Pt-Elektroenkefalografia (EEG), erittäin vaativa |  | Patient |  | EEG study |
| 4363 | pt-eeg-tav |  |  | 2823 | 2517 | 100% | name | 100 |  |  | N[13] |  | Pt-Elektroenkefalografia (EEG), valveilla |  | Patient |  | EEG study --awake |
| 4364 | pt-eeg-ud |  |  | 546 | 487 | 100% | name | 100 |  |  |  |  | Pt-Elektroenkefalografia (EEG), unideprivaatio tai luonnollinen uni |  | Patient |  | EEG study --sleep deprivation |
| 4365 | pt-eeg-ud2 |  |  | 911 | 493 | 100% | name | 100 |  |  |  |  | Pt-Elektroenkefalografia (EEG), unideprivaatio, vaativa |  | Patient |  | EEG study --sleep deprivation |
| 4366 | pt-eneg-1 |  |  | 4539 | 3509 | 100% | name | 100 |  |  | N[411] |  | Pt-Elektroneurografia (ENG), yhden ongelman tutkimus |  | Patient |  | Nerve conduction study |
| 4367 | pt-enmg-1 |  |  | 987 | 943 | 100% | name | 100 |  |  | N[152] |  | Pt -Elektroneuromyografia (ENMG), 1-4 lihaksen tai hermosegmentin tutkimus |  | Patient |  | Electromyography and nerve conduction study |
| 4368 | pt-enmg-2 |  |  | 13080 | 10748 | 100% | name | 99.95 |  |  | N[495] |  | Pt -Elektroneuromyografia (ENMG), yhden raajan tai ongelman tutkimus |  | Patient |  | Electromyography and nerve conduction study |
| 4369 | pt-enmg-3 |  |  | 5225 | 4371 | 100% | name | 100 |  |  | N[128] |  | Pt-Elektroneuromyografia (ENMG), usean raajan tai ongelman tutkimus |  | Patient |  | Electromyography and nerve conduction study |
| 4370 | shigella/eiec(enteroinvasiivinene.coli) |  |  | 2046 | 1606 | 100% | name | 100 |  |  | N[430] | NEG 100% |  |  |  |  | Shigella sp and Escherichia coli enteroinvasive [Presence] in Specimen |
| 4371 | trichophytontonsurans |  |  | 578 | 549 | 100% | name | 100 |  |  | N[501] |  |  |  |  |  | Trichophyton tonsurans [Presence] in Specimen |
| 4372 | u-gcnho |  |  | 140608 | 62758 | 100% | name | 100 |  |  | N[21398];A[182] | POS <1%, NEG 98% | U -Neisseria gonorrhoeae, nukleiinihappo (kval) |  | Urine |  | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection |
| 4373 | u-neisseriagonorrhoeae,nho(kval) |  |  | 1103 | 721 | 100% | name | 100 |  |  |  | NEG 99% |  |  | Urine |  | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection |
| 4374 | u-neisseriagonorrhoeae,nukleiinihappo(kval) |  |  | 6885 | 5024 | 100% | name | 100 |  |  | N[1025] | POS <1%, NEG 93% |  |  | Urine |  | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection |
| 4375 | u-neisseriagonorrhoeae,nukleiinihappokotona(kval) |  |  | 1890 | 1167 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Urine |  | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection |

