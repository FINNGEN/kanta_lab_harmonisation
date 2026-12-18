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
Here is group 1054.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 375,926,800 |
| 3017937 | Magnesium [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 19,690 |
| 3012095 | Magnesium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 4,765,280 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 282,512,310 |
| 3044943 | Nickel [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3013603 | Prostate specific Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 64,853,740 |
| 3020630 | Protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 233,663,530 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 5,770 |
| 3019050 | Tissue transglutaminase IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 1.000 | 942,420 |
| 3017400 | Magnesium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 5,780 |
| 3015066 | Potassium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 4,900 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 1.000 | 5,800 |
| 3046870 | Tissue transglutaminase IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.976 | 388,190 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3046538 | Tissue transglutaminase IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.963 | 125,340 |
| 3025734 | Magnesium [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.951 | 1,830 |
| 3027464 | Nickel [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.948 | 0 |
| 40759657 | Tissue transglutaminase IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.947 | 31,580 |
| 3036688 | Tissue transglutaminase IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 20,170 |
| 3025942 | Nickel [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.940 | 0 |
| 36659912 | Diabetes risk [Score] Calculated | LOINC | TRUE |  | 0.937 | 0 |
| 3010973 | Magnesium [Moles/time] in 4 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.936 | 0 |
| 3013561 | Magnesium [Moles/time] in 2 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.935 | 0 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.934 | 82,760 |
| 42529229 | Prostate specific Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.934 | 470,000 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.933 | 73,930 |
| 647325 | Tissue transglutaminase IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.931 | 0 |
| 3037249 | Prostate specific Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 0 |
| 3018601 | Magnesium [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.924 | 88,550 |
| 40758733 | Microscopic observation [Identifier] in Endometrium by Cyto stain | LOINC | TRUE |  | 0.921 | 0 |
| 3001420 | Magnesium [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 79,472,720 |
| 3006804 | Neuronal Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.914 | 0 |
| 3019738 | Magnesium [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.912 | 198,810 |
| 44816594 | Magnesium [Moles/volume] in 12 hour Urine | LOINC | TRUE | mmol/L | 0.911 | 0 |
| 36305393 | Pure tone threshold audiometry panel | LOINC | TRUE |  | 0.909 | 0 |
| 3021197 | Magnesium Ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.908 | 249,540 |
| 3007110 | Nickel [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.908 | 0 |
| 42870551 | Thromboelastography after addtion of heparinase panel - Blood | LOINC | TRUE |  | 0.907 | 23,590 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.906 | 2,658,390 |
| 648579 | Nickel [Measurement] in Urine | LOINC | FALSE |  | 0.905 | 0 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 21,580 |
| 647093 | Tissue transglutaminase IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.904 | 0 |
| 3003738 | Nickel [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.904 | 0 |
| 3042793 | Prostate specific Ag.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.903 | 35,240 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.902 | 1,878,280 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.901 | 142,440,150 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.894 | 0 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.894 | 1,397,470 |
| 3032915 | Prostate specific Ag [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3007755 | Magnesium [Moles/time] in 24 hour Stool | LOINC | TRUE | mmol/(24.h) | 0.891 | 0 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.890 | 11,507,800 |
| 3027260 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.890 | 0 |
| 3050931 | Microscopic observation [Identifier] in Endometrium by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.890 | 0 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.887 | 7,160 |
| 3006828 | Magnesium [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.887 | 11,350 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.887 | 213,920,280 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.885 | 5,093,210 |
| 1469680 | Protein [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.885 | 0 |
| 3038011 | Prostate specific Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.884 | 0 |
| 3052038 | Prostate specific Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.884 | 385,950 |
| 3033836 | Magnesium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.882 | 312,000 |
| 646194 | Tissue transglutaminase IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.882 | 0 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 267,765,170 |
| 40760482 | Magnesium [Mass/time] in 12 hour Urine | LOINC | TRUE | mg/(24.h) | 0.878 | 0 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.878 | 15,852,820 |
| 37169906 | Magnesium molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.877 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 37169155 | Nickel molar concentration in urine | SNOMED | TRUE |  | 0.875 | 0 |
| 1761861 | Pure tone bone conduction threshold audiometry panel | LOINC | TRUE |  | 0.874 | 0 |
| 3001657 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood | LOINC | TRUE | 10*9/L | 0.873 | 1,860,570 |
| 40759093 | Phosphate [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.872 | 0 |
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.870 | 0 |
| 3012767 | Neuronal Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.870 | 0 |
| 3023920 | Nickel [Presence] in Urine | LOINC | TRUE |  | 0.868 | 0 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.868 | 1,687,850 |
| 3037820 | Gliadin IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.867 | 78,960 |
| 3013666 | Nickel [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | ug/L | 0.867 | 0 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 3024145 | Nickel [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.867 | 0 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.866 | 1,185,480 |
| 3033171 | Tissue transglutaminase IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.866 | 51,640 |
| 3041106 | Extrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.863 | 11,540 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.863 | 421,865,550 |
| 3005920 | Turbidity [Presence] of Cerebral spinal fluid Qualitative | LOINC | TRUE |  | 0.863 | 156,630 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.862 | 5,921,990 |
| 40757500 | Chloride [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.862 | 6,590 |
| 40768058 | Magnesium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.862 | 0 |
| 37169610 | Magnesium molar concentration in urine | SNOMED | TRUE |  | 0.862 | 0 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.861 | 13,205,110 |
| 3026514 | Neutrophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.860 | 36,630 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.860 | 0 |
| 3041678 | Intrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.859 | 11,540 |
| 1617495 | Sodium [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 1617300 | Sodium [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | mmol/L | 0.858 | 0 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.858 | 118,510 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.857 | 2,900 |
| 40762241 | Calcium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.856 | 0 |
| 3000515 | Antithrombin actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.856 | 142,730 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.854 | 18,073,290 |
| 3026305 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.853 | 0 |
| 646694 | Magnesium [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.853 | 0 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.852 | 20,710 |
| 3025665 | Magnesium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.852 | 7,170 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.850 | 0 |
| 3035717 | Potassium [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.849 | 0 |
| 3002190 | Sodium [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.849 | 0 |
| 40759058 | Magnesium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.849 | 0 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.848 | 108,200 |
| 1616723 | Sodium [Moles/volume] in Dialysis fluid --4 hour specimen | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.848 | 4,420 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.847 | 544,340 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.847 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.846 | 49,040 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.845 | 0 |
| 3027984 | Protein [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.845 | 26,960 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.845 | 0 |
| 3042811 | Magnesium Ionized [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.844 | 2,808,100 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.844 | 2,453,870 |
| 3008034 | Magnesium [Moles/volume] in Stool | LOINC | TRUE | mmol/L | 0.843 | 0 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.843 | 0 |
| 3964621 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.842 | 0 |
| 3003771 | Antithrombin Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.842 | 114,000 |
| 37208676 | Protein mass concentration in serum | SNOMED | TRUE |  | 0.842 | 0 |
| 3028494 | Microscopic observation [Identifier] in Tissue by Dry mount | LOINC | TRUE |  | 0.839 | 0 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.837 | 0 |
| 4091134 | Pure tone audiometry | SNOMED | TRUE |  | 0.836 | 459,010 |
| 3051560 | Endocrine newborn screening panel | LOINC | TRUE |  | 0.835 | 0 |
| 43533989 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free DNA | LOINC | TRUE |  | 0.834 | 11,590 |
| 3013435 | Neuronal nuclear type 2 Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.834 | 0 |
| 646969 | Neuronal Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.834 | 0 |
| 3964669 | Hr^s Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.834 | 0 |
| 40757626 | Glucose [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.834 | 0 |
| 3005029 | Protein [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.834 | 485,620 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.834 | 3,040,140 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.832 | 246,772,240 |
| 21494110 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Line blot | LOINC | TRUE |  | 0.831 | 0 |
| 4324051 | Newborn blood spot screening | SNOMED | TRUE |  | 0.830 | 4,260 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.829 | 44,370 |
| 3015711 | Magnesium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.828 | 18,910 |
| 3024869 | Neuronal Ab [Presence] in Serum | LOINC | TRUE |  | 0.827 | 0 |
| 3050402 | First trimester maternal screen with nuchal translucency panel | LOINC | TRUE |  | 0.827 | 0 |
| 3029810 | Clarity of Cerebral spinal fluid | LOINC | TRUE |  | 0.826 | 84,710 |
| 37208675 | Protein mass concentration in plasma | SNOMED | TRUE |  | 0.825 | 0 |
| 3965591 | Dh^a Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.821 | 0 |
| 40760904 | Newborn screening test results panel - DBS | LOINC | TRUE |  | 0.821 | 134,990 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.821 | 58,160 |
| 3007692 | Neuronal nuclear Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.820 | 1,020 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.819 | 0 |
| 1002415 | Sodium [Moles/volume] in Serum or Plasma --2 hours post dose vasopressin | LOINC | TRUE | mmol/L | 0.816 | 0 |
| 40758528 | Diabetes tracking panel | LOINC | TRUE |  | 0.816 | 6,700 |
| 3039815 | Urea [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.816 | 0 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.816 | 0 |
| 3965130 | Hr^B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 3048886 | First and Second trimester integrated maternal screen panel | LOINC | TRUE |  | 0.813 | 0 |
| 4088671 | Time since previous micturition | SNOMED | TRUE |  | 0.813 | 0 |
| 1091125 | Protein.monoclonal [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.811 | 0 |
| 43533762 | Newborn screening test results panel - Point of Care | LOINC | TRUE |  | 0.808 | 0 |
| 40766830 | Hemoglobin observations newborn screening panel | LOINC | TRUE |  | 0.807 | 41,820 |
| 3041650 | Intrinsic coagulation system with heparin inhibition thromboelastography panel - Blood | LOINC | TRUE |  | 0.806 | 0 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.805 | 0 |
| 21493399 | B IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.805 | 0 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.804 | 0 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.804 | 0 |
| 4033233 | Peripheral blood smear interpretation | SNOMED | TRUE |  | 0.804 | 2,052,220 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.803 | 18,259,490 |
| 21493397 | A IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.803 | 0 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.803 | 1,300 |
| 4057437 | CSF (cerebrospinal fluid) appearance turbid | SNOMED | TRUE |  | 0.802 | 0 |
| 40768030 | Rh32 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.801 | 0 |
| 645351 | Global Hemostasis with heparin neutralization (HN) panel - Blood by Resonance TEG | LOINC | FALSE |  | 0.801 | 0 |
| 37020081 | Noninvasive prenatal fetal aneuploidy and microdeletion panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.800 | 0 |
| 3053322 | Second trimester quad maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.800 | 4,920 |
| 37172998 | Antithrombin III percent activity in plasma | SNOMED | TRUE |  | 0.799 | 0 |
| 43533828 | CCHD newborn screening panel | LOINC | TRUE |  | 0.799 | 0 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.799 | 0 |
| 3050953 | Thyroid newborn screening panel | LOINC | TRUE |  | 0.799 | 3,260 |
| 4064918 | Diabetes mellitus screening | SNOMED | TRUE |  | 0.798 | 5,901,020 |
| 3041411 | Thromboelastography without activation panel - Blood | LOINC | TRUE |  | 0.797 | 0 |
| 3051572 | Hemoglobinopathies newborn screening panel | LOINC | TRUE |  | 0.797 | 40,110 |
| 3032802 | Second trimester triple maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.796 | 9,020 |
| 46236733 | Noninvasive prenatal fetal 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.796 | 0 |
| 3026986 | P1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.795 | 2,420 |
| 3037998 | Microscopic observation [Identifier] in Specimen by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.795 | 0 |
| 4101715 | General health panel | SNOMED | TRUE |  | 0.794 | 61,285,320 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.792 | 613,875,770 |
| 3039594 | Extrinsic coagulation system with fibrinolysis inhibition thromboelastography panel - Blood | LOINC | TRUE |  | 0.792 | 1,090 |
| 3016608 | B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3049840 | Microscopic observation [Identifier] in Endocervical brush by Cyto stain | LOINC | TRUE |  | 0.790 | 0 |
| 3018760 | Blood smear finding [Identifier] in Blood by Light microscopy | LOINC | TRUE |  | 0.789 | 998,290 |
| 648878 | Global Hemostasis panel - Blood by Resonance TEG | LOINC | FALSE |  | 0.789 | 0 |
| 3041652 | Amino acid newborn screen panel | LOINC | TRUE |  | 0.788 | 25,440 |
| 3966430 | Hro Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.787 | 0 |
| 46236732 | Noninvasive prenatal fetal 13 and 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.785 | 3,640 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.784 | 15,180,960 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.783 | 2,280,550 |
| 4268295 | Plasma antithrombin III activity | SNOMED | TRUE |  | 0.781 | 1,162,770 |
| 3022519 | Antithrombin [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.780 | 5,430 |
| 647894 | Global Hemostasis with Lysis panel - Blood by Resonance TEG | LOINC | FALSE |  | 0.778 | 0 |
| 3025156 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 0.778 | 17,230 |
| 3021466 | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.777 | 17,550 |
| 3050944 | Newborn screening panel American Health Information Community (AHIC) | LOINC | TRUE |  | 0.777 | 108,140 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.776 | 1,890 |
| 1617363 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.774 | 0 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.774 | 237,200 |
| 3049557 | Second trimester penta maternal screen [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.772 | 7,280 |
| 37394218 | Plasma antithrombin III level | SNOMED | TRUE |  | 0.771 | 0 |
| 44807217 | Diabetes UK diabetes risk score | SNOMED | TRUE |  | 0.768 | 0 |
| 42870499 | Thrombin time actual/Normal | LOINC | TRUE | % | 0.767 | 0 |
| 1617152 | Noninvasive prenatal fetal aneuploidy and 22q11.2 deletion panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.766 | 0 |
| 40769412 | Clot strength in Blood by Thromboelastography --after addition of heparinase | LOINC | TRUE |  | 0.765 | 3,470 |
| 3049229 | Second trimester quad maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.762 | 162,700 |
| 21495039 | Heparin dose response panel - Blood | LOINC | TRUE |  | 0.761 | 0 |
| 3023410 | Appearance of Cerebral spinal fluid | LOINC | TRUE |  | 0.760 | 117,320 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.759 | 5,911,060 |
| 3031800 | Alpha 1 antitrypsin actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.755 | 0 |
| 646647 | Antithrombin Ag [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.751 | 0 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.748 | 2,670 |
| 46235160 | Noninvasive prenatal fetal aneuploidy and microdeletion panel based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific circulating cell free (ccf) DNA | LOINC | TRUE |  | 0.748 | 0 |
| 602912 | Cerebrospinal fluid appearance cloudy | SNOMED | TRUE |  | 0.747 | 0 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.746 | 0 |
| 4016237 | Peripheral blood smear examination, light microscopy | SNOMED | TRUE |  | 0.746 | 0 |
| 4087235 | Antenatal screening | SNOMED | TRUE |  | 0.743 | 1,026,420 |
| 3051257 | Erythrocyte morphology [Interpretation] in Urine sediment by Light microscopy Narrative | LOINC | TRUE |  | 0.743 | 154,800 |
| 3016005 | Antithrombin Ag [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | mg/L | 0.742 | 15,100 |
| 3031674 | Blood coagulation device panel | LOINC | TRUE |  | 0.741 | 0 |
| 3028315 | Blood smear finding positive [Identifier] in Blood by Light microscopy | LOINC | TRUE |  | 0.739 | 0 |
| 3034112 | Fetal cell screen [Interpretation] in Blood | LOINC | TRUE |  | 0.734 | 13,630 |
| 3040556 | Viscosity of Pleural fluid Qualitative | LOINC | TRUE |  | 0.732 | 0 |
| 3014891 | Appearance of Pleural fluid | LOINC | TRUE |  | 0.732 | 117,490 |
| 4016801 | Fetal cell screen | SNOMED | TRUE |  | 0.731 | 0 |
| 3050583 | Platelets panel - Blood by Automated count | LOINC | TRUE |  | 0.730 | 0 |
| 3025856 | Turbidity [Presence] of Body fluid Qualitative | LOINC | TRUE |  | 0.730 | 152,200 |
| 3011368 | Poikilocytosis [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.730 | 3,904,040 |
| 4339534 | Obstetric panel | SNOMED | TRUE |  | 0.729 | 0 |
| 42596485 | Discoloration of cerebrospinal fluid | SNOMED Veterinary | FALSE |  | 0.729 | 0 |
| 1617160 | Diagnostic audiology results panel | LOINC | TRUE |  | 0.729 | 0 |
| 4202350 | Basic comprehensive audiometry testing | SNOMED | TRUE |  | 0.727 | 0 |
| 3048596 | Maternal screen clinical predictors panel | LOINC | TRUE |  | 0.726 | 0 |
| 40760205 | Congenital adrenal hyperplasia newborn screening panel | LOINC | TRUE |  | 0.725 | 104,510 |
| 46257465 | Fetal chromosomal aneuploidy (eg, trisomy 21, monosomy X) genomic sequence analysis panel, circulating cell-free fetal DNA in maternal blood, must include analysis of chromosomes 13, 18, and 21 | CPT4 | TRUE |  | 0.724 | 1,998,680 |
| 4079014 | Pure tone audiometry using attention raising techniques | SNOMED | TRUE |  | 0.723 | 0 |
| 4097751 | Turbidity of fluid | SNOMED | TRUE |  | 0.723 | 0 |
| 4069408 | Basic pure tone audiometry, air and bone | SNOMED | TRUE |  | 0.722 | 0 |
| 4143609 | Blood cell morphology | SNOMED | TRUE |  | 0.722 | 0 |
| 3040480 | Viscosity of Cerebral spinal fluid Qualitative | LOINC | TRUE |  | 0.722 | 0 |
| 40761066 | Erythrocytes [Morphology] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.721 | 8,040 |
| 4216324 | Serum neural tube defect screening test | SNOMED | TRUE |  | 0.720 | 0 |
| 3031750 | Smear morphology panel - Blood | LOINC | TRUE |  | 0.719 | 65,850 |
| 1616467 | Auditory brainstem response panel | LOINC | TRUE |  | 0.719 | 0 |
| 764135 | Diabetic nephropathy screening | SNOMED | TRUE |  | 0.719 | 0 |
| 44810731 | Sexual health screening | SNOMED | TRUE |  | 0.717 | 0 |
| 3010437 | Character of Cerebral spinal fluid | LOINC | TRUE |  | 0.715 | 6,990 |
| 4091727 | Air conduction pure tone audiometry, manual with ear phones | SNOMED | TRUE |  | 0.715 | 0 |
| 4091729 | Automated pure tone audiometry | SNOMED | TRUE |  | 0.714 | 0 |
| 3036792 | Smudge cells [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.714 | 284,740 |
| 1617092 | Icteric interference index of Cerebral spinal fluid | LOINC | TRUE | 1 | 0.711 | 0 |
| 3037616 | Tube number of Pleural fluid | LOINC | TRUE |  | 0.710 | 0 |
| 3050452 | Leukogram panel - Blood | LOINC | TRUE |  | 0.710 | 0 |
| 3038934 | Bilirubin.total [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.708 | 0 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.707 | 0 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.707 | 0 |
| 40763954 | Clarity of Pleural fluid from Fetus | LOINC | TRUE |  | 0.706 | 0 |
| 4056999 | Pleural fluid appearance | SNOMED | TRUE |  | 0.706 | 0 |
| 40481009 | Finnish diabetes risk score | SNOMED | TRUE |  | 0.706 | 0 |
| 36768111 | Atypical/suspicious Pleural Fluid | Cancer Modifier | TRUE |  | 0.705 | 0 |
| 3016098 | Osmolality of Pleural fluid | LOINC | TRUE | mmol/kg | 0.704 | 0 |
| 1617190 | Total risk score FINDRISC | LOINC | TRUE |  | 0.703 | 0 |
| 36031264 | Diabetes 8Y risk [Likelihood] Calculation | LOINC | TRUE |  | 0.700 | 0 |
| 3051427 | Turbidity [Presence] of Synovial fluid Qualitative | LOINC | TRUE |  | 0.699 | 8,130 |
| 4064903 | HIV screening | SNOMED | TRUE |  | 0.697 | 76,030 |
| 4047556 | Diabetic retinopathy screening | SNOMED | TRUE |  | 0.687 | 630,780 |
| 44811212 | QDiabetes risk calculator | SNOMED | TRUE |  | 0.686 | 0 |
| 40769420 | Coagulation index in Blood by Thromboelastography | LOINC | TRUE | 10*3.[arb'U]/L | 0.684 | 70,930 |
| 37394055 | Leicester Diabetes Risk Score | SNOMED | TRUE |  | 0.684 | 0 |
| 4064904 | Hepatitis B screening | SNOMED | TRUE |  | 0.680 | 0 |
| 1001796 | Transfusion reaction panel | LOINC | TRUE |  | 0.677 | 0 |
| 4191851 | Urine screening test for diabetes | SNOMED | TRUE |  | 0.676 | 0 |
| 40768546 | Cardiovascular disease 10Y risk [#] SCORE.PC.Conroy 2003 | LOINC | TRUE |  | 0.671 | 0 |
| 4098209 | Hepatitis B antigen screening | SNOMED | TRUE |  | 0.671 | 0 |
| 1761575 | Hepatocellular carcinoma risk [Score] by GAAD | LOINC | TRUE | 1 | 0.670 | 0 |
| 35609815 | Hepatitis A screening | SNOMED | TRUE |  | 0.670 | 0 |
| 44791795 | Child health screening | SNOMED | TRUE |  | 0.670 | 0 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 0.669 | 38,093,470 |
| 3022978 | HLA-DR3 [Presence] | LOINC | TRUE |  | 0.669 | 0 |
| 4064381 | Nephropathy screening | SNOMED | TRUE |  | 0.666 | 1,419,450 |
| 37167634 | Gestational diabetes mellitus screening | SNOMED | TRUE |  | 0.664 | 0 |
| 3026560 | Insulin Ab [Presence] in Serum | LOINC | TRUE |  | 0.664 | 5,990 |
| 44806419 | Blood screening test | SNOMED | TRUE |  | 0.664 | 45,880 |
| 40761508 | Leukocyte morphology panel - Blood | LOINC | TRUE |  | 0.663 | 0 |
| 4077808 | Screening - health check | SNOMED | TRUE |  | 0.662 | 86,480 |
| 1002036 | Epstein Barr virus Ab panel - Serum from Donor | LOINC | TRUE |  | 0.660 | 0 |
| 3039510 | HLA-DQ8 [Presence] | LOINC | TRUE |  | 0.659 | 27,590 |
| 4086918 | Viral screening | SNOMED | TRUE |  | 0.659 | 17,570,390 |
| 4131386 | Hepatitis C screening | SNOMED | TRUE |  | 0.658 | 505,420 |
| 4075941 | Well women screening | SNOMED | TRUE |  | 0.658 | 0 |
| 646145 | Sexually transmitted blood borne infections panel - Serum by Immunoassay | LOINC | FALSE |  | 0.657 | 0 |
| 37396459 | Adolescent health screen | SNOMED | TRUE |  | 0.657 | 0 |
| 40768547 | Cardiovascular disease 10Y risk [#] SCORE.Quick.Conroy 2003 | LOINC | TRUE |  | 0.657 | 0 |
| 3012831 | HLA-DR2 [Presence] | LOINC | TRUE |  | 0.656 | 0 |
| 3042240 | HLA-DQB1*2 [Presence] | LOINC | TRUE |  | 0.651 | 33,160 |
| 4149382 | Endocrine/metabolic screening | SNOMED | TRUE |  | 0.649 | 2,214,620 |
| 21491692 | Cardiovascular disease history panel | LOINC | TRUE |  | 0.648 | 0 |
| 3032984 | Metabolic syndrome [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.647 | 14,240 |
| 3000826 | HLA-DQ1 [Presence] | LOINC | TRUE |  | 0.645 | 2,330 |
| 4152047 | Hyperlipidemia screening | SNOMED | TRUE |  | 0.641 | 8,339,040 |
| 44804609 | Adolescent health screening | SNOMED | TRUE |  | 0.641 | 0 |
| 3035338 | HLA-DQ4 [Presence] | LOINC | TRUE |  | 0.640 | 0 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.626 | 0 |
| 4201551 | Time of last oral fluid intake | SNOMED | TRUE |  | 0.611 | 0 |
| 3016750 | Collection duration of Urine | LOINC | TRUE | h | 0.600 | 1,005,460 |
| 44806219 | Urinary flow time | SNOMED | TRUE |  | 0.596 | 0 |
| 44809742 | Time since last hyperglycaemic episode | SNOMED | TRUE |  | 0.585 | 0 |
| 4090812 | Duration of micturition | SNOMED | TRUE |  | 0.582 | 0 |
| 4090343 | Urinary times | SNOMED | TRUE |  | 0.579 | 0 |
| 4264261 | Measure of urination | SNOMED | TRUE |  | 0.571 | 0 |
| 4227850 | Timed urine volume | SNOMED | TRUE |  | 0.567 | 0 |
| 21493222 | Voiding time by Uroflowmetry | LOINC | TRUE |  | 0.566 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2396 | -diagn.. |  |  | 311 | 216 | 100% | name | 100 |  |  | N[99] |  |  |  |  |  |  |
| 2397 | -kiiretutk |  |  | 148 | 142 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2398 | aika/ed.virt | h | h | 4668 | 3309 | 96% | name+unit+values | 0.04 | [2, 3, 3, 4, 4, 5, 5, 6.5, 8] |  | N[1621] |  |  |  |  |  | Time since last urination [Time] |
| 2399 | aika/ed.virt |  |  | 178 | 169 | 4% | name | 100 |  |  |  |  |  |  |  |  | Time since last urination [Time] |
| 2400 | b-aptem |  |  | 286 | 180 | 100% | name | 100 |  |  | N[54] |  |  |  | Blood |  | Thromboelastometry.aprotinin panel - Blood |
| 2401 | b-heptem |  |  | 348 | 257 | 100% | name | 100 |  |  | N[50] |  |  |  | Blood |  | Thromboelastometry.heparinase panel - Blood |
| 2402 | b-niptseu |  |  | 215 | 208 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Prenatal cell-free DNA screening panel - Blood |
| 2403 | b-pvk+neut |  |  | 343 | 64 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC and Neutrophils panel - Blood |
| 2404 | b-pvk+t,leuk |  |  | 201 | 201 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC and Platelets panel - Blood |
| 2405 | b-rotem |  |  | 357 | 273 | 100% | name | 100 |  |  | N[47] |  |  |  | Blood |  | Thromboelastometry panel - Blood |
| 2406 | b-sively |  |  | 356 | 292 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Blood smear morphology [Interpretation] in Blood by Light microscopy |
| 2407 | b-vasseu2 |  |  | 348 | 346 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Newborn screening panel - Blood |
| 2408 | b-vt-leuk |  |  | 120 | 101 | 100% | name+values | 0.83 | [5.2, 6.5, 7.1, 7.9, 8.9, 9.8, 10.6, 11.7, 14.8] |  |  |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 2409 | biopseerum |  |  | 111 | 110 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2410 | diabetes | form | form | 187 | 187 | 76% | name+unit+values | 0 | [3, 6, 7, 9, 10, 11, 13, 15, 17] |  |  |  |  |  |  |  | Diabetes risk [Score] |
| 2411 | diabetes-p |  |  | 477 | 390 | 100% | name | 100 |  |  |  |  |  |  |  | Upright (standing) | Diabetes screening panel |
| 2412 | du-mg | mmol | mmol | 609 | 556 | 79% | name+unit+values | 0.33 | [2.1, 2.6, 3.1, 3.5, 4, 4.4, 5, 5.7, 7] | AF[1,12] AM[1,12] | N[197];A[20] |  | dU-Magnesium |  | 24-hour urine |  | Magnesium [Moles/time] in 24 hour Urine |
| 2413 | du-mg |  |  | 165 | 139 | 21% | name | 72.12 |  | AF[0.6,12] | N[7];A[8] | BELOW 13% | dU-Magnesium |  | 24-hour urine |  | Magnesium [Moles/time] in 24 hour Urine |
| 2414 | igakeli |  |  | 200 | 193 | 100% | name | 100 |  |  | N[36] | ABOVE 18% |  |  |  |  | Tissue transglutaminase IgA Ab [Units/volume] in Serum |
| 2415 | kiirgenlab |  |  | 447 | 446 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2416 | li-aitneu |  |  | 469 | 449 | 100% | name | 100 |  |  | N[185];A[7] | POS 6%, NEG 91% |  |  | Cerebrospinal fluid |  | Antineuronal Ab [Presence] in Cerebral spinal fluid |
| 2417 | li-samesup |  |  | 135 | 112 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Turbidity of Cerebral spinal fluid |
| 2418 | li-sameus |  |  | 161 | 135 | 100% | name | 81.37 |  |  |  |  |  |  | Cerebrospinal fluid |  | Turbidity of Cerebral spinal fluid |
| 2419 | luov.seul. |  |  | 121 | 66 | 100% | name | 100 |  |  | N[62] |  |  |  |  |  | Blood donor screening panel |
| 2420 | p-at3. | % | % | 4852 | 4357 | 95% | name+unit+values | 0 | [83, 91, 96, 100, 104, 108, 112, 117, 124] | AF[85,125] AM[85,125] MF[85,125] MM[85,125] | N[1515];A[658];L[246];H[221] |  |  |  | Plasma |  | Antithrombin actual/normal in Plasma |
| 2421 | p-at3. |  |  | 272 | 260 | 5% | name+values | 21.32 | [88, 93, 98, 100, 105, 109, 113, 118, 123] | AF[84,108] AM[85,125] | N[15];A[36];L[8];H[46] |  |  |  | Plasma |  | Antithrombin actual/normal in Plasma |
| 2422 | p-ked. | mmol/l | mmol/l | 346 | 12 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma --pre dialysis |
| 2423 | p-kjd. | mmol/l | mmol/l | 160 | 9 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma --post dialysis |
| 2424 | p-magnesium | mmol/l | mmol/l | 3339 | 1668 | 95% | name+unit+values | 0 | [0.63, 0.7, 0.74, 0.77, 0.8, 0.82, 0.85, 0.88, 0.93] | AF[0.71,0.94] AM[0.71,0.94] | N[384];A[912];L[70];H[46] |  |  |  | Plasma |  | Magnesium [Moles/volume] in Serum or Plasma |
| 2425 | p-magnesium |  |  | 174 | 151 | 5% | name+values | 8.62 | [0.64, 0.72, 0.77, 0.8, 0.83, 0.85, 0.88, 0.9, 0.94] | AF[0.7,1] AM[0.7,1] | N[127];A[34] |  |  |  | Plasma |  | Magnesium [Moles/volume] in Serum or Plasma |
| 2426 | p-na-ses | mmol/l | mmol/l | 454 | 141 | 97% | name+unit+values | 0 | [134, 135.3, 137, 138, 139, 140, 141, 143, 144] |  | A[155] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 2427 | p-naed. | mmol/l | mmol/l | 308 | 11 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma --pre dialysis |
| 2428 | p-najd. | mmol/l | mmol/l | 154 | 8 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma --post dialysis |
| 2429 | p-psaleik | ug/l | ug/l | 164 | 147 | 8% | name+unit+values | 0 | [0.05, 0.05, 0.05, 0.06, 0.06, 0.07, 0.08, 0.1, 0.16] |  |  |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 2430 | p-psaleik |  |  | 2017 | 400 | 92% | name | 100 |  |  |  |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 2431 | pf-sameus |  |  | 163 | 119 | 100% | name+values | 28.22 | [1, 1, 1, 1, 2, 2, 3, 3, 3] |  | A[105] |  |  |  | Pleural fluid |  | Turbidity of Pleural fluid |
| 2432 | pika-leuk |  |  | 109 | 72 | 100% | name+values | 0 | [4.2, 5.2, 6, 6.6, 7, 8.6, 9.8, 11.6, 14.8] |  |  |  |  |  |  |  | Leukocytes [#/volume] in Blood |
| 2433 | pipelle |  |  | 428 | 397 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Endometrium |
| 2434 | pt-diabet |  |  | 135 | 114 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Diabetes mellitus [Presence] |
| 2435 | pt-nainenp |  |  | 310 | 278 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Female health screening panel |
| 2436 | pt-naistp |  |  | 118 | 110 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Female health screening panel |
| 2437 | pt-äänesk |  |  | 435 | 378 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Pure tone audiometry panel |
| 2438 | rhdnegseul |  |  | 160 | 140 | 100% | name | 100 |  |  |  |  |  |  |  |  | Rh D Ab [Presence] in Serum or Plasma |
| 2439 | s-aitsu |  |  | 248 | 227 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Prenatal screening panel - Serum |
| 2440 | s-pro.seer |  |  | 111 | 55 | 100% | name | 100 |  |  | N[15] |  |  |  | Serum |  | Protein [Mass/volume] in Serum or Plasma |
| 2441 | s-trseul |  |  | 125 | 117 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | First trimester maternal screen panel - Serum |
| 2442 | s-varseer |  |  | 101 | 92 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2443 | s-äit-seula |  |  | 117 | 112 | 100% | name | 100 |  |  | N[55] |  |  |  | Serum |  | Prenatal screening panel - Serum |
| 2444 | ts-jääleik |  |  | 101 | 99 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Frozen section |
| 2445 | u-mg | mmol/l | mmol/l | 138 | 110 | 84% | name+unit+values | 0.72 | [0.82, 1.31, 1.62, 2, 2.29, 2.97, 3.57, 4.3, 6.38] |  | N[19] |  | U -Magnesium |  | Urine |  | Magnesium [Moles/volume] in Urine |
| 2446 | u-ni | umol/l | umol/l | 785 | 359 | 60% | name+unit+values | 0.89 | [0.01, 0.01, 0.02, 0.02, 0.02, 0.03, 0.03, 0.04, 0.06] | AF[,0.05] AM[,0.05] | N[132];H[51] |  | U -Nikkeli |  | Urine |  | Nickel [Moles/volume] in Urine |
| 2447 | u-ni |  |  | 365 | 265 | 28% | name | 92.6 |  |  | N[50] | BELOW 43% | U -Nikkeli |  | Urine |  | Nickel [Moles/volume] in Urine |
| 2448 | xxneut | % | % | 199 | 161 | 100% | name+unit+values | 0 | [45, 49, 52, 55, 57, 59, 63, 65, 70] | AF[41,81] AM[41,81] | N[185];A[14] |  |  |  |  |  | Neutrophils/100 leukocytes in Blood |
| 2449 | äit-seula |  |  | 210 | 159 | 100% | name | 100 |  |  | N[52] |  |  |  |  |  | Prenatal screening panel |

