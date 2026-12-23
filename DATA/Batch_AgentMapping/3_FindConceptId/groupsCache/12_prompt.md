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
Here is group 12.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 375,926,800 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 1,687,850 |
| 3016543 | Leukocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 1.000 | 149,180 |
| 3029856 | Leukocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 1.000 | 6,270 |
| 3045414 | Leukocytes [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,498,510 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 1092245 | Leukocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.955 | 0 |
| 3042733 | HLA Ab [Presence] in Serum | LOINC | TRUE |  | 0.948 | 12,760 |
| 1988100 | Leukocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.946 | 0 |
| 3040562 | Leukocytes [#/volume] in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | 10*9/L | 0.940 | 0 |
| 46234826 | Other cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.938 | 88,370 |
| 46234832 | Other cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.938 | 0 |
| 46234831 | Other cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.937 | 2,190 |
| 3011710 | Leukocytes other [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.935 | 0 |
| 3002125 | Leukocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*6/L | 0.934 | 17,720 |
| 46234850 | Other cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.934 | 0 |
| 3023694 | Leukocytes [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*6/L | 0.928 | 132,110 |
| 3023487 | Leukocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.914 | 32,990 |
| 3052389 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.911 | 0 |
| 3029315 | Leukocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.911 | 2,363,030 |
| 3003542 | Nonhematic cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.909 | 0 |
| 3005489 | Leukocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.908 | 1,484,820 |
| 3035516 | HLA Ab [Presence] | LOINC | TRUE |  | 0.907 | 3,710 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 143,776,910 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 21,580 |
| 3033463 | Neutrophils [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.905 | 59,040 |
| 3004560 | Lymphocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.902 | 108,590 |
| 3051232 | Leukocytes [#/volume] in Dialysis fluid | LOINC | TRUE | 10*9/L | 0.901 | 0 |
| 3022547 | Leukocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.898 | 407,940 |
| 44786797 | Granulocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.898 | 0 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.898 | 20,300 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.895 | 23,920 |
| 3031314 | Other cells/Leukocytes [Identifier] in Cerebral spinal fluid | LOINC | TRUE |  | 0.894 | 2,200 |
| 3029037 | Other cells/Leukocytes [Identifier] in Synovial fluid | LOINC | TRUE |  | 0.893 | 0 |
| 3008855 | Leukocytes other/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.891 | 68,100 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.890 | 11,507,800 |
| 3037442 | Leukocytes other [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,020 |
| 3014749 | Leukocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.889 | 4,275,810 |
| 3030862 | Granulocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.889 | 0 |
| 3040340 | Leukocytes [Presence] in Urine by Visual | LOINC | TRUE |  | 0.889 | 3,590 |
| 3052599 | HLA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.888 | 26,800 |
| 1092217 | Leukocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.888 | 0 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.887 | 213,920,280 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 3,885,950 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.885 | 5,093,210 |
| 3040517 | Leukocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.885 | 379,610 |
| 36660377 | HLA-A+B+C (class I) Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.885 | 26,780 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.885 | 58,800 |
| 3004437 | Lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.884 | 61,580 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 3044435 | Leukocytes [#/volume] in Cerebral spinal fluid --3rd tube | LOINC | TRUE | 10*6/L | 0.882 | 0 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.880 | 85,270 |
| 40761899 | Leukocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.880 | 94,940 |
| 3032882 | Unidentified cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.879 | 0 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 267,765,170 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 44786796 | Mononuclear cells [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.877 | 0 |
| 3022840 | Leukocytes other/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.877 | 93,390 |
| 4077498 | Leukocytes in urine | SNOMED | TRUE |  | 0.876 | 37,480 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 3032908 | Unidentified cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.875 | 13,430 |
| 3028029 | Mesothelial cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.875 | 18,630 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.875 | 88,370 |
| 3001657 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood | LOINC | TRUE | 10*9/L | 0.873 | 1,860,570 |
| 3029285 | HLA Ab [Type] in Serum | LOINC | TRUE |  | 0.872 | 9,140 |
| 3033206 | Leukocytes other [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.872 | 0 |
| 3015094 | Leukocytes other/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.871 | 44,820 |
| 3036822 | Unidentified cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.871 | 1,690 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 3048411 | HLA-DP+DQ+DR (class II) Ab in Serum | LOINC | TRUE | % | 0.871 | 50,150 |
| 3043889 | HLA Ab in Serum | LOINC | TRUE | % | 0.870 | 35,540 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.869 | 27,380 |
| 46235833 | Other cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.869 | 4,090 |
| 3032894 | Unidentified cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.868 | 0 |
| 3020951 | Lymphocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.867 | 68,730 |
| 3024271 | Mesothelial cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.865 | 21,010 |
| 3001307 | Neutrophil Ab [Presence] in Serum | LOINC | TRUE |  | 0.865 | 7,470 |
| 3033822 | Leukocytes [#/volume] in Peritoneal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.864 | 19,060 |
| 3013794 | Leukocytes other/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.864 | 11,570 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.862 | 5,921,990 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.860 | 0 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.860 | 8,420 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.859 | 36,910 |
| 3021437 | Nonhematic cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.859 | 0 |
| 43055285 | HLA-DP+DQ+DR (class II) IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.859 | 277,130 |
| 3046003 | Blasts/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.858 | 0 |
| 1989586 | Cerebroventricular lining cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.858 | 0 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.857 | 48,290 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3048757 | HLA-A+B+C (class I) Ab in Serum | LOINC | TRUE | % | 0.857 | 50,170 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.857 | 2,900 |
| 1091922 | Leukocytes [#/volume] in Urethra by Wet preparation | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3002858 | Leukocytes [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.856 | 157,370 |
| 3053157 | Plasma cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.854 | 0 |
| 3005532 | Lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.848 | 80,160 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 5,898,250 |
| 3044629 | Leukocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.848 | 1,250 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.847 | 8,120 |
| 1091414 | Leukocyte esterase [Presence] in Urine | LOINC | TRUE |  | 0.846 | 0 |
| 3038692 | Leukocytes other/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.846 | 22,950 |
| 40762648 | HLA IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.846 | 0 |
| 3003329 | Lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.845 | 50,660 |
| 46234828 | Other cells/Leukocytes in Pericardial fluid by Manual count | LOINC | TRUE | % | 0.845 | 0 |
| 3017800 | H Ab [Presence] in Serum | LOINC | TRUE |  | 0.845 | 0 |
| 37021492 | Other cells/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.845 | 0 |
| 3028296 | Leukocytes other/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.844 | 6,970 |
| 3034891 | Synovial lining cells/cells in Synovial fluid | LOINC | TRUE | % | 0.844 | 28,280 |
| 43055286 | HLA-A+B+C (class I) IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.842 | 276,990 |
| 3028880 | Blasts/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.842 | 0 |
| 3044864 | Leukocytes [Presence] in Semen | LOINC | TRUE |  | 0.837 | 2,760 |
| 3048433 | Leukocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.835 | 0 |
| 3041780 | Neutrophils/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.831 | 6,270 |
| 3018291 | Platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.819 | 12,370 |
| 3039495 | Lysozyme Ab [Presence] in Serum | LOINC | TRUE |  | 0.812 | 0 |
| 3025123 | LW Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.811 | 0 |
| 3039759 | Lactoferrin Ab [Presence] in Serum | LOINC | TRUE |  | 0.809 | 0 |
| 3049683 | HLA Ab panel - Serum | LOINC | TRUE |  | 0.804 | 18,220 |
| 3020811 | Streptococcus sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.793 | 2,240 |
| 3011358 | Neutrophil Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.792 | 0 |
| 3039547 | Neutrophil Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.790 | 0 |
| 3016080 | Myeloperoxidase Ab [Presence] in Serum | LOINC | TRUE |  | 0.789 | 10,370 |
| 40768030 | Rh32 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.755 | 0 |
| 3966430 | Hro Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.751 | 0 |
| 648009 | HLA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.745 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 537 | as-leukmuu | % | % | 118 | 75 | 94% | name+unit+values | 0 | [4, 10, 17, 22, 30, 40, 49, 60, 70] |  |  |  |  |  | Ascitic fluid |  | Other cells/100 leukocytes in Peritoneal fluid |
| 538 | b-leuc | e9/l | e9/l | 4051 | 1240 | 100% | name+unit+values | 0 | [4.6, 5.3, 5.9, 6.4, 7, 7.6, 8.3, 9.3, 11.2] | AF[3.4,8.2] AM[3.4,8.2] MF[3.4,8.2] | A[1248];H[101] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 539 | b-leuc-v |  |  | 1002 | 614 | 100% | name+values | 0.5 | [4.4, 5.6, 6.5, 7.3, 8.4, 9.2, 10.5, 12, 14.6] |  | A[524] |  |  |  | Blood | Free or unconjugated | Leukocytes [#/volume] in Blood |
| 540 | b-leuk-hoi |  |  | 107 | 70 | 100% | name+values | 0.93 | [5.2, 6.4, 6.7, 7.9, 8.9, 9.7, 10.5, 11.8, 13.5] |  |  |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 541 | b-leuk-pt | e9/l | e9/l | 678 | 563 | 71% | name+unit+values | 0 | [4.8, 5.4, 6.2, 6.9, 7.5, 8.2, 9.2, 10.4, 11.9] | AF[3.4,8.2] AM[3.4,8.2] | N[319];A[280] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 542 | b-leuk-pt |  |  | 278 | 231 | 29% | name+values | 10.43 | [4.9, 5.7, 6.4, 7.2, 7.7, 8.3, 9.3, 10.3, 12.3] | AF[3.4,8.2] AM[3.4,8.2] | N[115];A[101] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 543 | b-leuk/pi |  |  | 379 | 292 | 100% | name+values | 0 | [4.5, 5, 5.8, 6.5, 7.5, 8.5, 9.3, 10.9, 13.4] |  |  |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 544 | b-leukos | e9/l | e9/l | 102 | 69 | 100% | name+unit+values | 0 | [14.8, 21.5, 28.8, 35.8, 41.6, 46, 47.7, 53.8, 63.3] |  | N[35] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 545 | b-leukp | e9/l | e9/l | 7467 | 4618 | 99% | name+unit+values | 0 | [4.7, 5.5, 6, 6.6, 7.2, 7.8, 8.5, 9.5, 11.1] | AF[3.3,8.2] AM[3.3,8.2] MF[3.3,8.2] MM[3.3,8.2] | N[893];L[99];H[2476] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 546 | b-leukpä | e9/l | e9/l | 105 | 73 | 100% | name+unit+values | 0 | [4.2, 5.3, 6.3, 7.4, 8.3, 9.3, 10.9, 12.2, 14.6] | AF[3.4,8.2] AM[3.4,8.2] | H[53] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 547 | b-leukvt | e9/l | e9/l | 600 | 428 | 100% | name+unit+values | 0 | [4.6, 5.6, 6.4, 7.1, 7.9, 8.6, 9.4, 10.5, 12.7] | AF[3.4,8.2] AM[3.4,8.2] | N[351];L[29];H[220] |  |  |  | Blood |  | Leukocytes [#/volume] in Blood |
| 548 | b-neu/abs | e9/l | e9/l | 2097 | 641 | 100% | name+unit+values | 0 | [1.9, 2.3, 2.7, 3, 3.3, 3.8, 4.3, 5, 6.2] |  |  |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 549 | b-neutab | e9/l | e9/l | 108 | 88 | 100% | name+unit+values | 0 | [2.34, 2.62, 2.88, 3.38, 3.77, 4.3, 4.82, 5.5, 6.63] |  | H[9] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 550 | b-neutabs | e9/l | e9/l | 5579 | 1190 | 100% | name+unit+values | 0 | [1.9, 2.5, 2.9, 3.3, 3.7, 4.1, 4.6, 5.35, 6.7] | AF[1.7,7] AM[1.7,7] | N[78];A[561] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 551 | cb-leuk-hy | e9/l | e9/l | 281 | 238 | 60% | name+unit+values | 0 | [5, 6.2, 7, 7.7, 8.6, 9.4, 10.4, 11.5, 14] |  | A[90] |  |  |  | Capillary blood |  | Leukocytes [#/volume] in Capillary blood |
| 552 | cb-leuk-hy |  |  | 189 | 154 | 40% | name+values | 1.06 | [5, 6.4, 7.2, 7.7, 8.6, 9.8, 11.4, 12.8, 15.2] |  | A[40] |  |  |  | Capillary blood |  | Leukocytes [#/volume] in Capillary blood |
| 553 | leuc |  |  | 286 | 139 | 100% | name | 100 |  |  | N[286] | NEG 3% |  |  |  |  | Leukocytes [Presence] in Urine |
| 554 | li-leuk-3 | e6/l | e6/l | 242 | 226 | 96% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 2, 4, 7] |  | A[50] |  |  |  | Cerebrospinal fluid |  | Leukocytes [#/volume] in Cerebral spinal fluid |
| 555 | li-leukmuu | % | % | 113 | 83 | 58% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 11] |  |  |  |  |  | Cerebrospinal fluid |  | Other cells/100 leukocytes in Cerebral spinal fluid |
| 556 | pd-leuk. | e6/l | e6/l | 143 | 38 | 100% | name+unit | 0 |  |  | N[13] |  |  |  | Peritoneal dialysis fluid |  | Leukocytes [#/volume] in Peritoneal dialysis fluid |
| 557 | pd-leukmuu | % | % | 149 | 24 | 96% | name+unit | 0 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Other cells/100 leukocytes in Peritoneal dialysis fluid |
| 558 | pf-leukmuu | % | % | 383 | 316 | 96% | name+unit+values | 0 | [2, 6, 8, 11, 15, 20, 28, 37, 54] |  |  |  |  |  | Pleural fluid |  | Other cells/100 leukocytes in Pleural fluid |
| 559 | s-leu-eo |  |  | 8411 | 1691 | 100% | name | 100 |  |  | N[2035] |  |  |  | Serum |  | Leukocyte Ab [Presence] in Serum |
| 560 | s-leu-es |  |  | 1575 | 733 | 100% | name | 100 |  |  | N[460] |  |  |  | Serum |  | Leukocyte Ab [Presence] in Serum |
| 561 | s-leuab1 |  |  | 281 | 40 | 100% | name | 100 |  |  | A[119] |  |  |  | Serum |  | HLA class I Ab [Presence] in Serum |
| 562 | s-leuab2 |  |  | 276 | 37 | 100% | name | 100 |  |  | A[51] |  |  |  | Serum |  | HLA class II Ab [Presence] in Serum |
| 563 | s-leuk-abo |  |  | 836 | 165 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Leukocyte Ab [Presence] in Serum |
| 564 | s-leukab |  |  | 671 | 122 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Leukocyte Ab [Presence] in Serum |
| 565 | s-leukab1 |  |  | 181 | 46 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | HLA class I Ab [Presence] in Serum |
| 566 | s-leukab2 |  |  | 194 | 45 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | HLA class II Ab [Presence] in Serum |
| 567 | s-leukabw |  |  | 151 | 32 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Leukocyte Ab [Presence] in Serum |
| 568 | s-leukpra |  |  | 198 | 113 | 100% | name | 100 |  |  | N[57] |  |  |  | Serum |  | HLA panel reactive Ab [Presence] in Serum |
| 569 | sy-leukmuu | % | % | 986 | 762 | 87% | name+unit+values | 0 | [2, 3, 5, 7, 9, 12, 19, 29, 47] |  |  |  |  |  | Synovial fluid |  | Other cells/100 leukocytes in Synovial fluid |
| 570 | sy-leukmuu |  |  | 151 | 141 | 13% | name+values | 46.36 | [0, 2, 5, 7, 12, 14, 30, 38, 47] |  |  |  |  |  | Synovial fluid |  | Other cells/100 leukocytes in Synovial fluid |
| 571 | u-leuk-0 |  |  | 2964 | 987 | 100% | name+values | 90.49 | [0, 1, 1, 2, 2, 2, 3, 4, 4] |  | N[1829];A[276] | POS 19%, NEG 32% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 572 | u-leuk-bv | e6/l | e6/l | 19306 | 5846 | 97% | name+unit+values | 0 | [0.9, 1.7, 2.7, 4.2, 7.2, 13.9, 34.2, 117.3, 598.2] | AF[,10] AM[,10] MF[,10] MM[,10] | N[1101];A[8519] |  |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 573 | u-leuk-bv |  |  | 640 | 441 | 3% | name | 100 |  | AF[,10] AM[,10] MF[,10] | N[55] |  |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 574 | u-leuk-de |  |  | 156 | 154 | 100% | name+values | 2.56 | [984, 1017, 1058, 1070, 1083, 1096, 1115, 1155, 1269] |  |  |  |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 575 | u-leuk-hy |  |  | 2751 | 1425 | 100% | name | 100 |  |  | A[1201] | NEG 56% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 576 | u-leuk-o. |  |  | 25779 | 11481 | 100% | name | 99.96 |  |  | N[6982] | POS 36%, NEG 62% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 577 | u-leuk-ov |  |  | 818 | 553 | 100% | name | 97.56 |  |  |  | POS 48%, NEG 52% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 578 | u-leuk. |  |  | 150054 | 51126 | 100% | name+values | 99.79 | [0.4, 0.9, 1.2, 1.7, 2.5, 4.5, 10, 30.9, 464.3] |  | N[100358] | POS 29%, NEG 69% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 579 | u-leukb |  |  | 210 | 145 | 100% | name+values | 4.29 | [0.5, 1, 1.5, 2.2, 2.9, 4.8, 14.8, 61.2, 387.7] |  | N[210] |  |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 580 | u-leukbv | e6/l | e6/l | 3982 | 1601 | 98% | name+unit+values | 0 | [1, 1, 2, 4, 8, 17, 52, 173, 958] |  |  |  |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 581 | u-leukla | e6/l | e6/l | 2575 | 1462 | 96% | name+unit+values | 0.04 | [1, 2, 3, 4, 7, 13, 29, 110, 550] | AF[,10] AM[,10] | A[1113] |  |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 582 | u-leukla |  |  | 103 | 84 | 4% | name | 100 |  | AF[,10] AM[,10] | A[38] | ABOVE 37% |  |  | Urine |  | Leukocytes [#/volume] in Urine |
| 583 | u-leuko-o |  |  | 235 | 161 | 100% | name | 100 |  |  | A[67] | POS 29%, NEG 71% |  |  | Urine | Qualitative test (also semi-quantitative) | Leukocytes [Presence] in Urine |

