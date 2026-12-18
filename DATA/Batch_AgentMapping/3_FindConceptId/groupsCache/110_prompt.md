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
Here is group 110.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3030408 | 3-Methoxytyramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 1,860,420 |
| 3015322 | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,246,980 |
| 3005229 | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,244,770 |
| 3043723 | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 486,640 |
| 3043747 | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 489,520 |
| 3016417 | Amylase.pancreatic [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 13,270 |
| 3000081 | cloZAPine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3023465 | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 2,355,980 |
| 3000185 | Iron saturation [Mass Fraction] in Serum or Plasma | LOINC | TRUE | % | 1.000 | 9,230,980 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 1.000 | 0 |
| 1092280 | Pregabalin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3020630 | Protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 233,663,530 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 76,920 |
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 67,010 |
| 3015399 | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 26,540 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3022907 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.980 | 88,920 |
| 3007847 | Interleukin 2 Receptor Soluble [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.975 | 4,530 |
| 44786754 | Tacrolimus [Mass/volume] in Blood by LC/MS/MS | LOINC | TRUE | ug/L | 0.971 | 328,140 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 3046681 | Beta 2 globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.955 | 0 |
| 3043509 | Interleukin 2 receptor alpha chain soluble [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 1,040 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.948 | 11,465,700 |
| 3046569 | Transferrin receptor.soluble [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.945 | 42,230 |
| 46236077 | 3-Methoxytyramine.free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.943 | 0 |
| 3009814 | Iron saturation [Molar fraction] in Serum or Plasma | LOINC | TRUE | % | 0.941 | 308,110 |
| 3016771 | Amylase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.936 | 7,957,750 |
| 3003245 | Complement C1 esterase inhibitor [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.934 | 28,390 |
| 3048248 | Gamma 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.933 | 0 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.933 | 0 |
| 3044138 | Interleukin 2 receptor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 0 |
| 3013751 | cloZAPine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.933 | 44,920 |
| 3002960 | cloZAPine+Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.932 | 0 |
| 46235736 | Interleukin 2 Receptor Soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.931 | 9,460 |
| 3005685 | Amylase.salivary [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.931 | 6,430 |
| 3026250 | Tacrolimus [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.927 | 1,049,950 |
| 44786753 | Tacrolimus [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ug/L | 0.927 | 130,800 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3044301 | Interleukin 2 Receptor Soluble [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.924 | 0 |
| 40758926 | cycloSPORINE [Mass/volume] in Blood by LC/MS/MS | LOINC | TRUE | ug/L | 0.923 | 18,700 |
| 1091762 | Alpha 1 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.922 | 0 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.921 | 1,936,440 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 43054903 | Holo-transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.920 | 0 |
| 1092292 | Alpha 2 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.919 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.918 | 562,590 |
| 3030664 | Beta 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 12,710 |
| 3044821 | Beta 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 146,840 |
| 3020192 | Gamma globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.914 | 163,820 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.913 | 38,655,570 |
| 3018301 | Testosterone Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.913 | 32,580 |
| 40763353 | cloZAPine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.912 | 0 |
| 1988791 | Gamma globulin [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.912 | 0 |
| 42529563 | Testosterone [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.910 | 0 |
| 3030947 | Beta 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.910 | 99,000 |
| 3028602 | Gamma globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.910 | 53,670 |
| 40758648 | Testosterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 40757485 | Beta 2 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.908 | 6,790 |
| 3014729 | Amylase.P1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.907 | 0 |
| 40757484 | Beta 1 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.907 | 1,400 |
| 3008512 | Albumin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.907 | 111,620 |
| 40766851 | Pregabalin [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.906 | 10,420 |
| 40758897 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.905 | 19,000 |
| 3041269 | Direct antiglobulin test.polyspecific reagent [presence] on Cord red blood cells | LOINC | TRUE |  | 0.905 | 22,270 |
| 3052303 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells --after transfusion reaction | LOINC | TRUE |  | 0.904 | 33,610 |
| 46236951 | Amylase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.904 | 25,350 |
| 3000516 | Gamma globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.904 | 0 |
| 3012633 | Alpha 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.903 | 270,020 |
| 3022361 | Alpha 1 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.903 | 21,130 |
| 3045286 | Beta globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.902 | 0 |
| 649439 | Interleukin 2 Receptor Soluble [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.902 | 0 |
| 3008893 | Testosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.901 | 6,572,560 |
| 37020221 | Pregabalin [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.901 | 16,400 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 3045561 | Albumin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.899 | 0 |
| 3009039 | Amylase.P2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.897 | 0 |
| 42870366 | Fibrin D-dimer [Mass/volume] in Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.896 | 26,150 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3037039 | Alpha 2 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.895 | 15,160 |
| 3030972 | Beta 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.895 | 99,000 |
| 40758898 | Direct antiglobulin test.IgM specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.894 | 0 |
| 43055428 | Alpha 1 globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.894 | 49,490 |
| 46236053 | Tacrolimus [Mass/volume] in Blood --trough | LOINC | TRUE | ug/L | 0.893 | 210,520 |
| 3010043 | Alpha 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.893 | 146,640 |
| 1260040 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells from Fetus | LOINC | TRUE |  | 0.892 | 0 |
| 3008832 | Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.892 | 0 |
| 1988608 | Beta 2 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.890 | 0 |
| 1988171 | Alpha 1 antitrypsin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.889 | 0 |
| 3046310 | Tacrolimus [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.889 | 245,740 |
| 3004339 | Complement C1 esterase inhibitor.functional [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.888 | 13,380 |
| 3037124 | Interleukin 2 [Units/volume] in Serum or Plasma | LOINC | TRUE |  | 0.888 | 0 |
| 1989002 | Beta 1 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.888 | 0 |
| 40759043 | IgG [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3002590 | Prealbumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.888 | 8,740 |
| 3029389 | cloZAPine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.888 | 0 |
| 1259476 | Pregabalin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.886 | 0 |
| 3015877 | Amylase.P3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.886 | 0 |
| 43055424 | Alpha 2 globulin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.886 | 49,490 |
| 43055432 | Albumin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.886 | 49,490 |
| 3018997 | Alpha 1 globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.886 | 0 |
| 3024800 | Alpha 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.885 | 455,340 |
| 1469680 | Protein [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.885 | 0 |
| 37021210 | Fibrin D-dimer [Mass/volume] in Blood by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.885 | 0 |
| 40758896 | Direct antiglobulin test.IgA specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.883 | 2,180 |
| 3014626 | cloZAPine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.883 | 1,050 |
| 648227 | cycloSPORINE [Moles/volume] in Blood by LC/MS/MS | LOINC | FALSE |  | 0.882 | 0 |
| 3006330 | Alpha 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.881 | 433,330 |
| 3000310 | cloZAPine+Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.881 | 9,400 |
| 3016625 | Amylase S1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.880 | 0 |
| 3029581 | Direct antiglobulin test.unspecified reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.880 | 928,130 |
| 3053118 | Interleukin 2 receptor [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.879 | 1,040 |
| 3004155 | Amylase S2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.878 | 0 |
| 3046948 | Albumin/Globulin [Mass Ratio] in Serum or Plasma by Electrophoresis | LOINC | TRUE | 1 | 0.878 | 99,050 |
| 645421 | cloZAPine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.878 | 0 |
| 3010475 | Direct antiglobulin test.complement specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.877 | 21,140 |
| 3048530 | Fibrin D-dimer DDU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.876 | 228,960 |
| 3000939 | Alpha 2 globulin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.876 | 0 |
| 40771878 | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting | LOINC | TRUE | U/L | 0.875 | 0 |
| 645363 | Pregabalin [Measurement] in Urine | LOINC | FALSE |  | 0.874 | 0 |
| 3030511 | Albumin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.874 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.872 | 16,730,830 |
| 3004789 | Transferrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.870 | 7,008,090 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.870 | 0 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.869 | 246,772,240 |
| 3013480 | cycloSPORINE [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ug/L | 0.869 | 57,870 |
| 3009581 | Albumin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.868 | 0 |
| 3032418 | 3-Methoxy-4-Hydroxyphenylglycol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.867 | 0 |
| 3020208 | cloZAPine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 1,790 |
| 37020504 | Tacrolimus [Mass/volume] in Blood --2 hours post dose | LOINC | TRUE | ug/L | 0.865 | 0 |
| 44816699 | Transferrin receptor.soluble/log Ferritin index [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.864 | 14,490 |
| 40771026 | Gabapentin [Presence] in Urine | LOINC | TRUE |  | 0.864 | 357,350 |
| 3027515 | Transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.863 | 0 |
| 40762049 | Direct antiglobulin test.complement C3b+C4d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.862 | 6,500 |
| 37209008 | Tacrolimus mass concentration in whole blood | SNOMED | TRUE |  | 0.862 | 0 |
| 21491283 | 2-Methyltyrosine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.861 | 0 |
| 37020008 | Tacrolimus [Mass/volume] in Blood --4 hours post dose | LOINC | TRUE | ug/L | 0.861 | 0 |
| 645222 | Tacrolimus [Measurement] in Blood | LOINC | FALSE |  | 0.861 | 0 |
| 40758895 | Direct antiglobulin test.complement C3d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.860 | 2,280 |
| 37020499 | Tacrolimus [Mass/volume] in Blood --1 hour post dose | LOINC | TRUE | ug/L | 0.860 | 0 |
| 3007059 | Interleukin 2 receptor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.859 | 2,530 |
| 3010375 | cycloSPORINE [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.859 | 293,940 |
| 645536 | Testosterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.858 | 0 |
| 1450272 | Pregabalin in urine qualitative result | SNOMED | TRUE |  | 0.856 | 0 |
| 3035161 | Testosterone [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.855 | 0 |
| 40762331 | Testosterone [Moles/volume] in Body fluid | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 1175791 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells --after transfusion reaction | LOINC | TRUE |  | 0.852 | 0 |
| 1092372 | Pregabalin [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.852 | 0 |
| 647499 | Fibrin D-dimer [Mass/volume] in Serum, Plasma or Blood by Immunoassay.FEU | LOINC | FALSE |  | 0.851 | 0 |
| 40759592 | Direct antiglobulin test.complement C3c specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.851 | 0 |
| 3036758 | Complement C1 esterase inhibitor [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.850 | 0 |
| 3033250 | 3-O-Methyldopa [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.848 | 0 |
| 3046299 | Protein.monoclonal [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.848 | 952,780 |
| 3051714 | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.847 | 1,760,430 |
| 3052716 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.847 | 3,550 |
| 645718 | Pregabalin [Presence] in Saliva (oral fluid) | LOINC | FALSE |  | 0.847 | 0 |
| 37169471 | 3-Methoxytyramine molar concentration in plasma | SNOMED | TRUE |  | 0.846 | 0 |
| 40761929 | Testosterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.846 | 0 |
| 3020219 | cycloSPORINE+Metabolites [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.845 | 8,390 |
| 3027984 | Protein [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.845 | 26,960 |
| 37208598 | Cyclosporin mass concentration in whole blood | SNOMED | TRUE |  | 0.843 | 0 |
| 3039655 | Complement C1 esterase inhibitor bound Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.842 | 0 |
| 37208676 | Protein mass concentration in serum | SNOMED | TRUE |  | 0.842 | 0 |
| 37208683 | Iron saturation in serum | SNOMED | TRUE |  | 0.840 | 0 |
| 1092223 | Testosterone [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ng/L | 0.839 | 0 |
| 37173083 | Pregabalin mass concentration in urine | SNOMED | TRUE |  | 0.839 | 0 |
| 40759008 | 3-Hydroxyanthranilate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.836 | 0 |
| 3048544 | cycloSPORINE [Mass/volume] in Blood by Immunoassay --trough | LOINC | TRUE | ug/L | 0.834 | 0 |
| 3005029 | Protein [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.834 | 485,620 |
| 1176181 | Protein electrophoresis and M protein isotype panel - Serum or Plasma | LOINC | TRUE |  | 0.832 | 0 |
| 3028986 | 3-Methoxytyramine [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | nmol/L | 0.832 | 0 |
| 37174072 | Complement C1 esterase inhibitor mass concentration in plasma | SNOMED | TRUE |  | 0.828 | 0 |
| 3965838 | 3-Methoxytyramine.free/Creatinine [Molar ratio] in Serum or Plasma | LOINC | TRUE | /10*6 | 0.827 | 0 |
| 37208684 | Iron saturation in plasma | SNOMED | TRUE |  | 0.827 | 0 |
| 3010612 | cycloSPORINE [Mass/volume] in Serum | LOINC | TRUE |  | 0.826 | 7,920 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.826 | 35,660 |
| 3052648 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.FEU | LOINC | TRUE | mg/L | 0.826 | 176,770 |
| 3037202 | Fibrin+Fibrinogen fragments [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.826 | 66,690 |
| 37208675 | Protein mass concentration in plasma | SNOMED | TRUE |  | 0.825 | 0 |
| 3042505 | cycloSPORINE [Mass/volume] in Blood --trough | LOINC | TRUE | ug/L | 0.824 | 157,500 |
| 3038551 | 3-Methylcrotonylglycine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.824 | 0 |
| 3018950 | cycloSPORINE [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.824 | 31,440 |
| 3023659 | Complement C1 esterase inhibitor.functional/Complement C1 esterase inhibitor.total in Serum or Plasma | LOINC | TRUE | % | 0.823 | 19,650 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.821 | 58,160 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.821 | 0 |
| 40759046 | IgM [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.821 | 0 |
| 3000391 | Complement C1 esterase inhibitor.functional [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.818 | 1,780 |
| 1175452 | Monoclonal gammopathy panel - Serum or Plasma | LOINC | TRUE |  | 0.816 | 0 |
| 3045699 | Interleukin 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.815 | 4,550 |
| 3023017 | Iron/Transferrin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | /10*6 | 0.815 | 166,840 |
| 3033186 | Complement C1 esterase inhibitor.functional [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.814 | 324,020 |
| 37208861 | Transferrin mass concentration in serum | SNOMED | TRUE |  | 0.814 | 0 |
| 3025552 | Complement C1 esterase inhibitor free IgG Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.813 | 0 |
| 3002818 | Complement C1s [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.812 | 0 |
| 3005628 | Complement C1r [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.812 | 0 |
| 1091125 | Protein.monoclonal [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.811 | 0 |
| 3023286 | Complement C1 esterase inhibitor bound IgM Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.809 | 0 |
| 40762302 | Transcobalamin I+Transcobalamin III [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.807 | 0 |
| 3006448 | Complement C1 esterase inhibitor bound IgG Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.807 | 0 |
| 3017647 | Transcobalamin [Mass/volume] in Serum | LOINC | TRUE |  | 0.807 | 0 |
| 43054900 | Apo-transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.805 | 0 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.803 | 18,259,490 |
| 37172928 | D-dimer mass concentration in plasma | SNOMED | TRUE |  | 0.803 | 0 |
| 43054901 | Apo-transcobalamin I [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.803 | 0 |
| 648872 | Transferrin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.803 | 0 |
| 3045398 | Protein.monoclonal [Units/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.803 | 1,530 |
| 37209010 | D-dimer FEU (fibrinogen equivalent units) mass concentration in whole blood | SNOMED | TRUE |  | 0.803 | 0 |
| 42529012 | Complement C1 esterase inhibitor [Units/volume] in Serum or Plasma by Chromogenic method | LOINC | TRUE | 10*3.[iU]/L | 0.802 | 0 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.802 | 17,170,840 |
| 37208860 | Transferrin mass concentration in plasma | SNOMED | TRUE |  | 0.799 | 0 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.799 | 0 |
| 3028938 | Iron [Mass/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | ug/L | 0.797 | 0 |
| 3049801 | Complement C1 esterase inhibitor actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.797 | 6,300 |
| 36303967 | Iron saturation goal Serum or Plasma | LOINC | TRUE |  | 0.796 | 105,460 |
| 40758424 | Protein electrophoresis and Immunoglobulins panel - Serum | LOINC | TRUE |  | 0.794 | 0 |
| 3006844 | Transcobalamin I [Mass/volume] in Serum | LOINC | TRUE |  | 0.793 | 0 |
| 36304336 | Complement C1q.functional [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.791 | 0 |
| 42529420 | Cytokines panel - Serum or Plasma | LOINC | TRUE |  | 0.787 | 0 |
| 36305551 | Protein electrophoresis panel - Body fluid | LOINC | TRUE |  | 0.786 | 0 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.786 | 1,050,440 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.786 | 2,660 |
| 3046859 | Protein.monoclonal/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.786 | 83,190 |
| 37170309 | sTfR (soluble transferrin receptor) mass concentration in serum | SNOMED | TRUE |  | 0.786 | 0 |
| 3009035 | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.785 | 175,910 |
| 3044927 | Protein electrophoresis panel - Urine | LOINC | TRUE |  | 0.780 | 10,820 |
| 43533386 | Complement C1.functional [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.777 | 0 |
| 3039818 | Protein.monoclonal [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.771 | 20,630 |
| 40759002 | Hydroxocobalamin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.768 | 0 |
| 3029379 | Protein.monoclonal band 4 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.768 | 0 |
| 3016782 | Immunoelectrophoresis panel - Serum | LOINC | TRUE |  | 0.768 | 76,720 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.765 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.704 | 0 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 0.666 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.660 | 0 |
| 42868488 | Positive airway pressure panel | LOINC | TRUE |  | 0.657 | 0 |
| 40758294 | Paroxysmal nocturnal panel - Blood | LOINC | TRUE |  | 0.650 | 2,160 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.648 | 0 |
| 21494982 | Neurological assessment panel | LOINC | TRUE |  | 0.642 | 0 |
| 21491758 | Electroretinography (ERG) panel | LOINC | TRUE |  | 0.641 | 0 |
| 36031935 | Sedation panel NPASS | LOINC | TRUE |  | 0.638 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4963 | -albumiini,seerumi,elektroforeesifraktio(g/l) | g/l | g/l | 1065 | 282 | 99% | name+unit+values | 0 | [31.9, 34.3, 36, 37.2, 38.2, 39.4, 40.8, 42.1, 44.4] |  | N[132];A[427];L[267] |  |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 4964 | -alfa-1-globuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1067 | 282 | 100% | name+unit+values | 0 | [1.6, 1.9, 2.4, 2.6, 2.8, 3, 3.2, 3.4, 3.9] |  | N[309];A[142];H[93] |  |  |  |  |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 4965 | -alfa-2-globuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1068 | 282 | 100% | name+unit+values | 0 | [5.3, 5.9, 6.2, 6.6, 6.9, 7.3, 7.6, 8.3, 9.3] |  | N[316];A[251];L[29];H[63] |  |  |  |  |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 4966 | -beta-1-globuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1069 | 282 | 100% | name+unit+values | 0 | [3.2, 3.5, 3.7, 3.8, 4, 4.1, 4.3, 4.5, 4.8] |  | N[330];A[189];L[69];H[9] |  |  |  |  |  | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 4967 | -beta-2-globuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1069 | 282 | 100% | name+unit+values | 0 | [1.9, 2.1, 2.3, 2.5, 2.7, 2.9, 3.1, 3.6, 4.1] |  | N[321];A[97];L[53];H[34] |  |  |  |  |  | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 4968 | -gammaglobuliini,seerumi,elektroforeesifraktio | g/l | g/l | 1065 | 282 | 99% | name+unit+values | 0 | [3.1, 3.9, 4.9, 6.2, 7.7, 9, 10.6, 13, 17.9] |  | N[144];A[422];L[194];H[69] |  |  |  |  |  | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 4969 | -trfesat | % | % | 63344 | 27750 | 99% | name+unit+values | 0.04 | [9, 13.1, 17, 20, 23, 26, 30, 34, 42] | AF[15,50] AM[15,50] MF[15,50] MM[15,50] | N[12109];A[5306];L[4069];H[1099] |  | -Transferriinin rautakyllästeisyys |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 4970 | -trfesat |  |  | 728 | 625 | 1% | name | 100 |  | AF[15,50] AM[15,50] | N[71];A[41] |  | -Transferriinin rautakyllästeisyys |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 4971 | b-fidd | mg/l | mg/l | 1820 | 1414 | 82% | name+unit+values | 0.16 | [0.16, 0.2, 0.25, 0.3, 0.37, 0.47, 0.59, 0.8, 1.4] | AF[0,0.5] AM[0,0.49] | N[898];A[525];H[133] |  | B -Fibriinin D-dimeerit |  | Blood |  | Fibrin D-dimer [Mass/volume] in Blood |
| 4972 | b-fidd-o | mg/l | mg/l | 814 | 627 | 67% | name+unit+values | 0 | [0.16, 0.21, 0.27, 0.32, 0.4, 0.5, 0.62, 0.9, 1.51] | AF[0.1,0.5] AM[0.1,0.5] | N[342];A[64];H[208] |  |  | Fibriinin D-dimeerit (kval) | Blood | Qualitative test (also semi-quantitative) | Fibrin D-dimer [Mass/volume] in Blood |
| 4973 | b-siklosporiinia,massaspektrometrinen | ug/l | ug/l | 1083 | 83 | 96% | name+unit+values | 0 | [49.4, 59, 67, 75.9, 83, 93.3, 104.9, 124.2, 163.4] |  |  |  |  |  | Blood |  | Cyclosporine [Mass/volume] in Blood by Tandem mass spectrometry |
| 4974 | b-takrolimuusi,massaspekrometrinen | ug/l | ug/l | 563 | 35 | 100% | name+unit | 0 |  |  |  |  |  |  | Blood |  | Tacrolimus [Mass/volume] in Blood by Tandem mass spectrometry |
| 4975 | b-takrolimuusi,massaspektrometrinen | ug/l | ug/l | 3457 | 192 | 96% | name+unit+values | 0 | [4.5, 5.2, 5.7, 6.2, 6.6, 7.2, 8, 8.9, 10.4] |  |  |  |  |  | Blood |  | Tacrolimus [Mass/volume] in Blood by Tandem mass spectrometry |
| 4976 | e-coomb-o | estimate | estimate | 577 | 502 | 3% | name+unit | 100 |  |  |  |  | E -Coombs, suora (mono- tai polyspesifinen antiseerumi) (kval) |  | Erythrocyte | Qualitative test (also semi-quantitative) | Direct antiglobulin test [Presence] on Red Blood Cells |
| 4977 | e-coomb-o |  |  | 16741 | 10384 | 97% | name | 99.53 |  |  | N[1612];A[855] | POS 22%, NEG 74% | E -Coombs, suora (mono- tai polyspesifinen antiseerumi) (kval) |  | Erythrocyte | Qualitative test (also semi-quantitative) | Direct antiglobulin test [Presence] on Red Blood Cells |
| 4978 | e-coombm |  |  | 684 | 560 | 100% | name | 100 |  |  | N[21] | POS <1%, NEG 18% | E -Coombs, suora (monospesifinen antiseerumi) |  | Erythrocyte |  | Direct antiglobulin test.monospecific [Presence] on Red Blood Cells |
| 4979 | e-coombp |  |  | 1439 | 1205 | 100% | name+values | 92.84 | [1, 1, 1, 1, 1, 1, 1, 2, 3] |  | N[254];A[34] | POS 18%, NEG 77% | E -Coombs, suora (polyspesifinen antiseerumi) |  | Erythrocyte |  | Direct antiglobulin test.polyspecific [Presence] on Red Blood Cells |
| 4980 | fp-transferriininrautakyllästeisyys | % | % | 5447 | 3140 | 99% | name+unit+values | 0 | [9, 13, 17, 20, 23, 26, 29, 34, 41] | AF[17,52] AM[17,52] | N[941];A[1442];L[235];H[15] |  |  |  | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 4981 | fp-transferriininrautasaturaatio | % | % | 730 | 600 | 98% | name+unit+values | 0.14 | [7, 11, 15, 17, 20, 23, 27, 31, 38] |  | A[306] |  |  |  | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 4982 | fp-trfesat | % | % | 98266 | 35128 | 98% | name+unit+values | 0.03 | [9, 13, 16, 19, 22, 25, 28, 33, 40] | AF[17,52] AM[17,52] MF[17,52] MM[17,52] | N[31921];A[12114];L[17265];H[2123] |  |  | -Transferriinin rautakyllästeisyys | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 4983 | fp-trfesat |  |  | 2401 | 1942 | 2% | name | 100 |  | AF[17,52] AM[17,52] | N[23] |  |  | -Transferriinin rautakyllästeisyys | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 4984 | fs-transferiininrautakyllästeisyys |  |  | 3833 | 2212 | 100% | name+values | 41.04 | [0.08, 0.12, 0.15, 0.19, 0.22, 0.25, 0.28, 0.32, 0.4] | AF[0.15,0.45] AM[0.15,0.45] | N[818];A[812];L[359];H[69] |  |  |  | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 4985 | fs-trfesat | % | % | 1915 | 1017 | 14% | name+unit+values | 0 | [7, 11, 14, 17, 20, 23, 27, 32, 39] | AF[17,52] AM[17,52] | A[7];L[67];H[11] |  |  | -Transferriinin rautakyllästeisyys | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 4986 | fs-trfesat | osuus | ratio | 11503 | 5198 | 81% | name+unit+values | 0 | [0.09, 0.13, 0.16, 0.19, 0.22, 0.25, 0.29, 0.34, 0.42] | AF[0.15,0.45] AM[0.15,0.45] MF[0.15,0.45] MM[0.15,0.45] | N[202];A[3842];L[46] |  |  | -Transferriinin rautakyllästeisyys | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 4987 | fs-trfesat |  |  | 692 | 439 | 5% | name | 100 |  | AF[0.15,0.45] AM[0.15,0.45] | A[143] |  |  | -Transferriinin rautakyllästeisyys | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 4988 | gamma-fraktio,seerumista | g/l | g/l | 980 | 345 | 100% | name+unit+values | 0 | [3.7, 5.2, 6.4, 7.5, 8.3, 9.4, 10.5, 12.9, 19.7] |  | A[378] |  |  |  |  |  | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 4989 | klotsapiini,seerumi | nmol/l | nmol/l | 1414 | 76 | 96% | name+unit+values | 0 | [627, 1061, 1280, 1444, 1599, 1758, 1946, 2144, 2626] | AF[1100,1800] AM[1100,1800] | A[526];L[120];H[202] |  |  |  |  |  | Clozapine [Moles/volume] in Serum or Plasma |
| 4990 | m-komponentti-1,seerumista | g/l | g/l | 927 | 318 | 90% | name+unit+values | 0 | [0, 0, 0, 0, 0, 2, 4.5, 7.9, 17.4] |  | A[412] |  |  |  | Muscle |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 4991 | p-amylaasi,haimaperäinen | u/l | u/l | 4257 | 2223 | 73% | name+unit+values | 0 | [23, 25, 28, 31, 34, 38, 43, 52, 76] | AF[0,65] AM[0,65] | N[15];A[554] |  |  |  | Plasma |  | Amylase.pancreatic [Enzymatic activity/volume] in Serum or Plasma |
| 4992 | p-amylaasi,haimaperäinen |  |  | 1551 | 925 | 27% | name | 100 |  | AF[0,65] AM[0,65] |  | BELOW 31% |  |  | Plasma |  | Amylase.pancreatic [Enzymatic activity/volume] in Serum or Plasma |
| 4993 | p-amylp | u/l | u/l | 102430 | 41180 | 85% | name+unit+values | 0 | [15, 20, 23, 27, 30, 34, 40, 51, 83] | AF[10,65] AM[10,65] MF[14,54] MM[14,54] | N[40641];A[8617];L[1081];H[6516];HH[2312] |  | P -Amylaasi, haimaperäinen |  | Plasma |  | Amylase.pancreatic [Enzymatic activity/volume] in Serum or Plasma |
| 4994 | p-amylp |  |  | 18231 | 9379 | 15% | name | 100 |  | AF[0,65] AM[0,65] | N[15078];A[414];L[286] | BELOW 98% | P -Amylaasi, haimaperäinen |  | Plasma |  | Amylase.pancreatic [Enzymatic activity/volume] in Serum or Plasma |
| 4995 | p-c1inhbk | % | % | 1496 | 1236 | 87% | name+unit+values | 0.07 | [78, 91, 99, 105, 111, 118, 125, 131, 144] | AF[70,130] AM[70,] | N[123];A[85];H[23] |  | P -C1-Esteraasin inhibiittori, aktiivisuus |  | Plasma |  | C1 esterase inhibitor.functional [Units/volume] in Serum or Plasma |
| 4996 | p-fibriinidimeerit | mg/l | mg/l | 591 | 536 | 91% | name+unit+values | 0 | [0.2, 0.3, 0.4, 0.4, 0.5, 0.7, 0.9, 1.4, 2.3] | AF[0,0.5] AM[0,0.5] | N[317];H[274] |  |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Serum or Plasma |
| 4997 | p-fibriinind-dimeerit | mg/l | mg/l | 1586 | 1358 | 86% | name+unit+values | 0.19 | [0.3, 0.3, 0.4, 0.6, 0.7, 0.9, 1.3, 1.9, 3.8] | AF[,0.5] AM[,0.5] | N[22];A[1021];H[16] |  |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Serum or Plasma |
| 4998 | p-fidd | mg/l | mg/l | 135920 | 75985 | 81% | name+unit+values | 0.52 | [0.22, 0.3, 0.4, 0.53, 0.7, 1, 1.4, 2.1, 4.3] | AF[0,0.5] AM[0,0.5] MF[,0.5] MM[,0.5] | N[14555];A[48914];AA[14];H[35105];HH[242] |  | P -Fibriinin D-dimeerit |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Serum or Plasma |
| 4999 | p-fidd |  |  | 30907 | 23342 | 19% | name | 100 |  | AF[0,0.5] AM[0,0.5] MF[,0.5] MM[,0.5] | N[7782];A[903];AA[18];L[8];H[118];HH[9] | POS <1%, NEG 2%, ABOVE 2%, BELOW 90% | P -Fibriinin D-dimeerit |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Serum or Plasma |
| 5000 | p-fidd-o | mg/l | mg/l | 13715 | 11102 | 82% | name+unit+values | 0 | [0.1, 0.2, 0.2, 0.2, 0.3, 0.3, 0.4, 0.6, 1] | AF[0,0.5] AM[0,0.5] | N[1006];A[291];H[2580] |  | P -Fibriinin D-dimeerit (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Fibrin D-dimer [Mass/volume] in Serum or Plasma |
| 5001 | p-fidd-o |  |  | 2981 | 2625 | 18% | name+values | 77.52 | [0.2, 0.2, 0.3, 0.3, 0.4, 0.5, 0.7, 0.9, 1.6] | AF[,0.5] AM[,0.5] | N[59];A[48];H[265] | POS 1%, NEG 4%, ABOVE 4%, BELOW 61% | P -Fibriinin D-dimeerit (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Fibrin D-dimer [Mass/volume] in Serum or Plasma |
| 5002 | p-il2r | u/ml | u/ml | 8100 | 3122 | 99% | name+unit+values | 0.04 | [233, 280, 328, 383, 452, 545, 692, 965, 1808] | AF[160,620] AM[160,620] MF[160,620] MM[160,620] | N[2967];A[1531];L[52];H[1329] |  | P -Interleukiini-2:n reseptori, liukoinen |  | Plasma |  | Interleukin 2 receptor.soluble [Units/volume] in Serum or Plasma |
| 5003 | p-tfr | mg/l | mg/l | 204689 | 84473 | 92% | name+unit+values | 0.01 | [0.9, 1.5, 2.2, 2.6, 3, 3.4, 4, 4.8, 6.4] | AF[1.8,4.4] AM[1.8,4.7] MF[0,1.8] MM[0,1.8] | N[46683];A[44009];L[800];H[20802] |  | P -Transferriinireseptori, liukoinen |  | Plasma |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 5004 | p-tfr |  |  | 17356 | 12822 | 8% | name | 100 |  | AF[0,1.2] AM[0,1.4] MF[0,1.8] MM[0,1.8] | N[9800];A[32];H[29] | ABOVE <1%, BELOW 88% | P -Transferriinireseptori, liukoinen |  | Plasma |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 5005 | p-transferriininrautakyllästeisyys,fp-fe/tr,fp-fe/tran,fp-fe/trans | % | % | 628 | 423 | 100% | name+unit+values | 0 | [9, 13, 15, 18, 21, 24, 27, 32, 38] |  | L[123];H[7] |  |  |  | Plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 5006 | p-transferriinireseptori | mg/l | mg/l | 2398 | 1454 | 52% | name+unit+values | 0 | [0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.3, 1.5, 2] | AF[0,1.2] AM[0,1.4] | N[148];A[669];H[58] |  |  |  | Plasma |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 5007 | p-transferriinireseptori |  |  | 2179 | 1859 | 48% | name+values | 11.66 | [2.2, 2.5, 2.8, 3, 3.4, 3.8, 4.3, 5.1, 6.3] | AF[1.7,4.1] AM[1.7,4.1] | N[1347];A[628] | BELOW 11% |  |  | Plasma |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 5008 | p-transferriinireseptori,liukoinen | mg/l | mg/l | 2963 | 2069 | 97% | name+unit+values | 0 | [0.9, 1.2, 1.9, 2.4, 2.8, 3.2, 3.8, 4.6, 6.2] | AF[1.8,4.6] | A[906] |  |  |  | Plasma |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 5009 | p-troponiinit,kvantitatiivinen | ng/l | ng/l | 1302 | 573 | 97% | name+unit+values | 0 | [5, 8, 10, 13, 16, 21, 29, 45, 97] |  | A[724] |  |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 5010 | proteiini,fraktiot,seerumista |  |  | 1357 | 396 | 100% | name | 100 |  |  |  |  |  |  |  |  | Protein electrophoresis panel - Serum or Plasma |
| 5011 | proteiini,ty,seerumista | g/l | g/l | 910 | 309 | 100% | name+unit+values | 0 | [57, 60, 63, 65, 67, 68, 70, 73, 78] |  | A[308] |  |  |  |  |  | Protein [Mass/volume] in Serum or Plasma |
| 5012 | pt-polamb |  |  | 28576 | 25770 | 100% | name | 100 |  |  | N[1468];A[9];IND[15] |  | Pt-Yöpolygrafia, ambulatorinen |  | Patient |  | Polysomnography panel |
| 5013 | pt-polamb1 |  |  | 670 | 625 | 100% | name | 100 |  |  | N[86];A[77] |  | Pt-Yöpolygrafia, suppea, ambulatorinen |  | Patient |  | Polysomnography panel |
| 5014 | pt-yöpolygrafia,ambulatorinen,hyvinsuppeaunirekisteröintikotona |  |  | 807 | 644 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Polysomnography panel |
| 5015 | s-b12-tc2 | pmol/l | pmol/l | 246844 | 133495 | 54% | name+unit+values | 0.22 | [52.2, 66, 77, 86.8, 96, 105, 115, 125, 141] | AF[35,] AM[35,] MF[35,] MM[35,] | N[75383];A[5027];L[1929];H[769] |  | S -B12-vitamiini, transkobalamiini II:een sitoutunut |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5016 | s-b12-tc2 |  |  | 206153 | 117024 | 46% | name | 100 |  | AF[35,] AM[35,] MF[35,] MM[35,] | N[74617];A[176];L[8239];H[21] | ABOVE 96%, BELOW <1% | S -B12-vitamiini, transkobalamiini II:een sitoutunut |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5017 | s-b12-vitamiini,aktiivinen | pmol/l | pmol/l | 1762 | 1272 | 71% | name+unit+values | 0 | [58, 75, 89, 101, 115, 128, 153, 178, 211] | AF[50,] | N[27];A[88];L[26] |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5018 | s-b12-vitamiini,aktiivinen |  |  | 713 | 645 | 29% | name+values | 89.2 | [64, 71, 87, 95, 102, 116, 128, 135, 140] | AF[50,] AM[50,] | N[297] | ABOVE 88% |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5019 | s-b12-vitamiini,transkobalamiiniii:eensitoutun | pmol/l | pmol/l | 2545 | 1885 | 36% | name+unit+values | 0 | [53, 67, 79, 89, 100, 109, 118, 126, 136] | AM[35,] | A[75] |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5020 | s-b12-vitamiini,transkobalamiiniii:eensitoutun |  |  | 4430 | 3302 | 64% | name | 100 |  | AF[35,] AM[35,] |  | ABOVE 99% |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5021 | s-b12-vitamiini,transkobalamiiniii:eensitoutunut |  |  | 3039 | 2944 | 100% | name+values | 8.95 | [58, 72, 84, 96, 108, 122, 139, 156, 203] | AF[38,] AM[38,] | N[2990] | ABOVE 9% |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5022 | s-b12-vitamiini,transkobalamiiniii:nsitoutunut | pmol/l | pmol/l | 2019 | 1803 | 63% | name+unit+values | 0 | [50.4, 63.8, 74.6, 83.7, 92.7, 102, 111, 122, 135] | AF[35,] | N[1965];L[54] |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5023 | s-b12-vitamiini,transkobalamiiniii:nsitoutunut |  |  | 1162 | 1070 | 37% | name | 100 |  | AF[35,] |  |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5024 | s-b12-vitamiini.aktiivinen | pmol/l | pmol/l | 3362 | 2793 | 61% | name+unit+values | 0 | [54, 66, 77, 87, 97, 105, 115, 125, 137] | AF[35,] AM[35,] | A[55] |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5025 | s-b12-vitamiini.aktiivinen |  |  | 2155 | 1780 | 39% | name | 100 |  | AF[35,] AM[35,] |  | ABOVE 99% |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5026 | s-c1inh | g/l | g/l | 1672 | 1394 | 79% | name+unit+values | 0.12 | [0.23, 0.25, 0.27, 0.28, 0.3, 0.31, 0.33, 0.35, 0.4] | AF[0.21,0.39] AM[0.2,0.45] | N[449];A[90];L[26];H[27] |  | S -C1-Esteraasin inhibiittori |  | Serum |  | C1 esterase inhibitor [Mass/volume] in Serum or Plasma |
| 5027 | s-mta | nmol/l | nmol/l | 1086 | 796 | 12% | name+unit+values | 41.71 | [0.1, 0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.3, 0.7] | AF[0,0.1] AM[0,0.1] | N[15];A[344];H[138] |  | S -Metoksityramiini (3-) seerumista |  | Serum |  | 3-Methoxytyramine [Moles/volume] in Serum or Plasma |
| 5028 | s-mta |  |  | 8252 | 6440 | 88% | name | 99.75 |  | AF[0,0.1] AM[0,0.1] MF[,0.1] MM[,0.1] | N[2093];A[32] | BELOW 99% | S -Metoksityramiini (3-) seerumista |  | Serum |  | 3-Methoxytyramine [Moles/volume] in Serum or Plasma |
| 5029 | s-testosteroni,seerumista | nmol/l | nmol/l | 596 | 357 | 79% | name+unit+values | 0 | [1.9, 5.5, 8.3, 10.1, 12, 14.3, 16.9, 19.8, 25.4] | AM[10,38] | N[12];A[217] |  |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 5030 | s-tfr | mg/l | mg/l | 84856 | 40329 | 98% | name+unit+values | 0 | [1, 1.2, 1.5, 1.9, 2.31, 2.8, 3.3, 4.1, 5.6] | AF[0.8,1.8] AM[0.8,1.8] MF[0.8,2.7] MM[0.8,1.8] | N[8563];A[17812];L[701];H[8443];HH[79] |  | S -Transferriinireseptori, liukoinen |  | Serum |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 5031 | s-tfr |  |  | 1564 | 1309 | 2% | name | 100 |  | AF[0.8,1.8] AM[0.8,1.8] | N[11];A[376] | ABOVE 12%, BELOW <1% | S -Transferriinireseptori, liukoinen |  | Serum |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 5032 | s-transferriinireseptori | mg/l | mg/l | 3526 | 2314 | 100% | name+unit+values | 0 | [2.3, 2.6, 2.9, 3.3, 3.6, 4, 4.5, 5.3, 7] | AF[1.7,4.1] | N[2214];L[19];H[1293] |  |  |  | Serum |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 5033 | siklosporiinia,massaspektrometrinen,verestä | ug/l | ug/l | 645 | 66 | 95% | name+unit+values | 0 | [53, 65, 72, 79, 86, 93, 101, 113, 144] |  |  |  |  |  |  |  | Cyclosporine [Mass/volume] in Blood by Tandem mass spectrometry |
| 5034 | takrolimuusi,massaspektrometrinen,verestä | ug/l | ug/l | 602 | 66 | 98% | name+unit+values | 0 | [4.1, 4.6, 5.3, 5.8, 6.4, 6.9, 7.5, 8.1, 9.1] |  |  |  |  |  |  |  | Tacrolimus [Mass/volume] in Blood by Tandem mass spectrometry |
| 5035 | transferriininrautakyllästeisyys | % | % | 4448 | 2485 | 90% | name+unit+values | 0 | [8, 11, 15, 18, 21, 24, 27, 32, 39] | AF[15,50] AM[15,50] | N[124];A[1332] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 5036 | transferriininrautakyllästeisyys |  |  | 511 | 445 | 10% | name+values | 11.55 | [8.1, 11.4, 14.6, 17.7, 20.1, 23.1, 26.9, 30.6, 36.6] |  |  |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 5037 | transferriininrautakyllästeisyys(fp-) | % | % | 612 | 459 | 97% | name+unit+values | 0 | [11, 15, 18, 21, 25, 28, 32, 37, 43] | AF[17,52] AM[17,52] | N[451];A[161] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 5038 | u-pregabaliini,kvalitatiivinen |  |  | 527 | 32 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Urine |  | Pregabalin [Presence] in Urine |

