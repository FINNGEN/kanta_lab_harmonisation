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
Here is group 114.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044532 | 9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3038267 | risperiDONE+9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3045209 | Lutropin/Follitropin [Ratio] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 33,315,770 |
| 3002082 | risperiDONE+9-Hydroxyrisperidone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.950 | 2,870 |
| 646756 | 9-Hydroxyrisperidone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.942 | 0 |
| 3037884 | Follitropin/Lutropin [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.940 | 0 |
| 3023194 | 9-Hydroxyrisperidone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 3,560 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.923 | 12,080 |
| 1616424 | Nucleated erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.918 | 0 |
| 3038864 | risperiDONE [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.914 | 0 |
| 3007238 | Nucleated erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.913 | 20,005,040 |
| 3006135 | Nucleated erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.908 | 9,040,580 |
| 3034708 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood | LOINC | TRUE | % | 0.902 | 9,465,980 |
| 1175665 | 9-Hydroxyrisperidone [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.896 | 0 |
| 3031042 | Nucleated cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.893 | 43,730 |
| 3024461 | Microorganism identified in Specimen by Culture | LOINC | TRUE |  | 0.887 | 3,642,490 |
| 3049207 | Fetal Trisomy 21 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.879 | 248,480 |
| 4006866 | 9-Hydroxyrisperidone measurement | SNOMED | TRUE |  | 0.877 | 0 |
| 3015637 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 0.877 | 0 |
| 3033740 | Microorganism or agent identified in Specimen | LOINC | TRUE |  | 0.875 | 132,650 |
| 3003195 | risperiDONE [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.874 | 4,360 |
| 40765176 | Nucleated erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.872 | 0 |
| 40763174 | 9-Hydroxyrisperidone [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.868 | 0 |
| 40761514 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Automated count | LOINC | TRUE | % | 0.866 | 71,043,200 |
| 40765009 | Nucleated erythrocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*9/L | 0.865 | 0 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 0.865 | 362,010,460 |
| 3003311 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Manual count | LOINC | TRUE | % | 0.864 | 16,986,780 |
| 3006032 | Nucleated erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.864 | 49,780 |
| 40761863 | Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.863 | 4,160 |
| 3053291 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid | LOINC | TRUE | % | 0.862 | 2,380,050 |
| 649166 | 9-Hydroxyrisperidone [Measurement] in Urine | LOINC | FALSE |  | 0.857 | 0 |
| 40769422 | Nucleated erythrocytes/Leukocytes [Ratio] in Cord blood | LOINC | TRUE | % | 0.856 | 0 |
| 3047352 | Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.856 | 257,130 |
| 21492206 | 9-Hydroxyrisperidone [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.854 | 0 |
| 46235244 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.852 | 0 |
| 3009214 | Lutropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.851 | 2,042,340 |
| 40758287 | risperiDONE and 9-Hydroxyrisperidone panel - Serum or Plasma | LOINC | TRUE |  | 0.851 | 0 |
| 4019563 | Follitropin/lutropin ratio measurement | SNOMED | TRUE |  | 0.851 | 0 |
| 647582 | Lutropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.851 | 0 |
| 40765174 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 3037945 | Nucleated erythrocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.849 | 2,100 |
| 3004053 | ERBB2 gene duplication [Presence] in Tissue by FISH | LOINC | TRUE |  | 0.848 | 7,920 |
| 42868644 | Nucleated erythrocytes/cells in Pleural fluid | LOINC | TRUE | % | 0.848 | 0 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 0.848 | 85,160 |
| 3043238 | Trisomy 21 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.848 | 253,240 |
| 3044002 | Follitropin and Lutropin panel [Units/volume] - Serum or Plasma | LOINC | TRUE |  | 0.846 | 1,700 |
| 3053315 | Nucleated erythrocytes/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.846 | 0 |
| 40763175 | 9-Hydroxyrisperidone [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.842 | 0 |
| 40765177 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid by Automated count | LOINC | TRUE | % | 0.840 | 0 |
| 40771130 | Nucleated erythrocytes/Leukocytes [Ratio] in Synovial fluid | LOINC | TRUE | % | 0.836 | 0 |
| 3010582 | Lutropin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE |  | 0.834 | 0 |
| 648775 | risperiDONE [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.833 | 0 |
| 3036078 | Lutropin [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.830 | 150,640 |
| 42529220 | Lutropin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.827 | 25,920 |
| 3023323 | Follitropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.827 | 2,568,390 |
| 43055490 | risperiDONE [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.822 | 0 |
| 3007392 | Haloperidol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.821 | 0 |
| 40759151 | Karyotype [Identifier] in Urine by FISH Narrative | LOINC | TRUE |  | 0.819 | 11,820 |
| 3029040 | Trisomy 18 risk cutoff in Fetus | LOINC | TRUE |  | 0.819 | 39,420 |
| 609162 | Atherosclerotic cardiovascular disease risk assessment score | SNOMED | TRUE |  | 0.815 | 0 |
| 46235246 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.810 | 1,960 |
| 3012013 | Amoeba identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.806 | 0 |
| 44816752 | ERBB2 gene copy number/nucleus in Tissue by FISH | LOINC | TRUE | 1 | 0.803 | 2,080 |
| 4235821 | QRISK cardiovascular disease risk score | SNOMED | TRUE |  | 0.801 | 0 |
| 37020961 | Microorganism identified in Isolate or Specimen by Molecular genetics method | LOINC | TRUE |  | 0.800 | 2,870 |
| 3966544 | Chronic lymphocytic leukemia gene rearrangements in Blood or Marrow by FISH | LOINC | TRUE |  | 0.798 | 0 |
| 3052868 | Fetal Trisomy 18 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.797 | 205,910 |
| 3049860 | Trisomy 21+Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.797 | 0 |
| 602833 | Framingham cardiovascular disease 30 year risk score | SNOMED | TRUE |  | 0.796 | 0 |
| 3964665 | Chronic lymphocytic leukemia gene targeted rearrangements in Blood or Marrow by FISH | LOINC | TRUE |  | 0.795 | 0 |
| 44792509 | QRISK cardiovascular disease 10 year risk score | SNOMED | TRUE |  | 0.795 | 0 |
| 3032190 | Trisomy 21 risk cutoff in Fetus | LOINC | TRUE |  | 0.792 | 38,260 |
| 46235238 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.791 | 0 |
| 46235240 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.790 | 1,920 |
| 35621952 | QRISK cardiovascular disease 10 year risk calculator score | SNOMED | TRUE |  | 0.790 | 0 |
| 3025722 | Staphylococcus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.788 | 5,200 |
| 40770418 | Trisomy 18 + Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.787 | 6,510 |
| 40757362 | Semen analysis fertility panel | LOINC | TRUE |  | 0.787 | 3,960 |
| 3017611 | Mycoplasma sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.786 | 4,240 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.784 | 0 |
| 40768547 | Cardiovascular disease 10Y risk [#] SCORE.Quick.Conroy 2003 | LOINC | TRUE |  | 0.784 | 0 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 0.782 | 12,736,890 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.782 | 8,070 |
| 46235163 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.780 | 1,920 |
| 3033427 | Fungus identified in Specimen | LOINC | TRUE |  | 0.779 | 3,560 |
| 40768546 | Cardiovascular disease 10Y risk [#] SCORE.PC.Conroy 2003 | LOINC | TRUE |  | 0.778 | 0 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.778 | 1,440 |
| 46235159 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.777 | 0 |
| 1091745 | Staphylococcus sp identified in Specimen | LOINC | TRUE |  | 0.776 | 0 |
| 1617486 | ERBB2 gene duplication in Tumor by FISH | LOINC | TRUE |  | 0.775 | 0 |
| 3050401 | Trisomy 21 risk based on maternal age+Pregnancy associated plasma protein A+Choriogonadotropin+Nuchal translucency [Likelihood] in Fetus | LOINC | TRUE |  | 0.775 | 0 |
| 40765108 | Chromosome analysis panel by FISH | LOINC | TRUE |  | 0.771 | 86,190 |
| 35976975 | ERBB2 gene amplification measurement | OMOP Genomic | FALSE |  | 0.769 | 0 |
| 3032386 | ERBB2 gene copy number/Chromosome 17 copy number in Tissue by FISH | LOINC | TRUE |  | 0.765 | 5,900 |
| 3047142 | Chronic leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.765 | 0 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.763 | 0 |
| 43533991 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.763 | 4,840 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.763 | 0 |
| 40765088 | Chromosome analysis.prenatal panel by FISH | LOINC | TRUE |  | 0.762 | 0 |
| 37160530 | Human epidermal growth factor receptor 2 gene amplification detected | SNOMED | TRUE |  | 0.760 | 0 |
| 3965730 | MYC gene amplification in Tissue by FISH | LOINC | TRUE |  | 0.760 | 0 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.760 | 0 |
| 46235161 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.759 | 0 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.758 | 9,850 |
| 44816777 | ERBB2 gene (HER2) duplication associated observations panel - Tissue by FISH | LOINC | TRUE |  | 0.757 | 0 |
| 40757359 | Lymphoma - CLL screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.756 | 2,190 |
| 3964769 | Acute myeloid leukemia panel - Blood or Tissue by FISH | LOINC | TRUE |  | 0.754 | 0 |
| 46235164 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA Narrative | LOINC | TRUE |  | 0.754 | 1,920 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.752 | 4,080 |
| 40765087 | Chromosome analysis.interphase panel - Amniotic fluid by FISH | LOINC | TRUE |  | 0.750 | 0 |
| 4196272 | Framingham coronary heart disease 10 year risk score | SNOMED | TRUE |  | 0.750 | 0 |
| 4201634 | Framingham coronary heart disease 5 year risk score | SNOMED | TRUE |  | 0.746 | 0 |
| 3964606 | B-cell acute lymphocytic leukemia in Blood or Tissue by FISH | LOINC | TRUE |  | 0.746 | 0 |
| 43533990 | Fetal Trisomy 18 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.745 | 4,840 |
| 3051868 | Trisomy 21 risk based on maternal age+Alpha-1-Fetoprotein+Choriogonadotropin+Estriol.unconjugated [Likelihood] in Fetus | LOINC | TRUE |  | 0.743 | 5,420 |
| 35609806 | Framingham Cardiovascular Disease 10 year risk score calculator | SNOMED | TRUE |  | 0.739 | 0 |
| 3964901 | B-cell acute lymphoblastic leukemia in Blood or Tissue by FISH | LOINC | TRUE |  | 0.738 | 0 |
| 43055014 | HER2 [Presence] in Tissue by Immunoassay | LOINC | TRUE |  | 0.735 | 0 |
| 1002311 | MDM2 gene amplification in Tissue by FISH | LOINC | TRUE |  | 0.733 | 0 |
| 43533992 | Fetal Trisomy 21 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.727 | 4,840 |
| 36303380 | Trisomy 18 risk based on maternal age + Pregnancy associated plasma protein A + Choriogonadotropin + Nuchal translucency [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.725 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.715 | 0 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.702 | 0 |
| 3008607 | Semen analysis panel | LOINC | TRUE |  | 0.700 | 6,430 |
| 4339534 | Obstetric panel | SNOMED | TRUE |  | 0.692 | 0 |
| 21494434 | Karyotype in Bone marrow | LOINC | TRUE |  | 0.683 | 17,050 |
| 4252860 | Bone marrow culture | SNOMED | TRUE |  | 0.681 | 0 |
| 37175373 | Fertility testing observable | SNOMED | TRUE |  | 0.677 | 0 |
| 4092037 | Cardiac pacemaker electrocardiographic pattern | SNOMED | TRUE |  | 0.671 | 0 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.668 | 0 |
| 4094377 | Bone marrow laboratory procedure | SNOMED | TRUE |  | 0.666 | 0 |
| 43055123 | DNA double strand [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.665 | 11,070 |
| 3014761 | Prosthetic cardiac pacemaker [Interpretation] by EKG | LOINC | TRUE |  | 0.658 | 0 |
| 21493621 | Subtelomere analysis in Bone marrow by FISH | LOINC | TRUE |  | 0.657 | 0 |
| 4016801 | Fetal cell screen | SNOMED | TRUE |  | 0.657 | 0 |
| 3048596 | Maternal screen clinical predictors panel | LOINC | TRUE |  | 0.652 | 0 |
| 1989451 | Pacemaker type | LOINC | TRUE |  | 0.647 | 0 |
| 1988463 | Pacemaker Atrial electrical activity captured | LOINC | TRUE |  | 0.643 | 0 |
| 4149382 | Endocrine/metabolic screening | SNOMED | TRUE |  | 0.638 | 2,214,620 |
| 43020943 | Fetal chromosomal abnormality screening | SNOMED | TRUE |  | 0.636 | 8,950 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.634 | 44,370 |
| 1989527 | Pacemaker rate | LOINC | TRUE |  | 0.631 | 63,940 |
| 1988903 | Pacemaker Ventricular electrical activity captured | LOINC | TRUE |  | 0.630 | 0 |
| 4043761 | Bone marrow examination | SNOMED | TRUE |  | 0.629 | 803,960 |
| 3036520 | Type of Pacemaker by EKG | LOINC | TRUE |  | 0.629 | 0 |
| 1259729 | D13S319 deletion in Bone marrow by FISH | LOINC | TRUE |  | 0.629 | 0 |
| 3024513 | Pacing interval Pacemaker | LOINC | TRUE |  | 0.629 | 0 |
| 44786880 | Cytochemical stains in Bone marrow Narrative | LOINC | TRUE |  | 0.626 | 0 |
| 44786878 | Immunohistochemical stains in Bone marrow Narrative | LOINC | TRUE |  | 0.625 | 0 |
| 1091264 | Cells.recipient derived/cells in Bone marrow by Molecular genetics method --post stem cell transplant | LOINC | TRUE | % | 0.619 | 0 |
| 3030987 | CD1 blasts in Bone marrow | LOINC | TRUE |  | 0.617 | 0 |
| 3004540 | DNA index in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.596 | 0 |
| 3031442 | DNA index in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.593 | 0 |
| 3964908 | in Blood or Tissue by FISH | LOINC | TRUE |  | 0.590 | 0 |
| 40763308 | DNA index 4 in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.589 | 0 |
| 3031454 | DNA index 2 in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.587 | 0 |
| 3031183 | DNA index 3 in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.587 | 0 |
| 4057747 | Specimen organism isolated | SNOMED | TRUE |  | 0.587 | 0 |
| 3030068 | Diagnosis status | LOINC | TRUE |  | 0.585 | 0 |
| 3965092 | Nannizzia gypsea DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.578 | 0 |
| 3031196 | DNA index 2 in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.572 | 0 |
| 3031431 | DNA index 3 in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.569 | 0 |
| 1091141 | Micrococcus luteus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.567 | 0 |
| 645605 | Blood pathogen DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.566 | 0 |
| 3030078 | Cell type in Specimen | LOINC | TRUE |  | 0.565 | 51,930 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.560 | 0 |
| 46236023 | DNA analysis discrete sequence variation basic associated observations panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.553 | 0 |
| 3015081 | Mycobacterium tuberculosis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.552 | 0 |
| 3966771 | DNAI1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.550 | 0 |
| 3035405 | HTLV I+II DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.547 | 1,270 |
| 3031373 | Virus identified in Isolate | LOINC | TRUE |  | 0.540 | 0 |
| 4188157 | Herpes simplex virus isolation | SNOMED | TRUE |  | 0.540 | 0 |
| 40765665 | PhenX - social isolation protocol 181001 | LOINC | TRUE |  | 0.537 | 0 |
| 4225712 | Circulation status | SNOMED | TRUE |  | 0.537 | 951,590 |
| 4276426 | P.M. isolation: organism - finding | SNOMED | TRUE |  | 0.528 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5122 | -dnaex |  |  | 2880 | 2661 | 100% | name | 100 |  |  | N[317] |  | -DNA, eristys |  |  |  | DNA isolation in Specimen |
| 5123 | -kvriski |  |  | 149 | 141 | 100% | name+values | 0.67 | [0, 2, 2, 4, 5, 6, 7, 7, 9] |  |  |  |  |  |  |  | Cardiovascular disease risk score |
| 5124 | -tunnist |  |  | 812 | 123 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microorganism identified in Specimen |
| 5125 | b-dnaex | form | form | 420 | 412 | 35% | name+unit | 100 |  |  |  |  |  | -DNA, eristys | Blood |  | DNA isolation in Blood |
| 5126 | b-dnaex |  |  | 766 | 731 | 65% | name | 100 |  |  |  |  |  | -DNA, eristys | Blood |  | DNA isolation in Blood |
| 5127 | b-erblas | e9/l | e9/l | 2891 | 1624 | 47% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 5128 | b-erblas |  |  | 3289 | 1666 | 53% | name | 100 |  |  |  |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 5129 | b-erblast | e9/l | e9/l | 677775 | 92811 | 88% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[224260] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 5130 | b-erblast |  |  | 96432 | 27628 | 12% | name | 100 |  |  | N[7517] | BELOW 97% |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 5131 | b-kllfish |  |  | 245 | 196 | 100% | name | 100 |  |  | N[84] |  |  |  | Blood |  | Chronic lymphocytic leukemia panel - Blood by FISH |
| 5132 | bm-dnaex |  |  | 148 | 122 | 77% | name | 100 |  |  |  |  |  | -DNA, eristys | Bone marrow |  | DNA isolation in Bone marrow |
| 5133 | down-riski |  |  | 3450 | 2634 | 100% | name | 100 |  |  | N[88] |  |  |  |  |  | Trisomy 21 risk |
| 5134 | down-riskisuhde |  |  | 230 | 207 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 21 risk [Ratio] |
| 5135 | down-risuh |  |  | 19824 | 12474 | 100% | name | 100 |  |  | N[4496] |  |  |  |  |  | Trisomy 21 risk [Ratio] |
| 5136 | erblast |  |  | 974 | 657 | 100% | name+values | 23.61 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  | BELOW 24% |  |  |  |  | Nucleated erythrocytes [#/volume] |
| 5137 | fertil.sel |  |  | 126 | 125 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fertility screening panel |
| 5138 | ikäriski |  |  | 21402 | 14476 | 100% | name | 100 |  |  | N[4335] |  |  |  |  |  | Trisomy 21 risk based on maternal age |
| 5139 | l-erblast | u/100leuk | u/100leuk | 1314 | 418 | 85% | name+unit+values | 0 | [1, 1, 1, 1, 2, 2, 3, 5, 9] |  |  |  |  |  | Leukocyte |  | Nucleated erythrocytes/100 leukocytes in Blood |
| 5140 | l-erblast |  |  | 133 | 82 | 9% | name+values | 11.28 | [1, 1, 1, 1, 2, 3, 4, 5, 9] |  |  |  |  |  | Leukocyte |  | Nucleated erythrocytes/100 leukocytes in Blood |
| 5141 | p-lh/fsh |  |  | 906 | 761 | 100% | name+values | 0.55 | [0.5, 0.7, 0.9, 1, 1.2, 1.4, 1.7, 2.1, 2.8] |  | N[51] |  |  |  | Plasma |  | Lutropin/Follitropin [Ratio] in Serum or Plasma |
| 5142 | pt-downiri |  |  | 481 | 455 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Trisomy 21 risk based on maternal age |
| 5143 | pt-downris |  |  | 481 | 455 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Trisomy 21 risk |
| 5144 | pt-erist |  |  | 1541 | 953 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Isolation status |
| 5145 | pt-naistp |  |  | 118 | 110 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 5146 | pt-tahdist |  |  | 211 | 209 | 100% | name | 100 |  |  | N[73] |  |  |  | Patient |  | Cardiac pacemaker evaluation |
| 5147 | s-9-hrisp | nmol/l | nmol/l | 357 | 231 | 72% | name+unit+values | 0.56 | [20, 32.4, 39, 45.6, 54, 64.9, 84.6, 103.2, 141] |  | N[98] |  |  |  | Serum |  | 9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma |
| 5148 | s-9-hrisp |  |  | 141 | 77 | 28% | name | 21.28 |  |  |  | BELOW 14% |  |  | Serum |  | 9-Hydroxyrisperidone in Serum or Plasma |
| 5149 | s-9hrispe | nmol/l | nmol/l | 177 | 103 | 88% | name+unit+values | 0 | [23.2, 32.8, 42.1, 46.8, 53.8, 66, 77.2, 86.6, 107.6] |  | N[31] |  |  |  | Serum |  | 9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma |
| 5150 | s-kvriski |  |  | 251 | 232 | 97% | name+values | 4.38 | [1, 2, 3, 4, 5, 6, 7, 8, 10] |  | N[7] |  |  |  | Serum |  | Cardiovascular disease risk score |
| 5151 | s-riski |  |  | 126 | 124 | 100% | name+values | 0.79 | [1, 2, 3, 4, 5, 6, 6, 7, 10] |  |  |  |  |  | Serum |  | Cardiovascular disease risk score |
| 5152 | s-sumrisp | nmol/l | nmol/l | 167 | 120 | 49% | name+unit+values | 2.99 | [33, 45, 57, 67.9, 81, 97.6, 113.1, 151, 195.2] |  | N[43];A[19];L[18];H[25] |  |  |  | Serum |  | Risperidone+9-Hydroxyrisperidone [Moles/volume] in Serum or Plasma |
| 5153 | s-sumrisp |  |  | 175 | 128 | 51% | name | 94.29 |  |  | N[53] |  |  |  | Serum |  | Risperidone+9-Hydroxyrisperidone in Serum or Plasma |
| 5154 | t18-riski |  |  | 3421 | 2606 | 100% | name | 100 |  |  | N[88] |  |  |  |  |  | Trisomy 18 risk |
| 5155 | tr13riskisuhde |  |  | 526 | 503 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 13 risk [Ratio] |
| 5156 | tr13risuh |  |  | 461 | 439 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 13 risk [Ratio] |
| 5157 | tr18riskisuhde |  |  | 526 | 503 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 18 risk [Ratio] |
| 5158 | tr18risuh |  |  | 461 | 439 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 18 risk [Ratio] |
| 5159 | tri18risuh |  |  | 18779 | 12300 | 100% | name | 100 |  |  | N[4258] |  |  |  |  |  | Trisomy 18 risk [Ratio] |
| 5160 | ts-hercish |  |  | 1828 | 1638 | 100% | name | 100 |  |  | N[12] |  |  |  | Tissue |  | ERBB2 gene amplification [Presence] in Tissue by CISH |
| 5161 | tu-fish | form | form | 102 | 99 | 35% | name+unit | 100 |  |  |  |  |  | Fluoresenssi in situ hybridisaatiotutkimus, virtsan solut |  |  | Chromosome analysis [Interpretation] in Urine by FISH |
| 5162 | tu-fish |  |  | 193 | 177 | 65% | name | 100 |  |  |  |  |  | Fluoresenssi in situ hybridisaatiotutkimus, virtsan solut |  |  | Chromosome analysis [Interpretation] in Urine by FISH |
| 5163 | tunnistus |  |  | 128 | 97 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microorganism identified in Specimen |

