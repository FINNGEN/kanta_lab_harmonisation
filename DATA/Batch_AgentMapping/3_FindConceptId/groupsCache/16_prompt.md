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
Here is group 16.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 17,390 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 61,170 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 15,520 |
| 3014792 | Clue cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 12,060 |
| 3003327 | Ova and parasites identified in Stool by Light microscopy | LOINC | TRUE |  | 1.000 | 197,340 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.956 | 21,580 |
| 3047204 | Trichomonas vaginalis [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.953 | 81,010 |
| 3047152 | Clue cells [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.948 | 85,900 |
| 3013727 | Leukocytes other/Leukocytes in Blood | LOINC | TRUE | % | 0.943 | 75,710 |
| 3046986 | Leukocytes [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.943 | 0 |
| 3014506 | Trichomonas vaginalis [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.942 | 5,610 |
| 46234826 | Other cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.938 | 88,370 |
| 46234832 | Other cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.938 | 0 |
| 46234831 | Other cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.937 | 2,190 |
| 3034835 | Trichomonas vaginalis [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.935 | 25,230 |
| 647478 | Clue cells [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.935 | 0 |
| 3035595 | Trichomonas vaginalis [Presence] in Urethra by Wet preparation | LOINC | TRUE |  | 0.934 | 0 |
| 46234850 | Other cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.934 | 0 |
| 3009648 | Yeast [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.927 | 1,480 |
| 40758442 | Yeast [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.924 | 7,100 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.920 | 14,770 |
| 3012744 | Ova and parasites identified in Specimen by Light microscopy | LOINC | TRUE |  | 0.917 | 367,430 |
| 3047178 | Yeast [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.912 | 93,320 |
| 3018910 | Alkaline phosphatase.bone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.912 | 55,160 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.911 | 233,686,740 |
| 42869858 | Acute and chronic leukemia fusion transcript panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.910 | 0 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.909 | 0 |
| 3003542 | Nonhematic cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.909 | 0 |
| 3050675 | Wet mount panel - Vaginal fluid | LOINC | TRUE |  | 0.908 | 4,990 |
| 1176102 | Trichomonas vaginalis [Presence] in Vaginal fluid by Light microscopy | LOINC | TRUE |  | 0.905 | 0 |
| 3025093 | Yeast [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.903 | 24,710 |
| 3020030 | Yeast [Presence] in Urethra by Wet preparation | LOINC | TRUE |  | 0.901 | 0 |
| 43054875 | Acute and chronic leukemia fusion transcript per control transcript panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.901 | 0 |
| 3045665 | Trichomonas vaginalis [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.897 | 0 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.896 | 375,926,800 |
| 3031314 | Other cells/Leukocytes [Identifier] in Cerebral spinal fluid | LOINC | TRUE |  | 0.894 | 2,200 |
| 40761543 | Other elements [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.893 | 24,162,130 |
| 3029037 | Other cells/Leukocytes [Identifier] in Synovial fluid | LOINC | TRUE |  | 0.893 | 0 |
| 3008855 | Leukocytes other/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.891 | 68,100 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.891 | 64,100 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.888 | 16,160 |
| 645900 | Alkaline phosphatase.bone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 3033169 | Leukocytes other [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.888 | 121,490 |
| 3023547 | Leukocytes other/Leukocytes in Body fluid | LOINC | TRUE | % | 0.887 | 56,710 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.885 | 58,800 |
| 3004437 | Lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.884 | 61,580 |
| 3030232 | Leukocytes other [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.883 | 0 |
| 3039920 | Leukocytes [#/area] in Cervix by Wet preparation | LOINC | TRUE | /[HPF] | 0.881 | 0 |
| 1469907 | Ova and parasites identified in Aspirate by Light microscopy | LOINC | TRUE |  | 0.881 | 0 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.881 | 11,270 |
| 3046787 | Ova and parasites identified in Stool by Trichrome stain | LOINC | TRUE |  | 0.881 | 197,440 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.880 | 85,270 |
| 3013229 | Ova and parasites identified in Stool by Light microscopy--3rd specimen | LOINC | TRUE |  | 0.879 | 17,660 |
| 3032882 | Unidentified cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.879 | 0 |
| 3022840 | Leukocytes other/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.877 | 93,390 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.877 | 0 |
| 3036354 | Leukocytes other [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.876 | 1,720 |
| 3021466 | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.876 | 17,550 |
| 3032908 | Unidentified cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.875 | 13,430 |
| 3028029 | Mesothelial cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.875 | 18,630 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.875 | 88,370 |
| 37020114 | Ova and parasites identified in Sputum by Light microscopy | LOINC | TRUE |  | 0.874 | 0 |
| 647359 | Yeast [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.874 | 0 |
| 3004649 | Leukocytes other/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.874 | 236,770 |
| 36032273 | Leukocytes [#/area] in Prostatic fluid by Light microscopy | LOINC | TRUE | 1 | 0.873 | 0 |
| 3014321 | Ova and parasites identified in Tissue by Light microscopy | LOINC | TRUE |  | 0.873 | 0 |
| 3015094 | Leukocytes other/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.871 | 44,820 |
| 3036822 | Unidentified cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.871 | 1,690 |
| 3002706 | Ova and parasites identified in Duodenal fluid or Gastric fluid by Light microscopy | LOINC | TRUE |  | 0.871 | 0 |
| 3005499 | Ova and parasites identified in Stool by Light microscopy--2nd specimen | LOINC | TRUE |  | 0.870 | 17,920 |
| 3008662 | Pear Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 0 |
| 3046989 | Yeast [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.870 | 0 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.869 | 27,380 |
| 46235833 | Other cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.869 | 4,090 |
| 44816914 | CD63 (Activated) Basophils/Basophils in Blood by Flow cytometry (FC) | LOINC | TRUE | % | 0.868 | 0 |
| 3032894 | Unidentified cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.868 | 0 |
| 3042177 | Leukocytes other/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.868 | 3,010 |
| 3004361 | Ova and parasites identified in Stool by Kinyoun iron hematoxylin stain | LOINC | TRUE |  | 0.867 | 0 |
| 3020951 | Lymphocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.867 | 68,730 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.867 | 0 |
| 3024271 | Mesothelial cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.865 | 21,010 |
| 1091847 | Trichomonas vaginalis [Presence] in Specimen | LOINC | TRUE |  | 0.864 | 0 |
| 3013794 | Leukocytes other/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.864 | 11,570 |
| 37020440 | Trichomonas vaginalis [Presence] in Genital specimen by Light microscopy | LOINC | TRUE |  | 0.863 | 0 |
| 3035728 | Oat pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.863 | 10,160 |
| 3032246 | Trichomonas vaginalis Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.862 | 11,020 |
| 3015305 | Plum Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.861 | 0 |
| 36031484 | Leukocytes [#/area] in Body fluid by Light microscopy | LOINC | TRUE | 1 | 0.860 | 0 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.860 | 8,420 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.859 | 36,910 |
| 3021437 | Nonhematic cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.859 | 0 |
| 3046003 | Blasts/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.858 | 0 |
| 3026389 | Candida sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.858 | 42,010 |
| 1989586 | Cerebroventricular lining cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.858 | 0 |
| 3006420 | Alfalfa Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.857 | 0 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.857 | 48,290 |
| 3053157 | Plasma cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.854 | 0 |
| 3021944 | Rape Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 3014480 | Olive Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.853 | 91,530 |
| 3005562 | Chestnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.851 | 0 |
| 3033183 | Leukocytes other [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.849 | 0 |
| 40758441 | Yeast.pseudohyphae [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.849 | 0 |
| 3005532 | Lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.848 | 80,160 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.847 | 8,120 |
| 3040554 | Leukocytes [#/area] in Urethra by Wet preparation | LOINC | TRUE | /[HPF] | 0.846 | 0 |
| 4266755 | Red blood cell morphology | SNOMED | TRUE |  | 0.846 | 0 |
| 3003329 | Lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.845 | 50,660 |
| 46234828 | Other cells/Leukocytes in Pericardial fluid by Manual count | LOINC | TRUE | % | 0.845 | 0 |
| 3033195 | Leukocytes other [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 3011710 | Leukocytes other [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 3028296 | Leukocytes other/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.844 | 6,970 |
| 3034891 | Synovial lining cells/cells in Synovial fluid | LOINC | TRUE | % | 0.844 | 28,280 |
| 3003524 | Yew IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 0 |
| 3022434 | Sunflower Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 0 |
| 3028880 | Blasts/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.842 | 0 |
| 3017427 | Lupus anticoagulant neutralization dilute phospholipid [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.841 | 16,880 |
| 3045532 | Bacteria [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.841 | 0 |
| 1176136 | Gardnerella vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.840 | 0 |
| 3022690 | Leukocytes other/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.839 | 9,330 |
| 3005193 | Mango Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 19,670 |
| 40761542 | Other elements in Urine sediment | LOINC | TRUE |  | 0.838 | 0 |
| 43055006 | Microscopic method - Urine | LOINC | TRUE |  | 0.838 | 141,290 |
| 3025633 | Candida sp identified in Saliva (oral fluid) by Organism specific culture | LOINC | TRUE |  | 0.837 | 0 |
| 1176352 | Trichomonas vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.835 | 0 |
| 40768828 | Leukocytes other [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.827 | 0 |
| 3041120 | Leukocytes [#/area] in Specimen by Wet preparation | LOINC | TRUE | /[HPF] | 0.827 | 18,640 |
| 3038697 | Lupus anticoagulant neutralization platelet [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.826 | 2,790 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.825 | 11,507,800 |
| 3045744 | Candida sp identified in Vaginal fluid by Cyto stain | LOINC | TRUE |  | 0.821 | 30,830 |
| 3012167 | Candida sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.821 | 0 |
| 3015093 | Bacteria [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.819 | 8,220 |
| 3051343 | DXA Bone [Mass/Area] Bone density | LOINC | TRUE |  | 0.819 | 9,132,640 |
| 3027184 | Lupus anticoagulant [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.818 | 113,720 |
| 3034456 | Yeast [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.817 | 14,660 |
| 37020469 | Candida sp DNA [Presence] in Vaginal fluid by Probe | LOINC | TRUE |  | 0.817 | 0 |
| 1092217 | Leukocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.816 | 0 |
| 647789 | Hematologic malignancy gene fusion panel - Specimen by Molecular genetics method | LOINC | FALSE |  | 0.815 | 0 |
| 3003007 | Microscopic observation [Identifier] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.815 | 2,520 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.815 | 0 |
| 3046551 | Epithelial cells.squamous [#/area] in Vaginal fluid by Light microscopy | LOINC | TRUE |  | 0.814 | 0 |
| 40758436 | Fungus [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.814 | 0 |
| 3020321 | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.813 | 216,800 |
| 37174432 | Clue cells in high vaginal swab microscopy qualitative result | SNOMED | TRUE |  | 0.813 | 0 |
| 4143609 | Blood cell morphology | SNOMED | TRUE |  | 0.812 | 0 |
| 1175680 | Candida auris [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |
| 3030941 | Leukocytes other/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.810 | 9,610 |
| 3006425 | Neisseria gonorrhoeae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.810 | 0 |
| 3005706 | CD63 cells/cells in Blood | LOINC | TRUE | % | 0.810 | 0 |
| 3048267 | Leukocytes [#/area] in Semen by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.809 | 38,800 |
| 3002766 | Leukocytes [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.809 | 7,890 |
| 42529473 | Bone density quantitative measurement by DXA panel | LOINC | TRUE |  | 0.807 | 799,930 |
| 42870567 | Bacterial vaginosis [Interpretation] in Vaginal fluid Qualitative | LOINC | TRUE |  | 0.806 | 1,444,340 |
| 3034171 | Yeast [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.805 | 2,560,900 |
| 3011241 | Epithelial cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.804 | 3,590 |
| 3042871 | Bacteria [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.804 | 3,160 |
| 1092008 | Casts [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.804 | 0 |
| 3046905 | Bacteria [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.803 | 1,030 |
| 3041524 | t(9;22)(q34.1;q11)(ABL1,BCR) transcript detection panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.797 | 0 |
| 3039071 | Ependymal cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.796 | 0 |
| 44810401 | Lupus anticoagulant positive | SNOMED | TRUE |  | 0.794 | 0 |
| 3038224 | Microscopic observation [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.793 | 15,257,480 |
| 4133316 | Microscopic urinalysis | SNOMED | TRUE |  | 0.792 | 150,184,540 |
| 40771492 | Microscopic observation [Identifier] in Urine by KOH preparation | LOINC | TRUE |  | 0.790 | 0 |
| 4195803 | Bone density scan | SNOMED | TRUE |  | 0.788 | 182,390 |
| 4133662 | Peritoneal dialysis fluid cell count | SNOMED | TRUE |  | 0.788 | 0 |
| 40761066 | Erythrocytes [Morphology] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.787 | 8,040 |
| 4318967 | CT bone density | SNOMED | TRUE |  | 0.787 | 5,000 |
| 37174523 | DXA (dual energy x-ray photon absorptiometry) scan Z score | SNOMED | TRUE |  | 0.787 | 0 |
| 1617335 | Artifact [#/area] in Urine sediment by Light microscopy | LOINC | TRUE | /[HPF] | 0.785 | 0 |
| 37393267 | Urine microscopy | SNOMED | TRUE |  | 0.785 | 0 |
| 3035004 | Microscopic observation [Identifier] in Urine by Cyto stain | LOINC | TRUE |  | 0.784 | 12,620 |
| 3000855 | Microscopic observation [Identifier] in Vaginal fluid by Gram stain | LOINC | TRUE |  | 0.784 | 0 |
| 3040595 | Microscopic observation [Identifier] in Vaginal fluid by Cyto stain.thin prep | LOINC | TRUE |  | 0.783 | 0 |
| 3045918 | Clue cells [#/area] in Vaginal fluid by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.782 | 18,510 |
| 1091097 | Acute myeloid Leukemia multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.782 | 0 |
| 40764964 | t(10;11)(p12;q23)(MLLT10,MLL) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.781 | 0 |
| 3006595 | Microscopic observation [Identifier] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.779 | 50,450 |
| 40761539 | Cells [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.778 | 0 |
| 3004261 | Microscopic observation [Identifier] in Urine by Dark field examination | LOINC | TRUE |  | 0.778 | 0 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.777 | 20,300 |
| 3042713 | Malignant cells/cells in Peritoneal fluid | LOINC | TRUE | % | 0.777 | 15,010 |
| 3022443 | t(9;11)(p22;q23)(MLLT3,MLL) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.776 | 0 |
| 44816903 | t(4;11)(q21.3;q23)(AFF1,MLL) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.774 | 0 |
| 36304468 | Casts [Presence] in Urine | LOINC | TRUE |  | 0.774 | 11,270 |
| 42868752 | t(6;11)(q27;q23)(MLLT4,MLL) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.774 | 0 |
| 44816911 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.774 | 0 |
| 3021722 | DXA Femur [Mass/Area] Bone density | LOINC | TRUE |  | 0.773 | 743,480 |
| 1091363 | DXA Spine [T-score] Bone density | LOINC | TRUE |  | 0.771 | 0 |
| 3003745 | Microscopic observation [Identifier] in Urine by Gram stain | LOINC | TRUE |  | 0.770 | 545,280 |
| 3002279 | t(11;19)(q23;p13.3)(MLL,MLLT1) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.770 | 0 |
| 1091733 | Crystals [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.770 | 0 |
| 3042923 | Malignant cells/cells in Pleural fluid | LOINC | TRUE | % | 0.769 | 10,320 |
| 4268621 | Lupus anticoagulant assay | SNOMED | TRUE |  | 0.769 | 62,750 |
| 3011368 | Poikilocytosis [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.769 | 3,904,040 |
| 3042209 | Waxy casts [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.768 | 560,830 |
| 3007666 | Histiocytes/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.767 | 2,800 |
| 3053306 | t(12;21)(p13;q22.3)(ETV6,RUNX1) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.766 | 0 |
| 42868757 | t(11;19)(q23;p13.1)(MLL,ELL) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.766 | 0 |
| 43531299 | Microscopic examination of bacterial smear of urine specimen | SNOMED | TRUE |  | 0.766 | 0 |
| 40482218 | Microscopy for organism in urine specimen | SNOMED | TRUE |  | 0.765 | 0 |
| 3042862 | CD235a cells/cells in Peritoneal fluid | LOINC | TRUE | % | 0.764 | 0 |
| 3030467 | Casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.763 | 211,150 |
| 1092319 | Casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.763 | 0 |
| 3050489 | Study report Skeletal system DXA | LOINC | TRUE |  | 0.761 | 0 |
| 44816905 | t(9;12)(q34.1;p13)(ABL1,ETV6) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.761 | 0 |
| 3016396 | Synovial cells [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.761 | 1,010 |
| 3036353 | Mesothelial cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.761 | 41,940 |
| 44816904 | t(8;21)(q22;q22.3)(RUNX1T1,RUNX1) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.761 | 0 |
| 21494100 | DXA Femur [Z-score] Bone density | LOINC | TRUE |  | 0.760 | 0 |
| 3049581 | DXA Calcaneus [T-score] Bone density | LOINC | TRUE |  | 0.760 | 0 |
| 1092199 | Hyaline casts [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.760 | 0 |
| 3025472 | Microscopic observation [Identifier] in Body fluid by Wet preparation | LOINC | TRUE |  | 0.758 | 0 |
| 44816902 | t(15;17)(q24.1;q21.1)(PML,RARA) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.756 | 0 |
| 3041694 | Casts type not specified [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.756 | 0 |
| 3008425 | Leukocytes other [Identifier] in Blood by Automated count | LOINC | TRUE |  | 0.754 | 0 |
| 3011271 | Mesothelial cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.754 | 68,730 |
| 3032904 | Immature basophils/Leukocytes in Blood | LOINC | TRUE | % | 0.753 | 0 |
| 3029692 | CD61 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.753 | 0 |
| 3025590 | Crystals [type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.753 | 3,877,460 |
| 3051257 | Erythrocyte morphology [Interpretation] in Urine sediment by Light microscopy Narrative | LOINC | TRUE |  | 0.753 | 154,800 |
| 3034689 | CD3 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.752 | 0 |
| 3006800 | Mesothelial cells [Presence] in Peritoneal fluid by Light microscopy | LOINC | TRUE |  | 0.751 | 0 |
| 3039189 | Lupus anticoagulant neutralization dilute phospholipid [Time] in Platelet poor plasma | LOINC | TRUE |  | 0.750 | 28,000 |
| 3030283 | CD81 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.749 | 0 |
| 3043989 | Variant lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.748 | 21,010 |
| 3020412 | Sickle cells [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.748 | 1,048,750 |
| 3030843 | Unidentified cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.748 | 0 |
| 3009299 | Lupus anticoagulant neutralization platelet [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.748 | 58,100 |
| 3029053 | CD9 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.747 | 0 |
| 3030186 | CD42 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.747 | 0 |
| 3027627 | Lupus anticoagulant neutralization high phospholipid [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.744 | 2,440 |
| 44817125 | Crystals [#/area] in Body fluid by Light microscopy | LOINC | TRUE | /[LPF] | 0.744 | 24,580 |
| 3027920 | Ovalocytes [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.744 | 4,024,600 |
| 3039403 | Dyserythropoiesis [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.742 | 0 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.741 | 0 |
| 40761509 | Erythrocyte morphology panel - Blood | LOINC | TRUE |  | 0.740 | 87,200 |
| 3043694 | Mesothelial cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.739 | 11,650 |
| 3043419 | Normocytic [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.739 | 263,390 |
| 1092248 | Bacteria [#/area] in Urine sediment by Microscopy | LOINC | TRUE | /[HPF] | 0.739 | 0 |
| 3044211 | Unidentified crystals [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.738 | 11,800 |
| 44786796 | Mononuclear cells [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.736 | 0 |
| 36305388 | Crystals.amorphous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.735 | 0 |
| 3021583 | Cardiolipin Ab [Presence] in Serum | LOINC | TRUE |  | 0.734 | 14,030 |
| 3041209 | Appearance of Peritoneal dialysis fluid | LOINC | TRUE |  | 0.734 | 6,240 |
| 3003148 | CD93 cells/cells in Blood | LOINC | TRUE | % | 0.733 | 0 |
| 3028333 | Cardiolipin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.733 | 13,040 |
| 3023869 | Synovial lining cells [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.732 | 10,200 |
| 3006700 | Mesothelial cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.732 | 0 |
| 21491346 | Pathologic casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.731 | 0 |
| 40761537 | Casts [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.724 | 633,130 |
| 3045971 | Malignant cells/cells in Synovial fluid | LOINC | TRUE | % | 0.722 | 0 |
| 3024435 | Mesothelial cells [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.721 | 4,590 |
| 40763641 | Cell count and Differential panel - Peritoneal dialysis fluid | LOINC | TRUE |  | 0.721 | 0 |
| 3040799 | Casts [Presence] in Urine by Automated | LOINC | TRUE |  | 0.721 | 31,820 |
| 3022458 | CD61 cells/cells in Blood | LOINC | TRUE | % | 0.720 | 0 |
| 3032928 | Mesothelial cells [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.718 | 2,590 |
| 3012008 | CD83 cells/cells in Blood | LOINC | TRUE | % | 0.717 | 0 |
| 3046909 | Immature basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.715 | 2,340 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.714 | 23,920 |
| 37021492 | Other cells/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.712 | 0 |
| 3023846 | CD66b cells/cells in Blood | LOINC | TRUE | % | 0.709 | 0 |
| 3030856 | Unidentified cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.709 | 0 |
| 3029856 | Leukocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.702 | 6,270 |
| 36304415 | Microbiology CNAMTS panel - Vaginal fluid | LOINC | TRUE |  | 0.689 | 0 |
| 37021285 | Candida sp and Gardnerella vaginalis and Trichomonas vaginalis DNA panel - Vaginal fluid by Probe | LOINC | TRUE |  | 0.674 | 0 |
| 36768328 | Bone | Cancer Modifier | TRUE |  | 0.672 | 0 |
| 37019758 | Vaginal pathogens panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.672 | 0 |
| 2720582 | Wet mounts, including preparations of vaginal, cervical or skin specimens | HCPCS | TRUE |  | 0.668 | 3,495,560 |
| 36303239 | Bone ash/Bone.total in Bone | LOINC | TRUE | % | 0.581 | 0 |
| 4264820 | Bone observable | SNOMED | TRUE |  | 0.579 | 0 |
| 3964799 | Body bone mass | LOINC | TRUE |  | 0.574 | 0 |
| 4047792 | Bone age | SNOMED | TRUE |  | 0.567 | 0 |
| 4042080 | Bone profile | SNOMED | TRUE |  | 0.566 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 708 | as-muutsol | % | % | 258 | 160 | 41% | name+unit+values | 17.83 | [0, 2, 3, 6, 8, 12, 16, 25, 42] |  |  |  |  |  | Ascitic fluid |  | Other cells/100 leukocytes in Peritoneal fluid |
| 709 | as-muutsol |  |  | 366 | 159 | 59% | name | 97.54 |  |  |  |  |  |  | Ascitic fluid |  | Other cells in Peritoneal fluid |
| 710 | b-fuus-mr |  |  | 188 | 177 | 88% | name | 100 |  |  | N[24] |  |  |  | Blood |  | Leukemia fusion gene transcript panel - Blood by Molecular genetics method |
| 711 | b-muubat | % | % | 134 | 73 | 67% | name+unit+values | 0 | [1.4, 1.7, 1.9, 2.1, 2.3, 2.5, 2.9, 3.7, 4.6] |  | N[60] |  |  |  | Blood |  | CD63+ basophils/100 basophils in Blood |
| 712 | b-muut | e9/l | e9/l | 3089 | 2107 | 100% | name+unit+values | 0 | [0.3, 0.3, 0.4, 0.4, 0.5, 0.5, 0.6, 0.7, 0.8] |  | N[3089] |  |  |  | Blood |  | Leukocytes.other [#/volume] in Blood |
| 713 | bm-fuus-mr |  |  | 274 | 255 | 95% | name | 100 |  |  | N[53] |  |  |  | Bone marrow |  | Leukemia fusion gene transcript panel - Bone marrow by Molecular genetics method |
| 714 | e-luov-vr |  |  | 538 | 416 | 100% | name | 100 |  |  | N[197] |  |  |  | Erythrocyte | Staining | Red blood cell morphology in Blood by Light microscopy |
| 715 | f-mm-touk |  |  | 6835 | 3676 | 100% | name | 100 |  |  | N[373] | NEG <1% |  |  | Feces |  | Ova and parasites identified in Stool by Light microscopy |
| 716 | fl-fluor |  |  | 2060 | 1445 | 100% | name | 100 |  |  |  |  |  |  | Vaginal discharge |  | Wet preparation panel - Vaginal fluid |
| 717 | fl-fluor,candna |  |  | 392 | 201 | 100% | name | 100 |  |  |  | POS 8%, NEG 92% |  |  | Vaginal discharge |  | Candida sp [Presence] in Vaginal fluid by Wet preparation |
| 718 | fl-fluor,candvi |  |  | 392 | 201 | 100% | name | 100 |  |  |  | POS 12%, NEG 85% |  |  | Vaginal discharge |  | Candida sp [Presence] in Vaginal fluid by Organism specific culture |
| 719 | fl-fluor,muuta |  |  | 392 | 201 | 100% | name | 100 |  |  |  |  |  |  | Vaginal discharge |  | Microscopic observation in Vaginal fluid by Wet preparation |
| 720 | fl-fluor,nsv |  |  | 324 | 176 | 100% | name | 100 |  |  |  | POS 19%, NEG 81% |  |  | Vaginal discharge |  | Bacterial vaginosis [Presence] in Vaginal fluid by Wet preparation |
| 721 | fl-fluor,tricna |  |  | 392 | 201 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Vaginal discharge |  | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation |
| 722 | fluor,nat,fl-clue |  |  | 124 | 70 | 100% | name+values | 0 | [0, 0, 0, 0, 0, 0, 1, 1, 1] |  |  |  |  |  |  |  | Clue cells [Presence] in Vaginal fluid by Wet preparation |
| 723 | fluor,nat,fl-hiiva |  |  | 124 | 70 | 100% | name+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  |  |  | Yeast [Presence] in Vaginal fluid by Wet preparation |
| 724 | fluor,nat,fl-leuk |  |  | 125 | 71 | 100% | name+values | 2.4 | [0, 1, 1, 2, 2, 3, 5, 6, 10] |  |  |  |  |  |  |  | Leukocytes [#/area] in Vaginal fluid by Light microscopy |
| 725 | fluor,nat,muuta |  |  | 123 | 70 | 100% | name+values | 0 | [0, 0, 0, 1, 1, 1, 1, 1, 1] |  |  |  |  |  |  |  | Microscopic observation in Vaginal fluid by Wet preparation |
| 726 | l-muut | % | % | 3178 | 2175 | 100% | name+unit+values | 0 | [4, 6, 7, 7, 8, 9, 10, 11, 13] | AF[1,15] AM[1,15] | N[3006];A[110] |  |  |  | Leukocyte |  | Leukocytes.other/100 leukocytes in Blood |
| 727 | l-muuta |  |  | 106 | 64 | 100% | name | 92.45 |  |  |  |  |  |  | Leukocyte |  | Leukocytes.other in Blood |
| 728 | li-muut |  |  | 172 | 159 | 80% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Other cells in Cerebral spinal fluid |
| 729 | li-muutsol | % | % | 405 | 344 | 30% | name+unit | 98.52 |  | AF[0,1] AM[0,1] |  |  |  |  | Cerebrospinal fluid |  | Other cells/100 leukocytes in Cerebral spinal fluid |
| 730 | li-muutsol |  |  | 944 | 819 | 70% | name | 100 |  | AF[0,1] AM[0,1] |  |  |  |  | Cerebrospinal fluid |  | Other cells in Cerebral spinal fluid |
| 731 | li-muutsolut |  |  | 393 | 342 | 95% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Other cells in Cerebral spinal fluid |
| 732 | luusto-is | u/l | u/l | 1056 | 929 | 94% | name+unit+values | 0 | [25, 31, 37, 43, 49, 57, 66, 79, 105] | AF[,66] AM[,77] | A[294] |  |  |  |  | Isoenzymes | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 733 | muut | % | % | 8056 | 6246 | 99% | name+unit+values | 0 | [4, 4, 5, 5, 5, 6, 7, 8, 12] | AF[2,17] AM[2,17] MF[2,17] MM[2,17] | L[8];H[121] |  |  |  |  |  | Leukocytes.other/100 leukocytes in Blood |
| 734 | muut |  |  | 111 | 91 | 1% | name | 90.09 |  | AF[2,17] |  |  |  |  |  |  | Leukocytes.other/100 leukocytes in Blood |
| 735 | muut,3-osa | % | % | 3042 | 2440 | 100% | name+unit+values | 0 | [3.4, 3.8, 4.2, 4.5, 4.8, 5.2, 5.6, 6.1, 7.1] | AF[2,17] AM[2,17] MF[2,17] | N[2976];L[6];H[21] |  |  |  |  |  | Leukocytes.other/100 leukocytes in Blood |
| 736 | muuthav. |  |  | 410 | 121 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 737 | muuttutk |  |  | 467 | 404 | 100% | name | 100 |  |  | N[52] |  |  |  |  |  |  |
| 738 | p-lupusak. |  |  | 6637 | 5093 | 100% | name | 100 |  |  | N[2639];A[27] | POS 8%, NEG 75% |  |  | Plasma |  | Lupus anticoagulant [Presence] in Plasma |
| 739 | pd-muutsol |  |  | 258 | 56 | 74% | name | 100 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Other cells in Peritoneal dialysis fluid |
| 740 | pf-muutsol | % | % | 380 | 307 | 48% | name+unit+values | 12.63 | [0, 1, 2, 3, 5, 8, 15, 23, 40] |  |  |  |  |  | Pleural fluid |  | Other cells/100 leukocytes in Pleural fluid |
| 741 | pf-muutsol |  |  | 405 | 309 | 52% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Other cells in Pleural fluid |
| 742 | pf-muutsolut |  |  | 107 | 85 | 55% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Other cells in Pleural fluid |
| 743 | pt-luuspeg |  |  | 113 | 109 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | NM Bone SPECT |
| 744 | pt-luustog |  |  | 1368 | 902 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | NM Bone |
| 745 | pt-luutih2 |  |  | 1701 | 1419 | 100% | name | 100 |  |  | N[201] |  |  |  | Patient |  | DXA Bone density |
| 746 | pt-luutih3 |  |  | 167 | 160 | 100% | name | 100 |  |  | N[51] |  |  |  | Patient |  | DXA Bone density |
| 747 | pt-luutil2 |  |  | 1790 | 1495 | 100% | name | 100 |  |  | N[97] |  |  |  | Patient |  | DXA Bone density |
| 748 | pt-luutil3 |  |  | 301 | 274 | 100% | name | 100 |  |  | N[40] |  |  |  | Patient |  | DXA Bone density |
| 749 | s-luust | u/l | u/l | 101 | 92 | 100% | name+unit+values | 0 | [20, 24, 26.8, 32.9, 38.4, 41.8, 48.2, 52.9, 63.7] |  | H[8] |  |  |  | Serum |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 750 | s-luusto |  |  | 181 | 169 | 100% | name+values | 4.97 | [26, 32, 37, 41, 48, 55, 66, 81, 94] |  | A[46] |  |  |  | Serum |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 751 | s-puuer | u/ml | u/ml | 125 | 124 | 74% | name+unit+values | 0 | [0.02, 0.02, 0.03, 0.03, 0.04, 0.04, 0.06, 0.34, 2.95] | AF[,0.35] AM[,0.35] MF[,0.35] | N[17];A[17];H[8] |  |  |  | Serum |  | Tree pollen IgE Ab [Units/volume] in Serum |
| 752 | sy-muut |  |  | 126 | 107 | 88% | name | 100 |  |  |  |  |  |  | Synovial fluid |  | Other cells in Synovial fluid |
| 753 | sy-muutsol | % | % | 994 | 701 | 31% | name+unit+values | 33.4 | [0, 0, 0, 1, 2, 3, 4, 7, 12] |  |  |  |  |  | Synovial fluid |  | Other cells/100 leukocytes in Synovial fluid |
| 754 | sy-muutsol |  |  | 2247 | 1629 | 69% | name+values | 94.26 | [0, 0, 1, 1, 2, 3, 4, 7, 11] |  | N[10] |  |  |  | Synovial fluid |  | Other cells/100 leukocytes in Synovial fluid |
| 755 | sy-muutsolut | % | % | 275 | 235 | 56% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  | N[11] |  |  |  | Synovial fluid |  | Other cells/100 leukocytes in Synovial fluid |
| 756 | sy-muutsolut |  |  | 215 | 190 | 44% | name | 100 |  |  |  |  |  |  | Synovial fluid |  | Other cells in Synovial fluid |
| 757 | u-muulier | e6/l | e6/l | 11538 | 4271 | 93% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.13, 0.14, 0.41] | AF[,1] AM[,1] | N[1277];A[850] |  |  |  | Urine |  | Casts.other [#/volume] in Urine |
| 758 | u-muulier |  |  | 846 | 607 | 7% | name+values | 36.52 | [0, 0, 0, 0, 0, 0, 0, 0, 0.13] | AF[,1] AM[,1] | N[477];A[78] |  |  |  | Urine |  | Casts.other [#/volume] in Urine |
| 759 | u-muuta | u/field | u/field | 120 | 89 | 46% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Urine |  | Other elements [#/area] in Urine sediment by Light microscopy |
| 760 | u-muuta |  |  | 140 | 119 | 54% | name | 100 |  |  |  |  |  |  | Urine |  | Microscopic observation in Urine |

