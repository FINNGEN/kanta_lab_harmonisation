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
Here is group 275.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 667,050 |
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,139,390 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3013293 | Extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 76,040 |
| 3029075 | Extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 1.000 | 0 |
| 40764999 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 12,293,620 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,504,690 |
| 40759049 | Iodine/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*6 | 1.000 | 13,670 |
| 42869527 | Mitogen stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 332,780 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 33,315,770 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 1.000 | 38,093,470 |
| 3025839 | Triglyceride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,225,460 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 1.000 | 1,136,100 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 36660257 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.983 | 5,620,990 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 0.962 | 361,155,380 |
| 1619025 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.962 | 19,297,660 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.961 | 0 |
| 40766122 | Extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.959 | 47,090 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.957 | 0 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 0.953 | 185,449,030 |
| 3044912 | Iodine/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*3 | 0.953 | 0 |
| 3007738 | Microscopic observation [Identifier] in Breast fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.951 | 0 |
| 3004993 | Microscopic observation [Identifier] in Superficial tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.949 | 0 |
| 1619026 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.948 | 512,980 |
| 36303797 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M among non black population | LOINC | TRUE | mL/min | 0.946 | 25,689,800 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.940 | 0 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.938 | 0 |
| 40771922 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by based on 1.73 sq M | LOINC | TRUE | mL/min | 0.932 | 407,178,970 |
| 3965919 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine, Cystatin C and Urea-based formula (CKiD)/1.73 sq M | LOINC | TRUE | mL/min | 0.931 | 0 |
| 3046425 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon [Presence] in Blood | LOINC | TRUE |  | 0.931 | 929,350 |
| 3008853 | Microscopic observation [Identifier] in Thyroid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.930 | 0 |
| 3037444 | Microscopic observation [Identifier] in Abdomen fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.929 | 0 |
| 3030104 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (Schwartz)/1.73 sq M | LOINC | TRUE | mL/min | 0.929 | 300,519,620 |
| 3022192 | Triglyceride [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 122,062,100 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.925 | 0 |
| 3043496 | Extractable nuclear Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.925 | 0 |
| 3009522 | Microscopic observation [Identifier] in Parotid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.924 | 0 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.923 | 12,080 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.922 | 0 |
| 42869529 | Mitogen stimulated gamma interferon [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.919 | 432,200 |
| 3036321 | Microscopic observation [Identifier] in Submandibular fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.919 | 0 |
| 3014739 | Microscopic observation [Identifier] in Lung fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.919 | 0 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.919 | 211,150 |
| 1616424 | Nucleated erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.918 | 0 |
| 3027114 | Cholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 125,403,880 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 117,310 |
| 646451 | Extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.916 | 0 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.915 | 139,050 |
| 3007238 | Nucleated erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.913 | 20,005,040 |
| 3050388 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.910 | 1,001,130 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.908 | 3,110,520 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.908 | 1,963,280 |
| 3006135 | Nucleated erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.908 | 9,040,580 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3004501 | Glucose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 740,310,710 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.905 | 3,073,020 |
| 42529524 | Mycobacterium avium tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.905 | 0 |
| 3005135 | Extractable nuclear Ab identified in Serum | LOINC | TRUE |  | 0.904 | 2,440 |
| 37169459 | Iodine/creatinine molar concentration ratio in urine | SNOMED | TRUE |  | 0.904 | 0 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.903 | 30,130 |
| 44787075 | Cholestanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.902 | 0 |
| 40766121 | Extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.902 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3038920 | Triglyceride in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 1,410 |
| 40757504 | Cholesterol.non-esterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 0 |
| 3001775 | Smith extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.896 | 1,116,270 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3019038 | Triglyceride [Moles/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mmol/L | 0.894 | 0 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.894 | 192,550 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.894 | 28,650 |
| 3031042 | Nucleated cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.893 | 43,730 |
| 44817191 | Cholesterol sulfate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.893 | 0 |
| 42528656 | Mycobacterium bovis tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.892 | 0 |
| 42868692 | Triglyceride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.892 | 54,410 |
| 40759849 | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.891 | 0 |
| 36304997 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 66,300 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.888 | 0 |
| 1176003 | Microscopic observation [Identifier] in Skin by Gram stain | LOINC | TRUE |  | 0.888 | 0 |
| 3015548 | Cholesterol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.888 | 17,040 |
| 3012789 | Triglyceride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.887 | 7,410 |
| 3048446 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon [Units/volume] in Control Blood | LOINC | TRUE | 10*3.[iU]/L | 0.885 | 686,690 |
| 40759269 | Smith extractable nuclear Ab and Ribonucleoprotein extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 0.885 | 0 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 3050630 | Triglyceride in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.883 | 0 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.883 | 73,560,830 |
| 1176189 | Extractable nuclear antigen Ab.IgG panel - Serum | LOINC | TRUE |  | 0.883 | 0 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.880 | 0 |
| 36660327 | Microscopic observation [Identifier] in Skin by Acid fast stain | LOINC | TRUE |  | 0.878 | 0 |
| 1617039 | Mycobacterium tuberculosis stimulated gamma interferon release by T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.877 | 0 |
| 40762876 | Glucose [Moles/volume] in Serum or Plasma --3 PM specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.876 | 880,220 |
| 3009220 | Epithelial cells.squamous [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.874 | 4,177,890 |
| 3045291 | Glucose [Moles/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.874 | 622,780 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.873 | 3,902,940 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 40765176 | Nucleated erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.872 | 0 |
| 3020297 | Epithelial cells.renal [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.870 | 71,820 |
| 40766800 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 1,258,310 |
| 3029879 | Epithelial cells.squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.866 | 208,750 |
| 40765009 | Nucleated erythrocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*9/L | 0.865 | 0 |
| 42869528 | Mycobacterium tuberculosis stimulated gamma interferon [Interpretation] in Blood Qualitative | LOINC | TRUE |  | 0.865 | 754,360 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 0.865 | 362,010,460 |
| 3006032 | Nucleated erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.864 | 49,780 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.862 | 18,125,380 |
| 3026101 | Triglyceride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.859 | 11,160 |
| 36305335 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.859 | 935,450 |
| 3040324 | Triglyceride in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.858 | 0 |
| 1092385 | Gamma interferon background [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.858 | 0 |
| 3022001 | Microscopic observation [Identifier] in Skin by KOH preparation | LOINC | TRUE |  | 0.858 | 3,220 |
| 3038351 | Mycobacterium bovis tuberculin stimulated gamma interferon-control stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.857 | 0 |
| 3042274 | Mycobacterium bovis tuberculin stimulated gamma interferon-Mycobacterium avium tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.856 | 0 |
| 3030814 | Protein [Interpretation] in Urine | LOINC | TRUE |  | 0.856 | 7,230 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.856 | 0 |
| 42869531 | Gamma interferon background [Units/volume] in Blood by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.855 | 698,980 |
| 3030306 | Epithelial cells.non-squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.854 | 33,740 |
| 647761 | Protein [Measurement] in Urine | LOINC | FALSE |  | 0.851 | 0 |
| 3027661 | Interferon gamma [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.848 | 0 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.847 | 3,715,660 |
| 3040373 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon in Blood | LOINC | TRUE |  | 0.845 | 34,800 |
| 3047166 | Epithelial cells [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.844 | 162,840 |
| 42869530 | Mycobacterium tuberculosis stimulated gamma interferon panel - Blood | LOINC | TRUE |  | 0.840 | 38,320 |
| 3026719 | Microscopic observation [Identifier] in Skin by Tzanck smear | LOINC | TRUE |  | 0.834 | 1,020 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.833 | 1,410 |
| 647537 | Epithelial cells [Measurement] in Urine sediment | LOINC | FALSE |  | 0.833 | 0 |
| 3017756 | Protein [Units/volume] in Urine | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 999,130 |
| 40761178 | Urinalysis complete W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.829 | 1,649,240 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.829 | 0 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.826 | 18,259,490 |
| 43054874 | Cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.824 | 17,590 |
| 3024471 | HLA-A [Type] | LOINC | TRUE |  | 0.822 | 34,740 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.821 | 5,911,060 |
| 3025652 | Iron/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*6 | 0.821 | 0 |
| 3010003 | Thiocyanate/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.819 | 0 |
| 44786921 | Mycobacterium tuberculosis stimulated gamma interferon ESAT-6 Ag spot count [#] in Blood | LOINC | TRUE | 1 | 0.818 | 83,520 |
| 1247084 | Interferon gamma in blood by Mycobacterium tuberculosis antigen stimulation | SNOMED | TRUE |  | 0.817 | 0 |
| 1469591 | Tubular cells [#/volume] in Urine sediment | LOINC | TRUE | /uL | 0.817 | 0 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.816 | 2,559,630 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.816 | 1,355,120 |
| 3038906 | Protein [Presence] in Urine by SSA method | LOINC | TRUE |  | 0.815 | 899,490 |
| 44786923 | Mitogen stimulated gamma interferon positive control spot count [#] in Blood | LOINC | TRUE | 1 | 0.815 | 92,600 |
| 3009920 | Isoleucine/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.814 | 0 |
| 42528654 | Gamma interferon.negative control [Units/volume] in Blood | LOINC | TRUE | 1 | 0.811 | 0 |
| 44786920 | Mycobacterium tuberculosis stimulated gamma interferon CFP10 Ag spot count [#] in Blood | LOINC | TRUE | 1 | 0.810 | 105,200 |
| 44786924 | Mycobacterium tuberculosis stimulated gamma interferon and spot count panel - Blood | LOINC | TRUE |  | 0.808 | 34,900 |
| 3005219 | Iodine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.807 | 137,420 |
| 3010479 | Ambulatory cardiac rhythm monitor (Holter) study | LOINC | TRUE |  | 0.807 | 19,190 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.806 | 11,134,140 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.801 | 989,750 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 3011028 | Thiodiglycolate/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.799 | 0 |
| 3022036 | Colony count [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.798 | 131,340 |
| 3045535 | Isoleucine/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.796 | 0 |
| 3044268 | Uranium/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*6 | 0.796 | 0 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.794 | 19,566,170 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.791 | 613,875,770 |
| 3025311 | HLA-B [Type] | LOINC | TRUE |  | 0.791 | 35,120 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.790 | 0 |
| 40760409 | HLA-A [Type] by High resolution | LOINC | TRUE |  | 0.789 | 3,250 |
| 3003905 | Microscopic observation [Identifier] in Specimen by Smear | LOINC | TRUE |  | 0.789 | 10,540 |
| 36303293 | Microscopic observation [Identifier] in Wound by Acid fast stain | LOINC | TRUE |  | 0.788 | 0 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.787 | 39,847,170 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.787 | 5,390,340 |
| 3000481 | Estrogen+Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.787 | 0 |
| 3028494 | Microscopic observation [Identifier] in Tissue by Dry mount | LOINC | TRUE |  | 0.787 | 0 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.783 | 221,540 |
| 40760417 | HLA-DRB1 [Type] | LOINC | TRUE |  | 0.783 | 12,440 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.782 | 0 |
| 3007245 | HLA-A+B [Type] | LOINC | TRUE |  | 0.781 | 0 |
| 3007654 | Microscopic observation [Identifier] in Wound by Gram stain | LOINC | TRUE |  | 0.781 | 1,005,790 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.781 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 40760410 | HLA-B [Type] by High resolution | LOINC | TRUE |  | 0.774 | 4,580 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.773 | 1,890 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.766 | 225,450 |
| 4173097 | Estrogen-progesterone receptor assay measurement | SNOMED | TRUE |  | 0.766 | 0 |
| 46236982 | HLA-A [Type] by Low resolution | LOINC | TRUE |  | 0.760 | 11,720 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.758 | 2,795,540 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.758 | 15,180,960 |
| 40760412 | HLA-DRB1 [Type] by High resolution | LOINC | TRUE |  | 0.756 | 3,250 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.756 | 2,670 |
| 40760413 | HLA-DRB3 [Type] by High resolution | LOINC | TRUE |  | 0.755 | 3,250 |
| 3043232 | HLA-B SBT [Type] by High resolution | LOINC | TRUE |  | 0.754 | 0 |
| 1259758 | HLA-B gene.g.31431780T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.754 | 0 |
| 3003289 | Progesterone receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.750 | 4,870 |
| 40762115 | HLA-DRB3 [Type] | LOINC | TRUE |  | 0.749 | 11,140 |
| 3046192 | HLA-DRB1 SBT [Type] by High resolution | LOINC | TRUE |  | 0.749 | 0 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.747 | 59,584,140 |
| 3046063 | HLA-A SBT [Type] by High resolution | LOINC | TRUE |  | 0.746 | 0 |
| 3028765 | HLA-DR [Type] | LOINC | TRUE |  | 0.746 | 39,060 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.745 | 237,200 |
| 3040316 | HLA-DRB1 SBT [Type] in Specimen by High resolution | LOINC | TRUE |  | 0.745 | 0 |
| 40761143 | HLA-B SBT [Type] in Bone marrow by High resolution | LOINC | TRUE |  | 0.742 | 0 |
| 36031489 | HLA-A [Type] in Donor | LOINC | TRUE |  | 0.742 | 0 |
| 3053072 | HLA-A locus [Type] | LOINC | TRUE |  | 0.742 | 5,130 |
| 46236302 | HLA-C [Type] by High resolution typing | LOINC | TRUE |  | 0.741 | 3,220 |
| 3004390 | Estrogen receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.738 | 4,480 |
| 46236983 | HLA-B [Type] by Low resolution | LOINC | TRUE |  | 0.738 | 25,530 |
| 3029285 | HLA Ab [Type] in Serum | LOINC | TRUE |  | 0.737 | 9,140 |
| 40760414 | HLA-DRB4 [Type] by High resolution | LOINC | TRUE |  | 0.737 | 3,250 |
| 40760415 | HLA-DRB5 [Type] by High resolution | LOINC | TRUE |  | 0.734 | 3,250 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3040541 | Urinalysis other formed elements panel - Urine by Computer assisted method | LOINC | TRUE |  | 0.733 | 0 |
| 4205487 | Holter monitor test interpretation | SNOMED | TRUE |  | 0.730 | 0 |
| 3041343 | Estrogen receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.729 | 11,420 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.719 | 0 |
| 3041608 | Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.699 | 11,390 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.694 | 0 |
| 3016794 | Cells.estrogen receptor/cells in Tissue by Immune stain | LOINC | TRUE | % | 0.693 | 7,310 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.692 | 0 |
| 3022156 | Cells.progesterone receptor/cells in Tissue by Immune stain | LOINC | TRUE | % | 0.692 | 7,340 |
| 37174421 | Status of progesterone receptor stain in control cells by immunohistochemistry | SNOMED | TRUE |  | 0.691 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 46235184 | Cardiac stress test EKG study Type | LOINC | TRUE |  | 0.671 | 17,430 |
| 3009544 | EKG Study overall | LOINC | TRUE |  | 0.663 | 0 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.645 | 0 |
| 3013792 | Study duration by EKG | LOINC | TRUE |  | 0.643 | 0 |
| 1988133 | Cardiac loop monitor study Document | LOINC | TRUE |  | 0.626 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.624 | 0 |
| 3001473 | Type of EKG device | LOINC | TRUE |  | 0.620 | 0 |
| 36769612 | Abdomen | Cancer Modifier | TRUE |  | 0.617 | 0 |
| 3020855 | Comparison study [Interpretation] by EKG | LOINC | TRUE |  | 0.616 | 0 |
| 4261794 | Electrocardiogram with exercise test | SNOMED | TRUE |  | 0.613 | 220,900 |
| 3009218 | Diagnosis Abdomen | LOINC | TRUE |  | 0.605 | 0 |
| 3016620 | Fetal Abdomen Study observation US | LOINC | TRUE |  | 0.589 | 0 |
| 21494964 | Appearance of Abdomen | LOINC | TRUE |  | 0.584 | 0 |
| 3025013 | Fetal Abdomen [Area] Cross section derived by US | LOINC | TRUE |  | 0.578 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11878 | b-erybla(19978b-erybla),osatutkimus | e9/l | e9/l | 802 | 594 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 11879 | b-hlaad |  |  | 1527 | 1502 | 96% | name | 100 |  |  | N[358] |  | B -HLA-A, DNA-tutkimus |  | Blood |  | HLA-A [Type] in Blood by Molecular genetics |
| 11880 | b-hlabd |  |  | 1638 | 1537 | 96% | name | 100 |  |  | N[369] |  | B -HLA-B, DNA-tutkimus |  | Blood |  | HLA-B [Type] in Blood by Molecular genetics |
| 11881 | b-hladrbd |  |  | 1486 | 1463 | 96% | name | 100 |  |  | N[346] |  | B -HLA-DRB, DNA-tutkimus |  | Blood |  | HLA-DRB [Type] in Blood by Molecular genetics |
| 11882 | b-mito,osatutkimus |  |  | 606 | 557 | 100% | name | 100 |  |  | N[29] |  |  |  | Blood |  | Mitogen stimulated gamma interferon [Units/volume] in Blood |
| 11883 | b-nil,osatutkimus |  |  | 649 | 595 | 100% | name | 100 |  |  | N[29] |  |  |  | Blood |  | Unstimulated gamma interferon [Units/volume] in Blood |
| 11884 | b-pvk+t,osatutkimus |  |  | 1055 | 309 | 100% | name | 100 |  |  | N[1055] |  |  |  | Blood |  | CBC panel - Blood |
| 11885 | b-pvk+t,osatutkimus2474 |  |  | 632 | 183 | 100% | name | 100 |  |  | N[632] |  |  |  | Blood |  | CBC panel - Blood |
| 11886 | b-tb1,osatutkimus |  |  | 646 | 593 | 100% | name | 100 |  |  | N[143] | BELOW 48% |  |  | Blood |  | Mycobacterium tuberculosis Ag1 stimulated gamma interferon [Units/volume] in Blood |
| 11887 | b-tb2,osatutkimus |  |  | 648 | 595 | 100% | name | 100 |  |  | N[143] | BELOW 48% |  |  | Blood |  | Mycobacterium tuberculosis Ag2 stimulated gamma interferon [Units/volume] in Blood |
| 11888 | e-rdw(19976e-rdw),osatutkimus | % | % | 801 | 594 | 100% | name+unit+values | 0 | [12, 12, 13, 13, 13, 13, 13, 14, 15] | AF[0,15] AM[0,14] | N[735];A[66] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Blood |
| 11889 | ena,seulontatutkimus |  |  | 271 | 241 | 100% | name | 100 |  |  | N[80];A[27] | POS 21%, NEG 65% |  |  |  |  | Extractable nuclear Ab [Presence] in Serum |
| 11890 | glukoosi,plasmasta,osatutkimus | mmol/l | mmol/l | 297 | 99 | 100% | name+unit+values | 0 | [4.7, 4.9, 5.2, 5.7, 6.2, 6.5, 7.1, 7.9, 9.4] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma |
| 11891 | kolesteroli/lipiditosatutkimus | mmol/l | mmol/l | 1181 | 890 | 100% | name+unit+values | 0 | [3.6, 4, 4.3, 4.6, 4.8, 5.1, 5.3, 5.7, 6.2] |  | N[651];A[530] |  |  |  |  |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 11892 | koti-holtertutkimus |  |  | 214 | 190 | 100% | name | 100 |  |  |  |  |  |  |  |  | Holter EKG study |
| 11893 | kreatiniiniplasmasta,osatutkimus | umol/l | umol/l | 173 | 79 | 100% | name+unit+values | 0 | [56, 62, 67, 71, 76, 81, 88, 94, 103] | AF[50,90] AM[60,100] | N[137];A[36] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 11894 | ohutneulabiopsiatutkimus |  |  | 286 | 206 | 100% | name | 100 |  |  | A[8] |  |  |  |  |  | Microscopic observation [Identifier] in Fine needle aspirate by Cyto stain |
| 11895 | osatutkimus |  |  | 113 | 96 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 11896 | p-krea,osatutki4600 | umol/l | umol/l | 589 | 161 | 98% | name+unit+values | 0 | [54, 62, 70, 77, 87, 98, 111, 127, 157] | AF[50,90] AM[60,100] | N[296];A[293] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 11897 | p-krea,osatutkimus | umol/l | umol/l | 914 | 283 | 99% | name+unit+values | 0 | [58, 64, 69, 73, 80, 87, 96, 107, 135] | AF[50,90] AM[60,100] | N[576];A[338] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 11898 | pt-gfreepinosatutkimus |  |  | 1055 | 589 | 100% | name+values | 0.09 | [67, 75, 81, 85, 90, 94, 97, 101, 109] |  | N[800] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 11899 | s-enaabjatkotutkimus |  |  | 116 | 78 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Extractable nuclear Ab panel - Serum |
| 11900 | s-kolesteroliosatutkimus | mmol/l | mmol/l | 211 | 157 | 100% | name+unit+values | 0 | [3.7, 4.1, 4.6, 4.8, 5, 5.3, 5.7, 6.2, 6.6] | AF[0,5] AM[0,5] | N[107];A[104] |  |  |  | Serum |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 11901 | s-triglyseriditosatutkimus | mmol/l | mmol/l | 212 | 157 | 100% | name+unit+values | 0 | [0.8, 0.9, 1.1, 1.3, 1.4, 1.6, 2, 2.5, 3.3] |  | N[159];A[53] |  |  |  | Serum |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 11902 | sk-padnerv |  |  | 214 | 205 | 100% | name | 100 |  |  |  |  | Sk-Ihohermotutkimus |  | Skin |  | Microscopic observation [Identifier] in Skin |
| 11903 | tb1(b-tbifngosatutkimus) |  |  | 187 | 178 | 100% | name | 100 |  |  |  | NEG 96% |  |  |  |  | Mycobacterium tuberculosis Ag1 stimulated gamma interferon [Presence] in Blood |
| 11904 | tb2(b-tbifngosatutkimus) |  |  | 185 | 177 | 96% | name | 100 |  |  |  |  |  |  |  |  | Mycobacterium tuberculosis Ag2 stimulated gamma interferon [Units/volume] in Blood |
| 11905 | ts-fnab |  |  | 14331 | 11252 | 100% | name | 100 |  |  | N[1461];A[65];AA[461] |  | Ts-Ohutneulabiopsiatutkimus |  | Tissue |  | Microscopic observation [Identifier] in Fine needle aspirate by Cyto stain |
| 11906 | ts-ohutneulabiopsiatutkimus |  |  | 172 | 107 | 100% | name | 100 |  |  | A[8] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Fine needle aspirate by Cyto stain |
| 11907 | ts-ohutneulatutkimus |  |  | 233 | 151 | 100% | name | 100 |  |  | N[16];A[11] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Fine needle aspirate by Cyto stain |
| 11908 | ts-res |  |  | 1362 | 1142 | 100% | name | 100 |  |  |  |  | Ts-Reseptoritutkimus |  | Tissue |  | Estrogen and Progesterone receptor panel - Tissue |
| 11909 | ts-reseptoritutkimus |  |  | 153 | 126 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Estrogen and Progesterone receptor panel - Tissue |
| 11910 | u-epiteelisolut,osatutkimus | e6/l | e6/l | 150 | 112 | 93% | name+unit+values | 0 | [0.2, 0.3, 0.6, 1, 1.5, 2.1, 3.5, 5.3, 11.5] |  | N[46];A[18] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 11911 | u-i/u-kreaosatutkimus | ug/g | ug/g | 129 | 113 | 100% | name+unit+values | 0 | [50, 67, 85, 100, 119, 148, 204, 265, 635] |  | N[129] |  |  |  | Urine |  | Iodine/Creatinine [Mass Ratio] in Urine |
| 11912 | u-proteiini(kval),osatutkimus |  |  | 211 | 82 | 100% | name | 91.94 |  |  | N[184];A[27] | POS 13%, NEG 87% |  |  | Urine |  | Protein [Presence] in Urine |
| 11913 | u-solu,osatutkimus |  |  | 175 | 121 | 100% | name | 100 |  |  | N[161] |  |  |  | Urine |  | Cells [#/volume] in Urine |
| 11914 | u-tutk-1 |  |  | 10761 | 4570 | 100% | name+values | 93.26 | [0, 0, 1, 2, 5, 5, 5, 6, 7] |  | N[768];A[87] | POS 3%, NEG 3% | U -Virtsatutkimus 1 |  | Urine |  | Urinalysis complete panel - Urine |
| 11915 | u-tutk-2 |  |  | 2373 | 1480 | 100% | name | 100 |  |  | N[53] |  | U -Virtsatutkimus 2 |  | Urine |  | Urinalysis complete panel - Urine |
| 11916 | u-tutk-3 |  |  | 456 | 333 | 100% | name | 100 |  |  | N[15] |  | U -Virtsatutkimus 3 |  | Urine |  | Urinalysis complete panel - Urine |
| 11917 | virtsanliuskatutkimukset |  |  | 263 | 187 | 100% | name | 100 |  |  |  | NEG 16% |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 11918 | ylävatsalaajatutkimus |  |  | 180 | 177 | 100% | name | 100 |  |  |  |  |  |  |  |  | US Abdomen upper |

