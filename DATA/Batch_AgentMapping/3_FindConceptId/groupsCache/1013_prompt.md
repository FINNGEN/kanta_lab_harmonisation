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
Here is group 1013.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 16,160 |
| 3036185 | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 44,200 |
| 3035062 | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 2,690 |
| 3003785 | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,311,620 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 1.000 | 5,911,060 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3035124 | Erythrocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 72,649,860 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3035583 | Leukocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 76,162,200 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 3004562 | Bacteria [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 1.000 | 16,579,350 |
| 3005658 | Casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 1.000 | 36,778,250 |
| 43055190 | Macrophages [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 0 |
| 1092182 | Bacteria [Presence] in Urine sediment by Microscopy | LOINC | TRUE |  | 0.969 | 0 |
| 3015531 | Creatine kinase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.957 | 0 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.951 | 38,655,570 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.948 | 2,507,330 |
| 42529202 | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.945 | 516,400 |
| 3001494 | Erythrocytes [#/volume] in Urine sediment by Microscopy high power field | LOINC | TRUE | 10*3/L | 0.944 | 12,195,060 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 3007220 | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.935 | 25,107,120 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.930 | 40,030 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.930 | 233,686,740 |
| 3043507 | Leukocytes [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.923 | 29,270 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.920 | 35,200 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.919 | 3,040,140 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.919 | 613,875,770 |
| 3013735 | Carcinoembryonic Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.918 | 88,120 |
| 3027665 | Carcinoembryonic Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.915 | 0 |
| 3029790 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.914 | 756,270 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 649233 | Calcium/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.913 | 0 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3017179 | Broad casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.910 | 2,258,340 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3013094 | Hepatic function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.909 | 275,740 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.907 | 0 |
| 3013444 | Carcinoembryonic Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 37,600 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.907 | 880,220 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 3002481 | Calcium/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.905 | 37,760 |
| 3050658 | Leukocyte clumps [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.905 | 2,169,020 |
| 3009292 | Casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.904 | 1,335,990 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.903 | 64,100 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.902 | 16,525,740 |
| 43055189 | Lymphocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.899 | 0 |
| 40761550 | Erythrocyte clumps [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.898 | 84,430 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.897 | 0 |
| 647668 | Carcinoembryonic Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.897 | 0 |
| 42870305 | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.896 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 1092217 | Leukocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.895 | 0 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.894 | 6,797,280 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.893 | 0 |
| 40761543 | Other elements [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.893 | 24,162,130 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 1,900 |
| 3004472 | Leukocytes [#/area] in Sputum by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.893 | 0 |
| 3009804 | Carcinoembryonic Ag [Mass/volume] in Pleural fluid | LOINC | TRUE | ug/L | 0.893 | 33,930 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.892 | 11,270 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.890 | 1,516,890 |
| 42870307 | Alkaline phosphatase.placental 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.890 | 0 |
| 3017754 | Calcium/Creatinine [Molar ratio] in Urine | LOINC | TRUE | 1 | 0.889 | 6,500 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.888 | 17,390 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3003279 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma by Heat stability | LOINC | TRUE | U/L | 0.885 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.885 | 421,865,550 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 1092445 | Erythrocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.884 | 0 |
| 3048267 | Leukocytes [#/area] in Semen by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.884 | 38,800 |
| 3000745 | Histiocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.882 | 0 |
| 1616377 | Carcinoembryonic Ag [Mass/volume] in Aspirate | LOINC | TRUE | ug/L | 0.881 | 0 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3039057 | Leukocytes [#/area] in Stool by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.879 | 21,750 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.878 | 410,617,930 |
| 3042038 | Carcinoembryonic Ag [Mass/volume] in Peritoneal fluid | LOINC | TRUE | ug/L | 0.878 | 6,280 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.877 | 0 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.876 | 17,660 |
| 3035982 | Calcium/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.875 | 72,820 |
| 3029482 | Bacterial casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.873 | 116,160 |
| 3038812 | Alkaline phosphatase.liver 1 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.872 | 0 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.872 | 15,180,960 |
| 3042588 | Mixed cellular casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.871 | 2,008,470 |
| 3000531 | Carcinoembryonic Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.871 | 0 |
| 40766281 | Leukocytes [#/volume] by Microscopy high power field in Urine sediment collected for unspecified duration | LOINC | TRUE | 10*9/L | 0.870 | 0 |
| 3029741 | Coarse Granular Casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.868 | 194,760 |
| 3026863 | Hepatic function 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.868 | 131,830 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.867 | 0 |
| 3042572 | Alkaline phosphatase.liver 2 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 0 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.866 | 1,890 |
| 3044844 | Fine Granular Casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.866 | 762,580 |
| 3051014 | Leukocytes [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.865 | 1,429,420 |
| 3026942 | Alkaline phosphatase.liver 2/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.865 | 2,620 |
| 3030605 | Pseudocasts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.865 | 0 |
| 3021434 | Alkaline phosphatase.liver 1/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.864 | 2,710 |
| 3023147 | Calcium/Creatinine [Mass Ratio] in 2 hour Urine | LOINC | TRUE | /10*3 | 0.864 | 0 |
| 3030451 | Calcium/Creatinine [Molar ratio] in 24 hour Urine | LOINC | TRUE | 1 | 0.864 | 0 |
| 40761861 | Erythrocytes [#/area] in Semen by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.861 | 4,230 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 37170244 | Calcium/creatinine molar concentration ratio in urine | SNOMED | TRUE |  | 0.859 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3011483 | Granular casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.858 | 8,578,880 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3005785 | Creatine kinase.MB [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.858 | 8,158,990 |
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.858 | 71,435,870 |
| 3020851 | Waxy casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.856 | 3,055,720 |
| 3002052 | WBC casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.854 | 5,594,120 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.854 | 237,200 |
| 19643435 | JAK1 gene rearrangement measurement | OMOP Genomic | FALSE |  | 0.853 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 36304419 | Bacteria [Presence] in Urine | LOINC | TRUE |  | 0.852 | 560,830 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 44817126 | Erythrocytes [#/area] in Synovial fluid by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.852 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.852 | 1,614,860 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3016070 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.851 | 42,220 |
| 3016913 | Creatine kinase.MM [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.851 | 10,080 |
| 3048402 | Erythrocytes [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.849 | 1,298,800 |
| 3021344 | Bacteria [Presence] in Semen by Light microscopy | LOINC | TRUE |  | 0.849 | 1,110 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3045571 | Creatinine/Calcium [Mass Ratio] in Urine | LOINC | TRUE |  | 0.845 | 0 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.844 | 2,670 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.843 | 34,440 |
| 3028855 | Bacteria [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.840 | 54,870 |
| 1092248 | Bacteria [#/area] in Urine sediment by Microscopy | LOINC | TRUE | /[HPF] | 0.840 | 0 |
| 3042421 | RBC casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.839 | 2,001,330 |
| 40761542 | Other elements in Urine sediment | LOINC | TRUE |  | 0.838 | 0 |
| 3006044 | Creatine kinase.total/Creatine kinase.MB [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.837 | 268,020 |
| 43054974 | Bacteria [Presence] in Prostatic fluid by Light microscopy | LOINC | TRUE |  | 0.836 | 0 |
| 3023980 | Creatine kinase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.836 | 85,240 |
| 42529209 | Creatine kinase.MB [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.835 | 957,450 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.834 | 6,710 |
| 37208555 | Creatine kinase enzyme activity in serum | SNOMED | TRUE |  | 0.834 | 0 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.832 | 0 |
| 35959625 | JAK1 (Janus kinase 1) gene variant measurement | OMOP Genomic | FALSE |  | 0.831 | 0 |
| 3041765 | Neutrophils [Presence] in Urine by Light microscopy | LOINC | TRUE |  | 0.829 | 2,250 |
| 3028053 | Eosinophils [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.829 | 28,720 |
| 3051303 | Mucus [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.828 | 1,335,990 |
| 40761538 | Microorganisms seen [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.828 | 0 |
| 4354261 | Calcium/creatinine ratio measurement | SNOMED | TRUE |  | 0.825 | 5,640 |
| 3025255 | Bacteria [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.818 | 17,025,660 |
| 37392955 | JAK2 exon 12 mutation analysis | SNOMED | TRUE |  | 0.817 | 6,510 |
| 3051709 | JAK3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.816 | 0 |
| 21494669 | JAK2 gene exon 12 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.815 | 18,000 |
| 21494671 | JAK2 gene exon 14 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.815 | 0 |
| 4133756 | Urine calcium / creatinine ratio measurement | SNOMED | TRUE |  | 0.814 | 1,270 |
| 3020322 | Bladder cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.813 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.813 | 0 |
| 40758430 | JAK2 gene exon 13 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.807 | 11,900 |
| 3048870 | JAK2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.807 | 82,490 |
| 21494670 | JAK2 gene exon 14 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.806 | 0 |
| 40758429 | JAK2 gene exon 12 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.805 | 21,690 |
| 36031200 | Hepatocellular carcinoma risk panel - Serum or Plasma | LOINC | TRUE |  | 0.802 | 0 |
| 4035541 | Blood cell count, automated | SNOMED | TRUE |  | 0.788 | 79,057,890 |
| 3031639 | Reticulocytes panel - Blood | LOINC | TRUE |  | 0.786 | 79,990 |
| 1617335 | Artifact [#/area] in Urine sediment by Light microscopy | LOINC | TRUE | /[HPF] | 0.785 | 0 |
| 40761539 | Cells [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.778 | 0 |
| 4098135 | Hepatic function panel | SNOMED | TRUE |  | 0.777 | 7,504,200 |
| 4319466 | Complete blood count with white cell differential, automated | SNOMED | TRUE |  | 0.776 | 241,509,740 |
| 36659896 | Hepatitis C virus Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.773 | 0 |
| 1091733 | Crystals [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.770 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.768 | 0 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.765 | 655,680 |
| 3048564 | Hepatitis C virus FibroSURE panel - Serum or Plasma | LOINC | TRUE |  | 0.761 | 7,290 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.760 | 0 |
| 3004775 | Volume in Urine collected for unspecified duration | LOINC | TRUE | mL | 0.758 | 540,620 |
| 3025590 | Crystals [type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.753 | 3,877,460 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.749 | 0 |
| 2212652 | Blood count; red blood cell (RBC), automated | CPT4 | TRUE |  | 0.745 | 3,202,710 |
| 44817125 | Crystals [#/area] in Body fluid by Light microscopy | LOINC | TRUE | /[LPF] | 0.744 | 24,580 |
| 37174416 | Differential count of white blood cells by automated method | SNOMED | TRUE |  | 0.742 | 0 |
| 36305032 | Tobacco use panel | LOINC | TRUE |  | 0.738 | 0 |
| 3044211 | Unidentified crystals [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.738 | 11,800 |
| 36305388 | Crystals.amorphous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.735 | 0 |
| 3050583 | Platelets panel - Blood by Automated count | LOINC | TRUE |  | 0.732 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.728 | 684,850 |
| 3044045 | Cell count and Differential panel - Body fluid | LOINC | TRUE |  | 0.725 | 130,020 |
| 3016750 | Collection duration of Urine | LOINC | TRUE | h | 0.708 | 1,005,460 |
| 3015749 | Type of Urine collection method | LOINC | TRUE |  | 0.704 | 153,390 |
| 903650 | Cigarettes pack-years smoked during life | OMOP Extension | TRUE |  | 0.689 | 0 |
| 21492887 | Urine collection associated observations panel - 24 hour Urine | LOINC | TRUE |  | 0.689 | 0 |
| 40765290 | PhenX - tobacco - smoking status - adult protocol 030602 | LOINC | TRUE |  | 0.686 | 0 |
| 3021223 | Hemogram without Platelets and with Manual Differential panel - Blood | LOINC | TRUE |  | 0.680 | 142,340 |
| 3017817 | Protein [Mass] in Urine collected for unspecified duration | LOINC | TRUE | g | 0.673 | 7,700 |
| 3037052 | Creatinine [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.667 | 299,840 |
| 3015872 | Creatinine [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.662 | 4,320 |
| 3035511 | Protein [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.661 | 154,850 |
| 40765289 | PhenX - tobacco - smoking status - adolescent protocol 030601 | LOINC | TRUE |  | 0.658 | 0 |
| 4065542 | Measurement of urine volume over 6 hours | SNOMED | TRUE |  | 0.657 | 0 |
| 3024240 | Urea [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.656 | 0 |
| 37208712 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Tobacco total score | SNOMED | TRUE |  | 0.614 | 0 |
| 40765239 | PhenX - tobacco - nicotine dependence protocol 031001 | LOINC | TRUE |  | 0.593 | 0 |
| 4165427 | Reasons for smoking scale | SNOMED | TRUE |  | 0.592 | 0 |
| 40765912 | Tobacco IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.590 | 0 |
| 4165132 | Occasions for smoking scale | SNOMED | TRUE |  | 0.586 | 0 |
| 4203316 | Nicotine measurement | SNOMED | TRUE |  | 0.532 | 295,320 |
| 40765234 | PhenX - tobacco - 30D quantity and frequency - adult protocol 030802 | LOINC | TRUE |  | 0.529 | 0 |
| 40484023 | Number of alcohol units consumed on heaviest drinking day | SNOMED | TRUE |  | 0.527 | 0 |
| 649379 | Nicotine [Measurement] in Urine | LOINC | FALSE |  | 0.514 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 496 | (pikahb) |  |  | 112 | 95 | 91% | name+values | 0.89 | [99, 115, 120, 126, 128, 132, 135, 141, 148] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 497 | afosmaksa1 | u/l | u/l | 673 | 589 | 75% | name+unit+values | 0 | [31, 42, 53, 61, 69, 78, 93, 112, 156] | AF[0,68] | N[27] |  |  |  |  |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 498 | afosmaksa1 |  |  | 221 | 207 | 25% | name+values | 5.43 | [32, 44, 54, 62, 70, 77, 87, 98, 123] | AF[0,68] AM[0,67] | N[14];H[13] |  |  |  |  |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 499 | afosmaksa2 | u/l | u/l | 604 | 532 | 74% | name+unit+values | 0.17 | [4, 5, 7, 8, 10, 13, 21, 32, 65] | AF[0,12] | N[28] |  |  |  |  |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 500 | afosmaksa2 |  |  | 216 | 202 | 26% | name+values | 4.17 | [4, 5, 6, 7, 9, 11, 14, 24, 43] | AF[0,12] AM[0,12] | N[16];H[10] |  |  |  |  |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 501 | b-pakk-e |  |  | 249 | 10 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 502 | b-pvk+kd |  |  | 335 | 168 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC and Differential panel - Blood by Automated count |
| 503 | b-pvk+tk |  |  | 452 | 145 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC and Differential panel - Blood by Automated count |
| 504 | b-pvk-päi |  |  | 120 | 96 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC panel - Blood by Automated count |
| 505 | b-pvktmdl |  |  | 275 | 232 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | CBC and Differential panel - Blood |
| 506 | b-tvk+r |  |  | 465 | 318 | 100% | name | 100 |  |  | N[36] |  |  |  | Blood |  | CBC and Differential and Reticulocytes panel - Blood |
| 507 | cu-aika(s) | s | s | 1457 | 669 | 93% | name+unit+values | 0 | [25080, 27060, 28320, 29460, 30420, 31440, 32490, 33780, 36000] |  |  |  |  |  | Collected urine |  | Collection duration of Urine |
| 508 | cu-aika(s) |  |  | 102 | 98 | 7% | name+values | 32.35 | [27660, 28500, 29340, 30360, 31380, 33000, 34020, 35400, 37200] |  |  |  |  |  | Collected urine |  | Collection duration of Urine |
| 509 | f-pakkasl |  |  | 108 | 63 | 100% | name | 100 |  |  | N[19] |  |  |  | Feces |  |  |
| 510 | fs-pak-8 |  |  | 263 | 224 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 511 | fs-pak7 |  |  | 252 | 213 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 512 | fs-ttpak11 |  |  | 153 | 121 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 513 | fs-ttpakmu |  |  | 138 | 124 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  |  |
| 514 | jak1 |  |  | 117 | 64 | 100% | name | 100 |  |  |  |  |  |  |  |  | JAK1 gene mutation analysis |
| 515 | p-pakk-si |  |  | 268 | 52 | 100% | name | 100 |  |  | N[29] |  |  |  | Plasma |  |  |
| 516 | pika-hb | g/l | g/l | 1101 | 710 | 88% | name+unit+values | 0 | [99, 112, 119, 126, 130, 134, 139, 144, 152] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 517 | pika-hb |  |  | 150 | 91 | 12% | name+values | 2.67 | [91, 101, 112, 115, 121, 129, 133, 139, 147] |  | A[20] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 518 | pika-k | mmol/l | mmol/l | 147 | 91 | 100% | name+unit+values | 0 | [3.4, 3.6, 3.8, 3.9, 4, 4.1, 4.3, 4.4, 4.8] |  |  |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 519 | pika-krea | umol/l | umol/l | 144 | 91 | 100% | name+unit+values | 0 | [49, 61, 67, 76, 85, 93, 111, 128, 183] |  |  |  |  |  |  |  | Creatinine [Moles/volume] in Blood |
| 520 | pika-na | mmol/l | mmol/l | 145 | 90 | 100% | name+unit+values | 0 | [131, 135, 137, 138, 139, 140, 141, 142, 144] |  |  |  |  |  |  | Native preparation | Sodium [Moles/volume] in Blood |
| 521 | pika-tnt |  |  | 190 | 129 | 100% | name | 84.21 |  | AF[0,0.03] AM[0,0.03] |  | NEG 4%, BELOW 78% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Blood |
| 522 | pikatnt |  |  | 300 | 236 | 100% | name | 94.67 |  |  |  | BELOW 91% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Blood |
| 523 | pt-taksim1 |  |  | 257 | 211 | 100% | name | 100 |  |  | N[172] |  |  |  | Patient |  |  |
| 524 | pt-taksim3 |  |  | 112 | 69 | 100% | name | 100 |  |  | N[105] |  |  |  | Patient |  |  |
| 525 | s-afmaks1 | u/l | u/l | 199 | 173 | 94% | name+unit+values | 0 | [24, 33, 41, 49, 56, 64, 72, 84, 114] |  | A[69] |  |  |  | Serum |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 526 | s-afmaks2 | u/l | u/l | 205 | 180 | 97% | name+unit+values | 0 | [3, 5, 5, 6, 7, 8, 11, 16, 36] |  | A[58] |  |  |  | Serum |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 527 | s-ceakym | ug/l | ug/l | 141 | 118 | 93% | name+unit+values | 0 | [1.4, 1.8, 2.2, 2.6, 3, 3.9, 4.8, 6.7, 12.8] |  | A[39] |  |  |  | Serum |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 528 | s-ckmakr |  |  | 219 | 106 | 100% | name | 100 |  |  | N[73] | BELOW 94% |  |  | Serum |  | Creatine kinase.macro [Enzymatic activity/volume] in Serum or Plasma |
| 529 | s-maksa |  |  | 108 | 91 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma |
| 530 | s-maksa-1 | u/l | u/l | 116 | 105 | 95% | name+unit+values | 0 | [30.2, 43, 51.1, 61.1, 65.3, 70.4, 79.4, 87.5, 100.3] |  | H[43] |  |  |  | Serum |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 531 | s-maksa-2 | u/l | u/l | 111 | 100 | 90% | name+unit+values | 0 | [4, 5, 6, 6.9, 7.3, 8.1, 9.5, 13, 18.2] |  | H[21] |  |  |  | Serum |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 532 | s-maksa1 | u/l | u/l | 172 | 162 | 95% | name+unit+values | 0 | [35, 43, 52, 58, 67, 81, 90, 101, 154] |  | A[86] |  |  |  | Serum |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 533 | s-maksa2 | u/l | u/l | 170 | 159 | 94% | name+unit+values | 0 | [4, 5, 6, 8, 9, 11, 15, 22, 46] |  | A[64] |  |  |  | Serum |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 534 | s-maksap |  |  | 149 | 124 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Hepatic function panel - Serum or Plasma |
| 535 | s-pakast7 |  |  | 109 | 34 | 100% | name | 100 |  |  | N[27] |  |  |  | Serum |  |  |
| 536 | s-pakaste |  |  | 353 | 146 | 100% | name | 100 |  |  | N[85] |  |  |  | Serum |  |  |
| 537 | s-pakkase |  |  | 264 | 103 | 100% | name | 100 |  |  | N[82] |  |  |  | Serum |  |  |
| 538 | s-pakkasv |  |  | 366 | 130 | 100% | name | 100 |  |  | N[35] |  |  |  | Serum |  |  |
| 539 | s-ttpaka |  |  | 407 | 403 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 540 | sp-pakd |  |  | 140 | 21 | 100% | name | 100 |  |  | N[71] |  |  |  | Sperm / semen |  |  |
| 541 | tupakka | u/24h | u/24h | 599 | 593 | 85% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 10] |  |  |  |  |  |  |  | Cigarettes smoked per day |
| 542 | tupakka |  |  | 104 | 103 | 15% | name | 100 |  |  |  |  |  |  |  |  | Tobacco smoking status |
| 543 | u-cakre |  |  | 107 | 21 | 100% | name | 48.6 |  |  |  |  |  |  | Urine |  | Calcium/Creatinine in Urine |
| 544 | u-sakka,bakt |  |  | 330 | 195 | 100% | name | 80.91 |  |  |  | POS 69%, NEG 15% |  |  | Urine |  | Bacteria [Presence] in Urine sediment by Light microscopy |
| 545 | u-sakka,eryt | u/field | u/field | 1249 | 652 | 91% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 3, 7] | AF[0,2] AM[0,2] | N[59];H[27] |  |  |  | Urine |  | Erythrocytes [#/area] in Urine sediment by Microscopy high power field |
| 546 | u-sakka,eryt |  |  | 121 | 84 | 9% | name | 100 |  | AF[0,2] AM[0,2] |  | ABOVE 47% |  |  | Urine |  | Erythrocytes [#/area] in Urine sediment by Microscopy high power field |
| 547 | u-sakka,leuk | u/field | u/field | 1089 | 623 | 81% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 2, 5, 10] | AF[0,4] AM[0,4] | N[75];H[10] |  |  |  | Urine |  | Leukocytes [#/area] in Urine sediment by Microscopy high power field |
| 548 | u-sakka,leuk |  |  | 261 | 141 | 19% | name | 100 |  | AF[0,4] AM[0,4] |  | ABOVE 55% |  |  | Urine |  | Leukocytes [#/area] in Urine sediment by Microscopy high power field |
| 549 | u-sakka,lier |  |  | 367 | 231 | 100% | name+values | 5.72 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Urine |  | Casts [#/area] in Urine sediment by Microscopy low power field |
| 550 | u-sakka,makrof |  |  | 367 | 231 | 100% | name+values | 4.63 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Urine |  | Macrophages [#/area] in Urine sediment by Microscopy high power field |
| 551 | u-sakka,muuta |  |  | 456 | 299 | 100% | name+values | 25.88 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Urine |  | Other elements [#/area] in Urine sediment by Light microscopy |

