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
Here is group 1022.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3009986 | Bacteria identified in Catheter tip by Culture | LOINC | TRUE |  | 1.000 | 219,690 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 12,736,890 |
| 1761492 | Campylobacter sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 1.000 | 0 |
| 3027946 | Carbon dioxide [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 30,284,470 |
| 3021447 | Carbon dioxide [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 1,584,440 |
| 3021466 | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 17,550 |
| 3004616 | Nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 7,356,980 |
| 3037522 | Nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 280,910 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 30,240,600 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 1.000 | 28,990,570 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 38,655,570 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3012565 | Volume of 24 hour Urine | LOINC | TRUE | mL | 1.000 | 1,170,300 |
| 3024362 | Bacteria identified in Dialysis fluid by Culture | LOINC | TRUE |  | 1.000 | 0 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 4,788,950 |
| 3005629 | Inhaled oxygen flow rate | LOINC | TRUE |  | 1.000 | 172,450,490 |
| 3031569 | Natriuretic peptide B [Mass/volume] in Blood | LOINC | TRUE | ng/L | 1.000 | 11,995,540 |
| 3031219 | Potassium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 1.000 | 228,640 |
| 3031579 | Sodium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 1.000 | 229,070 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.972 | 3,649,880 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 21492989 | Influenza virus B Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.965 | 84,980 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.965 | 358,790 |
| 3020426 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.963 | 59,180 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.961 | 0 |
| 21492988 | Influenza virus A Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.958 | 42,890 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.957 | 0 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.956 | 2,410 |
| 43534059 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Rapid immunoassay | LOINC | TRUE |  | 0.951 | 1,340 |
| 3007738 | Microscopic observation [Identifier] in Breast fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.951 | 0 |
| 3004993 | Microscopic observation [Identifier] in Superficial tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.949 | 0 |
| 3040662 | Nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.947 | 3,200 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.944 | 0 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.944 | 52,460 |
| 42529408 | Campylobacter sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.943 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 3011688 | Influenza virus B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.942 | 34,030 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.942 | 0 |
| 3050002 | Nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.939 | 242,680 |
| 648025 | Respiratory syncytial virus Ag [Presence] in Nose by Rapid immunoassay | LOINC | FALSE |  | 0.938 | 0 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.938 | 0 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.936 | 0 |
| 3030988 | Plasmodium sp Ag [Presence] in Blood | LOINC | TRUE |  | 0.935 | 0 |
| 3028459 | Influenza virus A Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.935 | 19,620 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 3003007 | Microscopic observation [Identifier] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.932 | 2,520 |
| 1616369 | Campylobacter sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.931 | 0 |
| 3029103 | Nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.930 | 1,077,500 |
| 3008853 | Microscopic observation [Identifier] in Thyroid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.930 | 0 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.930 | 15,420 |
| 3032768 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE |  | 0.930 | 0 |
| 3037444 | Microscopic observation [Identifier] in Abdomen fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.929 | 0 |
| 3011960 | Natriuretic peptide B [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.929 | 6,007,880 |
| 3002971 | Nuclear Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.928 | 1,058,290 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.928 | 17,080 |
| 40771500 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.926 | 1,320 |
| 1176221 | Bacteria identified in Catheter tip by Aerobe culture | LOINC | TRUE |  | 0.926 | 0 |
| 3013978 | Campylobacter sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.924 | 670,600 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3024461 | Microorganism identified in Specimen by Culture | LOINC | TRUE |  | 0.924 | 3,642,490 |
| 3009522 | Microscopic observation [Identifier] in Parotid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.924 | 0 |
| 46236184 | Clostridium perfringens [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.923 | 0 |
| 3026389 | Candida sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.922 | 42,010 |
| 1175370 | Bacteria identified in Catheter tip by Anaerobe culture | LOINC | TRUE |  | 0.922 | 0 |
| 3006595 | Microscopic observation [Identifier] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.922 | 50,450 |
| 3021513 | Carbon dioxide [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.921 | 278,560 |
| 3029075 | Extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 0.921 | 0 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 3005444 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.920 | 459,470 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.920 | 8,740 |
| 3036321 | Microscopic observation [Identifier] in Submandibular fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.919 | 0 |
| 3014739 | Microscopic observation [Identifier] in Lung fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.919 | 0 |
| 3013290 | Carbon dioxide [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 0.918 | 14,704,950 |
| 1616989 | Carbon dioxide [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.918 | 0 |
| 3038458 | Plasmodium sp [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.918 | 0 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.918 | 14,530 |
| 3026136 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation.2 stage | LOINC | TRUE | % | 0.917 | 1,060 |
| 46236183 | Bacillus cereus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.917 | 0 |
| 3023609 | Respiratory syncytial virus Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.916 | 0 |
| 3017768 | Volume [Flow] of 24 hour Urine | LOINC | TRUE | L/(24.h) | 0.914 | 200,510 |
| 3000855 | Microscopic observation [Identifier] in Vaginal fluid by Gram stain | LOINC | TRUE |  | 0.914 | 0 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.914 | 118,510 |
| 3018358 | Nuclear Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.914 | 0 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 40770918 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.913 | 6,870 |
| 36303582 | Influenza virus B Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.912 | 0 |
| 3003740 | Influenza virus B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.911 | 165,960 |
| 3013704 | Influenza virus B Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.910 | 591,390 |
| 1761323 | Chloride [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.908 | 0 |
| 3043362 | Influenza virus B Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.908 | 41,290 |
| 3045560 | Bacteria # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.907 | 191,810 |
| 649009 | Nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 3030077 | Nuclear Ab [Titer] in Serum by Hep2 substrate | LOINC | TRUE | 1 | 0.907 | 211,240 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.906 | 0 |
| 3027315 | Oxygen [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 0.906 | 2,596,140 |
| 3012646 | Influenza virus A+B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.905 | 3,750 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.905 | 4,832,210 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.903 | 0 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.903 | 6,720,790 |
| 3002348 | Coagulation factor XII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.902 | 6,310 |
| 3024400 | Influenza virus A Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.902 | 749,210 |
| 3042756 | Influenza virus B Ag [Presence] in Bronchial specimen by Immunofluorescence | LOINC | TRUE |  | 0.902 | 0 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.901 | 0 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.901 | 7,810 |
| 3052074 | Coagulation factor VIII Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.901 | 2,770 |
| 3046524 | Influenza virus A Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.901 | 59,320 |
| 36304759 | Respiratory syncytial virus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.901 | 0 |
| 3002523 | Influenza virus A Ag [Presence] in Specimen | LOINC | TRUE |  | 0.900 | 48,790 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.900 | 0 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 0.899 | 85,160 |
| 3024940 | Influenza virus B Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.899 | 12,680 |
| 36304868 | Influenza virus A Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.899 | 0 |
| 3043038 | Influenza virus B Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.899 | 0 |
| 3003927 | Nuclear Ab [Titer] in Synovial fluid | LOINC | TRUE | 1 | 0.898 | 0 |
| 3006109 | Coagulation factor IX activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.897 | 44,230 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 3023024 | Carbon dioxide [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.895 | 1,363,370 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.895 | 1,859,200 |
| 3046647 | Bacteria # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.895 | 119,400 |
| 3001850 | Coagulation factor XI activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.894 | 10,350 |
| 1175680 | Candida auris [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.894 | 0 |
| 3017683 | Nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.894 | 2,700 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 44816700 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay --immediately after 1:1 addition of normal plasma | LOINC | TRUE | % | 0.893 | 0 |
| 3007696 | Carbon dioxide [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.893 | 149,390 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3023764 | Bacteria identified in Specimen by Respiratory culture | LOINC | TRUE |  | 0.892 | 1,460,670 |
| 3026784 | Influenza virus A Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.891 | 14,930 |
| 44816701 | von Willebrand factor (vWf).activity actual/normal in Control Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.891 | 0 |
| 3045058 | Bacteria # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 149,150 |
| 3043867 | Bacteria # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 42869601 | Oxygen saturation [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.890 | 0 |
| 40763091 | Bacteria identified in Peritoneal dialysis fluid by Culture | LOINC | TRUE |  | 0.890 | 6,480 |
| 3040595 | Microscopic observation [Identifier] in Vaginal fluid by Cyto stain.thin prep | LOINC | TRUE |  | 0.889 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.889 | 534,400 |
| 1616654 | Oxygen [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.888 | 0 |
| 3044420 | Bacteria # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.888 | 0 |
| 36303984 | Clostridium botulinum [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.888 | 0 |
| 3038071 | Oxygen [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.888 | 416,130 |
| 3046253 | Influenza virus B Ag [Presence] in Nose by Immunoassay | LOINC | TRUE |  | 0.887 | 10,920 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.887 | 55,160 |
| 40762162 | Nuclear Ab [Presence] in Serum by Hep2 substrate | LOINC | TRUE |  | 0.887 | 76,260 |
| 3003932 | Carbon dioxide [Partial pressure] in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.884 | 103,860 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.884 | 60,350 |
| 1091323 | Fungus identified in Catheter tip by Culture | LOINC | TRUE |  | 0.884 | 0 |
| 1617445 | Oxygen content in Central venous blood | LOINC | TRUE | mol/L | 0.884 | 0 |
| 43054998 | Influenza virus A+B Ag [Presence] in Nose by Rapid immunoassay | LOINC | TRUE |  | 0.884 | 4,370 |
| 3018904 | Nuclear Ab [Titer] in Pleural fluid | LOINC | TRUE | 1 | 0.883 | 0 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.882 | 1,178,870 |
| 3034773 | Microscopic observation [Identifier] in Vaginal fluid by Non-gynecological cytology method | LOINC | TRUE |  | 0.881 | 0 |
| 3012236 | Microscopic observation [Identifier] in Specimen by Wet preparation | LOINC | TRUE |  | 0.881 | 175,490 |
| 3025472 | Microscopic observation [Identifier] in Body fluid by Wet preparation | LOINC | TRUE |  | 0.881 | 0 |
| 3047225 | Influenza virus A Ag [Presence] in Nose by Immunoassay | LOINC | TRUE |  | 0.880 | 10,200 |
| 1091465 | Bacteria # 2 identified in Catheter tip by Aerobe culture | LOINC | TRUE |  | 0.880 | 0 |
| 46236091 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.878 | 0 |
| 3013293 | Extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.877 | 76,040 |
| 40760960 | Microscopic observation [Identifier] in Urethra by Wet preparation | LOINC | TRUE |  | 0.876 | 0 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.876 | 78,560 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 1091909 | Bacteria # 2 identified in Catheter tip by Anaerobe culture | LOINC | TRUE |  | 0.875 | 0 |
| 3052295 | Natriuretic peptide B [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.875 | 23,020 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.874 | 3,940 |
| 3034171 | Yeast [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.873 | 2,560,900 |
| 3019907 | Respiratory syncytial virus Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.871 | 0 |
| 21490848 | Carbon dioxide [Partial pressure] in Pulmonary artery | LOINC | TRUE |  | 0.869 | 0 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.869 | 24,690 |
| 3036035 | von Willebrand factor (vWf) Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.869 | 49,160 |
| 3035870 | Volume of 24 hour Specimen | LOINC | TRUE | mL | 0.868 | 18,700 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 1091623 | Bacteria # 3 identified in Catheter tip by Anaerobe culture | LOINC | TRUE |  | 0.866 | 0 |
| 1092431 | Bacteria # 3 identified in Catheter tip by Aerobe culture | LOINC | TRUE |  | 0.866 | 0 |
| 3017835 | Volume of 4 hour Urine | LOINC | TRUE | mL | 0.866 | 0 |
| 3003396 | Base excess in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.866 | 25,185,360 |
| 3011339 | Nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 7,730 |
| 43055555 | Base excess.100% oxygenated [Moles/volume] standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.865 | 1,380 |
| 43055557 | Base excess.100% oxygenated [Moles/volume] standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.864 | 0 |
| 3038738 | Fungus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.863 | 27,900 |
| 3028626 | Oxygen [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.861 | 682,270 |
| 21492987 | Influenza virus A and B Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.860 | 1,550 |
| 3026434 | Volume of 12 hour Urine | LOINC | TRUE | mL | 0.859 | 0 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.857 | 2,160 |
| 3013960 | Nuclear Ab [Presence] in Synovial fluid | LOINC | TRUE |  | 0.857 | 0 |
| 3002118 | Nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.856 | 20,650 |
| 3006598 | pH of Arterial cord blood | LOINC | TRUE | [pH] | 0.855 | 1,096,240 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.855 | 0 |
| 1469953 | von Willebrand factor activity.ristocetin cofactor (GPIbR) actual/normal in Platelet poor plasma by Turbidimetry | LOINC | TRUE | % | 0.854 | 0 |
| 3012167 | Candida sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 3012568 | Campylobacter sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.853 | 3,440 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.853 | 1,125,480 |
| 3004559 | Base deficit in Venous blood | LOINC | TRUE | mmol/L | 0.853 | 232,970 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3032065 | Neuronal nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.852 | 2,420 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3021421 | Base excess standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.851 | 142,410 |
| 3021706 | Oxygen [Partial pressure] in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.850 | 151,370 |
| 1259757 | Campylobacter and Salmonella and Shigella sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.850 | 0 |
| 3039364 | Plasmodium sp lactate dehydrogenase [Presence] in Blood | LOINC | TRUE |  | 0.849 | 0 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.849 | 394,272,380 |
| 3018465 | Oxygen saturation in Mixed venous blood | LOINC | TRUE |  | 0.849 | 2,218,670 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.848 | 4,817,960 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.847 | 29,610 |
| 3029847 | von Willebrand factor (vWf).collagen binding activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.847 | 4,520 |
| 3032663 | Fractional oxyhemoglobin in Mixed venous blood | LOINC | TRUE | % | 0.847 | 97,900 |
| 36304847 | Helicobacter pylori [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.846 | 0 |
| 3027480 | Carbon dioxide [Partial pressure] in Body fluid | LOINC | TRUE | mm[Hg] | 0.846 | 1,440 |
| 1091758 | Aeromonas sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.846 | 0 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.845 | 3,880,820 |
| 4141684 | Delivered oxygen flow rate | SNOMED | TRUE |  | 0.845 | 20,019,860 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.844 | 0 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.844 | 0 |
| 1469998 | Natriuretic peptide B [Mass/volume] adjusted for eGFR in Serum or Plasma | LOINC | TRUE | ng/L | 0.843 | 0 |
| 3042353 | Volume of 72 hour Urine | LOINC | TRUE | mL | 0.842 | 0 |
| 1616373 | Oxygen saturation in Central venous blood | LOINC | TRUE | % | 0.842 | 0 |
| 3047455 | Cryptococcus neoformans [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.842 | 0 |
| 3013430 | Campylobacter sp identified in Body fluid by Organism specific culture | LOINC | TRUE |  | 0.841 | 0 |
| 3047319 | Plasmodium sp Ag [Presence] in Blood by Immunoassay | LOINC | TRUE |  | 0.841 | 0 |
| 3034037 | Hematocrit [Volume Fraction] of Mixed venous blood by calculation | LOINC | TRUE | % | 0.841 | 2,510 |
| 3041290 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.839 | 404,140 |
| 3045156 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.838 | 3,062,850 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.838 | 544,310 |
| 3022345 | Volume of 8 hour Urine | LOINC | TRUE | mL | 0.837 | 0 |
| 36661369 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.836 | 0 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.836 | 359,320 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.835 | 350,670 |
| 37175121 | PO2 (partial pressure of oxygen) in arterial blood | SNOMED | TRUE |  | 0.835 | 0 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.834 | 156,950 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.833 | 2,069,150 |
| 21492393 | Bacteria identified in Implanted device by Culture | LOINC | TRUE |  | 0.833 | 0 |
| 3039153 | Plasmodium sp Ag [Identifier] in Blood | LOINC | TRUE |  | 0.833 | 1,200 |
| 3027190 | Salmonella enteritidis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.832 | 0 |
| 1175982 | Bacteria identified in Peritoneal dialysis fluid by Aerobe culture | LOINC | TRUE |  | 0.832 | 0 |
| 1616855 | Fractional oxyhemoglobin in Central venous blood | LOINC | TRUE | % | 0.831 | 0 |
| 3006284 | Serpulina hyodysenteria [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.831 | 0 |
| 3029187 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.830 | 2,860,760 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.830 | 127,870 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.829 | 16,821,960 |
| 3002142 | Oxygen [Partial pressure] in Gas | LOINC | TRUE | mm[Hg] | 0.829 | 0 |
| 40759269 | Smith extractable nuclear Ab and Ribonucleoprotein extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 0.828 | 0 |
| 42870364 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ng/L | 0.827 | 4,964,660 |
| 3025633 | Candida sp identified in Saliva (oral fluid) by Organism specific culture | LOINC | TRUE |  | 0.826 | 0 |
| 1616922 | Base excess in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.825 | 0 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.825 | 13,580 |
| 3023548 | Base deficit in Arterial blood | LOINC | TRUE | mmol/L | 0.825 | 3,191,980 |
| 3034456 | Yeast [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.824 | 14,660 |
| 646953 | Natriuretic peptide B [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.824 | 0 |
| 3006035 | Mycobacterium sp identified in Dialysis fluid by Organism specific culture | LOINC | TRUE |  | 0.824 | 0 |
| 3020381 | Volume of 2 hour Urine | LOINC | TRUE | mL | 0.824 | 0 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.823 | 32,190 |
| 3965594 | SARS-CoV-2 Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.823 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.823 | 0 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.823 | 34,820 |
| 3025817 | Bicarbonate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.822 | 275,350 |
| 3014553 | Volume of 10 hour Urine | LOINC | TRUE | mL | 0.821 | 0 |
| 3035140 | Volume of 24 hour Stool | LOINC | TRUE | mL | 0.821 | 0 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.820 | 0 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.819 | 1,240,060 |
| 3010991 | Clostridioides difficile [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.818 | 0 |
| 40767502 | Oxygen content in Mixed venous blood by calculation | LOINC | TRUE | % | 0.818 | 0 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.817 | 7,525,580 |
| 3025762 | Mycobacterium avium ss paratuberculosis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.816 | 0 |
| 3021002 | Oxygen [Partial pressure] in Inhaled gas | LOINC | TRUE | mm[Hg] | 0.816 | 0 |
| 44806434 | pH of umbilical cord arterial blood | SNOMED | TRUE |  | 0.815 | 0 |
| 1761571 | Yeast and Candida sp identification panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.815 | 0 |
| 3023001 | Base excess in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.814 | 275,340 |
| 3041392 | Hydrogen ion [Moles/volume] in Mixed venous blood | LOINC | TRUE | nmol/L | 0.813 | 0 |
| 3052926 | Gene mutations tested for [#] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.812 | 2,220 |
| 1617684 | Cryptococcus sp [Presence] in Isolate by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |
| 3007435 | Base excess in Venous cord blood by calculation | LOINC | TRUE | mmol/L | 0.811 | 114,250 |
| 3020716 | Inhaled oxygen concentration | LOINC | TRUE |  | 0.808 | 527,455,540 |
| 3019631 | Plasmodium sp identified in Blood by Thick film | LOINC | TRUE |  | 0.806 | 3,400 |
| 3029742 | Clostridium botulinum [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.805 | 0 |
| 43055554 | Base excess.100% oxygenated [Moles/volume] standard in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.804 | 0 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 0.804 | 49,285,820 |
| 1176189 | Extractable nuclear antigen Ab.IgG panel - Serum | LOINC | TRUE |  | 0.803 | 0 |
| 3050655 | Plasmodium sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.803 | 0 |
| 1092194 | Hemoglobin [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.802 | 0 |
| 1761753 | Glucose [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.800 | 0 |
| 3004446 | Plasmodium sp identified in Blood by Light microscopy | LOINC | TRUE |  | 0.798 | 6,780 |
| 3005135 | Extractable nuclear Ab identified in Serum | LOINC | TRUE |  | 0.797 | 2,440 |
| 3043496 | Extractable nuclear Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.797 | 0 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.797 | 1,080,290 |
| 4030916 | Base excess | SNOMED | TRUE |  | 0.796 | 0 |
| 1175346 | Bacteria identified in Peritoneal dialysis fluid by Anaerobe culture | LOINC | TRUE |  | 0.796 | 0 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 0.795 | 598,290 |
| 648637 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.794 | 0 |
| 3004959 | Base excess in Arterial cord blood by calculation | LOINC | TRUE | mmol/L | 0.794 | 378,200 |
| 3029435 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.793 | 1,930 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.791 | 1,537,530 |
| 3012501 | Base excess in Blood by calculation | LOINC | TRUE | mmol/L | 0.791 | 2,510,070 |
| 3966798 | Plasmodium sp DNA [Presence] in Blood by NAA with non-probe detection | LOINC | TRUE |  | 0.791 | 0 |
| 3002978 | Plasmodium sp identified in Blood by Thin film | LOINC | TRUE |  | 0.790 | 0 |
| 3036449 | Gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.790 | 19,240 |
| 3036940 | DNA ploidy [Interpretation] in Specimen by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.790 | 0 |
| 646451 | Extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.788 | 0 |
| 1469712 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ng/L | 0.786 | 0 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.784 | 117,310 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.779 | 3,403,090 |
| 646971 | Smith extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.779 | 0 |
| 3015522 | RNA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.776 | 12,720 |
| 36305689 | Fungus identified in Peritoneal dialysis fluid by Culture | LOINC | TRUE |  | 0.775 | 1,430 |
| 649445 | Total score Reported.MNA-SF | LOINC | FALSE |  | 0.773 | 0 |
| 44782836 | Delivered oxygen flow rate to non ventilated lung | SNOMED | TRUE |  | 0.771 | 0 |
| 619477 | MNA - Mini Nutritional Assessment | SNOMED | TRUE |  | 0.765 | 0 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.763 | 3,062,840 |
| 3004761 | Bacteria identified in Water by Culture | LOINC | TRUE |  | 0.761 | 0 |
| 44816924 | MPL gene mutations tested for in Bone marrow by Molecular genetics method Nominal | LOINC | TRUE |  | 0.759 | 0 |
| 4064992 | Respiratory flow rate | SNOMED | TRUE |  | 0.758 | 0 |
| 3020213 | Oxygen gas flow setting Oxymiser | LOINC | TRUE |  | 0.756 | 10,080 |
| 1469660 | pH of Arterial cord blood by calculation adjusted to eucapnic level | LOINC | TRUE | [pH] | 0.753 | 0 |
| 3019766 | DNA ploidy [Identifier] in Specimen by Flow cytometry (FC) Nominal | LOINC | TRUE |  | 0.753 | 0 |
| 1259855 | MET gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.747 | 0 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.744 | 409,190 |
| 645117 | Mini nutritional assessment - short form 3 months Reported.MNA-SF | LOINC | FALSE |  | 0.742 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.742 | 682,320 |
| 3014080 | Oxygen gas flow Oxygen delivery system | LOINC | TRUE |  | 0.739 | 16,422,080 |
| 1259680 | KIT gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.736 | 0 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.735 | 0 |
| 3036840 | RET gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.726 | 0 |
| 3044243 | Oxygen gas flow Oxygen delivery system --resting | LOINC | TRUE |  | 0.725 | 0 |
| 3030834 | Platelet genotype [Identifier] in Blood | LOINC | TRUE |  | 0.725 | 0 |
| 3000390 | OTC gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.717 | 0 |
| 3012132 | WT1 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.716 | 0 |
| 645338 | Gene mutations present/reference genome sequence in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.716 | 0 |
| 3001939 | NB gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.716 | 0 |
| 40762491 | RNA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.716 | 0 |
| 645316 | NGR1 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | FALSE |  | 0.714 | 0 |
| 3039618 | Terminal deoxyribonucleotidyl transferase cells/cells in Tissue by Flow cytometry (FC) | LOINC | TRUE | % | 0.712 | 0 |
| 3039184 | HRAS gene mutations found [Identifier] in Bone marrow by Molecular genetics method Nominal | LOINC | TRUE |  | 0.709 | 0 |
| 646344 | Bone marrow failure multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.708 | 0 |
| 507530 | Dietetic Intervention for Adult Undernutrition TOM (Therapy Outcome Measure) participation score | SNOMED | TRUE |  | 0.706 | 0 |
| 4089495 | Extracorporeal gas exchange flow rate | SNOMED | TRUE |  | 0.705 | 0 |
| 3012528 | Ribosomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.705 | 190,160 |
| 1762074 | Marburg virus RNA [Presence] in Blood by NAA with non-probe detection | LOINC | TRUE |  | 0.703 | 0 |
| 1002161 | Monotypic plasma cell DNA ploidy [Type] in Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.702 | 0 |
| 3025907 | HIV 1 RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.700 | 8,930 |
| 3008075 | Hepatitis C virus RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.698 | 765,570 |
| 645294 | Usutu virus RNA [Presence] in Blood by NAA with probe detection | LOINC | FALSE |  | 0.695 | 0 |
| 36203192 | HIV 1+2 RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.695 | 6,200 |
| 3004540 | DNA index in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.694 | 0 |
| 3040877 | MLL gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.694 | 0 |
| 40757578 | FLT3 gene targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.694 | 1,840 |
| 646598 | Rubella virus RNA [Presence] in Blood by NAA with probe detection | LOINC | FALSE |  | 0.693 | 0 |
| 3031442 | DNA index in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.693 | 0 |
| 3013769 | Border disease virus RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.692 | 0 |
| 3000022 | Inhaled oxygen mechanism Dose | LOINC | TRUE |  | 0.690 | 36,200 |
| 21494669 | JAK2 gene exon 12 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.687 | 18,000 |
| 40763629 | HC gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.687 | 7,310 |
| 21494671 | JAK2 gene exon 14 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.686 | 0 |
| 37477084 | Rapid Eating Assessment for Participants - Shortened Version score | SNOMED | FALSE |  | 0.683 | 0 |
| 3040176 | Placer DNA analysis test identifier [Identifier] | LOINC | TRUE |  | 0.676 | 0 |
| 3052061 | Genechip ID [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.676 | 0 |
| 507759 | Dietetic Intervention for Adult Undernutrition TOM (Therapy Outcome Measure) impairment score | SNOMED | TRUE |  | 0.676 | 0 |
| 1001761 | Monotypic plasma cell DNA index in Bone marrow by Flow cytometry (FC) | LOINC | TRUE | 1 | 0.675 | 0 |
| 37019889 | MET gene copy number/nucleus in Blood or Tissue by FISH | LOINC | TRUE | 1 | 0.673 | 0 |
| 3025939 | Karyotype [Identifier] in Blood or Tissue Nominal | LOINC | TRUE |  | 0.671 | 40,950 |
| 1450894 | Mini-Addenbrooke's Cognitive Examination total score | SNOMED | TRUE |  | 0.668 | 0 |
| 37208878 | SNAQ - Simplified Nutritional Appetite Questionnaire | SNOMED | TRUE |  | 0.668 | 0 |
| 1001709 | MDM2 gene copy number/nucleus in Tissue by FISH | LOINC | TRUE | 1 | 0.666 | 0 |
| 40758327 | Zygosity [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.666 | 0 |
| 507531 | Dietetic Intervention for Adult Undernutrition TOM (Therapy Outcome Measure) wellbeing score | SNOMED | TRUE |  | 0.666 | 0 |
| 1073431 | Malnutrition Screening Tool | SNOMED | TRUE |  | 0.664 | 0 |
| 3052324 | Genechip manufacturer ID [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.663 | 0 |
| 3051038 | Chromosome [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.661 | 20,870 |
| 3965092 | Nannizzia gypsea DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.655 | 0 |
| 3029427 | Karyotype [Identifier] in Blood or Tissue Narrative | LOINC | TRUE |  | 0.655 | 5,050 |
| 3042217 | Filler DNA analysis test identifier [Identifier] | LOINC | TRUE |  | 0.653 | 0 |
| 3015789 | Blood group antigens present [Identifier] in Blood | LOINC | TRUE |  | 0.652 | 3,460 |
| 43055123 | DNA double strand [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.647 | 11,070 |
| 46236023 | DNA analysis discrete sequence variation basic associated observations panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.642 | 0 |
| 709832 | Comparative DNA analysis using multiple selected single-nucleotide polymorphisms (SNPs), urine and buccal DNA, for specimen identity verification | CPT4 | TRUE |  | 0.632 | 0 |
| 1259968 | Dyserythropoietic anemia multigene analysis in Specimen by Sequencing | LOINC | TRUE |  | 0.623 | 0 |
| 3012915 | Genetic screen in Specimen by Molecular genetics method Narrative | LOINC | TRUE |  | 0.622 | 27,610 |
| 3031183 | DNA index 3 in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.622 | 0 |
| 40763308 | DNA index 4 in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.619 | 0 |
| 3965940 | Nannizzia incurvata DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.619 | 0 |
| 3030078 | Cell type in Specimen | LOINC | TRUE |  | 0.583 | 51,930 |
| 40769406 | Specimen type | LOINC | TRUE |  | 0.568 | 2,876,440 |
| 4327737 | Touch preparation of specimen | SNOMED | TRUE |  | 0.563 | 0 |
| 3024853 | Stain method [Type] in Specimen | LOINC | TRUE |  | 0.558 | 1,510 |
| 36660247 | Specimen Processing comment | LOINC | TRUE |  | 0.557 | 5,360 |
| 3003891 | Specimen preparation [Type] | LOINC | TRUE |  | 0.548 | 92,200 |
| 3042242 | Collection method - Specimen | LOINC | TRUE |  | 0.539 | 66,180 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 953 | -c19agvt |  |  | 298 | 214 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory specimen by Rapid immunoassay |
| 954 | -cand-vi |  |  | 285 | 184 | 100% | name | 100 |  |  | A[32] | POS 9%, NEG 27% |  |  |  | Culture | Candida sp [Presence] in Specimen by Organism specific culture |
| 955 | -inaagvt |  |  | 297 | 213 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Influenza virus A Ag [Presence] in Respiratory specimen by Rapid immunoassay |
| 956 | -inbagvt |  |  | 297 | 213 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Influenza virus B Ag [Presence] in Respiratory specimen by Rapid immunoassay |
| 957 | -ircagvt |  |  | 300 | 214 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) and Influenza virus A and B and Respiratory syncytial virus Ag panel - Respiratory specimen by Rapid immunoassay |
| 958 | -kat-vi |  |  | 205 | 163 | 100% | name | 100 |  |  | A[45] |  |  |  |  | Culture | Bacteria identified in Catheter tip by Culture |
| 959 | -rsvagvt |  |  | 297 | 213 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory syncytial virus Ag [Presence] in Respiratory specimen by Rapid immunoassay |
| 960 | ab-be-vt |  |  | 214 | 139 | 83% | name+values | 0.47 | [-4.7, -3, -1.9, -1.2, -0.6, -0.1, 0.5, 1.6, 3.7] |  | A[77] |  |  |  | Arterial blood |  | Base excess [Moles/volume] in Arterial blood |
| 961 | ab-pco2-vt |  |  | 175 | 111 | 66% | name+values | 1.14 | [3.63, 4, 4.3, 4.56, 4.79, 4.97, 5.22, 5.51, 6.42] |  | A[82] |  |  |  | Arterial blood |  | Carbon dioxide [Partial pressure] in Arterial blood |
| 962 | ab-ph-vt |  |  | 266 | 160 | 100% | name+values | 0 | [7.356, 7.392, 7.413, 7.424, 7.434, 7.444, 7.453, 7.47, 7.502] |  | A[102] |  |  |  | Arterial blood |  | pH of Arterial blood |
| 963 | ab-po2-vt |  |  | 184 | 119 | 66% | name+values | 1.09 | [6.37, 7.08, 8, 8.6, 9.64, 10.43, 11.11, 12.3, 13.91] |  | A[121] |  |  |  | Arterial blood |  | Oxygen [Partial pressure] in Arterial blood |
| 964 | b-bnp-v |  |  | 126 | 66 | 100% | name+values | 2.38 | [27.5, 63.5, 113, 276, 389, 537, 801, 932, 1860] |  | A[88] |  |  |  | Blood | Free or unconjugated | Natriuretic peptide B [Mass/volume] in Blood |
| 965 | b-dnabpg |  |  | 104 | 88 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | DNA [Identifier] in Blood |
| 966 | b-malarv |  |  | 130 | 57 | 100% | name | 100 |  |  |  | NEG 84% |  |  | Blood |  | Plasmodium sp [Presence] in Blood |
| 967 | b-na-pt | mmol/l | mmol/l | 514 | 415 | 82% | name+unit+values | 0 | [133, 135, 137, 138, 139, 140, 140, 141, 142] | AF[137,144] AM[137,144] | N[354];A[128] |  |  |  | Blood |  | Sodium [Moles/volume] in Blood |
| 968 | b-na-pt |  |  | 113 | 93 | 18% | name+values | 0.88 | [133, 136, 137, 138, 138, 139, 140, 141, 142] | AF[137,144] | N[82] |  |  |  | Blood |  | Sodium [Moles/volume] in Blood |
| 969 | b-na-v | mmol/l | mmol/l | 130 | 95 | 100% | name+unit+values | 0 | [128, 131, 132, 134, 135, 136, 137, 138, 140] |  | A[81] |  |  |  | Blood | Free or unconjugated | Sodium [Moles/volume] in Blood |
| 970 | b-rna.kt |  |  | 165 | 136 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | RNA [Presence] in Blood |
| 971 | b-tni-v |  |  | 272 | 161 | 100% | name | 85.66 |  |  | A[7] | BELOW 86% |  |  | Blood | Free or unconjugated | Troponin I.cardiac [Mass/volume] in Blood |
| 972 | b-tnt-hy |  |  | 351 | 282 | 87% | name | 100 |  |  |  | NEG 2%, BELOW 92% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 973 | b-tnt-o-p |  |  | 203 | 159 | 100% | name | 97.04 |  | AF[0,2000] AM[0,2000] |  | NEG 12%, BELOW 70% |  |  | Blood | Upright (standing) | Troponin T.cardiac [Mass/volume] in Blood |
| 974 | b-tnt-oho |  |  | 212 | 148 | 100% | name | 84.91 |  |  |  | BELOW 69% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 975 | b-tnt-os |  |  | 141 | 86 | 100% | name | 86.52 |  |  |  | BELOW 79% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 976 | b-tnt-ospkl |  |  | 139 | 96 | 100% | name | 84.17 |  |  |  | BELOW 80% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 977 | b-tnt-pt | ng/l | ng/l | 110 | 75 | 7% | name+unit+values | 0 | [42, 44, 45, 51, 58, 70, 86, 114, 239] | AF[0,50] AM[0,50] | N[17];A[69] |  |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 978 | b-tnt-pt |  |  | 1523 | 1196 | 93% | name | 95.4 |  | AF[0,50] AM[0,50] | N[465];A[33];H[8] | BELOW 92% |  |  | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 979 | bm-dnamut |  |  | 120 | 100 | 78% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Gene mutations tested for in Bone marrow |
| 980 | d-baktvi |  |  | 120 | 107 | 100% | name | 100 |  |  |  |  |  | Bakteeri, viljely; -Bakteeri, viljely; Bakteeri, viljely suonikanyylista; Bakteeri, viljely peritoneaalidialyysinesteestä |  |  | Bacteria identified in Dialysis fluid by Culture |
| 981 | dna-läh |  |  | 273 | 268 | 100% | name | 100 |  |  |  |  |  |  |  |  | DNA analysis in Specimen |
| 982 | dnauut1 |  |  | 166 | 165 | 100% | name | 100 |  |  |  |  |  |  |  |  | DNA extraction in Specimen |
| 983 | du-tilav | ml | ml | 3559 | 1921 | 89% | name+unit+values | 0.93 | [800, 1150, 1400, 1650, 1900, 2150, 2400, 2700, 3150] |  |  |  |  |  | 24-hour urine |  | Volume of 24 hour Urine |
| 984 | du-tilav |  |  | 462 | 335 | 11% | name+values | 22.08 | [1150, 1400, 1620, 1810, 2010, 2200, 2400, 2720, 3500] |  |  |  |  |  | 24-hour urine |  | Volume of 24 hour Urine |
| 985 | f-aurvi |  |  | 120 | 117 | 100% | name | 100 |  |  |  |  |  |  | Feces |  | Staphylococcus aureus [Presence] in Stool by Organism specific culture |
| 986 | f-bacevi |  |  | 118 | 115 | 100% | name | 100 |  |  |  |  |  |  | Feces |  | Bacillus cereus [Presence] in Stool by Organism specific culture |
| 987 | f-camp-vi |  |  | 167 | 145 | 100% | name | 100 |  |  |  |  |  |  | Feces | Culture | Campylobacter sp [Presence] in Stool by Organism specific culture |
| 988 | f-cereuvi |  |  | 206 | 152 | 100% | name | 100 |  |  |  |  |  |  | Feces |  | Bacillus cereus [Presence] in Stool by Organism specific culture |
| 989 | f-clpevi |  |  | 118 | 115 | 100% | name | 100 |  |  | A[12] |  |  |  | Feces |  | Clostridium perfringens [Presence] in Stool by Organism specific culture |
| 990 | fl-natiivi |  |  | 146 | 133 | 100% | name | 100 |  |  |  |  |  |  | Vaginal discharge |  | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation |
| 991 | mb-k-veka | mmol/l | mmol/l | 2503 | 51 | 96% | name+unit | 0 |  |  |  |  |  |  |  |  | Potassium [Moles/volume] in Mixed venous blood |
| 992 | mb-k-veka |  |  | 109 | 31 | 4% | name | 100 |  |  |  |  |  |  |  |  | Potassium [Moles/volume] in Mixed venous blood |
| 993 | mb-na-veka | mmol/l | mmol/l | 2502 | 51 | 96% | name+unit | 0 |  |  |  |  |  |  |  |  | Sodium [Moles/volume] in Mixed venous blood |
| 994 | mb-na-veka |  |  | 108 | 30 | 4% | name | 100 |  |  |  |  |  |  |  |  | Sodium [Moles/volume] in Mixed venous blood |
| 995 | mb-o2-vol | % | % | 375 | 151 | 100% | name+unit+values | 0 | [5.5, 7, 8.2, 8.8, 9.4, 10, 10.7, 11.3, 12.3] |  | N[338] |  |  |  |  |  | Oxygen [Volume Fraction] in Mixed venous blood |
| 996 | mna-lyhyt |  |  | 116 | 82 | 100% | name | 75 |  |  |  |  |  |  |  |  | Mini Nutritional Assessment short form total score |
| 997 | o2-virt |  |  | 324 | 255 | 67% | name+values | 48.77 | [0, 0, 0, 1, 1.5, 2, 3, 4, 8] |  |  |  |  |  |  |  | Inhaled oxygen flow rate |
| 998 | p-f8paiv | % | % | 216 | 61 | 95% | name+unit+values | 1.39 | [40, 76, 101, 114, 129, 143, 158, 199, 246] |  | A[121] |  |  |  | Plasma |  | Coagulation factor VIII activity actual/normal in Platelet poor plasma |
| 999 | p-na-pa | mmol/l | mmol/l | 200 | 168 | 100% | name+unit+values | 0 | [136, 138, 140, 141, 142, 142, 143, 144, 145] | AF[137,144] AM[137,144] | L[27];H[28] |  |  |  | Plasma | Long-term / prolonged | Sodium [Moles/volume] in Serum or Plasma |
| 1000 | p-nap | mmol/l | mmol/l | 342 | 109 | 100% | name+unit+values | 0.29 | [133, 135, 137, 139, 140, 141, 142, 143, 145] | AF[137,145] AM[137,145] | N[224];L[91];H[27] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 1001 | p-tnt-lb | ng/l | ng/l | 160 | 85 | 14% | name+unit+values | 0 | [44, 47, 52, 55, 65, 81, 115, 179, 425] | AF[,50] AM[,50] | A[115] |  |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1002 | p-tnt-lb |  |  | 991 | 635 | 86% | name | 100 |  | AF[,50] AM[,50] | A[69] | BELOW 93% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1003 | p-tnt-poc |  |  | 152 | 86 | 100% | name | 100 |  |  |  | BELOW 92% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1004 | p-tnt-pt | ng/l | ng/l | 191 | 113 | 11% | name+unit+values | 0 | [42, 44, 47, 49, 58, 73, 92, 162, 327] | AF[,50] AM[,50] | A[109] |  |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1005 | p-tnt-pt |  |  | 1476 | 1102 | 89% | name | 100 |  | AF[,50] AM[,50] |  | BELOW 97% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 1006 | p-vwfpaiv | % | % | 169 | 44 | 89% | name+unit | 11.24 |  |  | A[50] |  |  |  | Plasma |  | von Willebrand factor activity actual/normal in Platelet poor plasma |
| 1007 | s-ana(ait) | titre | titre | 114 | 105 | 44% | name+unit+values | 0 | [200, 200, 200, 200, 400, 400, 400, 1600, 6400] |  | A[25] |  |  |  | Serum |  | Nuclear Ab [Titer] in Serum |
| 1008 | s-ana(ait) |  |  | 148 | 140 | 56% | name | 100 |  |  |  | NEG 77% |  |  | Serum |  | Nuclear Ab [Presence] in Serum |
| 1009 | s-ana-ab |  |  | 264 | 246 | 88% | name | 88.26 |  | AF[,320] AM[,320] | N[115];A[16] | NEG 46%, BELOW 33% |  |  | Serum | Antibodies | Nuclear Ab [Titer] in Serum |
| 1010 | s-ana-ib |  |  | 333 | 303 | 100% | name | 100 |  |  |  | NEG 2% |  |  | Serum |  | Nuclear Ab [Presence] in Serum by Immunoblot |
| 1011 | s-anaty-jt |  |  | 273 | 245 | 100% | name | 100 |  |  | A[14] |  |  |  | Serum | Follow-up test | Nuclear.extractable Ab panel - Serum |
| 1012 | sc-hygvi |  |  | 251 | 174 | 100% | name | 100 |  |  |  |  |  | -Hygienianäyte, viljely; Hygienianäyte, viljely (äidinmaito) |  |  | Bacteria identified in Specimen by Culture |
| 1013 | ts-dnaflow |  |  | 349 | 194 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | DNA ploidy in Tissue by Flow cytometry |
| 1014 | ts-dnamut | form | form | 104 | 102 | 24% | name+unit | 100 |  |  |  |  |  |  | Tissue |  | Gene mutations tested for in Tissue |
| 1015 | ts-dnamut |  |  | 322 | 287 | 76% | name | 100 |  |  |  |  |  |  | Tissue |  | Gene mutations tested for in Tissue |
| 1016 | ts-fnab-p |  |  | 220 | 212 | 100% | name | 100 |  |  |  |  |  |  | Tissue | Upright (standing) | Microscopic observation [Identifier] in Fine needle aspirate by Cyto stain |
| 1017 | vb-be-vt | mmol/l | mmol/l | 399 | 300 | 38% | name+unit+values | 0 | [-2, -1, 0, 0.6, 1.1, 1.8, 2.5, 3.5, 5] |  | N[30];A[67] |  |  |  | Venous blood |  | Base excess [Moles/volume] in Venous blood |
| 1018 | vb-be-vt |  |  | 649 | 422 | 62% | name+values | 0.92 | [-3.3, -2, -1.2, -0.6, -0.2, 0.4, 1.2, 1.8, 3.2] |  | A[159] |  |  |  | Venous blood |  | Base excess [Moles/volume] in Venous blood |
| 1019 | vb-cl-vt |  |  | 114 | 98 | 100% | name+values | 0 | [98, 100, 102, 103, 104, 105, 106, 107, 108] |  |  |  |  |  | Venous blood |  | Chloride [Moles/volume] in Venous blood |
| 1020 | vb-pco2-vt | kpa | kpa | 335 | 236 | 29% | name+unit+values | 0 | [4.29, 4.68, 4.94, 5.22, 5.4, 5.59, 5.89, 6.12, 6.61] |  | N[22];A[132] |  |  |  | Venous blood |  | Carbon dioxide [Partial pressure] in Venous blood |
| 1021 | vb-pco2-vt |  |  | 817 | 605 | 70% | name+values | 1.47 | [4.42, 4.83, 5.17, 5.45, 5.66, 5.93, 6.38, 7.17, 24] |  | A[187] |  |  |  | Venous blood |  | Carbon dioxide [Partial pressure] in Venous blood |
| 1022 | zb-o2-vol | % | % | 4877 | 736 | 80% | name+unit+values | 0 | [7.3, 8.3, 9, 9.6, 10.2, 10.9, 11.5, 12.4, 13.5] | AF[13,18] AM[13,18] | N[73];A[3771];L[80] |  |  |  | Central blood |  | Oxygen [Volume Fraction] in Central venous blood |
| 1023 | zb-o2-vol | vol% | vol% | 142 | 16 | 2% | name+unit | 0 |  |  | A[50] |  |  |  | Central blood |  | Oxygen [Volume Fraction] in Central venous blood |
| 1024 | zb-o2-vol |  |  | 1067 | 145 | 18% | name | 100 |  |  |  |  |  |  | Central blood |  | Oxygen [Volume Fraction] in Central venous blood |

