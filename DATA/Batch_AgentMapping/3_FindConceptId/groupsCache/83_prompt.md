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
Here is group 83.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 1.000 | 6,953,000 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 1.000 | 394,980,000 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 1.000 | 220,360 |
| 3024731 | MCV [Entitic mean volume] in Red Blood Cells | LOINC | TRUE | fL | 1.000 | 360,858,490 |
| 3020630 | Protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 233,663,530 |
| 3964626 | Phosphatidylethanol panel - Blood | LOINC | TRUE |  | 0.967 | 0 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 3003338 | MCHC [Entitic Mass/volume] in Red Blood Cells | LOINC | TRUE | g/L | 0.936 | 412,003,450 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.931 | 2,422,920 |
| 46234771 | C reactive protein [Moles/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | nmol/L | 0.921 | 1,340 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.915 | 9,094,230 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.906 | 164,060 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.892 | 3,170,000 |
| 3023599 | MCV [Entitic mean volume] in Red Blood Cells by Automated count | LOINC | TRUE | fL | 0.889 | 221,833,740 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3035941 | MCH [Entitic mass] | LOINC | TRUE | pg | 0.886 | 347,881,280 |
| 1469680 | Protein [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.885 | 0 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3040026 | Transferrin.carbohydrate deficient panel - Serum or Plasma | LOINC | TRUE |  | 0.879 | 0 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.872 | 544,310 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 40762530 | MCHC [Entitic Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.869 | 232,970 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.867 | 64,470 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.867 | 0 |
| 3033229 | Signal Recognition Particle (SRP) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 14,980 |
| 3018676 | Antithrombin [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[iU]/L | 0.865 | 34,400 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.864 | 0 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.862 | 487,640 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.854 | 72,776,170 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.854 | 1,518,890 |
| 3008009 | Antithrombin Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.846 | 25,090 |
| 3027984 | Protein [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.845 | 26,960 |
| 46235199 | Phosphatidylethanol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.844 | 1,050 |
| 37208676 | Protein mass concentration in serum | SNOMED | TRUE |  | 0.842 | 0 |
| 3034254 | C reactive protein [Quintile] in Serum or Plasma by High sensitivity method | LOINC | TRUE |  | 0.840 | 5,440 |
| 3033658 | Prothrombin time (PT) actual/Normal | LOINC | TRUE | % | 0.837 | 8,572,880 |
| 3041381 | Signal Recognition Particle (SRP) Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.837 | 0 |
| 40762274 | C reactive protein [Mass/volume] in Cerebral spinal fluid by High sensitivity method | LOINC | TRUE | mg/L | 0.837 | 0 |
| 1175924 | Transferrin.carbohydrate deficient and Apolipoprotein C-III panel - Serum or Plasma | LOINC | TRUE |  | 0.835 | 0 |
| 3005029 | Protein [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.834 | 485,620 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.832 | 246,772,240 |
| 3051341 | MCH [Entitic mass] in Cord blood | LOINC | TRUE | pg | 0.831 | 11,720 |
| 40766285 | Signal Recognition Particle (SRP) Ab [Presence] in Serum or Plasma by Immunoblot | LOINC | TRUE |  | 0.830 | 8,410 |
| 3009744 | MCHC [Entitic Mass/volume] in Red Blood Cells by Automated count | LOINC | TRUE | g/L | 0.829 | 210,549,670 |
| 37208675 | Protein mass concentration in plasma | SNOMED | TRUE |  | 0.825 | 0 |
| 3051314 | MCHC [Entitic Mass/volume] in Red Blood Cells from Cord blood | LOINC | TRUE | g/L | 0.825 | 1,350 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.822 | 192,170 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.821 | 58,160 |
| 648514 | Signal Recognition Particle (SRP) Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.817 | 0 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 3012030 | MCH [Entitic mass] by Automated count | LOINC | TRUE | pg | 0.814 | 223,843,360 |
| 1091125 | Protein.monoclonal [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.811 | 0 |
| 42529067 | Signal Recognition Particle (SRP) IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.810 | 0 |
| 40762531 | MCH [Entitic substance] | LOINC | TRUE | fmol | 0.810 | 71,840 |
| 1616762 | Signal Recognition Particle (SRP) IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.809 | 0 |
| 1092447 | Signal Recognition Particle (SRP) Ab [Units/volume] in Serum Qualitative | LOINC | TRUE |  | 0.806 | 0 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.803 | 18,259,490 |
| 3016005 | Antithrombin Ag [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | mg/L | 0.800 | 15,100 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.798 | 7,019,740 |
| 4004235 | Carbohydrate deficient transferrin measurement | SNOMED | TRUE |  | 0.797 | 16,300 |
| 3014914 | Antithrombin [Moles/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE |  | 0.794 | 5,490 |
| 3023542 | Prothrombin index in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.790 | 2,580 |
| 3051950 | MCV [Entitic mean volume] in Cord blood | LOINC | TRUE | fL | 0.790 | 5,060 |
| 3040824 | Signal Recognition Particle (SRP) Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.790 | 0 |
| 3049858 | Reticulocyte mean volume [Entitic volume] in Reticulocytes | LOINC | TRUE | fL | 0.788 | 17,080 |
| 3039385 | Mean sphered cell volume [Entitic volume] in Red Blood Cells | LOINC | TRUE | fL | 0.788 | 0 |
| 1091858 | Prothrombin time (PT) factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE |  | 0.787 | 0 |
| 44805829 | Signal recognition particle IgG antibody measurement | SNOMED | TRUE |  | 0.786 | 0 |
| 40766287 | aPTT actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.785 | 0 |
| 3040469 | Prothrombin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.784 | 0 |
| 46285118 | Prothrombin time ratio | SNOMED | TRUE |  | 0.784 | 818,670 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.783 | 359,320 |
| 3050937 | sp100 Ab [Presence] in Serum | LOINC | TRUE |  | 0.781 | 0 |
| 37169101 | Erythrocytes MCV (mean corpuscular volume) in blood | SNOMED | TRUE |  | 0.779 | 0 |
| 40765004 | MCH [Entitic mass] in Fetus by Automated count | LOINC | TRUE | pg | 0.776 | 0 |
| 3015449 | Antithrombin Ag [Moles/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE |  | 0.775 | 0 |
| 646647 | Antithrombin Ag [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.775 | 0 |
| 3002681 | Prothrombin Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.774 | 0 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.772 | 3,020 |
| 44816559 | Phosphatidylethanol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.771 | 15,780 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 0 |
| 37393851 | MCV - Mean corpuscular volume | SNOMED | TRUE |  | 0.768 | 10,899,750 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 3052708 | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.768 | 5,860 |
| 40765003 | MCV [Entitic mean volume] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | fL | 0.766 | 4,570 |
| 3041133 | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.766 | 0 |
| 3003031 | Transferrin.carbohydrate deficient.disialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.765 | 10,830 |
| 37393850 | MCHC - Mean corpuscular haemoglobin concentration | SNOMED | TRUE |  | 0.763 | 0 |
| 37020917 | Transferrin.carbohydrate deficient.disialo/Transferrin.total standardized per IFCC-RMP for CDT in Serum or Plasma | LOINC | TRUE | % | 0.760 | 0 |
| 40765007 | MCHC [Entitic Mass/volume] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | g/L | 0.760 | 0 |
| 3034154 | Transferrin.carbohydrate deficient.trisialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.759 | 0 |
| 3038215 | Transferrin.carbohydrate deficient.tetrasialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.757 | 0 |
| 3022519 | Antithrombin [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.756 | 5,430 |
| 4268295 | Plasma antithrombin III activity | SNOMED | TRUE |  | 0.750 | 1,162,770 |
| 3009608 | Thromboglobulin [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.749 | 0 |
| 37170975 | Carbohydrate deficient transferrin arbitrary concentration in plasma | SNOMED | TRUE |  | 0.743 | 0 |
| 3005268 | Transferrin.carbohydrate deficient [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.742 | 17,440 |
| 3039326 | INR in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | 1 | 0.740 | 0 |
| 4021133 | Phosphoethanolamine measurement | SNOMED | TRUE |  | 0.726 | 0 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 3046629 | Coagulation factor II inhibitor [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.716 | 1,050 |
| 4260903 | Plasma phosphoethanolamine measurement | SNOMED | TRUE |  | 0.715 | 0 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.713 | 30,113,660 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.710 | 795,060 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.699 | 0 |
| 3042392 | Prothrombin time (PT) PIVKA insensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.698 | 0 |
| 645943 | Phosphatidylethanolamine Ab [Measurement] in Serum | LOINC | FALSE |  | 0.691 | 0 |
| 3017142 | Phosphoethanolamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.690 | 0 |
| 4039199 | Measurement of phosphatidylethanolamine antibody | SNOMED | TRUE |  | 0.689 | 0 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.683 | 0 |
| 1001913 | Ethyl sulfate and Ethyl glucuronide panel - Urine | LOINC | TRUE |  | 0.681 | 0 |
| 3017324 | Toxicology panel - Blood | LOINC | TRUE |  | 0.677 | 4,180 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3697 | -srp |  |  | 819 | 714 | 100% | name | 100 |  |  | A[6] | POS <1%, NEG 98% |  |  |  |  | Signal recognition particle Ab [Presence] in Serum |
| 3698 | b-hkrp | % | % | 1281 | 200 | 99% | name+unit+values | 0 | [35.4, 37.8, 39.4, 40.5, 41.5, 42.6, 43.7, 45, 46.8] | AF[35,46] AM[39,50] | N[1004];L[206] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 3699 | b-qr-crp | mg/l | mg/l | 1925 | 790 | 51% | name+unit+values | 0 | [7, 10, 13, 17, 23, 33, 46, 64, 90] |  | H[29] |  |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 3700 | b-qr-crp |  |  | 1846 | 816 | 49% | name+values | 78.87 | [9, 11, 13, 17, 24, 32, 45, 64, 90] |  |  | ABOVE <1%, BELOW 77% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 3701 | b-tt-inrv |  |  | 3466 | 162 | 100% | name+values | 0.35 | [1.9, 2.1, 2.2, 2.3, 2.5, 2.6, 2.8, 2.9, 3.3] | AF[2,3] AM[2,3] | A[914] |  |  |  | Blood |  | INR in Blood by Coagulation assay |
| 3702 | cb-tt-inrp |  |  | 7496 | 219 | 100% | name+values | 0.15 | [1.8, 2, 2.2, 2.4, 2.5, 2.7, 2.8, 3.1, 3.5] |  |  |  |  |  | Capillary blood |  | INR in Capillary blood by Coagulation assay |
| 3703 | cb-ttinrvt |  |  | 105 | 39 | 100% | name | 1.9 |  |  | A[59] |  |  |  | Capillary blood |  | INR in Capillary blood by Coagulation assay |
| 3704 | cp-crp | mg/l | mg/l | 2412 | 889 | 75% | name+unit+values | 0 | [6, 9.4, 14, 19, 27, 38, 52, 72, 108] | AF[0,10] AM[0,10] | N[540];A[1872] |  |  | C-reaktiivinen proteiini |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 3705 | cp-crp |  |  | 820 | 543 | 25% | name | 100 |  | AF[0,10] AM[0,10] | N[773];A[47] | ABOVE 5%, BELOW 90% |  | C-reaktiivinen proteiini |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 3706 | e-mchcp | g/l | g/l | 1281 | 194 | 99% | name+unit+values | 0 | [315, 319, 322, 324, 327, 329, 333, 336, 340] | AF[320,355] AM[320,355] | N[1004];L[266];H[11] |  |  |  | Erythrocyte |  | MCHC [Mass/volume] in Red Blood Cells |
| 3707 | e-mchp | pg | pg | 1279 | 194 | 99% | name+unit+values | 0 | [27.5, 28.5, 28.9, 29.4, 29.8, 30.3, 30.7, 31.3, 32.1] | AF[27,33] AM[27,33] | N[1146];L[92];H[41] |  |  |  | Erythrocyte |  | MCH [Entitic mass] in Red Blood Cells |
| 3708 | e-mcvp | fl | fl | 1282 | 194 | 99% | name+unit+values | 0 | [85, 86.9, 88.4, 89.5, 90.6, 92, 93.2, 94.5, 97.2] | AF[82,98] AM[82,98] | N[1126];L[56];H[100] |  |  |  | Erythrocyte |  | MCV [Entitic mean volume] in Red Blood Cells |
| 3709 | oma-crp | mg/l | mg/l | 23782 | 11341 | 63% | name+unit+values | 0 | [6, 8, 11, 16, 22, 30, 42, 61, 96] | AF[8,10] AM[8,10] | N[274];L[380];H[1565] |  |  | C-reaktiivinen proteiini |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 3710 | oma-crp |  |  | 13954 | 8690 | 37% | name | 100 |  | AF[8,10] AM[8,10] | N[151];L[1219];H[24] | ABOVE 2%, BELOW 93% |  | C-reaktiivinen proteiini |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 3711 | oma-p-crp |  | mg/l | 14773 | 6234 | 100% | name+unit+values | 38.72 | [6, 8, 11, 15, 21, 30, 43, 63, 96] |  |  | ABOVE 1%, BELOW 35% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 3712 | p-at3-spr | % | % | 329 | 313 | 73% | name+unit+values | 0 | [87, 91, 95, 98, 100, 103, 107, 110, 116] | AF[87,111] | A[88] |  |  |  | Plasma |  | Antithrombin [Units/volume] in Plasma |
| 3713 | p-at3-spr |  |  | 124 | 118 | 27% | name+values | 5.65 | [91, 95, 99, 101, 104, 106, 108, 112, 116] | AF[87,111] AM[87,111] | A[32] |  |  |  | Plasma |  | Antithrombin [Units/volume] in Plasma |
| 3714 | p-hs-crp | mg/l | mg/l | 1316 | 502 | 95% | name+unit+values | 0 | [0.3, 0.5, 0.7, 1, 1.3, 1.8, 2.55, 3.8, 6.2] | AF[0,3] AM[0,3] | A[287];H[54] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 3715 | p-tt-inrp |  |  | 182 | 33 | 92% | name | 0.55 |  |  | N[158] |  |  |  | Plasma |  | INR in Plasma by Coagulation assay |
| 3716 | p-tt-inrqc | inr | inr | 767 | 157 | 71% | name+unit+values | 0 | [1.9, 2, 2.2, 2.4, 2.5, 2.6, 2.8, 3.1, 3.5] | AF[0.9,1.2] AM[0.9,1.2] | A[759] |  |  |  | Plasma |  | INR in Plasma by Coagulation assay |
| 3717 | p-tt-inrqc |  |  | 311 | 103 | 29% | name+values | 18.01 | [1.9, 2.1, 2.3, 2.4, 2.5, 2.7, 2.8, 3, 3.4] | AF[0.9,1.2] AM[0.9,1.2] | A[176];H[80] |  |  |  | Plasma |  | INR in Plasma by Coagulation assay |
| 3718 | p-tt-spa | % | % | 450 | 400 | 78% | name+unit+values | 0.22 | [62, 74, 80, 87, 92, 97, 102, 110, 122] | AF[72,130] AM[70,130] | N[12];A[120] |  |  |  | Plasma |  | Prothrombin time (PT).actual/normal [Ratio] in Plasma by Coagulation assay |
| 3719 | p-tt-spa |  |  | 124 | 120 | 22% | name+values | 12.9 | [77, 84, 89, 96, 101, 107, 113, 120, 128] | AF[75,123] AM[75,123] | A[28] | ABOVE 6% |  |  | Plasma |  | Prothrombin time (PT).actual/normal [Ratio] in Plasma by Coagulation assay |
| 3720 | p-tt-spr | % | % | 512 | 464 | 84% | name+unit+values | 0.2 | [72, 81, 86, 90, 95, 100, 107, 112, 124] | AF[75,123] AM[75,123] | A[115] |  |  |  | Plasma |  | Prothrombin time (PT).actual/normal [Ratio] in Plasma by Coagulation assay |
| 3721 | p-ttinrsp | inr | inr | 478 | 443 | 83% | name+unit+values | 0.21 | [0.9, 0.9, 0.9, 1, 1, 1, 1, 1.1, 1.1] |  |  |  |  |  | Plasma |  | INR in Plasma by Coagulation assay |
| 3722 | pt-tthscr1 |  |  | 145 | 112 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 3723 | s-hcrp | mg/l | mg/l | 6473 | 5098 | 52% | name+unit+values | 0 | [0.5, 0.7, 1, 1.4, 1.8, 2.3, 3.1, 4.4, 7.3] | AF[,3] | H[1975] |  |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 3724 | s-hcrp |  |  | 5999 | 4767 | 48% | name | 100 |  | AF[,3] AM[,3] MF[,3] |  | ABOVE <1%, BELOW 99% |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 3725 | s-hs-crp | mg/l | mg/l | 8813 | 3829 | 94% | name+unit+values | 0.05 | [0.31, 0.5, 0.73, 1, 1.38, 1.93, 2.79, 4.47, 8.13] | AF[0.05,3] AM[0.05,2.5] | N[1986];A[1035];H[1555] |  |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 3726 | s-hs-crp |  |  | 537 | 384 | 6% | name+values | 75.98 | [0.3, 0.5, 0.81, 1.04, 1.4, 1.79, 2.79, 4.35, 9.6] | AF[0.05,3] AM[0.05,2.5] | N[38];A[46] | ABOVE 1%, BELOW 71% |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 3727 | s-seerp |  |  | 167 | 61 | 100% | name | 100 |  |  | N[55] |  |  |  | Serum |  | Protein [Mass/volume] in Serum or Plasma |
| 3728 | s-ucrp | mg/l | mg/l | 3231 | 1928 | 88% | name+unit+values | 0 | [0.4, 0.6, 1, 1.4, 1.9, 2.8, 4.2, 6.4, 10] | AF[,3] | A[1278] |  |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 3729 | s-ucrp |  |  | 422 | 361 | 12% | name+values | 45.97 | [1, 1, 1, 2, 2, 3, 4, 5, 7] | AF[,3] | A[81] | BELOW 45% |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 3730 | srp |  |  | 1434 | 1287 | 100% | name | 100 |  |  | N[26] | POS <1%, NEG 91% |  |  |  |  | Signal recognition particle Ab [Presence] in Serum |
| 3731 | tth-scng |  |  | 143 | 143 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3732 | tth-scrcdt |  |  | 6584 | 5855 | 100% | name | 100 |  |  |  |  |  |  |  |  | Carbohydrate-deficient transferrin screening panel - Serum or Plasma |
| 3733 | tth-screen |  |  | 64145 | 47720 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3734 | tth-screenlaajapethnextgen |  |  | 598 | 549 | 100% | name | 100 |  |  |  |  |  |  |  |  | Phosphatidylethanol screening panel - Blood |
| 3735 | tth-screennextgen |  |  | 19213 | 17571 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3736 | tth-screenpethnextgen |  |  | 3291 | 3101 | 100% | name | 100 |  |  |  |  |  |  |  |  | Phosphatidylethanol screening panel - Blood |
| 3737 | tth-screensuppea |  |  | 315 | 300 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3738 | tth-scrlaa |  |  | 2683 | 2311 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 3739 | tth-scrpet |  |  | 748 | 737 | 100% | name | 100 |  |  |  |  |  |  |  |  | Phosphatidylethanol screening panel - Blood |
| 3740 | tth-scrsup |  |  | 3842 | 3599 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |

