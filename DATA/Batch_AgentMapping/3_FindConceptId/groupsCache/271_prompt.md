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
Here is group 271.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40768442 | Cervix Pathology biopsy report | LOINC | TRUE |  | 0.857 | 2,180 |
| 646837 | Histopathological diagnosis Colon Endoscopy | LOINC | FALSE |  | 0.795 | 0 |
| 648335 | Histopathological diagnosis Stomach Endoscopy | LOINC | FALSE |  | 0.780 | 0 |
| 40768793 | Breast Pathology biopsy report | LOINC | TRUE |  | 0.776 | 0 |
| 40768795 | Lymph node Pathology biopsy report | LOINC | TRUE |  | 0.757 | 0 |
| 40768800 | Prostate Pathology biopsy report | LOINC | TRUE |  | 0.756 | 0 |
| 40768441 | Liver Pathology biopsy report | LOINC | TRUE |  | 0.755 | 0 |
| 40768797 | Stomach Pathology biopsy report | LOINC | TRUE |  | 0.753 | 0 |
| 3045142 | Bone marrow Pathology biopsy report | LOINC | TRUE |  | 0.750 | 10,470 |
| 40768440 | Muscle Pathology biopsy report | LOINC | TRUE |  | 0.742 | 0 |
| 40768796 | Uterus Pathology biopsy report | LOINC | TRUE |  | 0.742 | 0 |
| 40768446 | Kidney Pathology biopsy report | LOINC | TRUE |  | 0.733 | 7,260 |
| 3043090 | Cervical AndOr vaginal cytology study | LOINC | TRUE |  | 0.728 | 140,080 |
| 40760874 | Microscopic exam [Interpretation] of Bone marrow by Cytology | LOINC | TRUE |  | 0.723 | 2,770 |
| 40768791 | Bone Pathology biopsy report | LOINC | TRUE |  | 0.717 | 0 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.717 | 17,650 |
| 40768802 | Bone marrow Pathology biopsy report Narrative | LOINC | TRUE |  | 0.714 | 0 |
| 3042720 | Histologic type in Prostate tumor | LOINC | TRUE |  | 0.710 | 0 |
| 43530791 | Microscopic cytologic examination of specimen from prostate | SNOMED | TRUE |  | 0.709 | 0 |
| 4192429 | Bone marrow trephine examination | SNOMED | TRUE |  | 0.708 | 0 |
| 40768799 | Ovary Pathology biopsy report | LOINC | TRUE |  | 0.707 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.707 | 0 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.701 | 247,690 |
| 43531402 | Microscopic examination of cell block of specimen from lymph node | SNOMED | TRUE |  | 0.699 | 0 |
| 646375 | Histopathological diagnosis Esophagus Endoscopy | LOINC | FALSE |  | 0.694 | 0 |
| 42869893 | Pathology report.section heading | LOINC | TRUE |  | 0.692 | 0 |
| 43531397 | Microscopic examination of cell block of specimen from liver | SNOMED | TRUE |  | 0.690 | 0 |
| 3028736 | Colposcopy study | LOINC | TRUE |  | 0.689 | 0 |
| 647384 | Histopathological diagnosis Small bowel Endoscopy | LOINC | FALSE |  | 0.684 | 0 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.684 | 2,719,960 |
| 4043761 | Bone marrow examination | SNOMED | TRUE |  | 0.684 | 803,960 |
| 36305536 | Placenta examination findings Document | LOINC | TRUE |  | 0.683 | 0 |
| 44786878 | Immunohistochemical stains in Bone marrow Narrative | LOINC | TRUE |  | 0.682 | 0 |
| 3025438 | Cervix Study observation US | LOINC | TRUE |  | 0.682 | 0 |
| 3046336 | Histology type in Cancer specimen Narrative | LOINC | TRUE |  | 0.682 | 0 |
| 649534 | Histopathological diagnosis Duodenum Endoscopy | LOINC | FALSE |  | 0.680 | 0 |
| 3005983 | Pathology report Cancer Narrative | LOINC | TRUE |  | 0.679 | 16,470 |
| 43531208 | Microscopic examination of bacterial smear of specimen from lymph node | SNOMED | TRUE |  | 0.679 | 0 |
| 3042886 | Histiocytes [Presence] in Bone marrow by Light microscopy | LOINC | TRUE |  | 0.679 | 0 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.677 | 0 |
| 4243800 | Bone marrow staining and interpretation | SNOMED | TRUE |  | 0.676 | 634,320 |
| 43531400 | Microscopic examination of cell block of specimen from kidney | SNOMED | TRUE |  | 0.675 | 0 |
| 43531321 | Microscopic cytologic examination of smear of specimen from lymph node prepared using Papanicolaou technique | SNOMED | TRUE |  | 0.673 | 0 |
| 36304944 | Microscopic observation [Identifier] in Placenta by Gram stain | LOINC | TRUE |  | 0.671 | 0 |
| 36303746 | Microscopic observation [Identifier] in Bone marrow by Giemsa stain | LOINC | TRUE |  | 0.669 | 0 |
| 36304070 | Diagnosis of Placenta | LOINC | TRUE |  | 0.669 | 0 |
| 43531320 | Microscopic cytologic examination of smear of specimen from liver prepared using Papanicolaou technique | SNOMED | TRUE |  | 0.668 | 0 |
| 43531319 | Microscopic cytologic examination of smear of specimen from kidney prepared using Papanicolaou technique | SNOMED | TRUE |  | 0.668 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.668 | 0 |
| 645928 | Diagnosis and macroscopic findings Colon Endoscopy | LOINC | FALSE |  | 0.667 | 0 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.666 | 2,280,550 |
| 42527793 | Cancer pathology panel - Colorectal cancer specimen | LOINC | TRUE |  | 0.665 | 0 |
| 3014837 | Microscopic observation [Identifier] in Bone marrow by Wright Giemsa stain | LOINC | TRUE |  | 0.664 | 46,710 |
| 3001095 | Microscopic observation [Identifier] in Liver fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.663 | 0 |
| 3001180 | Physical findings of Lymph node | LOINC | TRUE |  | 0.662 | 0 |
| 40768803 | Thyroid Pathology biopsy report | LOINC | TRUE |  | 0.662 | 0 |
| 3035453 | Microscopic observation [Identifier] in Kidney fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.660 | 0 |
| 37398966 | Histology laboratory test | SNOMED | TRUE |  | 0.658 | 65,290 |
| 3028257 | Colonoscopy study | LOINC | TRUE |  | 0.657 | 219,480 |
| 42527794 | Cancer pathology panel - Prostate cancer | LOINC | TRUE |  | 0.655 | 0 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.655 | 0 |
| 3024863 | Cervix Study observation palpation | LOINC | TRUE |  | 0.654 | 0 |
| 36659965 | Intraductal carcinoma of prostate [Presence] in Specimen by Microscopy | LOINC | TRUE |  | 0.653 | 0 |
| 36203796 | Cancer pathology panel - Colorectal cancer specimen by CAP cancer protocols | LOINC | TRUE |  | 0.653 | 0 |
| 36769752 | Vascular disease in Non-neoplastic Kidney | Cancer Modifier | TRUE |  | 0.652 | 0 |
| 3002208 | Microscopic observation [Identifier] in Prostate fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.652 | 0 |
| 648434 | Endoscopic findings Stomach Endoscopy | LOINC | FALSE |  | 0.652 | 0 |
| 3027343 | Pathologist who read Cyto stain of Cervical or vaginal smear or scraping | LOINC | TRUE |  | 0.651 | 7,902,070 |
| 40768790 | Lung Pathology biopsy report | LOINC | TRUE |  | 0.650 | 0 |
| 46235180 | Neurology study | LOINC | TRUE |  | 0.649 | 0 |
| 3011386 | Physical findings of Cervix | LOINC | TRUE |  | 0.649 | 0 |
| 36659638 | High grade prostatic intraepithelial neoplasia [Presence] in Specimen by Microscopy | LOINC | TRUE |  | 0.649 | 0 |
| 43531206 | Microscopic examination of bacterial smear of specimen from liver | SNOMED | TRUE |  | 0.648 | 0 |
| 3018006 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep | LOINC | TRUE |  | 0.647 | 2,172,990 |
| 40768805 | Adrenal gland Pathology biopsy report | LOINC | TRUE |  | 0.646 | 0 |
| 43531202 | Microscopic examination of bacterial smear of specimen from endocrine gland | SNOMED | TRUE |  | 0.645 | 0 |
| 43531314 | Microscopic cytologic examination of smear of specimen from prostate prepared using Papanicolaou technique | SNOMED | TRUE |  | 0.644 | 0 |
| 3010089 | Iron.microscopic observation [Identifier] in Bone by Histomorphometry stain | LOINC | TRUE |  | 0.644 | 0 |
| 3034130 | Physical findings of Liver | LOINC | TRUE |  | 0.635 | 0 |
| 3032885 | Biopsy [Interpretation] in Muscle Narrative | LOINC | TRUE |  | 0.633 | 0 |
| 40768443 | Skin Pathology biopsy report | LOINC | TRUE |  | 0.632 | 0 |
| 3048407 | Cytology report of Breast fine needle aspirate Cyto stain | LOINC | TRUE |  | 0.632 | 0 |
| 3017719 | Fetal Kidney Study observation US | LOINC | TRUE |  | 0.631 | 0 |
| 3046468 | Tissue cores.positive.carcinoma in Tissue core | LOINC | TRUE | 1 | 0.630 | 0 |
| 43531328 | Microscopic cytologic examination of smear of specimen from endocrine gland prepared using Papanicolaou technique | SNOMED | TRUE |  | 0.628 | 0 |
| 3018259 | Fetal Kidney Narrative Study observation US | LOINC | TRUE |  | 0.627 | 0 |
| 21494730 | Tumor type in Stomach cancer by Macroscopy | LOINC | TRUE |  | 0.625 | 0 |
| 3039150 | Biopsy [Interpretation] in Specimen Narrative | LOINC | TRUE |  | 0.623 | 76,070 |
| 3022960 | Microscopic observation [Identifier] in Bone by Acid phosphatase stain | LOINC | TRUE |  | 0.621 | 0 |
| 3025763 | Microscopic exam [Interpretation] of Tissue fine needle aspirate by Cytology | LOINC | TRUE |  | 0.619 | 2,660 |
| 40768792 | Brain Pathology biopsy report | LOINC | TRUE |  | 0.619 | 0 |
| 21492978 | Gastric cancer pathology panel | LOINC | TRUE |  | 0.616 | 0 |
| 43531205 | Microscopic examination of bacterial smear of specimen from kidney | SNOMED | TRUE |  | 0.615 | 0 |
| 40768798 | Pancreas Pathology biopsy report | LOINC | TRUE |  | 0.612 | 0 |
| 4156557 | Cytologic examination of adrenal gland | SNOMED | TRUE |  | 0.607 | 0 |
| 3037048 | Herpes simplex virus identified in Placenta by Organism specific culture | LOINC | TRUE |  | 0.605 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.603 | 49,040 |
| 37018329 | Histologic test | SNOMED | TRUE |  | 0.603 | 219,150 |
| 3016659 | Aluminum.microscopic observation [Identifier] in Bone by Histomorphometry stain | LOINC | TRUE |  | 0.603 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.600 | 57,870 |
| 40762528 | Pathologist review of results | LOINC | TRUE |  | 0.599 | 430,610 |
| 3023359 | Microscopic observation [Identifier] in Tissue by Phosphotungstic acid Hematoxylin (PTAH) Stain | LOINC | TRUE |  | 0.597 | 0 |
| 3003825 | Coxiella burnetii [Presence] in Placenta by Light microscopy | LOINC | TRUE |  | 0.597 | 0 |
| 3027586 | Histology Cancer Narrative | LOINC | TRUE |  | 0.597 | 0 |
| 2213234 | Cytopathology, smears, any other source; extended study involving over 5 slides and/or multiple stains | CPT4 | TRUE |  | 0.587 | 143,860 |
| 3027771 | Heart chambers Study observation by US | LOINC | TRUE |  | 0.573 | 0 |
| 3020658 | Microscopic observation [Identifier] in Tissue by Mallory-Heidenhain stain | LOINC | TRUE |  | 0.563 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11755 | -pad |  |  | 216 | 134 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pathology study |
| 11756 | bm-luuytimenhistologinentutkimus |  |  | 305 | 223 | 100% | name | 100 |  |  | A[65] |  |  |  | Bone marrow |  | Pathology study in Bone marrow by Histology |
| 11757 | bm-pad |  |  | 6783 | 5012 | 100% | name | 100 |  |  | N[953];A[63];AA[801] |  | Bm-Luuytimen histologinen tutkimus |  | Bone marrow |  | Pathology study in Bone marrow by Histology |
| 11758 | bo-pad |  |  | 1237 | 1106 | 100% | name | 100 |  |  | N[47];AA[27] |  | Bo-Luun tai kovakudoksen histologinen tutkimus |  | Bone |  | Pathology study in Bone by Histology |
| 11759 | gastroskopianäytteenhistologinentutkimus |  |  | 323 | 236 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pathology study in Stomach by Histology |
| 11760 | gastroskopianäytteidenhistologinentutkimus |  |  | 1088 | 856 | 100% | name | 100 |  |  | A[13] |  |  |  |  |  | Pathology study in Stomach by Histology |
| 11761 | he-pad |  |  | 2081 | 444 | 100% | name | 100 |  |  | N[515] |  | He-Endomyocardiumin histologinen tutkimus |  | Heart |  | Pathology study in Heart by Histology |
| 11762 | ki-pad |  |  | 3598 | 2044 | 100% | name | 100 |  |  | N[1143] |  | Ki-Munuaisen histologinen tutkimus |  | Kidney |  | Pathology study in Kidney by Histology |
| 11763 | kolonoskopianäytteenhistologinentutkimus |  |  | 710 | 547 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pathology study in Colon by Histology |
| 11764 | kolonoskopianäytteidenhistologinentutkimus |  |  | 1765 | 1357 | 100% | name | 100 |  |  | A[86] |  |  |  |  |  | Pathology study in Colon by Histology |
| 11765 | kolposkopianäytteidenhistologinentutkimus |  |  | 2147 | 1354 | 100% | name | 100 |  |  | A[95] |  |  |  |  |  | Pathology study in Cervix by Histology |
| 11766 | ln-pad |  |  | 4329 | 3219 | 100% | name | 100 |  |  | N[460];A[76];AA[838] |  | Ln-Imusolmukkeen histologinen tutkimus |  | Lymph node |  | Pathology study in Lymph node by Histology |
| 11767 | lr-maksanhistologinentutkimus |  |  | 178 | 138 | 100% | name | 100 |  |  | A[39] |  |  |  | Liver |  | Pathology study in Liver by Histology |
| 11768 | lr-pad |  |  | 5026 | 3491 | 100% | name | 100 |  |  | N[994];A[57];AA[379] |  | Lr-Maksan histologinen tutkimus |  | Liver |  | Pathology study in Liver by Histology |
| 11769 | luuytimenhistologinentutkimus |  |  | 102 | 77 | 100% | name | 100 |  |  | A[20] |  |  |  |  |  | Pathology study in Bone marrow by Histology |
| 11770 | m-pad |  |  | 816 | 747 | 100% | name | 100 |  |  | N[82] |  | M -Lihaksen histologinen tutkimus |  | Muscle |  | Pathology study in Muscle by Histology |
| 11771 | pad |  |  | 415 | 282 | 100% | name | 100 |  |  | N[390] |  |  | Endomyocardiumin histologinen tutkimus; Hermon histologinen tutkimus; Imusolmukkeen histologinen tutkimus; Lihaksen histologinen tutkimus; Luun tai kovakudoksen histologinen tutkimus; Luuytimen histologinen tutkimus; Maksan histologinen tutkimus; Munuaisen histologinen tutkimus; Aivolisäkkeen histologinen tutkimus; Keskushermoston erillinen neuropatologinen tutkimus, obduktionäyte; Keuhkon histologinen tutkimus, parenkyymitaudin selvittely; Istukan histologinen tutkimus; Keuhkon parenkyymitaudin selvittely, biopsianäyte |  |  | Pathology study |
| 11772 | paksuneulabiopsianhistologinentutkimus |  |  | 441 | 324 | 100% | name | 100 |  |  | A[119] |  |  |  |  |  | Pathology study in Tissue by Core needle biopsy |
| 11773 | pi-pad |  |  | 106 | 96 | 100% | name | 100 |  |  |  |  | Pi-Aivolisäkkeen histologinen tutkimus |  | Pituitary gland |  | Pathology study in Pituitary by Histology |
| 11774 | pl-pad |  |  | 1275 | 1199 | 100% | name | 100 |  |  | N[258] |  | Pl-Istukan histologinen tutkimus |  | Placenta |  | Pathology study in Placenta by Histology |
| 11775 | prostatabiopsianhistologinentutkimus |  |  | 263 | 195 | 100% | name | 100 |  |  | A[113] |  |  |  |  |  | Pathology study in Prostate by Histology |
| 11776 | prostatabiopsianäytteidenhistologinentutkimus |  |  | 105 | 81 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pathology study in Prostate by Histology |
| 11777 | rinnanpaksuneulabiopsianhistologinentutkimus |  |  | 732 | 558 | 100% | name | 100 |  |  | N[76];A[52] |  |  |  |  |  | Pathology study in Breast by Core needle biopsy |
| 11778 | ts-colonoskopianäytteidenhistologinentutkimus |  |  | 770 | 535 | 100% | name | 100 |  |  | A[49] |  |  |  | Tissue |  | Pathology study in Colon by Histology |
| 11779 | ts-gastroskopianäytteenhistologinentutkimus |  |  | 219 | 175 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Pathology study in Stomach by Histology |
| 11780 | ts-gastroskopianäytteidenhistologinentutkimus |  |  | 2970 | 2364 | 100% | name | 100 |  |  | N[8];A[40] |  |  |  | Tissue |  | Pathology study in Stomach by Histology |
| 11781 | ts-kolonoskopianäytteidenhistologinentutkimus |  |  | 1810 | 1401 | 100% | name | 100 |  |  | N[7];A[84] |  |  |  | Tissue |  | Pathology study in Colon by Histology |
| 11782 | ts-kolposkopianäytteidenhistologinentutkimus |  |  | 513 | 313 | 100% | name | 100 |  |  | A[115] |  |  |  | Tissue |  | Pathology study in Cervix by Histology |
| 11783 | ts-pad |  |  | 7322 | 3974 | 100% | name | 100 |  |  |  |  |  | Endomyocardiumin histologinen tutkimus; Hermon histologinen tutkimus; Imusolmukkeen histologinen tutkimus; Lihaksen histologinen tutkimus; Luun tai kovakudoksen histologinen tutkimus; Luuytimen histologinen tutkimus; Maksan histologinen tutkimus; Munuaisen histologinen tutkimus; Aivolisäkkeen histologinen tutkimus; Keskushermoston erillinen neuropatologinen tutkimus, obduktionäyte; Keuhkon histologinen tutkimus, parenkyymitaudin selvittely; Istukan histologinen tutkimus; Keuhkon parenkyymitaudin selvittely, biopsianäyte | Tissue |  | Pathology study in Tissue by Histology |
| 11784 | ts-pad-pnb |  |  | 7449 | 6628 | 100% | name | 100 |  |  | N[1012];A[100];AA[1019] |  | Ts-Paksuneulabiopsian histologinen tutkimus |  | Tissue |  | Pathology study in Tissue by Core needle biopsy |
| 11785 | ts-padbrea |  |  | 13445 | 10610 | 100% | name | 100 |  |  | N[1561];A[126];AA[1272] |  | Ts-Rinnan paksuneulabiopsian histologinen tutkimus |  | Tissue |  | Pathology study in Breast by Core needle biopsy |
| 11786 | ts-padcolo |  |  | 77083 | 54443 | 100% | name | 100 |  |  | N[11731];A[249];AA[1827] |  | Ts-Kolonoskopianäytteiden histologinen tutkimus |  | Tissue |  | Pathology study in Colon by Histology |
| 11787 | ts-padgast |  |  | 80718 | 63769 | 100% | name | 100 |  |  | N[10308];A[89];AA[601] |  | Ts-Gastroskopianäytteiden histologinen tutkimus |  | Tissue |  | Pathology study in Stomach by Histology |
| 11788 | ts-padkolp | form | form | 769 | 628 | 7% | name+unit | 100 |  |  |  |  | Ts-Kolposkopianäytteiden histologinen tutkimus |  | Tissue |  | Pathology report in Cervix by Histology |
| 11789 | ts-padkolp |  |  | 10357 | 7250 | 93% | name | 100 |  |  | N[1081];A[80];AA[1524] |  | Ts-Kolposkopianäytteiden histologinen tutkimus |  | Tissue |  | Pathology study in Cervix by Histology |
| 11790 | ts-padpros |  |  | 9866 | 8041 | 100% | name | 100 |  |  | N[340];A[362];AA[1839] |  | Ts-Prostatabiopsian histologinen tutkimus |  | Tissue |  | Pathology study in Prostate by Histology |
| 11791 | ts-paksuneulabiopsianhistologinentutkimus |  |  | 784 | 574 | 100% | name | 100 |  |  | N[8];A[40] |  |  |  | Tissue |  | Pathology study in Tissue by Core needle biopsy |
| 11792 | ts-prostatabiopsianhistologinentutkimus |  |  | 345 | 267 | 100% | name | 100 |  |  | A[196] |  |  |  | Tissue |  | Pathology study in Prostate by Histology |
| 11793 | ts-rinnanpaksuneulabiopsianhistologinentutkimus |  |  | 322 | 217 | 100% | name | 100 |  |  | A[88] |  |  |  | Tissue |  | Pathology study in Breast by Core needle biopsy |
| 11794 | ts-yksinkertainenhistologinentutkimus |  |  | 221 | 185 | 100% | name | 100 |  |  | N[120] |  |  |  | Tissue |  | Pathology study in Tissue by Histology |
| 11795 | yksinkertainenhistologinentutkimus |  |  | 419 | 352 | 100% | name | 100 |  |  | N[261] |  |  |  |  |  | Pathology study in Tissue by Histology |

