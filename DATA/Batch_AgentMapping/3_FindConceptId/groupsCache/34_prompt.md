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
Here is group 34.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 1.000 | 30,113,660 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 1.000 | 3,020 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 1.000 | 394,980,000 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 107,300,520 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 2,402,890 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 375,926,800 |
| 3036588 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum | LOINC | TRUE |  | 1.000 | 15,340 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 1.000 | 682,320 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 1.000 | 1,537,530 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 1.000 | 125,016,930 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3046279 | Procalcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 3,378,780 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3009628 | Neutrophil cytoplasmic Ab [Presence] in Serum | LOINC | TRUE |  | 0.977 | 121,560 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3000423 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.962 | 63,960 |
| 1091466 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum | LOINC | TRUE |  | 0.949 | 0 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.948 | 124,890 |
| 647872 | Neutrophil cytoplasmic Ab.perinuclear.IgG [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.942 | 0 |
| 3005080 | Thrombin time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.941 | 1,570 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.937 | 0 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.933 | 702,620 |
| 3041690 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.931 | 14,460 |
| 44817130 | Procalcitonin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.929 | 412,750 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.927 | 795,060 |
| 1988947 | Procalcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.927 | 0 |
| 646007 | Neutrophil cytoplasmic Ab.perinuclear.IgA [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.925 | 0 |
| 648404 | Procalcitonin [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.922 | 0 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.920 | 83,690 |
| 3032077 | Neutrophil cytoplasmic Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.918 | 21,080 |
| 646231 | Neutrophil cytoplasmic Ab.perinuclear [Measurement] in Serum | LOINC | FALSE |  | 0.917 | 0 |
| 3043453 | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum | LOINC | TRUE | 1 | 0.916 | 18,110 |
| 3022600 | Neutrophil cytoplasmic IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 186,780 |
| 3036073 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum | LOINC | TRUE |  | 0.915 | 20,170 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.915 | 9,094,230 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3019631 | Plasmodium sp identified in Blood by Thick film | LOINC | TRUE |  | 0.913 | 3,400 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.912 | 3,919,530 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.912 | 71,900 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3038458 | Plasmodium sp [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.908 | 0 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.907 | 102,780 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 21,580 |
| 42868409 | Thrombin time.high dose in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.905 | 0 |
| 649327 | Procalcitonin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.905 | 0 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.904 | 765,260 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 836,870 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.902 | 4,651,140 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.901 | 4,841,100 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.898 | 2,700 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.898 | 0 |
| 3041133 | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.897 | 0 |
| 3018030 | Neutrophil cytoplasmic Ab.perinuclear [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.897 | 5,380 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.896 | 242,730 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 3005878 | Neutrophil cytoplasmic IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.895 | 0 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.894 | 7,220 |
| 3042436 | aPTT in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.894 | 0 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 40762125 | Lactate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.893 | 489,350 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.892 | 3,170,000 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.891 | 0 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.890 | 11,507,800 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.890 | 28,332,170 |
| 40766287 | aPTT actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.889 | 0 |
| 3021592 | Neutrophil cytoplasmic IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.889 | 0 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.888 | 0 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.887 | 0 |
| 40763951 | Prothrombin time (PT) in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | s | 0.887 | 0 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.887 | 213,920,280 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3026893 | Collection duration of Specimen | LOINC | TRUE | h | 0.886 | 47,710 |
| 3014749 | Leukocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.886 | 4,275,810 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.885 | 5,093,210 |
| 3045414 | Leukocytes [Presence] in Urine | LOINC | TRUE |  | 0.885 | 1,498,510 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 3000348 | Leukocyte esterase [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.884 | 121,712,060 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.883 | 409,190 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.883 | 0 |
| 3045509 | PT and aPTT panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.882 | 160,480 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.882 | 1,178,870 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.881 | 0 |
| 3003129 | Base excess in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.880 | 420,320 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3010463 | Neutrophil cytoplasmic Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.879 | 0 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 267,765,170 |
| 3016193 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.878 | 54,260 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.878 | 0 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 0.877 | 197,850 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 1092245 | Leukocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.875 | 0 |
| 40759053 | Lactate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 37161966 | Procalcitonin mass concentration in serum | SNOMED | TRUE |  | 0.874 | 0 |
| 3002978 | Plasmodium sp identified in Blood by Thin film | LOINC | TRUE |  | 0.874 | 0 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.874 | 0 |
| 3001657 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood | LOINC | TRUE | 10*9/L | 0.873 | 1,860,570 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.872 | 544,310 |
| 3030988 | Plasmodium sp Ag [Presence] in Blood | LOINC | TRUE |  | 0.872 | 0 |
| 3052968 | aPTT in Platelet poor plasma by Coagulation assay --after addition of APC | LOINC | TRUE | s | 0.870 | 10,610 |
| 3019634 | Microscopic observation [Identifier] in Tissue by Wright stain | LOINC | TRUE |  | 0.870 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.870 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.869 | 232,970 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.869 | 24,690 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.868 | 1,687,850 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.868 | 144,830 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.868 | 0 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.868 | 0 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.867 | 64,470 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.867 | 0 |
| 37168951 | Procalcitonin mass concentration in plasma | SNOMED | TRUE |  | 0.866 | 0 |
| 43055554 | Base excess.100% oxygenated [Moles/volume] standard in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.865 | 72,776,170 |
| 43055557 | Base excess.100% oxygenated [Moles/volume] standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.864 | 0 |
| 3016717 | Microscopic observation [Identifier] in Tissue by Steiner stain | LOINC | TRUE |  | 0.864 | 0 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.864 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.864 | 49,040 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.862 | 5,921,990 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.862 | 487,640 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.861 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3040340 | Leukocytes [Presence] in Urine by Visual | LOINC | TRUE |  | 0.859 | 3,590 |
| 3026613 | Base excess standard in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.859 | 34,070 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.858 | 13,290 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.858 | 295,160 |
| 3048415 | Thrombin time in Platelet poor plasma by Coagulation assay --after addition of heparinase | LOINC | TRUE | s | 0.857 | 1,250 |
| 42868544 | Hantavirus puumala IgM Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.857 | 0 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.857 | 2,900 |
| 3023542 | Prothrombin index in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.857 | 2,580 |
| 3020784 | Hemoglobin A2/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.857 | 751,980 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 3004559 | Base deficit in Venous blood | LOINC | TRUE | mmol/L | 0.853 | 232,970 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3042804 | Leukocyte esterase+Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.852 | 167,470 |
| 645971 | Hantavirus puumala IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.852 | 0 |
| 3031973 | Hemoglobin A/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.851 | 37,940 |
| 3030830 | pH of Body fluid by Test strip | LOINC | TRUE | [pH] | 0.851 | 0 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 42868545 | Hantavirus puumala IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.851 | 0 |
| 3022547 | Leukocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.849 | 407,940 |
| 3010153 | Plasmodium sp identified in Tissue by Thick film | LOINC | TRUE |  | 0.849 | 0 |
| 3040517 | Leukocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.849 | 379,610 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3002957 | Hemoglobin A3/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.848 | 0 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 40762352 | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol | LOINC | TRUE | % | 0.847 | 2,545,970 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3030327 | pH of Capillary blood from Fetus | LOINC | TRUE | [pH] | 0.845 | 0 |
| 3007339 | Hemoglobin H/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.844 | 0 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.844 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.843 | 7,019,740 |
| 40763086 | Leukocyte esterase [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.842 | 754,820 |
| 40765129 | Hemoglobin A1c/Hemoglobin.total in Blood by JDS/JSCC protocol | LOINC | TRUE | % | 0.841 | 0 |
| 3022670 | pH of Venous cord blood | LOINC | TRUE | [pH] | 0.841 | 114,270 |
| 37173653 | Puumala virus IgG antibody in serum immunoassay qualitative result | SNOMED | TRUE |  | 0.838 | 0 |
| 3052990 | Drugs of abuse panel - Meconium | LOINC | TRUE |  | 0.838 | 0 |
| 40761899 | Leukocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.837 | 94,940 |
| 43055234 | pH of Vaginal fluid by Test strip | LOINC | TRUE | [pH] | 0.836 | 0 |
| 1175815 | Drugs of abuse panel - Tissue | LOINC | TRUE |  | 0.835 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.834 | 0 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 0.833 | 15,315,560 |
| 649469 | Hantavirus puumala IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.833 | 0 |
| 3047319 | Plasmodium sp Ag [Presence] in Blood by Immunoassay | LOINC | TRUE |  | 0.831 | 0 |
| 3016750 | Collection duration of Urine | LOINC | TRUE | h | 0.831 | 1,005,460 |
| 3010989 | Calcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.830 | 111,180 |
| 3019199 | Base deficit in Capillary blood | LOINC | TRUE | mmol/L | 0.830 | 216,190 |
| 1616922 | Base excess in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.825 | 0 |
| 3006454 | Hantavirus puumala IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.824 | 0 |
| 3964760 | Hantavirus puumala IgM Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.820 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.819 | 0 |
| 3021990 | Hantavirus puumala IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.816 | 0 |
| 3004446 | Plasmodium sp identified in Blood by Light microscopy | LOINC | TRUE |  | 0.814 | 6,780 |
| 3023001 | Base excess in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.814 | 275,340 |
| 43055555 | Base excess.100% oxygenated [Moles/volume] standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.812 | 0 |
| 44806428 | pH of umbilical cord venous blood | SNOMED | TRUE |  | 0.811 | 0 |
| 3007435 | Base excess in Venous cord blood by calculation | LOINC | TRUE | mmol/L | 0.811 | 114,250 |
| 3049710 | Thrombin time.factor substitution in Platelet poor plasma by Coagulation assay --immediately after addition of bovine thrombin | LOINC | TRUE | s | 0.811 | 2,030 |
| 3966530 | Hantavirus puumala IgG Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.810 | 0 |
| 3016012 | Hantavirus puumala IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.809 | 0 |
| 3030537 | Base excess in Capillary blood from Fetus by calculation | LOINC | TRUE | mmol/L | 0.806 | 0 |
| 3012501 | Base excess in Blood by calculation | LOINC | TRUE | mmol/L | 0.806 | 2,510,070 |
| 3017294 | Collection duration of Stool | LOINC | TRUE | h | 0.806 | 6,960 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.806 | 3,403,090 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 0.805 | 125,271,600 |
| 3040135 | pH of Capillary blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.804 | 0 |
| 40771046 | pH of Peritoneal fluid by Test strip | LOINC | TRUE | [pH] | 0.800 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 3041622 | Parasite identified in Blood by Thick film | LOINC | TRUE |  | 0.798 | 1,200 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.798 | 0 |
| 3965143 | Calprotectin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.795 | 0 |
| 3050655 | Plasmodium sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.794 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 0.791 | 28,990,570 |
| 40760087 | Plasmodium sp Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.787 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 3003309 | Hemoglobin A1c/Hemoglobin.total in Blood by Electrophoresis | LOINC | TRUE | % | 0.777 | 22,940 |
| 3018840 | Calcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.774 | 0 |
| 40770969 | pH of Synovial fluid by Test strip | LOINC | TRUE | [pH] | 0.772 | 0 |
| 3052350 | Collection duration of Dialysis fluid | LOINC | TRUE | h | 0.771 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 36032094 | Hemoglobin A1c/Hemoglobin.total in DBS | LOINC | TRUE | % | 0.765 | 23,240 |
| 3014910 | Collection duration of Gastric fluid | LOINC | TRUE | min | 0.765 | 0 |
| 3043544 | IgE [Presence] in Serum | LOINC | TRUE |  | 0.764 | 40,510 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 606776 | Finding of venous blood pH | SNOMED | TRUE |  | 0.756 | 0 |
| 3006598 | pH of Arterial cord blood | LOINC | TRUE | [pH] | 0.755 | 1,096,240 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.748 | 0 |
| 44786996 | Sodium and Potassium panel [Moles/volume] - Blood | LOINC | TRUE |  | 0.747 | 0 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.743 | 404,160 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3045783 | Sodium and Potassium panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.723 | 0 |
| 3039686 | IgE Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.718 | 5,030 |
| 3037889 | Nuclear Ab.histone reactive [Presence] in Serum | LOINC | TRUE |  | 0.715 | 0 |
| 36660087 | Specimen Collection procedure comment | LOINC | TRUE |  | 0.704 | 0 |
| 3001307 | Neutrophil Ab [Presence] in Serum | LOINC | TRUE |  | 0.703 | 7,470 |
| 3015759 | IgM [Presence] in Serum | LOINC | TRUE |  | 0.703 | 0 |
| 3000636 | Histone Ab [Presence] in Serum | LOINC | TRUE |  | 0.701 | 20,000 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.700 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 3035293 | Fc epsilon RI Ab [Presence] in Serum | LOINC | TRUE |  | 0.692 | 0 |
| 3018291 | Platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.689 | 12,370 |
| 3030590 | Histone IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.687 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.682 | 0 |
| 40769406 | Specimen type | LOINC | TRUE |  | 0.678 | 2,876,440 |
| 1176375 | Specimen collection setting type | LOINC | TRUE |  | 0.676 | 87,350 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.674 | 0 |
| 1176344 | Sample collection timing related to drug dose | LOINC | TRUE |  | 0.673 | 0 |
| 3031585 | Age of Blood specimen | LOINC | TRUE | h | 0.673 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.654 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 36659643 | Aldosterone and sodium panel - 24 hour Urine | LOINC | TRUE |  | 0.647 | 0 |
| 4208938 | Sodium measurement, blood | SNOMED | TRUE |  | 0.643 | 49,241,260 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.638 | 0 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.638 | 19,566,170 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.632 | 0 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1558 | -eiaikaa |  |  | 215 | 204 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1559 | b-ghbpika |  |  | 141 | 51 | 100% | name | 0 |  |  | A[118] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 1560 | b-hb-pika |  |  | 376 | 254 | 100% | name+values | 0.53 | [96, 106, 115, 122, 129, 133, 138, 143, 150] |  |  |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 1561 | b-hb/pika | g/l | g/l | 2581 | 1425 | 99% | name+unit+values | 0 | [102, 113, 119, 124, 129, 134, 139, 144, 152] | AF[117,155] AM[134,167] MF[117,155] MM[124,161] | N[1596];L[886];H[99] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 1562 | b-hbpika | g/l | g/l | 178 | 158 | 73% | name+unit+values | 0 | [104, 116, 124, 129, 134, 137, 142, 147, 154] |  | A[58] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 1563 | b-leuk-pika | e9/l | e9/l | 480 | 247 | 100% | name+unit+values | 0 | [4.9, 6, 6.8, 7.6, 8.3, 9.4, 10.6, 11.9, 13.7] |  |  |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 1564 | b-leupika | e9/l | e9/l | 122 | 113 | 90% | name+unit+values | 0 | [5.3, 6.2, 6.8, 7.4, 8, 8.9, 9.5, 10.2, 12.8] |  | A[55] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 1565 | b-napika | mmol/l | mmol/l | 126 | 102 | 100% | name+unit+values | 0 | [130, 134, 137, 139, 139, 140, 141, 141, 143] |  | L[34] |  |  |  | Blood |  | Sodium [Moles/volume] in Blood |
| 1566 | c-ancapika |  |  | 101 | 99 | 100% | name | 100 |  |  | A[7] | NEG 85% |  |  |  |  | Neutrophil cytoplasmic Ab.cytoplasmic [Presence] in Serum |
| 1567 | cb-bepika |  |  | 3207 | 1197 | 100% | name+values | 7.3 | [-4, -2, 0, 1, 2, 4, 5, 8, 12] | AF[-2.5,2.5] AM[-2.5,2.5] | A[1953] |  |  |  | Capillary blood |  | Base excess [Moles/volume] in Capillary blood |
| 1568 | cb-phpika |  |  | 1702 | 713 | 100% | name+values | 0.29 | [7.36, 7.39, 7.4, 7.41, 7.42, 7.43, 7.45, 7.46, 7.48] | AF[7.35,7.45] AM[7.35,7.45] | A[542] |  |  |  | Capillary blood |  | pH of Capillary blood |
| 1569 | ghbpika | mmol/mol | mmol/mol | 158 | 43 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 1570 | hb-pika | g/l | g/l | 1804 | 1117 | 73% | name+unit+values | 0 | [98, 110, 116, 122, 128, 132, 138, 144, 153] | AF[117,155] AM[134,167] | A[369] |  |  |  | Hemoglobin |  | Hemoglobin [Mass/volume] in Blood |
| 1571 | hb-pika |  |  | 651 | 463 | 27% | name+values | 4.92 | [95, 111, 120, 126, 130, 135, 140, 146, 155] |  | A[114] |  |  |  | Hemoglobin |  | Hemoglobin [Mass/volume] in Blood |
| 1572 | hbpika | g/l | g/l | 1142 | 860 | 78% | name+unit+values | 0 | [105, 119, 126, 131, 136, 140, 145, 150, 157] | AF[121,160] AM[139,173] | A[399] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 1573 | hbpika |  |  | 327 | 240 | 22% | name+values | 1.53 | [91, 104, 113, 120, 125, 130, 135, 143, 152] | AF[121,160] AM[139,173] MF[121,160] | N[95];L[108] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 1574 | hema-pika |  |  | 1349 | 986 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hematocrit [Volume Fraction] of Blood |
| 1575 | k-pika | mmol/l | mmol/l | 1408 | 726 | 98% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.4, 4.5] | AM[3.3,4.8] | A[107] |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 1576 | kpika | mmol/l | mmol/l | 2342 | 1467 | 99% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.4, 4.5] | AF[3.3,4.8] | A[162] |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 1577 | laktpika | mmol/l | mmol/l | 1191 | 889 | 99% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1.1, 1.3, 1.5, 1.8, 2.2, 3] | AM[0.6,2.4] | A[280] |  |  |  |  |  | Lactate [Moles/volume] in Blood |
| 1578 | leuk-pika | e9/l | e9/l | 978 | 751 | 65% | name+unit+values | 0 | [4.5, 5.3, 6, 6.6, 7.3, 8, 8.7, 9.7, 11.1] | AF[3.4,8.2] AM[3.4,8.2] | A[368] |  |  |  |  |  | Leukocytes [#/volume] in Blood |
| 1579 | leuk-pika |  |  | 526 | 375 | 35% | name+values | 5.51 | [4.8, 5.6, 6.3, 6.9, 7.6, 8.1, 9, 10.2, 12.2] |  | A[202] |  |  |  |  |  | Leukocytes [#/volume] in Blood |
| 1580 | leukpika | e9/l | e9/l | 793 | 476 | 77% | name+unit+values | 0 | [4.9, 5.8, 6.5, 7, 7.7, 8.2, 9, 10, 12] | AF[3.4,8.2] AM[3.4,8.2] | A[320] |  |  |  |  |  | Leukocytes [#/volume] in Blood |
| 1581 | leukpika |  |  | 236 | 132 | 23% | name+values | 1.27 | [4.6, 5.6, 6.5, 7.3, 8, 8.9, 9.7, 11, 13.4] |  |  |  |  |  |  |  | Leukocytes [#/volume] in Blood |
| 1582 | na-pika | mmol/l | mmol/l | 1412 | 725 | 98% | name+unit+values | 0 | [134, 137, 139, 140, 141, 142, 142, 143, 144] | AF[137,144] | A[371] |  |  |  | Nail |  | Sodium [Moles/volume] in Serum or Plasma |
| 1583 | nakglupika |  |  | 252 | 158 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sodium and Potassium and Glucose panel - Blood |
| 1584 | napika | mmol/l | mmol/l | 2339 | 1464 | 99% | name+unit+values | 0 | [133, 136, 138, 139, 140, 140, 141, 142, 143] | AF[137,144] | A[543] |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 1585 | p-ancapika |  |  | 101 | 100 | 100% | name | 100 |  |  |  | NEG 88% |  |  | Plasma |  | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum |
| 1586 | p-aptaika | s | s | 136 | 121 | 92% | name+unit+values | 0 | [32, 33, 34, 35, 36, 37, 39, 41, 47] |  | A[46] |  |  |  | Plasma |  | aPTT in Platelet poor plasma by Coagulation assay |
| 1587 | p-kpika | mmol/l | mmol/l | 302 | 229 | 98% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.9, 4, 4.1, 4.2, 4.3, 4.6] |  | A[20] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 1588 | p-napika | mmol/l | mmol/l | 305 | 229 | 100% | name+unit+values | 0 | [134, 136, 138, 139, 140, 141, 142, 143, 144] |  | A[95] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 1589 | p-pctpika | ug/l | ug/l | 141 | 108 | 79% | name+unit+values | 0 | [0.06, 0.08, 0.1, 0.12, 0.17, 0.24, 0.36, 0.71, 2.1] |  |  |  |  |  | Plasma |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 1590 | p-proaika | s | s | 395 | 52 | 100% | name+unit | 0 |  |  | N[286];L[42] |  |  |  | Plasma |  | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay |
| 1591 | p-traika | s | s | 153 | 147 | 43% | name+unit+values | 0 | [19, 19, 20, 20, 20, 21, 22, 23, 26] |  | A[17] |  |  |  | Plasma |  | Thrombin time in Platelet poor plasma by Coagulation assay |
| 1592 | p-traika |  |  | 206 | 199 | 57% | name | 80.1 |  |  |  |  |  |  | Plasma |  | Thrombin time in Platelet poor plasma by Coagulation assay |
| 1593 | paksupisar |  |  | 156 | 60 | 100% | name | 100 |  |  |  | NEG 75% |  |  |  |  | Plasmodium sp [Presence] in Blood by Thick film |
| 1594 | pt-ekg-pika |  |  | 240 | 185 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 12 lead EKG panel |
| 1595 | ras.aika |  |  | 28318 | 7898 | 100% | name | 100 |  |  |  |  |  |  |  |  | Specimen collection time |
| 1596 | s-puumpik |  |  | 2003 | 1738 | 100% | name | 100 |  |  | A[239] | POS 12%, NEG 84% |  |  | Serum |  | Puumala virus IgM Ab [Presence] in Serum |
| 1597 | s-urtikar |  |  | 182 | 176 | 100% | name | 100 |  |  | N[53] | POS 18%, NEG 78% |  |  | Serum |  | Basophil histamine release [Presence] in Serum |
| 1598 | ts-ihpika |  |  | 168 | 168 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Immune stain |
| 1599 | u-huumpika |  |  | 805 | 276 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Drugs of abuse panel - Urine |
| 1600 | u-huupika |  |  | 169 | 112 | 100% | name | 100 |  |  | N[7] |  |  |  | Urine |  | Drugs of abuse panel - Urine |
| 1601 | u-leuk-pik |  |  | 419 | 271 | 100% | name+values | 63.25 | [1, 1, 2, 2, 2, 2, 3, 3, 4] |  |  | NEG 57% |  |  | Urine |  | Leukocytes [Presence] in Urine by Test strip |
| 1602 | u-leuk-pika |  |  | 245 | 184 | 100% | name+values | 62.86 | [1, 1, 2, 2, 2, 3, 3, 3, 4] |  |  | NEG 55% |  |  | Urine |  | Leukocytes [Presence] in Urine by Test strip |
| 1603 | u-liuska-pika |  |  | 133 | 105 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 1604 | u-ph-pika |  |  | 666 | 388 | 100% | name+values | 1.5 | [5.5, 5.5, 5.5, 6, 6, 6, 6.5, 7, 7] |  |  |  |  |  | Urine |  | pH of Urine by Test strip |
| 1605 | vb-bepika | mmol/l | mmol/l | 574 | 484 | 62% | name+unit+values | 0 | [0, 1, 1, 2, 2, 3, 4, 5, 6] |  | A[285] |  |  |  | Venous blood |  | Base excess [Moles/volume] in Venous blood |
| 1606 | vb-bepika |  |  | 355 | 291 | 38% | name+values | 8.73 | [-9, -6, -5, -4, -3, -2, -2, -1, -1] |  | A[183] |  |  |  | Venous blood |  | Base excess [Moles/volume] in Venous blood |
| 1607 | vb-phpika |  |  | 933 | 716 | 100% | name+values | 0.32 | [7.31, 7.35, 7.36, 7.38, 7.39, 7.4, 7.42, 7.43, 7.45] |  | A[348] |  |  |  | Venous blood |  | pH of Venous blood |

