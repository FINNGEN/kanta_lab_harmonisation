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
Here is group 55.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3004809 | Band form neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 19,107,730 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,420 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 85,270 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 67,064,170 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 1.000 | 3,020 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 18,074,310 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 18,073,290 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3019420 | Tryptase [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 267,340 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.951 | 38,655,570 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.951 | 325,230 |
| 40763593 | Tryptase.beta [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.945 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 3009490 | Mononuclear cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.941 | 33,060 |
| 3008509 | Bordetella parapertussis Ag [Presence] in Specimen | LOINC | TRUE |  | 0.940 | 0 |
| 1091810 | Bordetella parapertussis DNA [Presence] in Specimen | LOINC | TRUE |  | 0.935 | 0 |
| 3017161 | Band form neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.935 | 614,200 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.934 | 7,427,620 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 3042084 | Tryptase [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.933 | 0 |
| 3022005 | Segmented neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.933 | 680,130 |
| 3007591 | Band form neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.930 | 6,906,650 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.927 | 795,060 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.925 | 55,200 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3019355 | Segmented neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.923 | 330,410 |
| 3027502 | Tryptase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.922 | 0 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.922 | 10,781,090 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 42868528 | Mononuclear cells/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.920 | 0 |
| 3027270 | Segmented neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.918 | 482,080 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 3037577 | Monocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.904 | 68,730 |
| 3044114 | Bordetella parapertussis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.901 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 3042655 | Tryptase [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.900 | 0 |
| 3041133 | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.897 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3027995 | Electrolytes 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.894 | 23,910 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.893 | 30,113,660 |
| 3014584 | Bordetella pertussis Ag [Presence] in Specimen | LOINC | TRUE |  | 0.892 | 0 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.888 | 5,898,250 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.888 | 36,910 |
| 40763951 | Prothrombin time (PT) in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | s | 0.887 | 0 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.886 | 220,887,590 |
| 3037285 | Segmented neutrophils/cells in Bone marrow | LOINC | TRUE | % | 0.886 | 22,720 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 14,850 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 11,070 |
| 3019249 | Bordetella pertussis Ab [Presence] in Specimen | LOINC | TRUE |  | 0.884 | 2,360 |
| 3034152 | Mononuclear cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.884 | 16,830 |
| 646602 | Tryptase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.883 | 0 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.882 | 28,650 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 278,180,760 |
| 1091469 | Bordetella pertussis DNA [Presence] in Specimen | LOINC | TRUE |  | 0.879 | 0 |
| 3031086 | Tryptase.mature [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.878 | 0 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3042845 | Band form neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.876 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3010834 | Platelets [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.874 | 296,530 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.873 | 8,120 |
| 3023500 | Segmented neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.872 | 71,460 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.870 | 0 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.870 | 359,320 |
| 3020951 | Lymphocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.870 | 68,730 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3030345 | Segmented neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.869 | 0 |
| 3032608 | Segmented neutrophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.869 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.868 | 2,680 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.867 | 0 |
| 3014725 | Band form neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.867 | 141,640 |
| 3031201 | Segmented neutrophils [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.865 | 0 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.865 | 0 |
| 3031586 | Platelets [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.863 | 9,187,420 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3012014 | Bordetella parapertussis Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.863 | 0 |
| 3010686 | Segmented neutrophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.862 | 265,780 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3018553 | Bordetella parapertussis Ab [Presence] in Serum | LOINC | TRUE |  | 0.860 | 0 |
| 3020979 | Major crossmatch.re-crossmatch [Interpretation] | LOINC | TRUE |  | 0.860 | 0 |
| 3026397 | Monocytes+Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.859 | 40,970 |
| 3023542 | Prothrombin index in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.857 | 2,580 |
| 3037875 | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.855 | 49,960 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.855 | 0 |
| 3046126 | Bordetella parapertussis Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.854 | 0 |
| 3030960 | Fetal nuchal translucency measured by US | LOINC | TRUE |  | 0.854 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.852 | 2,660 |
| 3021855 | Mononuclear cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.851 | 4,680 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 1091122 | Band form neutrophils [Presence] in Blood | LOINC | TRUE |  | 0.850 | 0 |
| 1989444 | Band form neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.849 | 0 |
| 4015164 | Segmented neutrophil count, blood | SNOMED | TRUE |  | 0.848 | 66,330 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3045509 | PT and aPTT panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.847 | 160,480 |
| 3042424 | Monocytoid cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.846 | 17,060 |
| 40759045 | IgM.monoclonal [Presence] in Serum by Immunoelectrophoresis | LOINC | TRUE |  | 0.846 | 0 |
| 3028502 | Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.845 | 8,950 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.844 | 0 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.843 | 7,019,740 |
| 36660625 | Protein.monoclonal [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.843 | 316,850 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.840 | 368,958,620 |
| 1616298 | Platelets [#/volume] in Blood by Automated count.optical | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 0.840 | 824,550 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.836 | 72,776,170 |
| 40759042 | IgG.monoclonal [Presence] in Serum by Immunoelectrophoresis | LOINC | TRUE |  | 0.834 | 0 |
| 46237003 | Prothrombin activity [Units/volume] in Platelet poor plasma by Coagulation assay --immediately after addition of factor II depleted plasma | LOINC | TRUE | 10*3.[iU]/L | 0.832 | 0 |
| 646144 | Platelets [Measurement] in Blood | LOINC | FALSE |  | 0.826 | 0 |
| 3039827 | Platelets [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.826 | 11,552,610 |
| 3036932 | Minor crossmatch [Interpretation] | LOINC | TRUE |  | 0.825 | 0 |
| 1091858 | Prothrombin time (PT) factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE |  | 0.824 | 0 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.823 | 0 |
| 3030073 | Trypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.821 | 3,520 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.820 | 1,440 |
| 40758853 | Apolipoprotein A-I and A-II and B and C panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.819 | 1,360 |
| 4088671 | Time since previous micturition | SNOMED | TRUE |  | 0.813 | 0 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.811 | 7,810 |
| 3008257 | IgM.monoclonal [Presence] in Serum | LOINC | TRUE |  | 0.811 | 0 |
| 3005033 | Fetal Nuchal fold Thickness US | LOINC | TRUE |  | 0.809 | 160,580 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.808 | 76,920 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.806 | 0 |
| 3046299 | Protein.monoclonal [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.802 | 952,780 |
| 3013094 | Hepatic function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.802 | 275,740 |
| 3026658 | IgG.monoclonal [Presence] in Serum | LOINC | TRUE |  | 0.801 | 0 |
| 21490587 | Arterial blood temperature | LOINC | TRUE |  | 0.800 | 0 |
| 37172644 | Tryptase enzyme activity in serum | SNOMED | TRUE |  | 0.799 | 0 |
| 3023763 | Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.796 | 0 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.795 | 0 |
| 3045398 | Protein.monoclonal [Units/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.795 | 1,530 |
| 40758283 | Biotinidase panel - Serum or Plasma | LOINC | TRUE |  | 0.794 | 0 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.792 | 4,080 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.788 | 919,580 |
| 40759022 | IgA.monoclonal [Presence] in Serum by Immunoelectrophoresis | LOINC | TRUE |  | 0.788 | 0 |
| 3033000 | Neonatal bilirubin panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.787 | 43,060 |
| 3003488 | Major crossmatch [Interpretation] by Immediate spin | LOINC | TRUE |  | 0.787 | 18,646,360 |
| 3046859 | Protein.monoclonal/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.785 | 83,190 |
| 3048559 | Fetal Nuchal fold [Multiple of the median] Thickness US | LOINC | TRUE |  | 0.785 | 145,370 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.783 | 655,680 |
| 3026863 | Hepatic function 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.783 | 131,830 |
| 3044023 | Electrolytes 1998 and Venous pH panel - Serum or Plasma + Blood venous | LOINC | TRUE |  | 0.782 | 0 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 483,130 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 40759024 | IgD.monoclonal [Presence] in Serum by Immunoelectrophoresis | LOINC | TRUE |  | 0.782 | 0 |
| 3003160 | Major crossmatch [Interpretation] --post immediate spin | LOINC | TRUE |  | 0.778 | 0 |
| 40765089 | Chromosome analysis panel - Blood by G-banded | LOINC | TRUE |  | 0.777 | 9,650 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.777 | 0 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.774 | 0 |
| 46235471 | Iron panel - Serum or Plasma | LOINC | TRUE |  | 0.773 | 0 |
| 40765098 | Chromosome analysis overall interpretation Qualitative | LOINC | TRUE |  | 0.772 | 5,030 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.770 | 0 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 136,230 |
| 3039047 | Heavy metals panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 871,840 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.768 | 0 |
| 3049997 | Major crossmatch [Interpretation] --after transfusion reaction | LOINC | TRUE |  | 0.766 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.765 | 0 |
| 3001997 | Major crossmatch [Interpretation] by Prewarmed | LOINC | TRUE |  | 0.763 | 0 |
| 46236024 | Chromosome analysis basic associated observations panel - Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.758 | 0 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.757 | 9,850 |
| 3051807 | B cell crossmatch [Interpretation] | LOINC | TRUE |  | 0.753 | 49,260 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.750 | 0 |
| 3015370 | Fetal Nuchal fold Study observation US | LOINC | TRUE |  | 0.749 | 0 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.749 | 0 |
| 3038350 | Major crossmatch [Interpretation] by Electronic | LOINC | TRUE |  | 0.747 | 13,187,150 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.739 | 0 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.738 | 3,700 |
| 3001951 | Fetal Crown Rump length US | LOINC | TRUE |  | 0.725 | 160,500 |
| 3022803 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.722 | 3,062,860 |
| 645703 | Hemoglobin [Measurement] in Arterial blood | LOINC | FALSE |  | 0.717 | 0 |
| 3008803 | Fetal Nuchal fold Narrative Study observation US | LOINC | TRUE |  | 0.716 | 0 |
| 3046005 | Fetal Spine Length from T6 to L3 US | LOINC | TRUE |  | 0.716 | 0 |
| 3002155 | Fetal Femur diaphysis [Length] US | LOINC | TRUE |  | 0.706 | 0 |
| 3010441 | Fetal Femur length/Abdominal circumference derived by US | LOINC | TRUE |  | 0.703 | 0 |
| 3040332 | Fetal Nasal bone diaphysis [Length] US | LOINC | TRUE |  | 0.702 | 5,940 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.688 | 3,062,840 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.687 | 30,240,600 |
| 648264 | Glucose [Measurement] in Arterial blood | LOINC | FALSE |  | 0.687 | 0 |
| 3033254 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.681 | 13,990 |
| 3034260 | Hydrogen ion [Moles/volume] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | nmol/L | 0.678 | 0 |
| 3045156 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.678 | 3,062,850 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.672 | 10,283,980 |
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
| 2557 | -kskäynt |  |  | 14378 | 1410 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2558 | -nt | mm | mm | 16998 | 11640 | 95% | name+unit+values | 0 | [0.8, 1, 1.03, 1.1, 1.2, 1.3, 1.4, 1.6, 1.8] |  | N[4071] |  |  |  |  |  | Nuchal translucency [Length] in Fetus by US |
| 2559 | -nt |  |  | 988 | 945 | 5% | name | 100 |  |  | N[180] |  |  |  |  |  | Nuchal translucency [Length] in Fetus by US |
| 2560 | -xkoenäy |  |  | 852 | 540 | 100% | name | 100 |  |  |  |  |  |  |  |  | Crossmatch [Interpretation] in Blood |
| 2561 | ab-t | °c | °c | 4064 | 938 | 98% | name+unit+values | 0 | [36.2, 36.5, 36.7, 37, 37, 37, 37.2, 37.5, 37.9] |  |  |  |  |  | Arterial blood |  | Temperature [Temperature] in Arterial blood |
| 2562 | aika/ed.virt | h | h | 4668 | 3309 | 96% | name+unit+values | 0.04 | [2, 3, 3, 4, 4, 5, 5, 6.5, 8] |  | N[1621] |  |  |  |  |  | Time since last urination [Time] |
| 2563 | b-k-pt | mmol/l | mmol/l | 525 | 425 | 82% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.4, 4.6] | AF[3.5,4.8] AM[3.5,4.8] | N[419];A[60] |  |  |  | Blood |  | Potassium [Moles/volume] in Blood |
| 2564 | b-karyot |  |  | 686 | 612 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Chromosome analysis [Interpretation] in Blood |
| 2565 | b-lt | e9/l | e9/l | 1314 | 534 | 100% | name+unit+values | 0 | [1.93, 2.34, 2.74, 3.1, 3.51, 3.92, 4.42, 5.25, 6.61] |  | N[672];A[65];L[26];H[70] |  |  |  | Blood |  | Segmented neutrophils [#/volume] in Blood |
| 2566 | b-na-pt | mmol/l | mmol/l | 514 | 415 | 82% | name+unit+values | 0 | [133, 135, 137, 138, 139, 140, 140, 141, 142] | AF[137,144] AM[137,144] | N[354];A[128] |  |  |  | Blood |  | Sodium [Moles/volume] in Blood |
| 2567 | b-sopivuuskoenäyte |  |  | 833 | 453 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 2568 | b-sopnäyt |  |  | 2063 | 804 | 100% | name | 100 |  |  | N[293] |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 2569 | b-tnt-pt |  |  | 1523 | 1196 | 93% | name | 95.4 |  | AF[0,50] AM[0,50] | N[465];A[33];H[8] | BELOW 92% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 2570 | b-verensopivuuskoe |  |  | 2230 | 1294 | 100% | name | 100 |  |  | N[301] |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 2571 | b-verensopivuuskoenäyte |  |  | 590 | 310 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 2572 | b-xkoe | form | form | 2985 | 2561 | 1% | name+unit | 100 |  |  |  |  | B -Veren sopivuuskoe |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 2573 | b-xkoe |  |  | 379116 | 150588 | 99% | name | 100 |  |  | N[81898] |  | B -Veren sopivuuskoe |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 2574 | b.parapert |  |  | 619 | 441 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bordetella parapertussis [Presence] in Specimen |
| 2575 | gyn.notto |  |  | 1754 | 1400 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2576 | huumn.otto |  |  | 1041 | 1008 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2577 | l-nlt | % | % | 9646 | 3084 | 100% | name+unit+values | 0 | [22, 35, 44, 51, 57, 63, 69, 76, 83] | AF[41,81] AM[41,81] | N[128];A[3592] |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 2578 | l-nst | % | % | 9164 | 2985 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 5] | AF[0,5] AM[0,5] | N[125];A[761] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 2579 | li-l/yksit |  |  | 1176 | 935 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Mononuclear cells/Leukocytes in Cerebral spinal fluid |
| 2580 | nlt | % | % | 5883 | 2213 | 100% | name+unit+values | 0 | [21, 36, 45, 50.7, 55.9, 60.7, 66, 72, 80] | AF[41,81] AM[41,81] | N[7];A[1946] |  |  |  |  |  | Segmented neutrophils/100 leukocytes in Blood |
| 2581 | nst | % | % | 4683 | 1713 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 5] | AF[0,5] AM[0,5] | N[8];A[437] |  |  |  |  |  | Band form neutrophils/100 leukocytes in Blood |
| 2582 | näyt.käsit |  |  | 520 | 271 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2583 | näyte |  |  | 2563 | 468 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2584 | p-bilit |  |  | 2754 | 2034 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Bilirubin panel - Serum or Plasma |
| 2585 | p-k-pt | mmol/l | mmol/l | 530 | 309 | 100% | name+unit+values | 0 | [3.5, 3.6, 3.7, 3.8, 3.9, 4, 4.1, 4.3, 4.4] |  | A[60] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 2586 | p-na-pt | mmol/l | mmol/l | 530 | 309 | 100% | name+unit+values | 0 | [135, 137, 138, 139, 139, 140, 141, 141, 142] |  | A[99] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 2587 | p-nest-pt |  |  | 530 | 308 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Electrolytes panel - Serum or Plasma |
| 2588 | p-nest-vt |  |  | 2207 | 936 | 100% | name | 99.09 |  |  | N[453] |  |  |  | Plasma |  | Electrolytes panel - Serum or Plasma |
| 2589 | p-tnt-pt |  |  | 1476 | 1102 | 89% | name | 100 |  | AF[,50] AM[,50] |  | BELOW 97% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 2590 | p-varmtr | s | s | 1488 | 1152 | 93% | name+unit+values | 0 | [17, 18, 19, 19, 20, 20, 21, 22, 23] |  | N[948] |  |  |  | Plasma |  | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay |
| 2591 | p-varmtt | % | % | 1494 | 1154 | 93% | name+unit+values | 0 | [41, 74, 84, 92, 99, 104, 111, 119, 131] |  | N[955] |  |  |  | Plasma |  | Prothrombin time (PT) [Relative activity] in Platelet poor plasma by Coagulation assay |
| 2592 | patonäyte |  |  | 1431 | 1003 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2593 | plt | e9/l | e9/l | 3108 | 564 | 100% | name+unit+values | 0 | [172, 196, 213, 227, 243, 260, 280, 305, 350] | AF[150,360] AM[150,360] | A[412] |  |  |  |  |  | Platelets [#/volume] in Blood |
| 2594 | pt-biopankkinäyte |  |  | 609 | 604 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2595 | pt-fdg-pet |  |  | 2425 | 1831 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | PET Whole body FDG |
| 2596 | pt-fdgvpet |  |  | 735 | 432 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | PET Body FDG |
| 2597 | pt-psmapet |  |  | 509 | 411 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | PET Whole body PSMA |
| 2598 | pt-selvit |  |  | 589 | 548 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2599 | pt-syn |  |  | 947 | 594 | 100% | name | 100 |  |  | N[947] |  |  |  | Patient |  |  |
| 2600 | s-apot |  |  | 755 | 557 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Apolipoprotein panel - Serum or Plasma |
| 2601 | s-nt | mm | mm | 987 | 857 | 100% | name+unit+values | 0 | [1, 1.2, 1.3, 1.39, 1.42, 1.5, 1.6, 1.79, 1.9] |  |  |  |  |  | Serum |  | Nuchal translucency [Length] in Fetus by US |
| 2602 | s-parprot |  |  | 1578 | 288 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Monoclonal protein [Presence] in Serum or Plasma by Electrophoresis |
| 2603 | s-prkäsit |  |  | 767 | 217 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2604 | s-trypt | ug/l | ug/l | 3752 | 2416 | 91% | name+unit+values | 0.08 | [2.7, 3.5, 4.2, 4.9, 5.9, 7.6, 12, 18.5, 44.4] | AF[,13.5] AM[,13.5] MF[,13.5] MM[,13.5] | N[675];A[718];H[328] |  |  |  | Serum |  | Tryptase [Mass/volume] in Serum or Plasma |
| 2605 | sopivuuskoe,verestä |  |  | 7482 | 3351 | 100% | name | 100 |  |  |  |  |  |  |  |  | Crossmatch [Interpretation] in Blood |
| 2606 | sy-l/yksit | % | % | 683 | 518 | 65% | name+unit+values | 0 | [5, 9, 13, 19, 26, 38, 55, 77, 90] |  | A[59] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 2607 | työt |  |  | 534 | 326 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2608 | u-valvott |  |  | 1377 | 1004 | 100% | name | 100 |  |  | N[680] |  |  |  | Urine |  |  |
| 2609 | valv.notto |  |  | 535 | 271 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2610 | verensopivuuskoe,verestä |  |  | 577 | 392 | 100% | name | 100 |  |  |  |  |  |  |  |  | Crossmatch [Interpretation] in Blood |

