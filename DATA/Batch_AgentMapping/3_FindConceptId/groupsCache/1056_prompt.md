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
Here is group 1056.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 535,060 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 73,560,830 |
| 3006588 | Cancer Ag 15-3 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 1.000 | 422,700 |
| 3022914 | Cancer Ag 19-9 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 1.000 | 1,531,330 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 3,902,940 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 19,218,720 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 107,300,520 |
| 3027974 | Hepatitis B virus e Ag [Presence] in Serum | LOINC | TRUE |  | 1.000 | 238,660 |
| 1092199 | Hyaline casts [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 0 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 23,396,520 |
| 3000348 | Leukocyte esterase [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 121,712,060 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 124,044,480 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 1.000 | 125,016,930 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3051714 | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 1.000 | 1,760,430 |
| 3001850 | Coagulation factor XI activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.976 | 10,350 |
| 3002348 | Coagulation factor XII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.974 | 6,310 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.971 | 14,530 |
| 40763086 | Leukocyte esterase [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.970 | 754,820 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.969 | 8,740 |
| 3013945 | Hepatitis B virus e Ab [Presence] in Serum | LOINC | TRUE |  | 0.966 | 184,960 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.965 | 358,790 |
| 36306016 | Hyaline casts [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.964 | 78,630 |
| 42529200 | Cancer Ag 15-3 [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U] | 0.964 | 67,130 |
| 42529201 | Cancer Ag 19-9 [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U] | 0.953 | 415,740 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.952 | 3,676,940 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.951 | 38,655,570 |
| 3052648 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.FEU | LOINC | TRUE | mg/L | 0.950 | 176,770 |
| 3038575 | Hepatitis B virus e Ag [Presence] in Specimen | LOINC | TRUE |  | 0.950 | 11,740 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.948 | 2,507,330 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.948 | 124,890 |
| 3023378 | Hepatitis B virus e Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.947 | 249,570 |
| 1091414 | Leukocyte esterase [Presence] in Urine | LOINC | TRUE |  | 0.947 | 0 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.945 | 3,680,570 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.943 | 1,410 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.942 | 3,683,640 |
| 645908 | Cancer Ag 15-3 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.940 | 0 |
| 3027089 | Cancer Ag 15-3 [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 38,870 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.935 | 3,715,660 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.931 | 0 |
| 3048530 | Fibrin D-dimer DDU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.931 | 228,960 |
| 3042804 | Leukocyte esterase+Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.931 | 167,470 |
| 3032768 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE |  | 0.930 | 0 |
| 3026785 | Coagulation factor VII activity actual/normal [Molar ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.927 | 0 |
| 3043722 | Hyaline casts [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.926 | 6,848,910 |
| 3020066 | Coagulation factor XIII activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.925 | 5,040 |
| 46236251 | Leukocyte esterase [Presence] in Body fluid by Automated test strip | LOINC | TRUE |  | 0.925 | 999,210 |
| 3020472 | Cancer Ag 19-9 [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 39,160 |
| 46234929 | Hepatitis B virus e Ag [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.924 | 0 |
| 647002 | Cancer Ag 19-9 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.922 | 0 |
| 4150222 | Blood coagulation panel | SNOMED | TRUE |  | 0.921 | 520,380 |
| 3011724 | Hepatitis B virus e Ag [Presence] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE |  | 0.921 | 109,990 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 3046561 | Hyaline casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.919 | 1,335,990 |
| 3040941 | Hepatitis B virus e IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.919 | 0 |
| 3026136 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation.2 stage | LOINC | TRUE | % | 0.917 | 1,060 |
| 1469831 | Hyaline casts [#/volume] in Urine sediment by Automated count | LOINC | TRUE | 10*6/L | 0.917 | 0 |
| 3001036 | Coagulation factor VII+Coagulation factor X actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.914 | 0 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 19,578,100 |
| 646410 | Hepatitis B virus e Ag [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 3023945 | Coagulation factor V Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.913 | 0 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.912 | 3,919,530 |
| 3022509 | Hyaline casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.912 | 15,340,670 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.912 | 3,340 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 0.910 | 11,820,360 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 0.910 | 8,603,460 |
| 3033904 | Coagulation factor XI Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.910 | 0 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 596,910 |
| 3031305 | aPTT panel - Platelet poor plasma | LOINC | TRUE |  | 0.909 | 497,440 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.909 | 7,810 |
| 3036806 | Hepatitis B virus e Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.907 | 201,370 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.906 | 164,060 |
| 3030981 | Hyaline casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.905 | 813,770 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.904 | 6,760,160 |
| 3024402 | Coagulation factor VII+Acarboxy Ag activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.904 | 0 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.904 | 765,260 |
| 3013178 | Coagulation factor XIII Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.904 | 0 |
| 3028755 | Hepatitis B virus e Ag [Titer] in Serum | LOINC | TRUE | 1 | 0.903 | 2,810 |
| 3000337 | Cancer Ag 15-3 [Units/volume] in Pleural fluid | LOINC | TRUE | [arb'U]/L | 0.903 | 0 |
| 3034792 | Coagulation factor XII Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.903 | 0 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.902 | 16,525,740 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.901 | 4,841,100 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.901 | 0 |
| 3052074 | Coagulation factor VIII Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.901 | 2,770 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.901 | 130,388,900 |
| 3030424 | Coagulation factor VII Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.900 | 1,530 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.898 | 2,700 |
| 1091227 | Hyaline casts [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.897 | 0 |
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 487,440 |
| 3006109 | Coagulation factor IX activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.897 | 44,230 |
| 1616400 | Cancer Ag 15-3 [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[arb'U]/L | 0.897 | 0 |
| 3031327 | Cancer Ag 15-3 [Units/volume] in Peritoneal fluid | LOINC | TRUE | [arb'U]/L | 0.897 | 0 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.896 | 242,730 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.896 | 1,355,120 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.894 | 98,080 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.894 | 14,910 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.893 | 0 |
| 4106876 | Coagulation panel for thrombosis | SNOMED | TRUE |  | 0.891 | 0 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.890 | 2,422,920 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.890 | 1,516,890 |
| 3010726 | Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 38,510 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.889 | 10,082,680 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.888 | 0 |
| 3001448 | Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 12,220 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3045509 | PT and aPTT panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.887 | 160,480 |
| 3005897 | Protein [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.886 | 129,934,090 |
| 3023539 | Ketones [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.884 | 123,481,110 |
| 3032226 | Cancer Ag 19-9 [Units/volume] in Peritoneal fluid | LOINC | TRUE | [arb'U]/L | 0.883 | 0 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.883 | 38,093,470 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 0.882 | 38,093,470 |
| 3008116 | Ketones [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.882 | 1,444,360 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 22,960 |
| 3035118 | Cow hair+Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 8,100 |
| 3006742 | Cancer Ag 15-3 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 9,160 |
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 483,290 |
| 3052716 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.881 | 3,550 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3024552 | Cancer Ag 19-9 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.879 | 90,820 |
| 3031930 | Cancer Ag 15-3 [Units/volume] in Pericardial fluid | LOINC | TRUE | [arb'U]/L | 0.877 | 0 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.877 | 0 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.875 | 359,320 |
| 3002907 | Coagulation factor XII activated [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 0 |
| 3025483 | Cancer Ag 19-9 [Units/volume] in Pleural fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 0 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.874 | 21,201,480 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.873 | 1,504,690 |
| 42870366 | Fibrin D-dimer [Mass/volume] in Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.873 | 26,150 |
| 3003453 | Glucose [Presence] in Urine by Test strip --30 minutes post dose glucose | LOINC | TRUE |  | 0.873 | 414,910 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.873 | 4,910 |
| 3003557 | Cat dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 90,660 |
| 3030959 | Coagulation factor X activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.872 | 4,170 |
| 3000483 | Glucose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.871 | 61,133,820 |
| 3019493 | Glucose [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.871 | 8,430 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.870 | 0 |
| 46235168 | Fasting glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 40762353 | Leukocyte esterase [Presence] in Cerebral spinal fluid by Test strip | LOINC | TRUE |  | 0.870 | 0 |
| 3045501 | PT panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.868 | 1,195,980 |
| 1988325 | Hyaline-granular casts [#/area] in Urine sediment by Computer assisted method | LOINC | TRUE | /[HPF] | 0.868 | 0 |
| 40766103 | Ketones [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.868 | 0 |
| 1617235 | Cancer Ag 19-9 [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 0 |
| 3041934 | Coagulation factor XI activated [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 0 |
| 3035633 | Horse hair+Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 8,200 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.867 | 0 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.866 | 0 |
| 3044762 | Menorrhagia coagulation panel - Platelet poor plasma | LOINC | TRUE |  | 0.866 | 0 |
| 3005589 | Glucose [Presence] in Urine by Test strip --1.5 hours post dose glucose | LOINC | TRUE |  | 0.865 | 0 |
| 3035613 | Coagulation factor XIII activated [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.865 | 1,190 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.862 | 0 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.861 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 648594 | Leukocyte esterase [Measurement] in Urine | LOINC | FALSE |  | 0.861 | 0 |
| 3038383 | Fibrin D-dimer [Titer] in Platelet poor plasma | LOINC | TRUE | 1 | 0.860 | 26,440 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3020784 | Hemoglobin A2/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.857 | 751,980 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.857 | 3,715,640 |
| 3044763 | Cow epithelium+Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.856 | 0 |
| 3017617 | Epidermal Allergen Mix 1 (Cat dander+Cow dander+Dog dander+Horse dander) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.856 | 0 |
| 1988296 | Hyaline-granular casts [#/volume] in Urine sediment by Computer assisted method | LOINC | TRUE | 10*6/L | 0.854 | 0 |
| 648018 | Fibrin D-dimer [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.853 | 0 |
| 40766104 | Ketones [Presence] in Urine by Test strip --3 hours post dose glucose | LOINC | TRUE |  | 0.853 | 0 |
| 3033308 | Hyaline casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.853 | 710,990 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.852 | 1,614,860 |
| 3031973 | Hemoglobin A/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.851 | 37,940 |
| 3030830 | pH of Body fluid by Test strip | LOINC | TRUE | [pH] | 0.851 | 0 |
| 3048268 | PT and aPTT and Fibrinogen panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.851 | 0 |
| 1617375 | aPTT mixing study panel - Platelet poor plasma | LOINC | TRUE |  | 0.851 | 0 |
| 3049242 | von Willebrand panel - Platelet poor plasma | LOINC | TRUE |  | 0.851 | 2,800 |
| 40766105 | Ketones [Presence] in Urine by Test strip --4 hours post dose glucose | LOINC | TRUE |  | 0.849 | 6,950 |
| 3002957 | Hemoglobin A3/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.848 | 0 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.847 | 16,700 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.847 | 39,235,080 |
| 1001553 | PT mixing study panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.847 | 0 |
| 40762352 | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol | LOINC | TRUE | % | 0.847 | 2,545,970 |
| 3000600 | Renal tubular casts [#/area] in Urine by Light microscopy | LOINC | TRUE | /[LPF] | 0.846 | 24,490 |
| 37209010 | D-dimer FEU (fibrinogen equivalent units) mass concentration in whole blood | SNOMED | TRUE |  | 0.846 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 1616701 | Thrombin generation test panel - Platelet poor plasma | LOINC | TRUE |  | 0.845 | 0 |
| 3007339 | Hemoglobin H/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.844 | 0 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.842 | 102,610 |
| 40765129 | Hemoglobin A1c/Hemoglobin.total in Blood by JDS/JSCC protocol | LOINC | TRUE | % | 0.841 | 0 |
| 3006893 | Glucose [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.841 | 29,300 |
| 3013171 | Leukocyte esterase [Units/volume] in Urine | LOINC | TRUE |  | 0.840 | 7,897,610 |
| 43055234 | pH of Vaginal fluid by Test strip | LOINC | TRUE | [pH] | 0.836 | 0 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.835 | 827,210 |
| 1091481 | Hyaline casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.834 | 0 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 0.833 | 15,315,560 |
| 43055496 | Extrinsic coagulation factor activity 4 panel - Platelet poor plasma | LOINC | TRUE |  | 0.830 | 0 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 3029872 | Protein [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.828 | 1,383,240 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.827 | 0 |
| 4202372 | Blood coagulation panel, DIC | SNOMED | TRUE |  | 0.825 | 0 |
| 1616736 | Protein/Creatinine Qualitative in Urine by Test strip | LOINC | TRUE |  | 0.824 | 0 |
| 647683 | Hyaline casts [Measurement] in Urine sediment | LOINC | FALSE |  | 0.822 | 0 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.822 | 6,953,000 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.813 | 211,150 |
| 3036634 | Albumin [Presence] in 24 hour Urine by Electrophoresis | LOINC | TRUE |  | 0.809 | 29,280 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.808 | 0 |
| 4098200 | Urine dipstick for leukocyte esterase | SNOMED | TRUE |  | 0.808 | 16,970 |
| 3010169 | Leukocyte esterase [Enzymatic activity/volume] in Leukocytes | LOINC | TRUE |  | 0.807 | 3,140 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.802 | 3,768,370 |
| 40771046 | pH of Peritoneal fluid by Test strip | LOINC | TRUE | [pH] | 0.800 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.798 | 0 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.797 | 754,820 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.796 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.789 | 15,320 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.786 | 2,313,390 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.785 | 0 |
| 40761558 | Sulfites [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.784 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 3031674 | Blood coagulation device panel | LOINC | TRUE |  | 0.779 | 0 |
| 43055134 | VKORC1 gene c.1173C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.778 | 0 |
| 3003309 | Hemoglobin A1c/Hemoglobin.total in Blood by Electrophoresis | LOINC | TRUE | % | 0.777 | 22,940 |
| 42742303 | F5 (coagulation factor V) (eg, hereditary hypercoagulability) gene analysis, Leiden variant | CPT4 | TRUE |  | 0.775 | 1,603,720 |
| 40770969 | pH of Synovial fluid by Test strip | LOINC | TRUE | [pH] | 0.772 | 0 |
| 3038980 | VWF gene.p.Thr791Met [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.771 | 0 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.770 | 15,200 |
| 3030784 | F13A1 gene p.Val34Leu [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.767 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 36032094 | Hemoglobin A1c/Hemoglobin.total in DBS | LOINC | TRUE | % | 0.765 | 23,240 |
| 40762140 | F5 gene p.His1299Arg [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.761 | 0 |
| 3040586 | VWF gene.p.Arg854Gln [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.759 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 4101774 | Coagulation pathway screening | SNOMED | TRUE |  | 0.756 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3015816 | F5 gene p.Arg506Gln [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.752 | 21,070 |
| 4014032 | Coagulation factor assay | SNOMED | TRUE |  | 0.751 | 0 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 40481044 | Factor V Leiden screening test | SNOMED | TRUE |  | 0.750 | 0 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.748 | 82,760 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.748 | 0 |
| 37394217 | Blood coagulation test | SNOMED | TRUE |  | 0.746 | 0 |
| 4252068 | Factor V Leiden test | SNOMED | TRUE |  | 0.746 | 18,000 |
| 40758373 | HPFH-6 gene [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.743 | 0 |
| 3041106 | Extrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.743 | 11,540 |
| 1617361 | Intravascular coagulation and fibrinolysis panel | LOINC | TRUE |  | 0.739 | 0 |
| 3040425 | VWF gene p.Arg816Trp [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.738 | 0 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.736 | 83,500 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.654 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.638 | 19,566,170 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2494 | b-fv-d | form | form | 139 | 136 | 2% | name+unit | 100 |  |  |  |  | B -Hyytymistekijä V geeni, DNA-tutkimus |  | Blood | DNA test | Coagulation factor V Leiden [Presence] in Blood by Molecular genetics method |
| 2495 | b-fv-d |  |  | 8543 | 7685 | 98% | name | 100 |  |  | N[1925];A[13] | NEG <1% | B -Hyytymistekijä V geeni, DNA-tutkimus |  | Blood | DNA test | Coagulation factor V Leiden [Presence] in Blood by Molecular genetics method |
| 2496 | b-hyytymistekijävgeeni,dna-tutkimus |  |  | 227 | 199 | 100% | name | 100 |  |  | N[12] |  |  |  | Blood |  | Coagulation factor V Leiden [Presence] in Blood by Molecular genetics method |
| 2497 | d-dimer | mg/l | mg/l | 466 | 294 | 74% | name+unit+values | 0.21 | [0.16, 0.21, 0.27, 0.34, 0.42, 0.51, 0.65, 0.97, 1.6] | AF[0,0.5] AM[0,0.5] | N[266];A[161] |  |  |  |  |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 2498 | d-dimer |  |  | 165 | 140 | 26% | name | 100 |  | AF[0,0.5] AM[0,0.5] | N[27];A[6] | ABOVE 4%, BELOW 12% |  |  |  |  | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma |
| 2499 | ekgvieri |  |  | 429 | 346 | 100% | name | 100 |  |  |  |  |  |  |  |  | 12 lead EKG panel |
| 2500 | gluk-vieri |  |  | 310 | 195 | 100% | name+values | 0 | [5.1, 5.4, 5.8, 6.2, 6.7, 7.1, 8, 9, 11.3] | AF[3.5,5.5] | N[72];H[238] |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 2501 | glukvieri | mmol/l | mmol/l | 823 | 431 | 77% | name+unit+values | 0 | [5.3, 5.7, 6.1, 6.4, 6.9, 7.6, 8.6, 10.2, 12.3] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 2502 | glukvieri |  |  | 251 | 224 | 23% | name+values | 1.59 | [5.2, 5.5, 5.8, 6, 6.3, 6.8, 7.3, 8.6, 10.5] | AF[4,6] AM[4,6] | N[19];H[25] |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 2503 | hba1c-vieri | mmol/mol | mmol/mol | 111 | 65 | 100% | name+unit+values | 0 | [38, 41, 43, 48, 51, 54, 59, 64, 77] | AF[20,42] AM[20,42] | N[31];H[80] |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 2504 | hba1cvieri | % | % | 243 | 126 | 19% | name+unit+values | 0 | [5.6, 5.8, 6.1, 6.3, 6.6, 6.9, 7.4, 7.8, 8.3] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 2505 | hba1cvieri | mmol/mol | mmol/mol | 593 | 293 | 46% | name+unit+values | 0 | [38, 42, 44, 47, 50, 54, 59, 64, 72] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 2506 | hba1cvieri |  |  | 467 | 213 | 36% | name | 96.79 |  |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 2507 | hoitajiencrp | mg/l | mg/l | 394 | 318 | 49% | name+unit+values | 0.76 | [5, 6, 8, 12, 17, 27, 43, 69, 103] |  | A[258] |  |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 2508 | hoitajiencrp |  |  | 410 | 347 | 51% | name+values | 67.32 | [1.3, 2.5, 3.6, 5.2, 7, 12, 25, 55, 92] |  |  | ABOVE 3%, BELOW 63% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 2509 | hoitajienglukoosi |  |  | 173 | 153 | 100% | name+values | 0.58 | [5.3, 5.8, 6.2, 6.4, 6.9, 7.7, 8.6, 9.9, 12.8] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 2510 | hoitajienhemoglobiini-a1c | mmol/mol | mmol/mol | 124 | 116 | 17% | name+unit+values | 0.81 | [47, 51, 53, 56, 62, 66, 69, 77, 87] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 2511 | hoitajienhemoglobiini-a1c |  |  | 605 | 320 | 83% | name+values | 0 | [46, 50, 53, 56, 58, 61, 65, 70, 78] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 2512 | hoitajienhemoglobiinitutkimus |  |  | 137 | 117 | 100% | name+values | 0 | [93, 108, 118, 124, 130, 136, 140, 146, 154] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 2513 | hoitajienu-eryt-o,kemseul |  |  | 230 | 195 | 100% | name | 100 |  |  | A[103] | POS 45%, NEG 55% |  |  |  |  | Erythrocytes [Presence] in Urine by Test strip |
| 2514 | hoitajienu-gluk-o,kemseul |  |  | 234 | 197 | 100% | name | 100 |  |  | A[21] | POS 9%, NEG 91% |  |  |  |  | Glucose [Presence] in Urine by Test strip |
| 2515 | hoitajienu-kemseul |  |  | 188 | 161 | 100% | name | 100 |  |  |  |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 2516 | hoitajienu-keto-o,kemseul |  |  | 232 | 195 | 100% | name | 100 |  |  | A[25] | POS 11%, NEG 89% |  |  |  |  | Ketones [Presence] in Urine by Test strip |
| 2517 | hoitajienu-leuk-o,kemseul |  |  | 232 | 196 | 100% | name | 100 |  |  | A[95] | POS 41%, NEG 59% |  |  |  |  | Leukocyte esterase [Presence] in Urine by Test strip |
| 2518 | hoitajienu-nitr-o,kemseul |  |  | 234 | 197 | 100% | name | 100 |  |  | A[24] | POS 10%, NEG 90% |  |  |  |  | Nitrite [Presence] in Urine by Test strip |
| 2519 | hoitajienu-ph,kemseul |  |  | 220 | 187 | 100% | name+values | 0 | [5.5, 5.5, 5.5, 6, 6, 6, 6.5, 7, 7] |  |  |  |  |  |  |  | pH of Urine by Test strip |
| 2520 | hoitajienu-prot(kval) |  |  | 229 | 193 | 100% | name | 100 |  |  | A[89] | POS 39%, NEG 61% |  |  |  |  | Protein [Presence] in Urine by Test strip |
| 2521 | hoitajienu-suhti,kemseul |  |  | 219 | 185 | 100% | name+values | 3.65 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.025, 1.025] |  |  |  |  |  |  |  | Specific gravity of Urine by Test strip |
| 2522 | hyytymistekijävgeeni,dna-tutkimus |  |  | 183 | 146 | 100% | name | 100 |  |  |  |  |  |  |  |  | Coagulation factor V Leiden [Presence] in Blood or Tissue by Molecular genetics method |
| 2523 | multistix-vieri,alb |  |  | 136 | 98 | 100% | name | 100 |  |  |  | POS 37%, NEG 63% |  |  |  |  | Albumin [Presence] in Urine by Test strip |
| 2524 | multistix-vieri,eryt |  |  | 137 | 98 | 100% | name | 100 |  |  |  | POS 48%, NEG 52% |  |  |  |  | Erythrocytes [Presence] in Urine by Test strip |
| 2525 | multistix-vieri,gluk |  |  | 136 | 98 | 100% | name | 100 |  |  |  | POS 15%, NEG 85% |  |  |  |  | Glucose [Presence] in Urine by Test strip |
| 2526 | multistix-vieri,keto |  |  | 136 | 98 | 100% | name | 100 |  |  |  | POS 10%, NEG 90% |  |  |  |  | Ketones [Presence] in Urine by Test strip |
| 2527 | multistix-vieri,leuk |  |  | 137 | 98 | 100% | name | 100 |  |  |  | POS 39%, NEG 61% |  |  |  |  | Leukocyte esterase [Presence] in Urine by Test strip |
| 2528 | multistix-vieri,nitr |  |  | 137 | 98 | 100% | name | 100 |  |  |  | POS 13%, NEG 87% |  |  |  |  | Nitrite [Presence] in Urine by Test strip |
| 2529 | multistix-vieri,ph |  |  | 134 | 97 | 100% | name+values | 1.49 | [5, 5, 5, 6, 6, 6, 6, 6.5, 7] |  |  |  |  |  |  |  | pH of Urine by Test strip |
| 2530 | p-fv | % | % | 7244 | 3039 | 96% | name+unit+values | 0.04 | [44, 59, 70, 80, 90, 100, 111, 123, 140] | AF[65,140] AM[65,140] MF[65,140] MM[65,140] | N[1716];A[1556];L[886];H[275] |  | P -Hyytymistekijä V |  | Plasma |  | Coagulation factor V activity actual/normal in Platelet poor plasma |
| 2531 | p-fv |  |  | 266 | 235 | 4% | name+values | 40.98 | [69, 81, 89, 96, 101, 105, 112, 120, 134] | AF[79,139] AM[70,140] | N[14];A[46];L[7] | BELOW 5% | P -Hyytymistekijä V |  | Plasma |  | Coagulation factor V activity actual/normal in Platelet poor plasma |
| 2532 | p-fvii | % | % | 1891 | 1605 | 90% | name+unit+values | 0.16 | [48, 69, 86, 96, 104, 113, 123, 135, 151] | AF[76,170] AM[76,170] | N[379];A[300];L[157];H[29] |  | P -Hyytymistekijä VII |  | Plasma |  | Coagulation factor VII activity actual/normal in Platelet poor plasma |
| 2533 | p-fvii |  |  | 200 | 182 | 10% | name+values | 26.5 | [67, 82, 91, 98, 107, 114, 125, 138, 162] | AF[78,155] | N[8];A[21] |  | P -Hyytymistekijä VII |  | Plasma |  | Coagulation factor VII activity actual/normal in Platelet poor plasma |
| 2534 | p-fviiire | % | % | 267 | 41 | 75% | name+unit | 0.75 |  |  |  |  | P-Hyytymistekijä VIII, rekombinantti |  | Plasma |  | Coagulation factor VIII activity actual/normal in Platelet poor plasma |
| 2535 | p-fxi | % | % | 403 | 298 | 30% | name+unit+values | 0 | [49, 64, 75, 82, 90, 97, 105, 116, 141] | AF[60,120] | N[84];A[84];L[23];H[32] |  | P -Hyytymistekijä XI |  | Plasma |  | Coagulation factor XI activity actual/normal in Platelet poor plasma |
| 2536 | p-fxi |  |  | 923 | 855 | 70% | name | 98.92 |  |  | N[255];H[11] | ABOVE 1% | P -Hyytymistekijä XI |  | Plasma |  | Coagulation factor XI activity actual/normal in Platelet poor plasma |
| 2537 | p-fxii | % | % | 374 | 286 | 29% | name+unit+values | 0.27 | [39, 49, 59, 67, 76, 86, 95, 104, 120] | AF[52,142] | N[82];A[78];L[24];H[12] |  | P -Hyytymistekijä XII |  | Plasma |  | Coagulation factor XII activity actual/normal in Platelet poor plasma |
| 2538 | p-fxii |  |  | 930 | 862 | 71% | name | 98.82 |  | AF[60,150] | N[257];A[10] | BELOW 1% | P -Hyytymistekijä XII |  | Plasma |  | Coagulation factor XII activity actual/normal in Platelet poor plasma |
| 2539 | p-fxiii | % | % | 2289 | 1288 | 93% | name+unit+values | 0.13 | [47, 57, 68, 78, 90, 100, 114, 127, 142] | AF[76,156] AM[76,156] | N[516];A[418];L[449];H[24] |  | P -Hyytymistekijä XIII |  | Plasma |  | Coagulation factor XIII activity actual/normal in Platelet poor plasma |
| 2540 | p-fxiii |  |  | 178 | 163 | 7% | name+values | 24.16 | [92, 100, 108, 115, 122, 128, 133, 137, 152] | AF[64,154] | N[15];A[15] |  | P -Hyytymistekijä XIII |  | Plasma |  | Coagulation factor XIII activity actual/normal in Platelet poor plasma |
| 2541 | p-hae |  |  | 465 | 326 | 100% | name | 100 |  |  | N[24] |  |  |  | Plasma |  |  |
| 2542 | p-hyyerik |  |  | 156 | 118 | 92% | name | 100 |  |  |  |  |  |  | Plasma |  | Coagulation panel - Platelet poor plasma |
| 2543 | p-hyytymistekijäviii | % | % | 280 | 232 | 96% | name+unit+values | 0 | [101, 124, 141, 161, 183, 205, 234, 274, 328] | AF[70,160] | N[28];A[160];H[17] |  |  |  | Plasma |  | Coagulation factor VIII activity actual/normal in Platelet poor plasma |
| 2544 | p-hyytymistekijäviii(t) | % | % | 125 | 46 | 93% | name+unit | 0 |  |  | N[47];A[78] |  |  |  | Plasma |  | Coagulation factor VIII activity actual/normal in Platelet poor plasma |
| 2545 | p-hyytymistekijäviii. | % | % | 131 | 93 | 100% | name+unit+values | 0 | [107, 123, 148, 163, 186, 204, 217, 269, 367] |  | N[9];A[82] |  |  |  | Plasma |  | Coagulation factor VIII activity actual/normal in Platelet poor plasma |
| 2546 | pt-hyytek |  |  | 106 | 83 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Coagulation panel |
| 2547 | s-ca153ver | u/ml | u/ml | 231 | 222 | 97% | name+unit+values | 0 | [8, 11, 13, 15, 18, 23, 29, 55, 146] |  | A[66] |  |  |  | Serum |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 2548 | s-ca199ver | u/ml | u/ml | 427 | 408 | 88% | name+unit+values | 0 | [3, 4, 5, 6, 9, 14, 21, 42, 194] | AF[,37] | N[15];A[86] |  |  |  | Serum |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 2549 | s-eläiner | u/ml | u/ml | 220 | 218 | 63% | name+unit+values | 0 | [0.01, 0.02, 0.02, 0.03, 0.04, 0.07, 0.11, 0.32, 1.97] | AF[,0.35] AM[,0.35] MF[,0.35] | N[25];A[30];H[14] |  |  |  | Serum |  | Cat+Cow+Dog+Horse dander IgE Ab [Units/volume] in Serum |
| 2550 | s-eläiner |  |  | 129 | 113 | 37% | name+values | 52.71 | [0.01, 0.01, 0.02, 0.02, 0.02, 0.03, 0.03, 0.07, 0.23] | AF[0,0.35] | N[37] | BELOW 29% |  |  | Serum |  | Cat+Cow+Dog+Horse dander IgE Ab [Units/volume] in Serum |
| 2551 | s-hbe |  |  | 371 | 197 | 100% | name | 100 |  |  | N[80] |  |  |  | Serum |  | Hepatitis B virus e Ag [Presence] in Serum |
| 2552 | tntvieri |  |  | 185 | 146 | 89% | name | 100 |  |  |  | BELOW 86% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Blood |
| 2553 | u-hyalie | e6/l | e6/l | 15275 | 4893 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,1] AM[,1] MF[,1] | N[828];A[1403] |  |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 2554 | u-hyalie |  |  | 467 | 333 | 3% | name | 98.07 |  | AF[,1] AM[,1] | N[20];A[54] | ABOVE 10% |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 2555 | u-hyalier | e6/l | e6/l | 11470 | 4233 | 93% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.1, 0.1, 0.3, 0.6] | AF[,1] AM[,1] | N[1124];A[1014] |  |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 2556 | u-hyalier | u/field | u/field | 109 | 104 | 1% | name+unit+values | 8.26 | [0, 1, 1, 1, 1, 1, 1, 1, 2] |  |  |  |  |  | Urine |  | Hyaline casts [#/area] in Urine sediment by Microscopy |
| 2557 | u-hyalier |  |  | 816 | 595 | 7% | name+values | 30.88 | [0, 0, 0, 0, 0, 0, 0, 0, 0.3] | AF[,1] AM[,1] | N[487];A[65] |  |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 2558 | u-hyallie | e6/l | e6/l | 146 | 99 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0.1, 0.1, 0.4, 0.6, 1] | AF[0,1] AM[0,1] | N[127];A[19] |  |  |  | Urine |  | Hyaline casts [#/volume] in Urine |

