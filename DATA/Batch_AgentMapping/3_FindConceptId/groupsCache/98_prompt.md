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
Here is group 98.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3048469 | 10-Hydroxycarbazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3023530 | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 3,310 |
| 3030136 | 5-Hydroxyindoleacetate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3022756 | Ceruloplasmin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 426,670 |
| 3016616 | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 8,290 |
| 3017115 | Methotrexate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 34,460 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 33,315,770 |
| 3007238 | Nucleated erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 20,005,040 |
| 3034708 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood | LOINC | TRUE | % | 1.000 | 9,465,980 |
| 3024172 | Erythropoietin (EPO) [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.980 | 359,580 |
| 3021106 | 5-Hydroxyindoleacetate [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.951 | 2,670 |
| 40761514 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Automated count | LOINC | TRUE | % | 0.947 | 71,043,200 |
| 3027880 | Dehydroepiandrosterone (DHEA) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.943 | 1,830 |
| 3053291 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid | LOINC | TRUE | % | 0.938 | 2,380,050 |
| 3003311 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Manual count | LOINC | TRUE | % | 0.936 | 16,986,780 |
| 3005839 | 10-Hydroxycarbazepine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.936 | 13,990 |
| 3004187 | Methotrexate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.931 | 4,050 |
| 3006135 | Nucleated erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.930 | 9,040,580 |
| 40769422 | Nucleated erythrocytes/Leukocytes [Ratio] in Cord blood | LOINC | TRUE | % | 0.930 | 0 |
| 40765176 | Nucleated erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.928 | 0 |
| 3015884 | Dehydroepiandrosterone sulfate (DHEA-S) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.927 | 1,153,640 |
| 3003985 | Beta hydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.927 | 208,010 |
| 42868350 | 3-Hydroxyisobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.926 | 0 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.923 | 12,080 |
| 3028718 | 17-Hydroxyprogesterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.922 | 174,990 |
| 1616424 | Nucleated erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.918 | 0 |
| 40765009 | Nucleated erythrocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*9/L | 0.916 | 0 |
| 3038737 | Methotrexate [Moles/volume] in Serum or Plasma --12 hours post dose | LOINC | TRUE | mmol/L | 0.913 | 0 |
| 3042373 | Methotrexate [Moles/volume] in Serum or Plasma --24 hours post dose | LOINC | TRUE | mmol/L | 0.913 | 0 |
| 40765177 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid by Automated count | LOINC | TRUE | % | 0.913 | 0 |
| 3036309 | 5-Hydroxyindoleacetate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.913 | 6,910 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3020337 | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 3009695 | 17-Hydroxypregnenolone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 1988128 | Methotrexate [Moles/volume] in Serum or Plasma --5 minutes post dose | LOINC | TRUE | umol/L | 0.907 | 0 |
| 1989560 | Methotrexate [Moles/volume] in Serum or Plasma --18 hour post dose | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3015504 | Ceruloplasmin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.906 | 0 |
| 3011525 | 17-Hydroxyprogesterone [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 42868589 | Methotrexate [Moles/volume] in Serum or Plasma --9th specimen | LOINC | TRUE | umol/L | 0.905 | 0 |
| 3039945 | Methotrexate [Moles/volume] in Serum or Plasma --48 hours post dose | LOINC | TRUE | mmol/L | 0.905 | 0 |
| 42868581 | Methotrexate [Moles/volume] in Serum or Plasma --10th specimen | LOINC | TRUE | umol/L | 0.905 | 0 |
| 3040260 | Methotrexate [Moles/volume] in Serum or Plasma --4 hours post dose | LOINC | TRUE | mmol/L | 0.903 | 0 |
| 3039835 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid by Manual count | LOINC | TRUE | % | 0.901 | 64,540 |
| 40771130 | Nucleated erythrocytes/Leukocytes [Ratio] in Synovial fluid | LOINC | TRUE | % | 0.898 | 0 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.898 | 220,404,730 |
| 3031042 | Nucleated cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.893 | 43,730 |
| 21491052 | 3,4-Dihydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.893 | 0 |
| 40758717 | OXcarbazepine + 10-Hydroxycarbazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.889 | 0 |
| 3044334 | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.888 | 0 |
| 3010801 | 5-Hydroxyindoleacetate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3051403 | 5-Hydroxyindoleacetate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | nmol/L | 0.885 | 0 |
| 3021385 | 5-Hydroxyindoleacetate [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.880 | 23,250 |
| 40765175 | Nucleated erythrocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*6/L | 0.879 | 0 |
| 40765174 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*6/L | 0.878 | 0 |
| 42868348 | 3-Hydroxyglutarate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.876 | 0 |
| 40758603 | Dehydroepiandrosterone (DHEA) [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.875 | 0 |
| 3022000 | Dehydroepiandrosterone (DHEA) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.875 | 155,610 |
| 42868344 | 2-Hydroxyisobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.874 | 0 |
| 3965153 | 2-Ketobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.871 | 0 |
| 40763094 | 10-Hydroxycarbazepine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.870 | 0 |
| 42868340 | Alpha hydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.869 | 0 |
| 3006032 | Nucleated erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.869 | 49,780 |
| 44786993 | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma --20M post dose corticotropin | LOINC | TRUE | nmol/L | 0.868 | 0 |
| 40760658 | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma --pre dose dexamethasone | LOINC | TRUE | nmol/L | 0.868 | 0 |
| 40758599 | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma --1 hour post dose corticotropin | LOINC | TRUE | nmol/L | 0.868 | 0 |
| 44816667 | 5-Hydroxyindoleacetate [Moles/volume] in Platelet rich plasma | LOINC | TRUE | nmol/L | 0.866 | 0 |
| 40759672 | Dehydroepiandrosterone sulfate (DHEA-S) [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.866 | 0 |
| 3042324 | Beta hydroxybutyrate + Gamma aminobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 646177 | 17-Hydroxyprogesterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.865 | 0 |
| 3028955 | 5-Hydroxytryptophan [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.865 | 0 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 0.865 | 362,010,460 |
| 3006944 | 17-Hydroxyprogesterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.864 | 7,000 |
| 647414 | Erythropoietin (EPO) [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.862 | 0 |
| 3014670 | 5-Hydroxyindoleacetate [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.861 | 0 |
| 3018747 | Beta hydroxybutyrate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.860 | 132,520 |
| 648351 | Dehydroepiandrosterone sulfate (DHEA-S) [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | FALSE |  | 0.860 | 0 |
| 42868331 | 3-Hydroxy,3-Methylglutarate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.857 | 0 |
| 3023028 | 5-Hydroxyindoleacetate [Mass/volume] in 24 hour Urine | LOINC | TRUE | g/L | 0.855 | 19,900 |
| 3044342 | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.854 | 0 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.851 | 17,170,840 |
| 648240 | Dehydroepiandrosterone sulfate (DHEA-S) [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.851 | 0 |
| 3965241 | Ceruloplasmin [Mass/volume] in 24 hour Urine | LOINC | TRUE | g/L | 0.850 | 0 |
| 3014435 | Carbamazepine 10,11-Epoxide [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.843 | 0 |
| 3004789 | Transferrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.842 | 7,008,090 |
| 3027159 | OXcarbazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.842 | 0 |
| 3048406 | Carbamazepine 10,11-epoxide free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.841 | 0 |
| 3051957 | Ceruloplasmin [Mass/volume] in DBS | LOINC | TRUE | ng/L | 0.840 | 0 |
| 3027126 | Copper [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.838 | 302,810 |
| 3040880 | Ceruloplasmin actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.835 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.831 | 16,730,830 |
| 37169081 | Erythropoietin mass concentration in plasma | SNOMED | TRUE |  | 0.806 | 0 |
| 3016754 | Carbamazepine 10,11-Epoxide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.798 | 7,620 |
| 37168460 | Erythropoietin mass concentration in serum | SNOMED | TRUE |  | 0.797 | 0 |
| 3035485 | Oxytocin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.797 | 0 |
| 3018980 | carBAMazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.793 | 6,570 |
| 43055077 | 3-Hydroxysuberate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.792 | 0 |
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 0.786 | 349,550 |
| 3036969 | Erythropoietin (EPO) given [Units/volume] of Dose | LOINC | TRUE | [iU]/L | 0.779 | 0 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.773 | 79,800 |
| 3018171 | Choriogonadotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.773 | 8,059,370 |
| 3016244 | Insulin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.765 | 993,040 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.755 | 78,070,970 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.728 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.720 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.708 | 0 |
| 3029132 | Heart rate device panel | LOINC | TRUE |  | 0.694 | 0 |
| 3001473 | Type of EKG device | LOINC | TRUE |  | 0.693 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.690 | 2,810 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.689 | 19,566,170 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.682 | 0 |
| 40758534 | Heart failure tracking panel | LOINC | TRUE |  | 0.671 | 0 |
| 3010479 | Ambulatory cardiac rhythm monitor (Holter) study | LOINC | TRUE |  | 0.671 | 19,190 |
| 3035644 | Style Pacemaker lead by EKG | LOINC | TRUE |  | 0.666 | 0 |
| 3021659 | Heart rate 24 hour | LOINC | TRUE |  | 0.666 | 0 |
| 3004182 | Recording duration by EKG | LOINC | TRUE |  | 0.665 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.653 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4427 | b-erblas | e9/l | e9/l | 2891 | 1624 | 47% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 4428 | b-erblas |  |  | 3289 | 1666 | 53% | name | 100 |  |  |  |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 4429 | b-erblast | e9/l | e9/l | 677775 | 92811 | 88% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[224260] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 4430 | b-erblast |  |  | 96432 | 27628 | 12% | name | 100 |  |  | N[7517] | BELOW 97% |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 4431 | b-erytroblasti | e9/l | e9/l | 1459 | 814 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] |  |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 4432 | b-erytroblastit | e9/l | e9/l | 230510 | 33938 | 99% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] MF[,0.02] MM[,0.02] | N[961];A[4580];H[1113] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 4433 | b-erytroblastit |  |  | 1776 | 1273 | 1% | name | 100 |  | AF[,0.02] AM[,0.02] | N[9] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 4434 | b-erytroblastit,absoluuttiset,automaattidiffi | e9/l | e9/l | 11113 | 6063 | 95% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[808] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood by Automated count |
| 4435 | b-erytroblastit,absoluuttiset,automaattidiffi |  |  | 525 | 424 | 5% | name+values | 50.48 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[182] | BELOW 49% |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood by Automated count |
| 4436 | ekg,24hrekisteröinti |  |  | 949 | 913 | 100% | name | 100 |  |  |  |  |  |  |  |  | 24 hour EKG panel |
| 4437 | ekg-te |  |  | 629 | 319 | 100% | name | 100 |  |  |  |  | EKG, telemetria |  |  |  | Telemetry EKG panel |
| 4438 | erblast |  |  | 974 | 657 | 100% | name+values | 23.61 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  | BELOW 24% |  |  |  |  | Nucleated erythrocytes [#/volume] in Blood |
| 4439 | erytroblastit | e9/l | e9/l | 256126 | 46318 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] MF[,0.02] MM[,0.02] | N[136684];A[3537];H[4751] |  |  |  |  |  | Nucleated erythrocytes [#/volume] in Blood |
| 4440 | erytroblastit |  |  | 5798 | 4004 | 2% | name | 100 |  | AF[,0.02] AM[,0.02] | N[461] | BELOW 7% |  |  |  |  | Nucleated erythrocytes [#/volume] in Blood |
| 4441 | l-erblast | u/100leuk | u/100leuk | 1314 | 418 | 85% | name+unit+values | 0 | [1, 1, 1, 1, 2, 2, 3, 5, 9] |  |  |  |  |  | Leukocyte |  | Nucleated erythrocytes/100 leukocytes [Ratio] in Blood |
| 4442 | p-ohbutyr | mmol/l | mmol/l | 1116 | 413 | 74% | name+unit+values | 2.78 | [0.13, 0.2, 0.33, 0.5, 0.79, 1.15, 1.81, 2.6, 3.8] | AF[0,0.3] AM[0,0.3] | N[50];A[537];H[248];HH[21] |  | P -Beeta-hydroksibutyraatti |  | Plasma |  | 3-Hydroxybutyrate [Moles/volume] in Serum or Plasma |
| 4443 | s-17hprog | nmol/l | nmol/l | 681 | 344 | 92% | name+unit+values | 0 | [0.6, 1, 1.4, 1.9, 2.6, 3.8, 5.4, 13.3, 81] |  | N[87];A[148];H[71] |  | S -Hydroksiprogesteroni (17-) |  | Serum |  | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma |
| 4444 | s-5hiaa | nmol/l | nmol/l | 11195 | 3181 | 99% | name+unit+values | 0.06 | [45, 54, 62, 72, 83, 99, 127, 204, 554] | AF[0,123] AM[0,123] | N[2085];A[2559];H[915] |  | S-Hydroksi-indolyyliasetaatti (5-) |  | Serum |  | 5-Hydroxyindoleacetate [Moles/volume] in Serum or Plasma |
| 4445 | s-dheas | umol/l | umol/l | 4087 | 3163 | 92% | name+unit+values | 0.02 | [1.1, 1.9, 2.8, 3.7, 4.5, 5.4, 6.6, 7.9, 10] | AF[1.7,9.2] AM[3.5,11.6] | N[1066];A[385];L[125];H[125] |  | S -Dehydroepiandrosteroni, sulfaatti |  | Serum |  | Dehydroepiandrosterone sulfate (DHEA-S) [Moles/volume] in Serum or Plasma |
| 4446 | s-epo | iu/l | iu/l | 2562 | 2029 | 26% | name+unit+values | 0.43 | [4.9, 6.9, 8.8, 10.7, 13, 15.4, 19.6, 28.8, 50.1] | AF[4.3,29] AM[4.3,29] | N[356];A[662];L[24];H[24] |  | S -Erytropoietiini |  | Serum |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 4447 | s-epo | u/l | u/l | 6837 | 5459 | 70% | name+unit+values | 0 | [4.4, 6.4, 8, 9.8, 11.8, 14.3, 18.3, 27.3, 55.9] | AF[5.4,21.8] AM[5.4,21.8] | N[1292];A[1398];L[427];H[604] |  | S -Erytropoietiini |  | Serum |  | Erythropoietin [Units/volume] in Serum or Plasma |
| 4448 | s-kerulo | g/l | g/l | 1618 | 1533 | 37% | name+unit+values | 0.31 | [0.2, 0.23, 0.24, 0.26, 0.27, 0.29, 0.3, 0.32, 0.35] | AF[0.16,0.45] AM[0.22,0.48] | N[239];A[418] |  | S -Keruloplasmiini |  | Serum |  | Ceruloplasmin [Mass/volume] in Serum or Plasma |
| 4449 | s-kerulo | mg/l | mg/l | 2336 | 2202 | 54% | name+unit+values | 0.17 | [205, 235, 253, 272, 292, 310, 329, 354, 392] | AF[200,600] AM[200,600] MF[200,600] MM[200,600] | N[862];A[100];L[38];H[9] |  | S -Keruloplasmiini |  | Serum |  | Ceruloplasmin [Mass/volume] in Serum or Plasma |
| 4450 | s-mtx | umol/l | umol/l | 4974 | 528 | 88% | name+unit+values | 0.72 | [0.09, 0.12, 0.16, 0.24, 0.4, 0.72, 1.13, 2, 6.8] |  | N[846];A[26] |  | S -Metotreksaatti |  | Serum |  | Methotrexate [Moles/volume] in Serum or Plasma |
| 4451 | s-mtx |  |  | 684 | 241 | 12% | name | 82.46 |  |  | N[12] | BELOW 53% | S -Metotreksaatti |  | Serum |  | Methotrexate [Moles/volume] in Serum or Plasma |
| 4452 | s-ohkarba | umol/l | umol/l | 4339 | 1740 | 84% | name+unit+values | 0.02 | [27, 36, 42, 48, 55, 62, 69, 81, 100] | AF[30,160] AM[30,160] | N[1045];A[453];L[231];H[19] |  | S -Hydroksikarbatsepiini (10-) |  | Serum |  | 10-Hydroxycarbazepine [Moles/volume] in Serum or Plasma |
| 4453 | s-ohkarba |  |  | 823 | 460 | 16% | name+values | 53.95 | [25, 34, 41, 48, 54, 60, 70, 85, 105] | AF[30,120] AM[30,120] | N[7];A[226];L[39] | BELOW 25% | S -Hydroksikarbatsepiini (10-) |  | Serum |  | 10-Hydroxycarbazepine [Moles/volume] in Serum or Plasma |

