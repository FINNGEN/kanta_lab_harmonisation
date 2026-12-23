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
  - **A code that tests for several analytes or pathogens at once is a panel, not its first one.** When the name or `LongName` joins them (`ja`, `+`, or an abbreviation built from several, such as a respiratory test for influenza A and B and SARS-CoV-2), take the panel that covers all of them; mapping it to one of them silently drops the others.
  - **A row with no unit and no values of a bundle code is the order, not a value.** The same `TEST_NAME` often also arrives with a unit and numbers (a component reported under the panel's code); that does not make the empty row a component. If the code orders a bundle, answer the panel for the row with no unit and no values, whatever its other rows are.
  - **The cells of a body fluid** (`Li-`, `Pf-`, `Sy-`, `As-`, `Pd-Solut`: *solut*, cells) are counted and classified together; for the row with no unit and no values, take the fluid's `Cell count panel` when the candidates offer one, not `Cells [#/volume]`.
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
Here is group 50.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 535,060 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,139,390 |
| 3018954 | Choriogonadotropin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 18,414,760 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,504,690 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 19,218,720 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 107,300,520 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 23,396,520 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 124,044,480 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 1.000 | 125,016,930 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 993,040 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.955 | 0 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.952 | 3,676,940 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.948 | 11,465,700 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.948 | 613,875,770 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.948 | 124,890 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.945 | 3,680,570 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.942 | 3,683,640 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.922 | 0 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.918 | 562,590 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 3027114 | Cholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 125,403,880 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.913 | 38,655,570 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.912 | 3,919,530 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.912 | 3,340 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.911 | 71,900 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.911 | 622,780 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 0.910 | 11,820,360 |
| 3001501 | Glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.910 | 15,729,290 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 0.910 | 8,603,460 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 596,910 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.908 | 3,110,520 |
| 21492990 | Choriogonadotropin [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.907 | 1,240 |
| 3004501 | Glucose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 740,310,710 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.905 | 3,073,020 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.904 | 6,760,160 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 0.904 | 174,950 |
| 3004077 | Glucose [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.904 | 14,238,870 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.904 | 765,260 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.903 | 30,130 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.903 | 1,890 |
| 44787075 | Cholestanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.902 | 0 |
| 3042469 | Glucose [Moles/volume] in Serum or Plasma --pre-meal | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.901 | 4,841,100 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.901 | 15,180,960 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.901 | 3,902,940 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.901 | 130,388,900 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.899 | 83,690 |
| 3009417 | Choriogonadotropin.beta subunit [Presence] in Urine | LOINC | TRUE |  | 0.898 | 1,099,750 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.898 | 2,700 |
| 40757504 | Cholesterol.non-esterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 0 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.896 | 242,730 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.896 | 1,355,120 |
| 42870366 | Fibrin D-dimer [Mass/volume] in Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.896 | 26,150 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.894 | 28,650 |
| 44817191 | Cholesterol sulfate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.893 | 0 |
| 648034 | Choriogonadotropin [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 3008051 | Streptococcus pyogenes Ag [Presence] in Specimen | LOINC | TRUE |  | 0.890 | 33,370 |
| 3014536 | Streptococcus agalactiae Ag [Presence] in Throat | LOINC | TRUE |  | 0.890 | 4,300 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.889 | 10,082,680 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 3048522 | Glucose [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.889 | 0 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.888 | 0 |
| 3015548 | Cholesterol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.888 | 17,040 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.886 | 4,280 |
| 3014749 | Leukocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.886 | 4,275,810 |
| 3045414 | Leukocytes [Presence] in Urine | LOINC | TRUE |  | 0.885 | 1,498,510 |
| 46236950 | Fasting glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.885 | 0 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.885 | 0 |
| 37021210 | Fibrin D-dimer [Mass/volume] in Blood by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.885 | 0 |
| 3000348 | Leukocyte esterase [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.884 | 121,712,060 |
| 3023539 | Ketones [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.884 | 123,481,110 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 0.882 | 38,093,470 |
| 3008116 | Ketones [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.882 | 1,444,360 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.881 | 2,670 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.878 | 0 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.878 | 15,852,820 |
| 40762876 | Glucose [Moles/volume] in Serum or Plasma --3 PM specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.875 | 13,290 |
| 1092245 | Leukocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.875 | 0 |
| 3045291 | Glucose [Moles/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.874 | 21,201,480 |
| 3003453 | Glucose [Presence] in Urine by Test strip --30 minutes post dose glucose | LOINC | TRUE |  | 0.873 | 414,910 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.873 | 98,080 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.873 | 14,910 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.873 | 4,910 |
| 3019493 | Glucose [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.871 | 8,430 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.870 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.868 | 237,200 |
| 40766103 | Ketones [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.868 | 0 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.866 | 0 |
| 3005589 | Glucose [Presence] in Urine by Test strip --1.5 hours post dose glucose | LOINC | TRUE |  | 0.865 | 0 |
| 3015760 | Choriogonadotropin [Presence] in Body fluid | LOINC | TRUE |  | 0.864 | 5,250 |
| 3003191 | Choriogonadotropin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 3,894,180 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.861 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3023511 | Choriogonadotropin [Units/volume] in Urine | LOINC | TRUE | [iU]/L | 0.859 | 54,630 |
| 3040340 | Leukocytes [Presence] in Urine by Visual | LOINC | TRUE |  | 0.859 | 3,590 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3018121 | Streptococcus pyogenes Ag [Presence] in Serum | LOINC | TRUE |  | 0.858 | 0 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.858 | 118,510 |
| 1989578 | Choriogonadotropin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.858 | 0 |
| 3020784 | Hemoglobin A2/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.857 | 751,980 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.857 | 3,715,640 |
| 3011288 | Drugs identified in Urine by Screen method Nominal | LOINC | TRUE |  | 0.854 | 817,190 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 40766104 | Ketones [Presence] in Urine by Test strip --3 hours post dose glucose | LOINC | TRUE |  | 0.853 | 0 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.853 | 295,160 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.853 | 220,360 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3042804 | Leukocyte esterase+Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.852 | 167,470 |
| 3048530 | Fibrin D-dimer DDU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.852 | 228,960 |
| 3031973 | Hemoglobin A/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.851 | 37,940 |
| 3030830 | pH of Body fluid by Test strip | LOINC | TRUE | [pH] | 0.851 | 0 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.850 | 0 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.850 | 0 |
| 3022547 | Leukocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.849 | 407,940 |
| 40766105 | Ketones [Presence] in Urine by Test strip --4 hours post dose glucose | LOINC | TRUE |  | 0.849 | 6,950 |
| 1469937 | Drugs tested for in Urine by Screen method | LOINC | TRUE |  | 0.849 | 0 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.849 | 0 |
| 3040517 | Leukocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.849 | 379,610 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.848 | 73,560,830 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3002957 | Hemoglobin A3/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.848 | 0 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.847 | 16,700 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.847 | 39,235,080 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.847 | 544,340 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3007339 | Hemoglobin H/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.844 | 0 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.844 | 2,453,870 |
| 40763086 | Leukocyte esterase [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.842 | 754,820 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.842 | 102,610 |
| 3023596 | Amphetamines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.839 | 8,191,070 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.838 | 0 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.837 | 5,203,540 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.837 | 25,430,930 |
| 40761899 | Leukocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.837 | 94,940 |
| 43055234 | pH of Vaginal fluid by Test strip | LOINC | TRUE | [pH] | 0.836 | 0 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.835 | 827,210 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.835 | 0 |
| 647347 | Glucose [Measurement] in Capillary blood | LOINC | FALSE |  | 0.835 | 0 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 0.833 | 15,315,560 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.833 | 0 |
| 3011402 | Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.832 | 246,110 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.832 | 22,960 |
| 3002949 | Streptococcus pyogenes Ag [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.829 | 0 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.828 | 3,361,380 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.824 | 0 |
| 3038101 | Streptococcus agalactiae Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.823 | 1,560 |
| 4232336 | Drug of abuse screen | SNOMED | TRUE |  | 0.822 | 0 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.821 | 5,911,060 |
| 3051714 | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.821 | 1,760,430 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 647499 | Fibrin D-dimer [Mass/volume] in Serum, Plasma or Blood by Immunoassay.FEU | LOINC | FALSE |  | 0.817 | 0 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.815 | 0 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.813 | 211,150 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.811 | 1,410 |
| 3036634 | Albumin [Presence] in 24 hour Urine by Electrophoresis | LOINC | TRUE |  | 0.809 | 29,280 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.808 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 1,518,890 |
| 3052716 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.807 | 3,550 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 0.805 | 125,271,600 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.804 | 3,715,660 |
| 37172928 | D-dimer mass concentration in plasma | SNOMED | TRUE |  | 0.803 | 0 |
| 37209010 | D-dimer FEU (fibrinogen equivalent units) mass concentration in whole blood | SNOMED | TRUE |  | 0.803 | 0 |
| 40771046 | pH of Peritoneal fluid by Test strip | LOINC | TRUE | [pH] | 0.800 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.798 | 0 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.797 | 754,820 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.796 | 0 |
| 42869631 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.794 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.789 | 15,320 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.788 | 0 |
| 3034639 | Hemoglobin A1c [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.787 | 212,050 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.786 | 2,313,390 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.785 | 0 |
| 40761558 | Sulfites [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.784 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 42869632 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.779 | 0 |
| 40770969 | pH of Synovial fluid by Test strip | LOINC | TRUE | [pH] | 0.772 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 72,776,170 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.770 | 15,200 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 42869627 | Hemoglobin A2/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.767 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.741 | 684,850 |
| 36660157 | Sarcoma targeted gene fusion transcript analysis in Tissue by Sequencing | LOINC | TRUE |  | 0.735 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.732 | 0 |
| 3965170 | Lung cancer targeted gene fusion transcript analysis in Tissue by Sequencing | LOINC | TRUE |  | 0.728 | 0 |
| 745476 | Oncology (solid organ neoplasia), targeted genomic sequence analysis panel of 361 genes, interrogation for gene fusions, translocations, or other rearrangements, using DNA from formalin-fixed paraffin-embedded (FFPE) tumor tissue, report of clinically... | CPT4 | TRUE |  | 0.723 | 0 |
| 647789 | Hematologic malignancy gene fusion panel - Specimen by Molecular genetics method | LOINC | FALSE |  | 0.721 | 0 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.706 | 0 |
| 3965879 | Gastrointestinal stromal tumor multigene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.703 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.697 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.695 | 192,170 |
| 1733812 | Oncology (hematolymphoid neoplasms), DNA, targeted genomic sequence of 417 genes, interrogation for gene fusions, translocations, rearrangements, utilizing formalin-fixed paraffin-embedded (FFPE) tumor tissue, results report clinically significant vari... | CPT4 | FALSE |  | 0.690 | 0 |
| 745519 | Oncology (solid tumor), cell-free circulating DNA, targeted genomic sequence analysis panel of 84 genes, interrogation for sequence variants, aneuploidy-corrected gene copy number amplifications and losses, gene rearrangements, and microsatellite insta... | CPT4 | TRUE |  | 0.688 | 0 |
| 745570 | Oncology (solid tumor), next-generation targeted sequencing analysis, formalin-fixed paraffin-embedded (FFPE) tumor tissue, DNA analysis of 600 genes, interrogation for single-nucleotide variants, insertions/deletions, gene rearrangements, and copy num... | CPT4 | FALSE |  | 0.686 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 1552116 | Oncology (solid organ), targeted genomic sequence analysis, formalin-fixed paraffin-embedded (FFPE) tumor tissue, DNA analysis, 84 or more genes, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, microsatellite... | CPT4 | TRUE |  | 0.680 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.654 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.645 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.638 | 19,566,170 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2265 | oma,pvk+t |  |  | 218 | 150 | 55% | name | 83.49 |  |  |  |  |  |  |  |  | CBC panel - Blood |
| 2266 | oma,pvk+tv |  |  | 137 | 111 | 100% | name | 100 |  |  |  |  |  |  |  |  | CBC W Differential panel - Blood |
| 2267 | oma-b-fid |  |  | 116 | 110 | 89% | name+values | 6.03 | [0.15, 0.2, 0.23, 0.29, 0.34, 0.4, 0.52, 0.79, 1.6] |  |  |  |  |  |  |  | Fibrin D-dimer [Mass/volume] in Blood |
| 2268 | oma-b-fidd | mg/l | mg/l | 397 | 353 | 92% | name+unit+values | 0 | [0.16, 0.19, 0.26, 0.3, 0.39, 0.46, 0.64, 0.99, 1.89] |  |  |  |  |  |  |  | Fibrin D-dimer [Mass/volume] in Blood |
| 2269 | oma-b-hb | g/l | g/l | 614 | 435 | 68% | name+unit+values | 0 | [91, 102, 112, 117, 123, 128, 133, 139, 147] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 2270 | oma-b-hb |  |  | 285 | 190 | 32% | name+values | 5.96 | [96, 111, 118, 122, 124, 128, 134, 139, 148] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 2271 | oma-b-pvk+ |  |  | 419 | 275 | 100% | name | 100 |  |  |  |  |  |  |  |  | CBC panel - Blood |
| 2272 | oma-cp-glu |  |  | 171 | 137 | 96% | name+values | 1.17 | [5, 5.4, 5.9, 6.2, 6.5, 6.9, 7.8, 9.2, 13.1] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood |
| 2273 | oma-crp-pi |  |  | 2049 | 1055 | 100% | name+values | 37.77 | [8, 11, 14, 18, 26, 34, 47, 70, 104] | AF[0,10] AM[0,10] | N[89];H[67] | ABOVE 1%, BELOW 35% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 2274 | oma-crp-pika |  |  | 1928 | 1025 | 99% | name+values | 31.64 | [8, 10, 14, 19, 26, 37, 49, 66, 95] | AF[0,10] AM[0,10] | N[168];H[190] | ABOVE 1%, BELOW 30% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 2275 | oma-ekg |  |  | 833 | 560 | 100% | name | 98.8 |  |  |  |  |  |  |  |  | 12 lead EKG panel |
| 2276 | oma-fp-glu |  |  | 538 | 228 | 100% | name+values | 0.37 | [5.2, 5.6, 5.8, 6, 6.2, 6.5, 6.9, 7.3, 8.2] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 2277 | oma-fp-gluk |  |  | 1667 | 427 | 100% | name+values | 0.42 | [5.1, 5.4, 5.7, 6, 6.3, 6.6, 7, 7.7, 8.9] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma --fasting |
| 2278 | oma-ghb-a1 | mmol/mol | mmol/mol | 787 | 373 | 42% | name+unit+values | 0 | [50, 55, 59, 63, 66, 69, 74, 79, 87] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood |
| 2279 | oma-ghb-a1 |  |  | 1087 | 477 | 58% | name+values | 2.85 | [40, 43, 49, 53, 57, 62, 66, 73, 79] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood |
| 2280 | oma-ghb-a1c | mmol/mol | mmol/mol | 3249 | 1035 | 71% | name+unit+values | 0 | [46, 51, 55, 58, 62, 65, 69, 75, 82] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood |
| 2281 | oma-ghb-a1c |  |  | 1331 | 516 | 29% | name+values | 1.35 | [39, 43, 46, 50, 53, 56, 60, 65, 71] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood |
| 2282 | oma-ghba1c | % | % | 1078 | 465 | 40% | name+unit+values | 0 | [6.3, 6.8, 7.2, 7.5, 7.8, 8.1, 8.5, 9, 9.8] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 2283 | oma-ghba1c | mmol/mol | mmol/mol | 1077 | 413 | 40% | name+unit+values | 0 | [48, 54, 57, 61, 64, 67, 72, 77, 87] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood |
| 2284 | oma-ghba1c |  |  | 546 | 257 | 20% | name | 83.7 |  |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 2285 | oma-gluk | mmol/l | mmol/l | 18900 | 3038 | 98% | name+unit+values | 0 | [5.4, 6.1, 6.8, 7.5, 8.3, 9.3, 10.5, 12, 14.6] |  |  |  |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Serum or Plasma |
| 2286 | oma-gluk |  |  | 292 | 223 | 2% | name | 100 |  |  |  |  |  | Glukoosi; -Glukoosi |  |  | Glucose [Moles/volume] in Serum or Plasma |
| 2287 | oma-hb |  |  | 6322 | 2617 | 100% | name+values | 0.27 | [104, 115, 122, 127, 131, 136, 141, 146, 154] | AF[120,160] AM[130,180] MF[120,160] | N[362];L[193] |  |  | Hemoglobiini; Hemoglobiini, kokonais |  |  | Hemoglobin [Mass/volume] in Blood |
| 2288 | oma-hb-a1c |  |  | 306 | 93 | 100% | name+values | 29.74 | [6.9, 7.4, 7.6, 7.9, 8.1, 8.4, 8.8, 9.2, 13.4] |  |  |  |  | Hemoglobiini-A1C, glykoitunut |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 2289 | oma-hba1c | mmol | mmol | 443 | 181 | 11% | name+unit+values | 0 | [40, 44, 47, 50, 53, 58, 63, 67, 74] |  |  |  |  | Hemoglobiini-A1c |  |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood |
| 2290 | oma-hba1c | mmol/mol | mmol/mol | 922 | 353 | 23% | name+unit+values | 0 | [43, 47, 50, 53, 56, 60, 63, 68, 76] |  |  |  |  | Hemoglobiini-A1c |  |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood |
| 2291 | oma-hba1c |  |  | 2563 | 904 | 65% | name+values | 8.58 | [43, 49, 53, 57, 61, 65, 68, 75, 83] |  |  | ABOVE <1% |  | Hemoglobiini-A1c |  |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood |
| 2292 | oma-hcg-o |  |  | 135 | 117 | 100% | name | 80 |  |  |  | NEG 70% |  | Koriongonadotropiini (kval) |  | Qualitative test (also semi-quantitative) | Choriogonadotropin [Presence] in Urine |
| 2293 | oma-huums-o |  |  | 349 | 13 | 100% | name | 100 |  |  |  |  |  |  |  | Qualitative test (also semi-quantitative) | Drugs of abuse [Presence] in Urine by Screen method |
| 2294 | oma-huumse |  |  | 345 | 19 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drugs of abuse screen panel - Urine |
| 2295 | oma-i-stat |  |  | 152 | 111 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2296 | oma-inr |  |  | 6426 | 361 | 100% | name+values | 2.75 | [1.8, 2, 2.2, 2.3, 2.5, 2.6, 2.7, 2.9, 3.3] |  |  |  |  |  |  |  | INR in Blood by Coagulation assay |
| 2297 | oma-inr-pi |  |  | 966 | 86 | 100% | name+values | 2.69 | [1.8, 2, 2.2, 2.3, 2.4, 2.5, 2.7, 2.9, 3.2] |  |  |  |  |  |  |  | INR in Blood by Coagulation assay |
| 2298 | oma-inr-pika |  |  | 212 | 53 | 100% | name | 3.77 |  |  |  |  |  |  |  |  | INR in Blood by Coagulation assay |
| 2299 | oma-k |  |  | 157 | 147 | 100% | name+values | 0 | [3.3, 3.6, 3.7, 3.8, 3.9, 4.1, 4.1, 4.3, 4.5] |  |  |  |  | Kalium |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 2300 | oma-kemseu |  |  | 242 | 171 | 100% | name | 100 |  |  |  | NEG 13% |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 2301 | oma-kemseula |  |  | 108 | 88 | 100% | name | 100 |  |  |  |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 2302 | oma-kol |  |  | 350 | 154 | 100% | name+values | 3.43 | [4.32, 4.68, 4.94, 5.22, 5.53, 5.81, 6.15, 6.54, 6.93] |  |  | BELOW 2% |  | Kolesteroli |  |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 2303 | oma-na |  |  | 157 | 147 | 100% | name+values | 0 | [132, 135, 138, 139, 140, 141, 142, 142, 143] |  |  |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Serum or Plasma |
| 2304 | oma-p-gluk |  |  | 6012 | 1556 | 100% | name+values | 21.32 | [5.4, 5.9, 6.4, 7.1, 7.7, 8.6, 9.6, 11.1, 13.2] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma |
| 2305 | oma-p-tnt |  |  | 2260 | 1438 | 100% | name+values | 90.27 | [41, 44, 49, 58, 65, 70, 95, 138, 272] |  |  | ABOVE <1%, BELOW 77% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 2306 | oma-pt-ekg |  |  | 14257 | 5122 | 100% | name+values | 97.36 | [1, 1, 1, 1, 1, 1, 1, 1, 1] |  |  |  |  |  |  |  | 12 lead EKG panel |
| 2307 | oma-straag |  |  | 361 | 341 | 100% | name | 100 |  |  |  | POS 17%, NEG 80% |  | Streptococcus pyogenes (A), antigeeni |  |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 2308 | oma-strag |  |  | 636 | 532 | 100% | name | 100 |  |  |  | POS 9%, NEG 82% |  | -Streptococcus, antigeeni |  |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 2309 | oma-strepa |  |  | 379 | 347 | 100% | name | 100 |  |  |  | POS 9%, NEG 87% |  |  |  |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 2310 | oma-strept |  |  | 121 | 103 | 100% | name | 100 |  |  |  | NEG 82% |  |  |  |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 2311 | oma-strepta |  |  | 252 | 183 | 100% | name | 100 |  |  |  | POS 17%, NEG 78% |  |  |  |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 2312 | oma-tnt |  |  | 584 | 434 | 100% | name+values | 83.22 | [42, 45, 49, 51, 55, 62, 85, 137, 235] |  |  | NEG 9%, BELOW 72% |  | Troponiini T |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 2313 | oma-trop-2 |  |  | 1066 | 670 | 99% | name+values | 87.62 | [0.05, 41, 45, 48, 52, 58, 66, 113, 209] |  |  | NEG 2%, BELOW 79% |  |  |  |  | Troponin [Mass/volume] in Serum or Plasma |
| 2314 | oma-tropon |  |  | 131 | 110 | 100% | name | 100 |  |  |  | BELOW 93% |  |  |  |  | Troponin [Mass/volume] in Serum or Plasma |
| 2315 | oma-u-kems |  |  | 761 | 529 | 100% | name | 100 |  |  |  |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 2316 | oma-u-kemseul |  |  | 234 | 194 | 100% | name | 100 |  |  |  |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 2317 | oma-u-tutk |  |  | 2419 | 1415 | 100% | name | 100 |  |  |  | POS 3%, NEG 18% |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 2318 | oma-u-tutk,u-alb |  |  | 1592 | 865 | 100% | name+values | 78.14 | [0, 0, 1, 1, 1, 1, 2, 2, 3] |  |  | POS 28%, NEG 6% |  |  |  |  | Albumin [Presence] in Urine by Test strip |
| 2319 | oma-u-tutk,u-alb-o |  |  | 962 | 640 | 100% | name+values | 32.74 | [0, 0, 0, 0, 0, 0, 1, 1, 2] |  |  | POS 15%, NEG 3% |  |  |  | Qualitative test (also semi-quantitative) | Albumin [Presence] in Urine by Test strip |
| 2320 | oma-u-tutk,u-eryt |  |  | 1589 | 866 | 100% | name+values | 67.59 | [0, 1, 1, 2, 2, 3, 3, 3, 4] |  |  | POS 40%, NEG 5% |  |  |  |  | Erythrocytes [Presence] in Urine by Test strip |
| 2321 | oma-u-tutk,u-eryt-o |  |  | 958 | 639 | 100% | name+values | 31.11 | [0, 0, 0, 0, 0, 1, 2, 3, 3] |  |  | POS 20%, NEG 3% |  |  |  | Qualitative test (also semi-quantitative) | Erythrocytes [Presence] in Urine by Test strip |
| 2322 | oma-u-tutk,u-gluk |  |  | 1602 | 866 | 100% | name+values | 86.52 | [0, 0, 0, 0, 0, 0, 1, 2, 4] |  |  | POS 4%, NEG 9% |  |  |  |  | Glucose [Presence] in Urine by Test strip |
| 2323 | oma-u-tutk,u-gluk-o |  |  | 961 | 640 | 100% | name+values | 24.77 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  | POS 2%, NEG 5% |  |  |  | Qualitative test (also semi-quantitative) | Glucose [Presence] in Urine by Test strip |
| 2324 | oma-u-tutk,u-keto-o |  |  | 962 | 641 | 100% | name+values | 25.68 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  |  | POS 5%, NEG 5% |  |  |  | Qualitative test (also semi-quantitative) | Ketones [Presence] in Urine by Test strip |
| 2325 | oma-u-tutk,u-leuk |  |  | 1604 | 869 | 100% | name+values | 68.64 | [0, 1, 1, 2, 2, 3, 3, 3, 3] |  |  | POS 38%, NEG 5% |  |  |  |  | Leukocytes [Presence] in Urine by Test strip |
| 2326 | oma-u-tutk,u-leuk-o |  |  | 970 | 643 | 100% | name+values | 28.66 | [0, 0, 0, 0, 0, 1, 2, 3, 3] |  |  | POS 19%, NEG 3% |  |  |  | Qualitative test (also semi-quantitative) | Leukocytes [Presence] in Urine by Test strip |
| 2327 | oma-u-tutk,u-nitr |  |  | 1599 | 867 | 100% | name+values | 89.12 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  |  | POS 12%, NEG 10% |  |  |  |  | Nitrite [Presence] in Urine by Test strip |
| 2328 | oma-u-tutk,u-nitr-o |  |  | 968 | 642 | 100% | name+values | 30.68 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  | POS 7%, NEG 5% |  |  |  | Qualitative test (also semi-quantitative) | Nitrite [Presence] in Urine by Test strip |
| 2329 | oma-u-tutk,u-ph |  |  | 2541 | 1480 | 100% | name+values | 2.44 | [5, 5, 5, 5, 6, 6, 6, 7, 7] |  |  |  |  |  |  |  | pH of Urine by Test strip |
| 2330 | p-omagluk | mmol/l | mmol/l | 1464 | 1043 | 11% | name+unit+values | 0 | [5.5, 6, 6.4, 6.8, 7.3, 7.8, 8.5, 9.5, 12] |  |  |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 2331 | p-omagluk |  |  | 11398 | 4352 | 89% | name | 100 |  |  |  |  |  |  | Plasma |  | Glucose [Moles/volume] in Serum or Plasma |
| 2332 | pt-omaekg |  |  | 522 | 375 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 12 lead EKG panel |
| 2333 | ts-tmrfuus |  |  | 150 | 143 | 100% | name | 100 |  |  | N[120] |  |  |  | Tissue |  | Tumor gene fusion panel - Tissue |

