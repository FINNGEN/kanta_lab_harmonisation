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
Here is group 232.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 1.000 | 0 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 252,239,060 |
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 262,177,290 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 1.000 | 394,980,000 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 44816911 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 1.000 | 0 |
| 3048822 | levETIRAcetam [Moles/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 1.000 | 4,960 |
| 3017013 | Tricyclic antidepressants [Presence] in Urine | LOINC | TRUE |  | 1.000 | 292,880 |
| 3049056 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.980 | 12,020 |
| 3028956 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.976 | 74,400 |
| 3041559 | t(9;22)(q34.1;q11)(ABL1,BCR) b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.966 | 25,960 |
| 3039381 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.962 | 25,960 |
| 3042391 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.961 | 28,840 |
| 44816901 | inv(16)(p13.1;q22.1)(MYH11,CBFB) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.961 | 0 |
| 42529040 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.959 | 0 |
| 40758277 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.955 | 11,600 |
| 3013321 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.953 | 59,550 |
| 3964632 | inv(16)(p13.1;q22.1)(MYH11,CBFB) fusion transcript in Blood or Marrow by Molecular genetics method | LOINC | TRUE |  | 0.952 | 0 |
| 4087260 | Peak expiratory flow rate | SNOMED | TRUE |  | 0.951 | 1,465,220 |
| 46235711 | KRAS gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.950 | 0 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.948 | 613,875,770 |
| 3029271 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.946 | 3,090 |
| 44816908 | t(9;22)(q34.1;q11)(ABL1,BCR) e19a2 fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.946 | 0 |
| 3020666 | levETIRAcetam [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.945 | 163,730 |
| 44816907 | t(9;22)(q34.1;q11)(ABL1,BCR) b3a2 fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.943 | 0 |
| 40771901 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript/control transcript (International Scale) [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.941 | 41,100 |
| 44816909 | t(9;22)(q34.1;q11)(ABL1,BCR) e19a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.937 | 1,170 |
| 44816906 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.935 | 0 |
| 44816910 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.935 | 0 |
| 3032765 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.933 | 0 |
| 3025812 | Tricyclic antidepressants [Presence] in Urine by Immunoassay | LOINC | TRUE |  | 0.933 | 10,960 |
| 3011913 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript major break points [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.931 | 21,560 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.930 | 40,030 |
| 42868452 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.929 | 0 |
| 3034974 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.928 | 44,060 |
| 40758056 | t(9;22)(q34.1;q11)(ABL1,BCR) e19a2 fusion transcript [#/volume] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.928 | 0 |
| 3033239 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.928 | 19,440 |
| 3021302 | Basophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.924 | 1,744,760 |
| 3013429 | Basophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.921 | 140,363,950 |
| 3006006 | Tricyclic antidepressants [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.920 | 271,410 |
| 1259464 | KRAS Somatic mutation analysis in Tumor by Molecular genetics method | LOINC | TRUE |  | 0.918 | 0 |
| 42868762 | inv(16)(p13.1;q22.1)(MYH11,CBFB) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.916 | 0 |
| 42529041 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | 1 | 0.916 | 0 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.915 | 9,094,230 |
| 3044003 | Tricyclic antidepressants [Presence] in Specimen | LOINC | TRUE |  | 0.914 | 34,920 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.913 | 2,660 |
| 646099 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Specimen by Molecular genetics method | LOINC | FALSE |  | 0.912 | 0 |
| 43054952 | inv(16)(p13.1;q22.1)(MYH11,CBFB) fusion transcript/control transcript [# Ratio] in Bone marrow by Molecular genetics method | LOINC | TRUE | % | 0.911 | 0 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.911 | 16,728,500 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.910 | 164,852,120 |
| 3027651 | Basophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.909 | 5,629,740 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.908 | 9,500 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.907 | 880,220 |
| 44816905 | t(9;12)(q34.1;p13)(ABL1,ETV6) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.906 | 0 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.904 | 919,580 |
| 3028103 | Tricyclic antidepressants [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.904 | 11,570 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.903 | 1,890 |
| 3030548 | Basophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.903 | 1,330,220 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.901 | 15,180,960 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 483,130 |
| 4106714 | Peak expiratory flow measurement | SNOMED | TRUE |  | 0.898 | 3,370,090 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.894 | 6,797,280 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 1,900 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.892 | 3,170,000 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 648131 | Tricyclic antidepressants [Measurement] in Urine | LOINC | FALSE |  | 0.888 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3025478 | Tricyclic antidepressants [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 76,860 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.881 | 2,670 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 44787049 | Basophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 46236744 | inv(16)(p13.1;q22.1)(MYH11,CBFB) fusion transcript in Blood or Tissue by FISH | LOINC | TRUE |  | 0.880 | 0 |
| 43054953 | inv(16)(p13.1;q22.1)(MYH11,CBFB) fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.877 | 0 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.876 | 17,660 |
| 3021056 | Basophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.876 | 0 |
| 21491589 | Tricyclic antidepressants [Presence] in Urine by Screen method >300 ng/mL | LOINC | TRUE |  | 0.873 | 0 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.872 | 544,310 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.871 | 17,330 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.869 | 232,970 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.868 | 237,200 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.867 | 64,470 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.867 | 0 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.866 | 1,900 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.864 | 0 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.862 | 487,640 |
| 21491434 | Tricyclic antidepressants [Presence] in Urine by Screen method >1000 ng/mL | LOINC | TRUE |  | 0.862 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 21494637 | Tricyclic antidepressants [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.861 | 0 |
| 3032890 | Immature basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3022573 | NRAS gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.858 | 1,120 |
| 3014390 | Basophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.857 | 9,610 |
| 618886 | Peak expiratory flow rate after exercise | SNOMED | TRUE |  | 0.856 | 0 |
| 3030571 | Basophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.853 | 57,750 |
| 4066034 | Peak expiratory pressure | SNOMED | TRUE |  | 0.852 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.849 | 0 |
| 4208965 | Expected peak expiratory flow rate | SNOMED | TRUE |  | 0.848 | 644,840 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 255,264,390 |
| 3041717 | Basophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.846 | 211,920 |
| 3030902 | Basophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.846 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 40768825 | Basophils [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 42528713 | KRAS gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.842 | 0 |
| 3035782 | levETIRAcetam [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.842 | 0 |
| 3027034 | KRAS gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.836 | 3,150 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.834 | 6,710 |
| 4090330 | Single peak expiratory flow rate | SNOMED | TRUE |  | 0.830 | 0 |
| 44816903 | t(4;11)(q21.3;q23)(AFF1,MLL) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.827 | 0 |
| 4090327 | Maximum expiratory flow rate | SNOMED | TRUE |  | 0.821 | 0 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 4193576 | Peak expiratory flow rate after bronchodilation | SNOMED | TRUE |  | 0.814 | 163,440 |
| 44509509 | Measurement of peak expiratory flow rate | OPCS4 | TRUE |  | 0.814 | 0 |
| 3050925 | HRAS gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.813 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.813 | 0 |
| 3039274 | RS1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.812 | 0 |
| 36306064 | KIT gene exon 17 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.807 | 0 |
| 3035178 | RPS6KA3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.805 | 0 |
| 3039156 | BRAF gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.804 | 5,490 |
| 3966317 | NAT2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.801 | 0 |
| 4193585 | Peak expiratory flow rate before bronchodilation | SNOMED | TRUE |  | 0.800 | 646,890 |
| 3032648 | NR0B1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.800 | 0 |
| 4152161 | Total body plethysmography | SNOMED | TRUE |  | 0.798 | 159,670 |
| 21494290 | RMRP gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.798 | 3,440 |
| 40758330 | KIT gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.795 | 1,340 |
| 40763093 | PIK3CA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.795 | 0 |
| 3037989 | GNAS1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.794 | 0 |
| 3965582 | MT-RNR1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.792 | 0 |
| 1091396 | NTRK1 and NTRK2 and NTRK3 targeted gene mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.792 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 871,840 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.788 | 0 |
| 36304516 | KIT gene exon 13 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.785 | 0 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.775 | 5,911,060 |
| 21491048 | Levulinate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.769 | 0 |
| 3022515 | Vigabatrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.768 | 0 |
| 3009466 | Valproate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.764 | 22,610 |
| 3036032 | LORazepam [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.763 | 0 |
| 37169560 | Levetiracetam mass concentration in serum | SNOMED | TRUE |  | 0.763 | 0 |
| 37208932 | Kt/V (clearance multiplied by time divided by volume) for haemodialysis | SNOMED | TRUE |  | 0.760 | 0 |
| 3013094 | Hepatic function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.758 | 275,740 |
| 3044044 | Levodopa [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.751 | 0 |
| 3027159 | OXcarbazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.750 | 0 |
| 37208931 | Kt/V (clearance multiplied by time divided by volume) by combined peritoneal dialysate and urine method | SNOMED | TRUE |  | 0.748 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.741 | 684,850 |
| 4090981 | Body plethysmography - oscillation technique | SNOMED | TRUE |  | 0.741 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.732 | 0 |
| 4092964 | Body plethysmography - interruptor technique | SNOMED | TRUE |  | 0.729 | 0 |
| 43055237 | Amylase and triacylglycerol lipase panel - Serum or Plasma | LOINC | TRUE |  | 0.722 | 0 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 0.717 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.704 | 0 |
| 3028067 | Functional residual capacity by Plethysmograph body box | LOINC | TRUE |  | 0.687 | 0 |
| 3007515 | Volume Thoracic gas by Plethysmograph body box | LOINC | TRUE |  | 0.683 | 0 |
| 4082379 | Plethysmographic monitoring | SNOMED | TRUE |  | 0.682 | 0 |
| 42868488 | Positive airway pressure panel | LOINC | TRUE |  | 0.679 | 0 |
| 37020604 | Airway resistance measured/predicted by Plethysmograph body box | LOINC | TRUE |  | 0.677 | 0 |
| 4070662 | Plethysmography | SNOMED | TRUE |  | 0.672 | 3,030 |
| 44808357 | QKidney disease risk calculator | SNOMED | TRUE |  | 0.662 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.660 | 0 |
| 3037627 | Pedometer device panel | LOINC | TRUE |  | 0.650 | 0 |
| 40758294 | Paroxysmal nocturnal panel - Blood | LOINC | TRUE |  | 0.650 | 2,160 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.648 | 0 |
| 21493650 | Physical activity panel | LOINC | TRUE |  | 0.647 | 0 |
| 21494982 | Neurological assessment panel | LOINC | TRUE |  | 0.642 | 0 |
| 21491758 | Electroretinography (ERG) panel | LOINC | TRUE |  | 0.641 | 0 |
| 36031935 | Sedation panel NPASS | LOINC | TRUE |  | 0.638 | 0 |
| 4089853 | kt/V | SNOMED | TRUE |  | 0.638 | 0 |
| 36203454 | Kidney failure 5-year risk [Likelihood] by KFRE | LOINC | TRUE | % | 0.633 | 0 |
| 36203453 | Kidney failure 2-year risk [Likelihood] by KFRE | LOINC | TRUE | % | 0.633 | 0 |
| 3029132 | Heart rate device panel | LOINC | TRUE |  | 0.627 | 0 |
| 36304968 | Acute kidney injury risk [Likelihood] by Calculated by NephroCheck | LOINC | TRUE | 1 | 0.622 | 0 |
| 3007081 | Creatinine [Interpretation] in Urine | LOINC | TRUE |  | 0.621 | 3,260 |
| 40758542 | Pedometer tracking panel | LOINC | TRUE |  | 0.618 | 0 |
| 4092506 | kt/V - log ratio | SNOMED | TRUE |  | 0.615 | 0 |
| 36306168 | Chronic kidney disease education panel | LOINC | TRUE |  | 0.615 | 0 |
| 42528781 | Wearable device external physiologic monitoring panel | LOINC | TRUE |  | 0.613 | 0 |
| 36203455 | Kidney failure 2-year and 5-year risk panel by KFRE | LOINC | TRUE |  | 0.611 | 0 |
| 608557 | Kidney Failure Risk Equation (4 Variable) | SNOMED | TRUE |  | 0.605 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.604 | 0 |
| 1259860 | Renal calculus risk assessment [Likelihood] in 24 hour Urine Narrative | LOINC | TRUE |  | 0.596 | 0 |
| 3032833 | Metabolism measurement device panel | LOINC | TRUE |  | 0.594 | 0 |
| 40758556 | Seizure disorder tracking panel | LOINC | TRUE |  | 0.592 | 0 |
| 3965919 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine, Cystatin C and Urea-based formula (CKiD)/1.73 sq M | LOINC | TRUE | mL/min | 0.581 | 0 |
| 36659912 | Diabetes risk [Score] Calculated | LOINC | TRUE |  | 0.579 | 0 |
| 3052678 | Hematocrit [Volume Fraction] of Dialysis fluid by calculation | LOINC | TRUE | % | 0.578 | 0 |
| 4271754 | Measure of dialysis | SNOMED | TRUE |  | 0.576 | 0 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.573 | 0 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 0.570 | 185,449,030 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10119 | -kt/v,daugirdaksenkaava |  |  | 232 | 74 | 100% | name+values | 0 | [1.08, 1.19, 1.26, 1.31, 1.38, 1.42, 1.45, 1.5, 1.57] |  | N[48] |  |  |  |  |  | Kt/V [Ratio] by Daugirdas formula |
| 10120 | b-bcr-qr | form | form | 159 | 23 | 9% | name+unit | 100 |  |  |  |  | B -BCR-ABL1 -geenien fuusio-RNA: t(9:22), (kvant) |  | Blood |  | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Ratio] in Blood by Molecular genetics method |
| 10121 | b-bcr-qr |  |  | 1649 | 298 | 91% | name | 100 |  |  | N[30];A[31] |  | B -BCR-ABL1 -geenien fuusio-RNA: t(9:22), (kvant) |  | Blood |  | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Blood by Molecular genetics method |
| 10122 | b-bcr/abl-geeninfuusio-rnakr.myel.leukemiassa |  |  | 111 | 20 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Blood by Molecular genetics method |
| 10123 | b-bcr/abl-geeninfuusio-rnakroonisessamyelooisessaleukemiassa |  |  | 121 | 18 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Blood by Molecular genetics method |
| 10124 | b-tvk | % | % | 787 | 538 | 0% | name+unit+values | 0 | [0, 0, 1, 1, 1, 1, 1, 3, 40] | AF[0,1] AM[0,1] | N[579];A[23];H[13] |  | B -Täydellinen verenkuva |  | Blood |  | Basophils/100 leukocytes in Blood |
| 10125 | b-tvk | e9/l | e9/l | 637 | 491 | 0% | name+unit+values | 0 | [0.02, 0.03, 0.03, 0.04, 0.04, 0.05, 0.06, 0.07, 0.12] | AF[0.01,0.09] AM[0.01,0.09] | N[535];A[28] |  | B -Täydellinen verenkuva |  | Blood |  | Basophils [#/volume] in Blood |
| 10126 | b-tvk |  |  | 495921 | 104983 | 100% | name | 100 |  |  | N[26764];A[23] |  | B -Täydellinen verenkuva |  | Blood |  | CBC W Differential panel - Blood |
| 10127 | b-täydellinenverenkuva |  |  | 39891 | 12432 | 100% | name | 100 |  |  | N[149] |  |  |  | Blood |  | CBC W Differential panel - Blood |
| 10128 | b-täydellinenverenkuva(pi) |  |  | 226 | 164 | 100% | name | 100 |  |  | N[226] |  |  |  | Blood |  | CBC W Differential panel - Blood |
| 10129 | bm-bcr-qr |  |  | 156 | 39 | 100% | name | 100 |  |  | N[12] |  | Bm-BCR-ABL1 -geenien fuusio-RNA: t(9:22), (kvant) |  | Bone marrow |  | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Bone marrow by Molecular genetics method |
| 10130 | bm-cbfb-qr |  |  | 105 | 8 | 100% | name | 100 |  |  |  |  | Bm-CBFB/MYH11 -geenien fuusio-RNA inv(16) luuytimestä (kvant) |  | Bone marrow |  | inv(16)(p13.1;q22)(MYH11,CBFB) fusion transcript in Bone marrow by Molecular genetics method |
| 10131 | bodypl |  |  | 326 | 153 | 100% | name | 100 |  |  |  |  | Bodyplethysmografia |  |  |  | Body plethysmography panel |
| 10132 | hoitajienelektrolyyttinämittaamahematokriitti | % | % | 120 | 107 | 100% | name+unit+values | 0 | [31, 34, 37, 38, 39, 41, 43, 44, 46] |  | L[45];H[8] |  |  |  |  |  | Hematocrit [Volume Fraction] of Blood |
| 10133 | hoitajienelektrolyyttinämittaamahemoglobiini | g/l | g/l | 127 | 112 | 100% | name+unit+values | 0 | [105, 116, 126, 129, 133, 142, 143, 150, 156] |  | L[49];H[12] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 10134 | hoitajienelektrolyyttinämittaamakrea | umol/l | umol/l | 129 | 114 | 100% | name+unit+values | 0 | [61, 69, 74, 82, 90, 100, 113, 135, 202] |  | H[58] |  |  |  |  |  | Creatinine [Moles/volume] in Blood |
| 10135 | krooninenmunuaistenvajaatoimintariski |  |  | 19123 | 17704 | 100% | name | 100 |  |  | N[5181];A[616] |  |  |  |  |  | Chronic kidney disease risk [Interpretation] |
| 10136 | krooninenmunuaistenvajaatoimintariski,vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | N[1417];A[2557] |  |  |  |  |  | Chronic kidney disease risk [Interpretation] |
| 10137 | näyteenlaatu,lipehemoikte,advia |  |  | 142 | 111 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hemolysis, icterus and lipemia panel - Serum or Plasma |
| 10138 | pef-kotiseuranta |  |  | 216 | 194 | 100% | name | 100 |  |  |  |  |  |  |  |  | Peak expiratory flow |
| 10139 | pt-aktig |  |  | 181 | 176 | 100% | name | 100 |  |  |  |  | Pt-Liikeativiteettirekisteröinti, aktigrafia |  | Patient |  | Actigraphy panel |
| 10140 | pt-aktig-2 |  |  | 174 | 164 | 100% | name | 100 |  |  |  |  | Pt-Liikeaktiviteettirekisteröinti, aktigrafia, vaativa |  | Patient |  | Actigraphy panel |
| 10141 | pt-enmgbo1 |  |  | 378 | 81 | 100% | name | 100 |  |  |  |  | Pt -Botuliinihoito elektromyografia (EMG) ohjauksessa, tavallinen |  | Patient |  | Electromyography guidance for botulinum toxin injection |
| 10142 | pt-enmgbo2 |  |  | 523 | 88 | 100% | name | 100 |  |  |  |  | Pt-Botuliinihoito elektromyografia (EMG) ohjauksessa, vaativa |  | Patient |  | Electromyography guidance for botulinum toxin injection |
| 10143 | rasvapaketti,seuranta |  |  | 4111 | 2991 | 100% | name | 100 |  |  | N[2190] |  |  |  |  |  | Lipid panel - Serum or Plasma |
| 10144 | s-leveti | umol/l | umol/l | 510 | 221 | 83% | name+unit+values | 0.39 | [22.05, 32, 42, 53.92, 70, 93, 123, 157, 220] |  | N[108];A[132];L[77];H[9] |  | S -Levetirasetaami |  | Serum |  | Levetiracetam [Moles/volume] in Serum or Plasma |
| 10145 | trisyklisetantidepressantit(kval),virtsasta |  |  | 183 | 93 | 100% | name | 100 |  |  |  | NEG 78% |  |  |  |  | Tricyclic antidepressants [Presence] in Urine |
| 10146 | ts-kras-d |  |  | 359 | 351 | 100% | name | 100 |  |  |  |  | Ts-KRAS geenin pistemutaatiot |  | Tissue | DNA test | KRAS gene targeted mutation analysis in Tissue by Molecular genetics method |
| 10147 | ts-nras-d |  |  | 173 | 172 | 100% | name | 100 |  |  |  |  | Ts-NRAS geenin pistemutaatio |  | Tissue | DNA test | NRAS gene targeted mutation analysis in Tissue by Molecular genetics method |
| 10148 | täydellinenverenkuva |  |  | 21183 | 4480 | 100% | name | 100 |  |  | N[1040] |  |  |  |  |  | CBC W Differential panel - Blood |
| 10149 | u-trisy-o |  |  | 4459 | 2259 | 100% | name | 100 |  |  | N[1044];A[57] | POS 6%, NEG 89% |  | Trisykliset antidepressantit (kval) | Urine | Qualitative test (also semi-quantitative) | Tricyclic antidepressants [Presence] in Urine |
| 10150 | u-trisyklisetantidepressantit(kval) |  |  | 175 | 126 | 100% | name | 100 |  |  | N[19] | NEG 90% |  |  | Urine |  | Tricyclic antidepressants [Presence] in Urine |
| 10151 | uniapneatutkimus(yöpolygrafia) |  |  | 465 | 358 | 100% | name | 100 |  |  |  |  |  |  |  |  | Polysomnography panel |

