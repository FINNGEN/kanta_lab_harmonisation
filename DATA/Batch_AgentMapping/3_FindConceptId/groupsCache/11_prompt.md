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
Here is group 11.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 3,902,940 |
| 3006804 | Neuronal Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 0 |
| 3024869 | Neuronal Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3030628 | Neuronal nuclear type 1 Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 5,380 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 282,512,310 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 1,878,280 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 142,440,150 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 67,064,170 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 1.000 | 102,610 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,120 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 1.000 | 23,920 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 88,370 |
| 3010683 | Neuronal nuclear type 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.956 | 4,390 |
| 3001307 | Neutrophil Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 7,470 |
| 3035848 | Granulocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.948 | 53,320 |
| 3046662 | Neuronal nuclear type 1 Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.948 | 0 |
| 3032813 | Neuronal nuclear type 3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.947 | 6,720 |
| 3023099 | Granulocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.947 | 28,640 |
| 3013435 | Neuronal nuclear type 2 Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.945 | 0 |
| 3031698 | Neuronal nuclear type 1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.943 | 0 |
| 3046186 | Neuronal nuclear type 1 Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.941 | 0 |
| 3027260 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.940 | 0 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 25,690 |
| 3025879 | Neuronal nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 9,620 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.937 | 108,200 |
| 3012767 | Neuronal Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.936 | 0 |
| 3026240 | Neuronal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.935 | 0 |
| 42868526 | Granulocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 42868525 | Granulocytes/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.931 | 0 |
| 649427 | Neuronal nuclear type 1 Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.931 | 0 |
| 3019041 | Neuronal nuclear type 1 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.925 | 22,980 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.925 | 55,200 |
| 3042259 | Neuronal nuclear type 1 Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.924 | 0 |
| 645461 | Neuronal nuclear type 1 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.922 | 0 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.918 | 27,380 |
| 3031171 | Neutrophil associated Ab [Presence] in Blood | LOINC | TRUE |  | 0.917 | 0 |
| 646969 | Neuronal Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.913 | 0 |
| 646079 | Neuronal Ab [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 40766023 | Neuronal nuclear type 2 Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.913 | 0 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3029756 | Neuronal nuclear type 2 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.911 | 2,450 |
| 3045054 | Neuronal nuclear type 2 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.911 | 9,460 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.911 | 68,730 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.910 | 20,300 |
| 3026443 | Neuronal nuclear type 1 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.909 | 1,430 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.906 | 2,658,390 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 143,776,910 |
| 3025275 | Neuronal Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 0 |
| 3046854 | Neuronal IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.904 | 0 |
| 3013511 | Neuronal nuclear type 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.903 | 4,440 |
| 40760078 | Neuronal nuclear type 2 Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.902 | 0 |
| 21494111 | Neuronal nuclear type 2 Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.902 | 0 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.901 | 58,800 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.901 | 0 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.897 | 20,710 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.896 | 48,290 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.895 | 3,280 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.895 | 0 |
| 3032065 | Neuronal nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.895 | 2,420 |
| 3040949 | Neutrophils/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.894 | 30,900 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.894 | 98,080 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.894 | 14,910 |
| 36031714 | Neutrophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.891 | 0 |
| 3022340 | Neutrophils/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.890 | 19,950 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.890 | 67,960 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.889 | 10,781,090 |
| 3026305 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.889 | 0 |
| 3007902 | Neuronal Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.888 | 0 |
| 3964621 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.888 | 0 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 3,885,950 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.886 | 220,887,590 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.885 | 7,427,620 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.885 | 85,270 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 3023570 | Neutrophils/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.884 | 2,970 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.882 | 13,205,110 |
| 3030945 | Neutrophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.882 | 38,530 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 22,960 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 3041780 | Neutrophils/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.875 | 6,270 |
| 3019580 | Neutrophils/Leukocytes in Cerebral spinal fluid by Microscopy | LOINC | TRUE | % | 0.874 | 0 |
| 3010834 | Platelets [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.874 | 296,530 |
| 3011185 | Granulocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.874 | 19,828,660 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.873 | 1,504,690 |
| 3039547 | Neutrophil Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.871 | 0 |
| 21494110 | Neuronal nuclear Ab [Presence] in Cerebral spinal fluid by Line blot | LOINC | TRUE |  | 0.871 | 0 |
| 3000483 | Glucose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.871 | 61,133,820 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 46235168 | Fasting glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.869 | 4,810 |
| 3011358 | Neutrophil Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.868 | 0 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.866 | 1,185,480 |
| 3017900 | Segmented neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.864 | 6,520 |
| 3031586 | Platelets [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.863 | 9,187,420 |
| 3030884 | Polymorphonuclear cells [#/volume] in Cerebral spinal fluid | LOINC | FALSE |  | 0.862 | 53,660 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.861 | 375,926,800 |
| 3026514 | Neutrophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.860 | 36,630 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.854 | 18,073,290 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 5,898,250 |
| 1761382 | Granulocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.846 | 0 |
| 3006893 | Glucose [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.841 | 29,300 |
| 3009628 | Neutrophil cytoplasmic Ab [Presence] in Serum | LOINC | TRUE |  | 0.840 | 121,560 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.840 | 368,958,620 |
| 1616298 | Platelets [#/volume] in Blood by Automated count.optical | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 43055369 | Neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.840 | 5,500 |
| 3032532 | Neutrophil Ab [Presence] in Serum by Flow cytometry (FC) | LOINC | TRUE |  | 0.837 | 2,020 |
| 645974 | Neutrophil Ab [Measurement] in Serum | LOINC | FALSE |  | 0.836 | 0 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.835 | 325,230 |
| 646144 | Platelets [Measurement] in Blood | LOINC | FALSE |  | 0.826 | 0 |
| 3039827 | Platelets [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.826 | 11,552,610 |
| 36203196 | Neutrophil membrane Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.824 | 0 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.823 | 0 |
| 1092120 | Neutrophil membrane Ab [Presence] in Serum or Plasma by Agglutination | LOINC | TRUE |  | 0.822 | 0 |
| 3022600 | Neutrophil cytoplasmic IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.815 | 186,780 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 498 | as-neut+eo | % | % | 313 | 179 | 66% | name+unit+values | 12.78 | [3, 6, 8, 12, 15, 20, 30, 43, 71] |  |  |  |  |  | Ascitic fluid |  | Polymorphonuclear cells/100 leukocytes in Peritoneal fluid |
| 499 | as-neut+eo |  |  | 159 | 72 | 34% | name | 100 |  |  |  |  |  |  | Ascitic fluid |  | Polymorphonuclear cells/100 leukocytes in Peritoneal fluid |
| 500 | b-dextro | mmol/l | mmol/l | 307 | 222 | 100% | name+unit+values | 0 | [5.2, 5.6, 5.9, 6.2, 6.5, 6.9, 7.6, 8.4, 11] |  |  |  |  |  | Blood |  | Glucose [Moles/volume] in Blood |
| 501 | b-neu | % | % | 2479 | 1037 | 40% | name+unit+values | 0 | [40, 46, 50, 54, 57, 60, 63, 67, 72] | AF[41,81] AM[41,81] MF[41,81] | A[360] |  |  |  | Blood |  | Neutrophils/100 leukocytes in Blood |
| 502 | b-neu | e9/l | e9/l | 3653 | 1173 | 60% | name+unit+values | 0 | [1.97, 2.44, 2.8, 3.17, 3.58, 4.02, 4.61, 5.53, 6.91] | AF[1.5,6.7] AM[1.5,6.7] MF[1.5,6.7] | A[531] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 503 | b-neutp | % | % | 184 | 162 | 100% | name+unit+values | 0 | [41, 46, 51, 54, 58, 61, 65, 68, 73] |  | L[14] |  |  |  | Blood |  | Neutrophils/100 leukocytes in Blood |
| 504 | b-neutr | % | % | 2372 | 414 | 8% | name+unit+values | 0 | [43.1, 47.6, 51.8, 55, 57.9, 61, 64.4, 68.4, 74.4] | AF[40,75] AM[40,75] | N[59];A[308] |  |  |  | Blood |  | Neutrophils/100 leukocytes in Blood |
| 505 | b-neutr | e9/l | e9/l | 28857 | 11196 | 92% | name+unit+values | 0 | [2.01, 2.51, 2.94, 3.35, 3.76, 4.23, 4.81, 5.62, 7.11] | AF[1.5,6.7] AM[1.5,6.7] MF[1.5,6.7] | N[107];A[4654] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 506 | b-neutrof | e9/l | e9/l | 11558 | 6969 | 100% | name+unit+values | 0 | [2.2, 2.7, 3.1, 3.5, 3.9, 4.4, 4.97, 5.8, 7.3] | AF[1.5,6.7] AM[1.5,6.7] MF[1.5,6.7] MM[1.5,6.7] | A[440];L[92];H[1101] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 507 | b-neuvspr |  |  | 257 | 174 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Neutrophil Ab [Presence] in Blood |
| 508 | b-pseudtr |  |  | 172 | 148 | 100% | name | 100 |  |  | N[72] |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 509 | b-pseutro | e9/l | e9/l | 222 | 176 | 90% | name+unit+values | 0 | [53, 81, 94, 114, 142, 165, 196, 226, 263] |  |  |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 510 | b-pseutrom |  |  | 115 | 101 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Platelets [#/volume] in Blood |
| 511 | l-neut(a) | % | % | 681298 | 85656 | 99% | name+unit+values | 0 | [41, 48, 52, 55, 59, 62, 66, 70, 77] | AF[41,81] AM[41,81] MF[36,76] MM[36,76] | N[274824];A[42948];L[35780];H[22861] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 512 | l-neut(a) |  |  | 3467 | 1313 | 1% | name | 100 |  | AF[41,81] AM[41,81] MM[36,77] | N[1054];A[19] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 513 | l-neut-hy | % | % | 146 | 123 | 100% | name+unit+values | 1.37 | [47, 56, 58, 62, 65, 68, 72, 76, 81] |  | A[19] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 514 | l-neut-kd | % | % | 111 | 56 | 100% | name+unit | 0 |  | AM[40,75] | N[88];L[13];H[10] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 515 | l-neut-m | % | % | 7328 | 2222 | 91% | name+unit+values | 0 | [20, 31, 39, 46, 52, 58, 65, 73, 82] | AF[35,72] AM[35,72] | N[17];A[3217] |  |  |  | Leukocyte | Supine (lying down) | Neutrophils/100 leukocytes in Blood by Manual count |
| 516 | l-neut-m |  |  | 764 | 339 | 9% | name+values | 48.17 | [10, 17, 21.5, 26, 35, 43, 52, 62, 78] | AF[35,72] AM[35,72] | N[31];A[413] |  |  |  | Leukocyte | Supine (lying down) | Neutrophils/100 leukocytes in Blood by Manual count |
| 517 | l-neutr | % | % | 109397 | 23559 | 99% | name+unit+values | 0 | [44, 49, 53, 56, 59, 62, 66, 70, 76] | AF[41,81] AM[41,81] MF[41,81] MM[41,81] | N[5230];A[12601] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 518 | l-neutr | e9/l | e9/l | 296 | 39 | 0% | name+unit | 0 |  |  | A[65] |  |  |  | Leukocyte |  | Neutrophils [#/volume] in Blood |
| 519 | l-neutr |  |  | 309 | 223 | 0% | name | 100 |  | AF[41,81] AM[41,81] | N[9] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 520 | l-neutrof | % | % | 1733 | 461 | 100% | name+unit+values | 0 | [41, 47, 51, 53, 56, 59, 62, 66, 71] | AF[40,76] AM[40,76] | A[246] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood |
| 521 | li-neu |  |  | 218 | 206 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Neuronal Ab [Presence] in Cerebral spinal fluid |
| 522 | li-neur1 |  |  | 295 | 272 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Neuronal nuclear type 1 Ab [Presence] in Cerebral spinal fluid |
| 523 | li-neut+eo | % | % | 622 | 479 | 37% | name+unit+values | 64.15 | [0, 1, 3, 9, 26, 38, 58, 65, 80] | AF[0,6] AM[0,6] | A[137] |  |  |  | Cerebrospinal fluid |  | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid |
| 524 | li-neut+eo |  |  | 975 | 841 | 58% | name | 100 |  | AF[0,6] AM[0,6] |  |  |  |  | Cerebrospinal fluid |  | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid |
| 525 | neutro | % | % | 7687 | 5978 | 100% | name+unit+values | 0 | [49, 54, 58, 60.2, 64, 66, 69, 73, 78] | AF[40,75] AM[40,75] MF[40,75] MM[40,75] | L[181];H[1135] |  |  |  |  |  | Neutrophils/100 leukocytes in Blood |
| 526 | neutrof | % | % | 432 | 50 | 80% | name+unit | 0 |  |  | N[6] |  |  |  |  |  | Neutrophils/100 leukocytes in Blood |
| 527 | neutrof |  |  | 108 | 17 | 20% | name | 20.37 |  |  |  |  |  |  |  |  | Neutrophils/100 leukocytes in Blood |
| 528 | neutros | % | % | 18074 | 13208 | 100% | name+unit+values | 0 | [42.9, 47.4, 50.4, 53.1, 55.5, 57.9, 60.6, 63.7, 68.1] | AF[40,75] AM[40,75] MF[40,75] | L[1072];H[493] |  |  |  |  |  | Neutrophils/100 leukocytes in Blood |
| 529 | p-nest-pt |  |  | 530 | 308 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |  |
| 530 | p-nest-vt |  |  | 2207 | 936 | 100% | name | 99.09 |  |  | N[453] |  |  |  | Plasma |  |  |
| 531 | pd-neut+eo | % | % | 588 | 67 | 61% | name+unit+values | 16.67 | [14, 23, 32, 44, 53, 65, 75, 84, 89] |  |  |  |  |  | Peritoneal dialysis fluid |  | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid |
| 532 | pd-neut+eo |  |  | 372 | 79 | 39% | name | 100 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid |
| 533 | s-neu |  |  | 277 | 258 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Neuronal Ab [Presence] in Serum |
| 534 | s-neur1 |  |  | 320 | 288 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Neuronal nuclear type 1 Ab [Presence] in Serum |
| 535 | sy-neut+eo | % | % | 2019 | 1307 | 62% | name+unit+values | 15.8 | [10, 27, 46, 60, 71, 79, 86, 90, 94] | AF[0,25] AM[0,25] | N[13];A[625] |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 536 | sy-neut+eo |  |  | 1246 | 980 | 38% | name+values | 90.85 | [18, 39, 50, 62, 73, 77, 84, 89, 92] | AF[0,25] AM[0,25] | N[6];A[64];H[24] |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |

