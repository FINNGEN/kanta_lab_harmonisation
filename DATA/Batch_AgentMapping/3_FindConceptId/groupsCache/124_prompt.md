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
Here is group 124.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006511 | Appearance of Amniotic fluid | LOINC | TRUE |  | 1.000 | 0 |
| 3015421 | Appearance of Peritoneal fluid | LOINC | TRUE |  | 1.000 | 128,660 |
| 3014429 | Appearance of Body fluid | LOINC | TRUE |  | 1.000 | 2,701,720 |
| 3024263 | Appearance of Synovial fluid | LOINC | TRUE |  | 1.000 | 114,780 |
| 3014891 | Appearance of Pleural fluid | LOINC | TRUE |  | 1.000 | 117,490 |
| 3023410 | Appearance of Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 117,320 |
| 40760944 | Appearance of Dialysis fluid | LOINC | TRUE |  | 1.000 | 0 |
| 3041209 | Appearance of Peritoneal dialysis fluid | LOINC | TRUE |  | 1.000 | 6,240 |
| 3046572 | Appearance of Specimen | LOINC | TRUE |  | 1.000 | 208,260 |
| 3007876 | Appearance of Urine | LOINC | TRUE |  | 1.000 | 72,146,970 |
| 3020891 | Body temperature | LOINC | TRUE |  | 1.000 | 1,936,061,220 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 1.000 | 3,062,840 |
| 40761781 | Temperature of Urine | LOINC | TRUE | Cel | 1.000 | 81,410 |
| 4237318 | Vision screening | SNOMED | TRUE |  | 1.000 | 11,219,410 |
| 3045156 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.975 | 3,062,850 |
| 3022803 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.974 | 3,062,860 |
| 3033203 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Blood | LOINC | TRUE | mm[Hg] | 0.942 | 2,067,450 |
| 3013702 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Blood | LOINC | TRUE | mm[Hg] | 0.941 | 3,226,740 |
| 3019240 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Capillary blood | LOINC | TRUE | mm[Hg] | 0.935 | 63,360 |
| 3042462 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Capillary blood | LOINC | TRUE | mm[Hg] | 0.927 | 0 |
| 3030109 | pH of Arterial cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.923 | 0 |
| 3041290 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.913 | 404,140 |
| 3033254 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.912 | 13,990 |
| 3030091 | pH of Blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.908 | 2,047,740 |
| 3004529 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.907 | 194,680 |
| 3032759 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.906 | 19,920 |
| 4056982 | Synovial fluid appearance | SNOMED | TRUE |  | 0.903 | 0 |
| 4057151 | Amniotic fluid appearance | SNOMED | TRUE |  | 0.901 | 0 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.896 | 404,160 |
| 3019464 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.895 | 87,190 |
| 21490769 | Venous blood temperature | LOINC | TRUE |  | 0.895 | 0 |
| 3029306 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.892 | 85,140 |
| 3052598 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Cord blood | LOINC | TRUE | mm[Hg] | 0.891 | 0 |
| 3040135 | pH of Capillary blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.890 | 0 |
| 1617238 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.890 | 0 |
| 21490587 | Arterial blood temperature | LOINC | TRUE |  | 0.889 | 0 |
| 4065661 | Cerebrospinal fluid appearance | SNOMED | TRUE |  | 0.888 | 0 |
| 4056999 | Pleural fluid appearance | SNOMED | TRUE |  | 0.888 | 0 |
| 4143063 | Urine appearance | SNOMED | TRUE |  | 0.882 | 1,027,580 |
| 1617447 | pH of Central venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.881 | 0 |
| 1616289 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.881 | 0 |
| 3053227 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Cord blood | LOINC | TRUE | mm[Hg] | 0.878 | 0 |
| 3966585 | Oxygen/Gas total [Partial pressure] adjusted to patient's actual temperature in Arterial blood and Inhaled gas | LOINC | TRUE | mm[Hg] | 0.876 | 0 |
| 3030238 | pH of Mixed venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.874 | 84,960 |
| 3039862 | Appearance of Spun Dialysis fluid | LOINC | TRUE |  | 0.873 | 0 |
| 3039637 | Appearance of Spun Peritoneal fluid | LOINC | TRUE |  | 0.870 | 0 |
| 3030441 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.869 | 22,460 |
| 3029246 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.865 | 0 |
| 3033870 | Appearance of Spun Cerebral spinal fluid | LOINC | TRUE |  | 0.856 | 91,940 |
| 3038529 | Appearance of Spun Synovial fluid | LOINC | TRUE |  | 0.854 | 0 |
| 40768505 | Medication [Mass/volume] Dose | LOINC | TRUE |  | 0.854 | 358,470 |
| 21490586 | Blood temperature | LOINC | TRUE |  | 0.851 | 0 |
| 46235778 | Appearance of Cerebral spinal fluid--2nd tube | LOINC | TRUE |  | 0.851 | 0 |
| 3032186 | pH of Venous cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.850 | 0 |
| 3040784 | Appearance of Spun Pleural fluid | LOINC | TRUE |  | 0.849 | 0 |
| 46235777 | Appearance of Cerebral spinal fluid--1st tube | LOINC | TRUE |  | 0.849 | 0 |
| 46235779 | Appearance of Cerebral spinal fluid--3rd tube | LOINC | TRUE |  | 0.846 | 0 |
| 3049451 | pH of Cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.842 | 0 |
| 21492966 | Color of Peritoneal dialysis fluid | LOINC | TRUE |  | 0.839 | 22,960 |
| 46235780 | Appearance of Cerebral spinal fluid--4th tube | LOINC | TRUE |  | 0.838 | 0 |
| 3007636 | Appearance of Pericardial fluid | LOINC | TRUE |  | 0.832 | 2,790 |
| 3041816 | Color of Dialysis fluid | LOINC | TRUE |  | 0.828 | 0 |
| 3001729 | Color of Synovial fluid | LOINC | TRUE |  | 0.826 | 149,080 |
| 3027162 | Color of Urine | LOINC | TRUE |  | 0.824 | 145,418,810 |
| 3010437 | Character of Cerebral spinal fluid | LOINC | TRUE |  | 0.817 | 6,990 |
| 3029810 | Clarity of Cerebral spinal fluid | LOINC | TRUE |  | 0.816 | 84,710 |
| 3022890 | Cocaine [Presence] in Blood | LOINC | TRUE |  | 0.812 | 21,010 |
| 3038077 | Color of Cerebral spinal fluid | LOINC | TRUE |  | 0.812 | 162,900 |
| 4057617 | Ascitic fluid appearance | SNOMED | TRUE |  | 0.808 | 0 |
| 4094450 | Color of specimen | SNOMED | TRUE |  | 0.802 | 0 |
| 3021660 | Color of Peritoneal fluid | LOINC | TRUE |  | 0.800 | 170,480 |
| 4254074 | Children's vision screening | SNOMED | TRUE |  | 0.794 | 0 |
| 3025926 | Body temperature - Core | LOINC | TRUE |  | 0.792 | 0 |
| 4167406 | Eye disorder screening | SNOMED | TRUE |  | 0.787 | 3,747,370 |
| 3015213 | Urine output [Appearance] | LOINC | TRUE |  | 0.786 | 0 |
| 3049927 | Color of Amniotic fluid | LOINC | TRUE |  | 0.783 | 0 |
| 40480857 | Evaluation of peritoneal fluid | SNOMED | TRUE |  | 0.783 | 0 |
| 3000809 | Color of Pleural fluid | LOINC | TRUE |  | 0.780 | 120,830 |
| 3041112 | Appearance of Spun Pericardial fluid | LOINC | TRUE |  | 0.779 | 0 |
| 37019573 | Body temperature - Brain | LOINC | TRUE |  | 0.779 | 0 |
| 1469660 | pH of Arterial cord blood by calculation adjusted to eucapnic level | LOINC | TRUE | [pH] | 0.779 | 0 |
| 3012027 | Character of Synovial fluid | LOINC | TRUE |  | 0.776 | 0 |
| 4090652 | Peritoneal dialysis observable | SNOMED | TRUE |  | 0.766 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.763 | 0 |
| 3015579 | Color of Body fluid | LOINC | TRUE |  | 0.763 | 1,978,170 |
| 4260778 | Dialysis fluid examination | SNOMED | TRUE |  | 0.762 | 0 |
| 3040237 | Opiates [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.761 | 41,420 |
| 3031951 | Benzodiazepines [Presence] in Blood | LOINC | TRUE |  | 0.760 | 35,930 |
| 3028632 | Character of Urine | LOINC | TRUE |  | 0.759 | 745,320 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.756 | 0 |
| 3038183 | Appearance of Spun Body fluid | LOINC | TRUE |  | 0.754 | 25,780 |
| 3039691 | Amphetamines [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.749 | 24,500 |
| 44792701 | School entrant vision screening | SNOMED | TRUE |  | 0.747 | 0 |
| 21490688 | Body surface temperature | LOINC | TRUE |  | 0.747 | 0 |
| 3034157 | Drugs identified in Blood by Screen method Nominal | LOINC | TRUE |  | 0.746 | 306,530 |
| 1091069 | Medication maximum dose [Dosage] Medication | LOINC | TRUE |  | 0.744 | 0 |
| 3008204 | Clarity of Urine | LOINC | TRUE |  | 0.742 | 13,394,490 |
| 3025557 | Narcotics and opioids [Identifier] in Blood | LOINC | TRUE |  | 0.742 | 1,920 |
| 3037955 | Cannabinoids [Presence] in Blood | LOINC | TRUE |  | 0.741 | 4,140 |
| 44786712 | Dose form of Medication | LOINC | TRUE |  | 0.739 | 0 |
| 4174894 | Core body temperature | SNOMED | TRUE |  | 0.738 | 1,367,330 |
| 3031353 | Carboxy tetrahydrocannabinol [Presence] in Blood | LOINC | TRUE |  | 0.738 | 1,990 |
| 3004750 | Body temperature 10 hour | LOINC | TRUE |  | 0.735 | 0 |
| 3046312 | Clarity of Specimen | LOINC | TRUE |  | 0.732 | 4,140,490 |
| 1988377 | Body temperature - Hand surface | LOINC | TRUE |  | 0.731 | 0 |
| 4057464 | Synovial fluid examination | SNOMED | TRUE |  | 0.730 | 0 |
| 40771023 | Appearance of Vitreous fluid | LOINC | TRUE |  | 0.729 | 0 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.728 | 2,069,150 |
| 4082632 | Body temperature medium | SNOMED | TRUE |  | 0.727 | 0 |
| 1001880 | Clarity of Body fluid | LOINC | TRUE |  | 0.725 | 0 |
| 4057149 | Amniotic fluid examination | SNOMED | TRUE |  | 0.723 | 90,800 |
| 3038359 | Dose form Current medication | LOINC | TRUE |  | 0.723 | 0 |
| 4133662 | Peritoneal dialysis fluid cell count | SNOMED | TRUE |  | 0.722 | 0 |
| 44809207 | Target body temperature | SNOMED | TRUE |  | 0.720 | 0 |
| 3009663 | Fluid output [Appearance] | LOINC | TRUE |  | 0.718 | 0 |
| 21492967 | Volume of Peritoneal dialysis fluid | LOINC | TRUE | mL | 0.716 | 2,800 |
| 40771453 | Erythrocytes [Presence] in Dialysis fluid | LOINC | TRUE |  | 0.714 | 0 |
| 4062495 | Glaucoma screening | SNOMED | TRUE |  | 0.713 | 633,590 |
| 4305715 | Retinal screening | SNOMED | TRUE |  | 0.713 | 0 |
| 1092016 | Medication maximum dose allowed period Medication | LOINC | TRUE |  | 0.710 | 0 |
| 3029925 | Color of Urine by Auto | LOINC | TRUE |  | 0.706 | 3,711,250 |
| 3043748 | Appearance of Bronchial specimen | LOINC | TRUE |  | 0.705 | 9,410 |
| 1092036 | Medication total daily effective dose [Dosage] Medication | LOINC | TRUE |  | 0.703 | 0 |
| 4057154 | Amniotic fluid microscopy | SNOMED | TRUE |  | 0.703 | 0 |
| 37175377 | Urinalysis observable | SNOMED | TRUE |  | 0.702 | 0 |
| 4266626 | Appearance of stool | SNOMED | TRUE |  | 0.701 | 368,160 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.699 | 1,080,290 |
| 4271759 | Urine observable | SNOMED | TRUE |  | 0.698 | 0 |
| 1092369 | Medication maximum dose amount [#] Medication | LOINC | TRUE |  | 0.698 | 0 |
| 4269440 | Dialysis observable | SNOMED | TRUE |  | 0.697 | 0 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 0.693 | 3,100,570 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 0.691 | 28,990,570 |
| 3005439 | General appearance | LOINC | TRUE |  | 0.690 | 269,540 |
| 4217570 | Microscopic specimen observable | SNOMED | TRUE |  | 0.686 | 0 |
| 3005616 | Methadone [Mass] of Dose | LOINC | TRUE | mg | 0.686 | 0 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.686 | 1,537,530 |
| 4064922 | Cataract screening | SNOMED | TRUE |  | 0.685 | 0 |
| 4149385 | Neurological/special sense screening | SNOMED | TRUE |  | 0.684 | 65,970 |
| 4021679 | Consistency of specimen | SNOMED | TRUE |  | 0.682 | 0 |
| 3043591 | Medication route [Identifier] of Dose | LOINC | TRUE |  | 0.682 | 622,780 |
| 4062496 | Congenital eye disorder screening | SNOMED | TRUE |  | 0.681 | 0 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 0.679 | 52,179,580 |
| 3001368 | Midazolam [Mass] of Dose | LOINC | TRUE | mg | 0.679 | 0 |
| 3012196 | Lidocaine [Mass] of Dose | LOINC | TRUE | mg | 0.676 | 3,510 |
| 3035665 | Morphine [Mass] of Dose | LOINC | TRUE | mg | 0.674 | 0 |
| 3033634 | Methylphenidate [Mass] of Dose | LOINC | TRUE | mg | 0.672 | 0 |
| 3025704 | Body temperature - Urinary bladder | LOINC | TRUE |  | 0.671 | 32,240 |
| 1259463 | Views screening for diabetic retinopathy of Eyes | LOINC | TRUE |  | 0.668 | 0 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.667 | 30,240,600 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.666 | 3,880,820 |
| 1091842 | Medication dosage justification Medication Narrative | LOINC | TRUE |  | 0.664 | 0 |
| 1091735 | Medication administration method Medication | LOINC | TRUE |  | 0.663 | 0 |
| 44817246 | Macroscopic observation [Interpretation] in Specimen Narrative | LOINC | TRUE |  | 0.658 | 0 |
| 40769406 | Specimen type | LOINC | TRUE |  | 0.655 | 2,876,440 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 0.651 | 15,315,560 |
| 40761009 | Age of Specimen | LOINC | TRUE | d | 0.647 | 0 |
| 1617445 | Oxygen content in Central venous blood | LOINC | TRUE | mol/L | 0.641 | 0 |
| 4298391 | Arterial blood pressure | SNOMED | TRUE |  | 0.637 | 415,320 |
| 3046698 | Temperature of Semen | LOINC | TRUE | Cel | 0.634 | 0 |
| 44782835 | Core body temperature measured at urinary bladder | SNOMED | TRUE |  | 0.621 | 0 |
| 40761501 | Specimen pH acceptable of Urine | LOINC | TRUE |  | 0.616 | 150,700 |
| 3026782 | Osmolality of Urine | LOINC | TRUE | mmol/kg | 0.612 | 1,849,520 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.609 | 92,125,400 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5661 | -unäkö-n |  |  | 789 | 675 | 100% | name | 100 |  |  | N[364] |  |  |  |  |  | Appearance of Body fluid |
| 5662 | ab-happamuusaste,lämpötilakorjattu |  |  | 664 | 404 | 100% | name+values | 0.9 | [7.32, 7.37, 7.39, 7.41, 7.42, 7.44, 7.45, 7.47, 7.49] |  | A[21];L[87];H[187] |  |  |  | Arterial blood |  | pH of Arterial blood adjusted to patient's actual temperature |
| 5663 | ab-happiosapaine,lämpötilakorjattu | kpa | kpa | 655 | 404 | 99% | name+unit+values | 0 | [7.4, 8.2, 8.8, 9.3, 9.9, 10.6, 11.3, 12.3, 14.4] |  | L[454];H[89] |  |  |  | Arterial blood |  | Oxygen [Partial pressure] in Arterial blood adjusted to patient's actual temperature |
| 5664 | ab-hiilidioksidiosapaine,lämpötilakorjattu | kpa | kpa | 658 | 404 | 99% | name+unit+values | 0 | [3.73, 4.13, 4.39, 4.63, 4.84, 5.08, 5.37, 5.75, 6.65] |  | L[267];H[97] |  |  |  | Arterial blood |  | Carbon dioxide [Partial pressure] in Arterial blood adjusted to patient's actual temperature |
| 5665 | ab-lämpö | °c | °c | 1072 | 605 | 100% | name+unit+values | 0 | [36.8, 37, 37, 37, 37, 37, 37, 37, 37.7] |  |  |  |  |  | Arterial blood |  | Temperature of Arterial blood |
| 5666 | ab-lämpöti | °c | °c | 942 | 358 | 99% | name+unit+values | 0 | [36.4, 36.8, 37, 37, 37, 37, 37, 37, 37.4] |  |  |  |  |  | Arterial blood |  | Temperature of Arterial blood |
| 5667 | am-unäkö |  |  | 233 | 153 | 100% | name | 100 |  |  | N[52] |  |  |  | Amniotic fluid |  | Appearance of Amniotic fluid |
| 5668 | as-unäkö-n |  |  | 194 | 97 | 100% | name | 100 |  |  |  |  |  |  | Ascitic fluid |  | Appearance of Peritoneal fluid |
| 5669 | as-unäkö-o |  |  | 1894 | 1014 | 100% | name | 100 |  |  | N[626] |  | As-Ulkonäkö (kval) |  | Ascitic fluid | Qualitative test (also semi-quantitative) | Appearance of Peritoneal fluid |
| 5670 | b-lääk-hu |  |  | 169 | 123 | 100% | name | 100 |  |  | N[72] |  |  |  | Blood |  | Drugs of abuse [Presence] in Blood |
| 5671 | di-unäkö-o |  |  | 189 | 11 | 100% | name | 100 |  |  |  |  |  | Ulkonäkö (kval) | Dialysis fluid | Qualitative test (also semi-quantitative) | Appearance of Dialysis fluid |
| 5672 | li-unäkö |  |  | 106 | 98 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Appearance of Cerebral spinal fluid |
| 5673 | li-unäkö-n |  |  | 7696 | 4807 | 100% | name | 100 |  |  | N[2436] |  |  |  | Cerebrospinal fluid |  | Appearance of Cerebral spinal fluid |
| 5674 | li-unäkö-o |  |  | 9608 | 6075 | 100% | name | 100 |  |  | N[2294] |  | Li-Ulkonäkö (kval) |  | Cerebrospinal fluid | Qualitative test (also semi-quantitative) | Appearance of Cerebral spinal fluid |
| 5675 | li-unäkö-s |  |  | 219 | 201 | 100% | name | 100 |  |  | N[6] |  |  |  | Cerebrospinal fluid | Stimulation, stimulated | Appearance of Cerebral spinal fluid |
| 5676 | lämpöt. | °c | °c | 103 | 75 | 100% | name+unit+values | 0 | [37, 37, 37, 37, 37, 37, 37, 37, 37] |  |  |  |  |  |  |  | Body temperature |
| 5677 | lääkmää | mg/24h | mg/24h | 489 | 169 | 33% | name+unit+values | 0 | [150, 150, 250, 300, 350, 400, 450, 500, 700] |  |  |  |  |  |  |  | Medication dose [Mass/time] |
| 5678 | lääkmää |  |  | 1015 | 286 | 67% | name | 100 |  |  |  |  |  |  |  |  | Medication dose |
| 5679 | pd-unäkö-o |  |  | 279 | 36 | 100% | name | 100 |  |  |  |  |  | Ulkonäkö (kval) | Peritoneal dialysis fluid | Qualitative test (also semi-quantitative) | Appearance of Peritoneal dialysis fluid |
| 5680 | pf-unäkö-n |  |  | 356 | 282 | 100% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Appearance of Pleural fluid |
| 5681 | pf-unäkö-o |  |  | 5106 | 3352 | 100% | name | 100 |  |  | N[1675] |  | Pf-Ulkonäkö (kval) |  | Pleural fluid | Qualitative test (also semi-quantitative) | Appearance of Pleural fluid |
| 5682 | poikkeavalämpötila | °c | °c | 21354 | 2714 | 100% | name+unit+values | 0 | [37, 37, 37, 37, 37, 37, 37, 37, 37] |  |  |  |  |  |  |  | Body temperature |
| 5683 | potilaanlämpötila | °c | °c | 10187 | 4794 | 95% | name+unit+values | 0 | [37, 37, 37, 37, 37, 37, 37, 37, 37] |  |  |  |  |  |  |  | Body temperature |
| 5684 | potilaanlämpötila |  |  | 586 | 485 | 5% | name | 100 |  |  |  |  |  |  |  |  | Body temperature |
| 5685 | pt-lämpöt | °c | °c | 66463 | 12750 | 100% | name+unit+values | 0 | [36.3, 36.7, 37, 37, 37, 37, 37, 37.3, 37.7] |  |  |  |  |  | Patient |  | Body temperature |
| 5686 | pt-lämpöt |  |  | 298 | 248 | 0% | name+values | 59.73 | [36.3, 36.9, 37, 37, 37, 37, 37, 37, 37.2] |  |  |  |  |  | Patient |  | Body temperature |
| 5687 | pt-lämpötila | °c | °c | 23035 | 7270 | 100% | name+unit+values | 0 | [36.8, 37, 37, 37, 37, 37, 37, 37, 37] |  | N[23] |  |  |  | Patient |  | Body temperature |
| 5688 | pt-näkös |  |  | 112 | 105 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Vision screening |
| 5689 | sy-ulkonäkö(kval) |  |  | 406 | 351 | 100% | name | 100 |  |  | N[6] |  |  |  | Synovial fluid |  | Appearance of Synovial fluid |
| 5690 | sy-unäkö-0 |  |  | 147 | 123 | 100% | name | 100 |  |  | N[24] |  |  |  | Synovial fluid |  | Appearance of Synovial fluid |
| 5691 | sy-unäkö-n |  |  | 923 | 762 | 100% | name | 100 |  |  | N[26] |  |  |  | Synovial fluid |  | Appearance of Synovial fluid |
| 5692 | sy-unäkö-o |  |  | 9388 | 5793 | 100% | name | 100 |  |  | N[2719] |  | Sy-Ulkonäkö (kval) |  | Synovial fluid | Qualitative test (also semi-quantitative) | Appearance of Synovial fluid |
| 5693 | u-huum-10,lämpötila |  |  | 141 | 6 | 100% | name | 7.8 |  |  |  |  |  |  | Urine |  | Temperature of Urine |
| 5694 | u-unäkö-o |  |  | 120 | 93 | 100% | name | 100 |  |  | N[23] |  | U -Ulkonäkö (kval) |  | Urine | Qualitative test (also semi-quantitative) | Appearance of Urine |
| 5695 | ulkonäkö |  |  | 107 | 76 | 100% | name | 100 |  |  |  |  |  |  |  |  | Appearance of Specimen |
| 5696 | vb-lämpöti | °c | °c | 545 | 84 | 93% | name+unit+values | 0 | [37, 37, 37, 37, 37, 37, 37, 37, 37] |  |  |  |  |  | Venous blood |  | Temperature of Venous blood |

