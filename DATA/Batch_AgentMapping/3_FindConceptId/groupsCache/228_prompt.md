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
Here is group 228.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3027831 | CD3-CD16+CD56+ (Natural killer) cells/cells in Blood | LOINC | TRUE | % | 1.000 | 115,280 |
| 3014037 | CD3+CD4+ (T4 helper) cells/cells in Blood | LOINC | TRUE | % | 1.000 | 1,379,560 |
| 3007449 | CD3+CD8+ (T8 suppressor) cells/cells in Blood | LOINC | TRUE | % | 1.000 | 1,055,440 |
| 40761509 | Erythrocyte morphology panel - Blood | LOINC | TRUE |  | 1.000 | 87,200 |
| 3005578 | Mitotane [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 0 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 33,315,770 |
| 1761703 | CD3+CD8+ (T8 suppressor) cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.974 | 0 |
| 40757349 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.973 | 1,059,540 |
| 1761320 | CD3+CD4+ (T4 helper) cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.961 | 0 |
| 42528615 | Etanercept [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.951 | 0 |
| 3031121 | CD3+CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.936 | 13,480 |
| 3034432 | CD3-CD16+CD56+ (Natural killer) cells/cells in Specimen | LOINC | TRUE | % | 0.925 | 29,100 |
| 3002870 | CD3+CD4+ (T4 helper) cells/cells in Body fluid | LOINC | TRUE | % | 0.924 | 2,760 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.923 | 3,119,440 |
| 3001575 | CD3-CD16+CD56+ (Natural killer) cells/cells in Tissue | LOINC | TRUE | % | 0.923 | 0 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.923 | 12,080 |
| 3000683 | CD3+CD8+ (T8 suppressor) cells/cells in Body fluid | LOINC | TRUE | % | 0.922 | 3,110 |
| 3003466 | CD3+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.918 | 18,590 |
| 40758220 | CD3-CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.918 | 2,240 |
| 1616424 | Nucleated erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.918 | 0 |
| 42528614 | Etanercept Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.917 | 0 |
| 1091658 | Atopobium vaginae DNA [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.917 | 0 |
| 3007238 | Nucleated erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.913 | 20,005,040 |
| 3003300 | CD3-CD16+CD56+ (Natural killer) cells/cells in Bone marrow | LOINC | TRUE | % | 0.911 | 1,120 |
| 3014859 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Body fluid | LOINC | TRUE |  | 0.911 | 0 |
| 3001405 | CD3+CD8+ (T8 suppressor) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.911 | 1,101,260 |
| 3041326 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Tissue | LOINC | TRUE |  | 0.908 | 0 |
| 3006135 | Nucleated erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.908 | 9,040,580 |
| 3029895 | CD3+CD4+ (T4 helper) cells/cells in Tissue | LOINC | TRUE | % | 0.905 | 5,580 |
| 3033899 | CD3+CD8+ (T8 suppressor) cells/cells in Specimen | LOINC | TRUE | % | 0.903 | 89,190 |
| 3044045 | Cell count and Differential panel - Body fluid | LOINC | TRUE |  | 0.903 | 130,020 |
| 3018724 | CD3+CD8+ (T8 suppressor) cells/cells in Bone marrow | LOINC | TRUE | % | 0.901 | 5,810 |
| 3015455 | CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.899 | 206,110 |
| 3000739 | CD3+CD4+ (T4 helper) cells/cells in Specimen | LOINC | TRUE | % | 0.895 | 63,660 |
| 3020073 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Specimen | LOINC | TRUE |  | 0.894 | 71,700 |
| 3031042 | Nucleated cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.893 | 43,730 |
| 40762014 | CD4+CD45RO+ cells/CD3+CD4+ (T4 helper) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.891 | 0 |
| 3044039 | Cell count panel - Body fluid | LOINC | TRUE |  | 0.880 | 35,050 |
| 3015209 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Bone marrow | LOINC | TRUE | % | 0.880 | 0 |
| 3023029 | CD3+CD4+ (T4 helper) cells/cells in Bone marrow | LOINC | TRUE | % | 0.872 | 4,680 |
| 3020144 | Enterobius vermicularis [Presence] in Anal by Pinworm exam | LOINC | TRUE |  | 0.872 | 0 |
| 40765176 | Nucleated erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.872 | 0 |
| 3008437 | Enterobius vermicularis [Presence] in Specimen by Pinworm exam | LOINC | TRUE |  | 0.870 | 22,360 |
| 3028167 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.869 | 1,335,590 |
| 3035854 | CD4+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.866 | 2,340 |
| 40765009 | Nucleated erythrocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*9/L | 0.865 | 0 |
| 3041668 | Urinalysis microscopic panel [#/area] - Urine sediment by Automated count | LOINC | TRUE |  | 0.865 | 69,690 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 0.865 | 362,010,460 |
| 3006032 | Nucleated erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.864 | 49,780 |
| 36203575 | Enterobacter cloacae complex DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.856 | 23,670 |
| 3013641 | Bacteroides fragilis Ag [Presence] in Specimen | LOINC | TRUE |  | 0.854 | 0 |
| 1001582 | Enterobacter cloacae complex DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.852 | 2,480 |
| 3011592 | Carotene [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.850 | 1,140 |
| 3050452 | Leukogram panel - Blood | LOINC | TRUE |  | 0.842 | 0 |
| 40761533 | Casts panel - Urine sediment | LOINC | TRUE |  | 0.841 | 0 |
| 1616541 | Acinetobacter calcoaceticus-baumannii complex DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.838 | 5,810 |
| 40761534 | Crystals panel - Urine sediment | LOINC | TRUE |  | 0.838 | 24,290 |
| 40761507 | Platelet morphology panel - Blood | LOINC | TRUE |  | 0.838 | 1,420 |
| 37174054 | CD4/CD8 ratio in blood | SNOMED | TRUE |  | 0.836 | 0 |
| 3034458 | CD4+CD45RA+ cells/CD8 Cells [# Ratio] in Blood | LOINC | TRUE |  | 0.835 | 0 |
| 3037799 | Differential panel - Body fluid | LOINC | TRUE |  | 0.835 | 33,030 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.833 | 225,450 |
| 36031982 | Enterobacterales DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.828 | 6,080 |
| 3045450 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Bronchial specimen | LOINC | TRUE | % | 0.827 | 3,350 |
| 3029287 | Urinalysis microscopic panel [#/volume] - Urine by Automated count | LOINC | TRUE |  | 0.826 | 131,020 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.825 | 0 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.823 | 10,020 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.821 | 989,750 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.815 | 14,130 |
| 40757365 | Cell count and Diff panel with Gluc and Prot - Body fluid | LOINC | TRUE |  | 0.815 | 0 |
| 40761508 | Leukocyte morphology panel - Blood | LOINC | TRUE |  | 0.814 | 0 |
| 42870564 | Atopobium vaginae DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.810 | 630,300 |
| 3040541 | Urinalysis other formed elements panel - Urine by Computer assisted method | LOINC | TRUE |  | 0.807 | 0 |
| 42868509 | Bacteroides fragilis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.806 | 0 |
| 36031423 | Enterococcus faecium DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.805 | 5,810 |
| 4014489 | Cell count, urine | SNOMED | TRUE |  | 0.803 | 0 |
| 36032118 | Bacteroides fragilis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.803 | 5,810 |
| 36203574 | Enterobacteriaceae DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.802 | 16,070 |
| 46236051 | Enterobius vermicularis [Presence] in Anal by Pinworm exam --3rd specimen | LOINC | TRUE |  | 0.800 | 0 |
| 36031282 | Enterococcus faecalis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.800 | 9,370 |
| 4266755 | Red blood cell morphology | SNOMED | TRUE |  | 0.800 | 0 |
| 37021132 | Enterococcus faecium DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.799 | 1,690 |
| 37173284 | Beta carotene molar concentration in plasma | SNOMED | TRUE |  | 0.799 | 0 |
| 1175178 | Eculizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.798 | 0 |
| 3045874 | Casts [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.797 | 221,840 |
| 3001599 | Carotene [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.796 | 17,750 |
| 1001735 | Bacteroides fragilis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.795 | 6,430 |
| 3017816 | Listeria sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.794 | 0 |
| 36031836 | Tocilizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.793 | 0 |
| 37019777 | Enterococcus faecalis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.792 | 1,690 |
| 4193927 | Cell count and differential, body fluid | SNOMED | TRUE |  | 0.792 | 0 |
| 46236050 | Enterobius vermicularis [Presence] in Anal by Pinworm exam --2nd specimen | LOINC | TRUE |  | 0.791 | 0 |
| 37173011 | beta-Carotene molar concentration in serum | SNOMED | TRUE |  | 0.788 | 0 |
| 21491451 | Anakinra [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.786 | 0 |
| 648926 | Atopobium vaginae DNA [Measurement] in Vaginal fluid | LOINC | FALSE |  | 0.786 | 0 |
| 36305353 | Listeria monocytogenes DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.785 | 0 |
| 1001759 | Serratia marcescens DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.785 | 2,480 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.785 | 0 |
| 1091897 | Risankizumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.784 | 0 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.784 | 7,420 |
| 3044282 | Cell count and Differential panel - Pleural fluid | LOINC | TRUE |  | 0.783 | 0 |
| 36203580 | Serratia marcescens DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.781 | 8,990 |
| 1091821 | Enterobacter cloacae complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.780 | 0 |
| 3018008 | Dimethoate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.780 | 0 |
| 21495030 | Cell count and Differential panel - Dialysis fluid | LOINC | TRUE |  | 0.780 | 0 |
| 3050218 | Voriconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.780 | 19,710 |
| 1469753 | Acinetobacter calcoaceticus-baumannii complex DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.779 | 0 |
| 645809 | Acinetobacter calcoaceticus-baumannii complex DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.779 | 0 |
| 36204425 | Listeria monocytogenes DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.779 | 9,240 |
| 1091686 | Acinetobacter calcoaceticus-baumannii complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.778 | 0 |
| 36303704 | Enterococcus faecium hsp60 gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.778 | 0 |
| 3039350 | Urinalysis other formed elements panel [#/volume] - Urine by Computer assisted method | LOINC | TRUE |  | 0.778 | 0 |
| 3041369 | Urinalysis other formed elements panel [#/area] - Urine by Computer assisted method | LOINC | TRUE |  | 0.778 | 0 |
| 37020933 | Listeria monocytogenes DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.777 | 2,190 |
| 4143609 | Blood cell morphology | SNOMED | TRUE |  | 0.776 | 0 |
| 4006352 | Mitotane measurement | SNOMED | TRUE |  | 0.776 | 0 |
| 3048885 | Erythrogram panel - Blood | LOINC | TRUE |  | 0.776 | 0 |
| 1469918 | Enterobacter cloacae complex DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.775 | 0 |
| 3012490 | Ketoconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.775 | 0 |
| 36304340 | Urinary cell count CNAMTS panel - 3 hour Urine | LOINC | TRUE |  | 0.774 | 0 |
| 36203573 | Acinetobacter baumannii DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.774 | 6,800 |
| 3016088 | Carotene.alpha [Moles/volume] in Plasma | LOINC | TRUE | umol/L | 0.773 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.773 | 1,136,100 |
| 44816799 | Beta sitosterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.773 | 0 |
| 3044320 | Cell count and Differential panel - Peritoneal fluid | LOINC | TRUE |  | 0.773 | 0 |
| 21493536 | Voriconazole N-oxide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.773 | 0 |
| 36305551 | Protein electrophoresis panel - Body fluid | LOINC | TRUE |  | 0.773 | 0 |
| 3047969 | XR Chest Diameter.lateral | LOINC | TRUE |  | 0.773 | 0 |
| 3031750 | Smear morphology panel - Blood | LOINC | TRUE |  | 0.772 | 65,850 |
| 3019885 | Itraconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.771 | 5,080 |
| 3027115 | Bacteroides fragilis Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.771 | 0 |
| 3010816 | Methoxychlor [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.771 | 0 |
| 36305155 | Enterococcus faecalis hsp60 gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.771 | 0 |
| 3038158 | Molindone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.771 | 0 |
| 1001537 | Acinetobacter baumannii DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.770 | 1,950 |
| 37473905 | Beta-carotene mass concentration in plasma | SNOMED | FALSE |  | 0.770 | 0 |
| 3021887 | Glutethimide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.770 | 0 |
| 40763641 | Cell count and Differential panel - Peritoneal dialysis fluid | LOINC | TRUE |  | 0.769 | 0 |
| 3044007 | Cell count panel - Peritoneal fluid | LOINC | TRUE |  | 0.768 | 10,420 |
| 36660203 | Enterobacter cloacae complex DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.767 | 0 |
| 3966464 | Crystals panel - Urine | LOINC | TRUE |  | 0.767 | 0 |
| 1989408 | Enterobacter cloacae complex DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.766 | 0 |
| 3044941 | Cell count panel - Synovial fluid | LOINC | TRUE |  | 0.766 | 2,680 |
| 1091341 | Vancomycin resistant enterococcus [Presence] in Specimen | LOINC | TRUE |  | 0.765 | 0 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 0.765 | 282,360 |
| 36303327 | Enterobacter sp gyrB+metB genes [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.764 | 0 |
| 36203578 | Enterococcus sp DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.763 | 7,860 |
| 3020657 | XR Chest Diameter.anterior-posterior | LOINC | TRUE |  | 0.763 | 0 |
| 1616771 | Enterobacter cloacae complex DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.761 | 0 |
| 1470011 | Bacteroides fragilis DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.758 | 0 |
| 646197 | Enterobius vermicularis DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.757 | 0 |
| 37019902 | Enterococcus sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.757 | 0 |
| 40761536 | Microorganisms panel - Urine sediment | LOINC | TRUE |  | 0.756 | 0 |
| 1989140 | Red blood cell membrane evaluation panel - Red Blood Cells | LOINC | TRUE |  | 0.753 | 0 |
| 3045788 | Cell count panel - Pleural fluid | LOINC | TRUE |  | 0.752 | 0 |
| 1091247 | Enterobacterales DNA [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.751 | 0 |
| 3013005 | Retinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.751 | 13,370 |
| 1091963 | Bacterial vaginosis associated bacterium 2 DNA [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.751 | 0 |
| 1470004 | Enterobacterales DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.751 | 0 |
| 3044290 | Cell count panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.751 | 15,300 |
| 40759788 | Carotene.alpha [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.749 | 0 |
| 1091693 | Enterobacter cloacae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.749 | 0 |
| 3005534 | Adenovirus Ag [Presence] in Throat | LOINC | TRUE |  | 0.749 | 0 |
| 1001901 | Serratia sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.748 | 0 |
| 1001635 | Enterobacter aerogenes+Enterobacter amnigenus+Enterobacter gergoviae DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.747 | 0 |
| 3965739 | Atopobium vaginae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.747 | 0 |
| 1092174 | Acinetobacter calcoaceticus-baumannii complex DNA [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.747 | 0 |
| 3041418 | Urinalysis type of non-squamous epithelial cells panel - Urine by Computer assisted method | LOINC | TRUE |  | 0.746 | 0 |
| 3023894 | Epithelial cells [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.744 | 0 |
| 3012764 | Erythrocyte [Morphology] in Blood | LOINC | TRUE |  | 0.743 | 4,277,320 |
| 37021583 | Listeria sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.743 | 0 |
| 3004664 | Listeria sp Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.742 | 0 |
| 3015977 | Adenovirus Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.741 | 0 |
| 3042206 | Streptococcus agalactiae Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.740 | 0 |
| 3000208 | Alpha tocopherol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.740 | 1,000 |
| 3031639 | Reticulocytes panel - Blood | LOINC | TRUE |  | 0.738 | 79,990 |
| 3014875 | Echinococcus sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.738 | 0 |
| 1469475 | Enterococcus faecium DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.738 | 0 |
| 647014 | Adenovirus Ag [Measurement] in Throat | LOINC | FALSE |  | 0.734 | 0 |
| 37393316 | Differential white cell count | SNOMED | TRUE |  | 0.733 | 0 |
| 3042694 | Eosinophils [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.733 | 80,410 |
| 1091512 | Bacteroides fragilis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.731 | 0 |
| 1616993 | Bacteroides fragilis DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.730 | 0 |
| 3050138 | Taenia solium Ag [Presence] in Stool | LOINC | TRUE |  | 0.727 | 0 |
| 3008787 | Adenovirus Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.727 | 0 |
| 3029735 | Chlamydia sp Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.727 | 0 |
| 1469977 | Enterococcus faecalis DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.726 | 0 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 0.726 | 993,040 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.724 | 613,875,770 |
| 3037154 | XR Chest Diameter.anterior-posterior W inspiration | LOINC | TRUE |  | 0.724 | 0 |
| 3032246 | Trichomonas vaginalis Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.724 | 11,020 |
| 3025088 | Taenia sp eggs [Presence] in Stool by Probe | LOINC | TRUE |  | 0.723 | 0 |
| 36304460 | Acinetobacter sp rpsA gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.721 | 0 |
| 3007165 | Listeria monocytogenes Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.720 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.720 | 684,850 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.720 | 14,770 |
| 3036340 | XR Chest Diameter.anterior-posterior W expiration | LOINC | TRUE |  | 0.719 | 0 |
| 44787056 | Differential panel - Cord blood | LOINC | TRUE |  | 0.718 | 0 |
| 3965109 | Bacterial Vaginosis Associated Bacteria-2+Atopobium vaginae+Megasphaera sp type 1 DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.718 | 0 |
| 40762156 | Lymphocyte proliferation panel - Blood | LOINC | TRUE |  | 0.716 | 0 |
| 36305783 | Listeria sp tuf gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.715 | 0 |
| 36659855 | Serratia marcescens DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.715 | 0 |
| 44789053 | Blast cell panel | SNOMED | TRUE |  | 0.714 | 0 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.714 | 237,200 |
| 40764163 | Serratia marcescens DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.713 | 17,700 |
| 4047060 | Bacteroides fragilis antigen assay | SNOMED | TRUE |  | 0.713 | 0 |
| 4013251 | Differential white blood cell count procedure | SNOMED | TRUE |  | 0.712 | 120,780 |
| 1469709 | Serratia marcescens DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.708 | 0 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 0.705 | 174,950 |
| 648413 | Listeria monocytogenes Ab [Measurement] in Serum | LOINC | FALSE |  | 0.705 | 0 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.705 | 1,890 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.704 | 4,280 |
| 645566 | Listeria sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.700 | 0 |
| 1091575 | Bacteroides fragilis DNA [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.698 | 0 |
| 604973 | Serratia marcescens or Serratia ureilytica | SNOMED | TRUE |  | 0.697 | 0 |
| 3964803 | Pharyngeal pathogens DNA and RNA panel - Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.689 | 0 |
| 36304429 | Pseudomonas aeruginosa sodA gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.688 | 0 |
| 1988841 | Serratia marcescens DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.683 | 0 |
| 3966678 | Adenovirus DNA [Presence] in Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.682 | 0 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.681 | 0 |
| 37398302 | Serratia screening | SNOMED | TRUE |  | 0.679 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10040 | -cd4-solujensuhdecd8-soluihin |  |  | 950 | 432 | 100% | name+values | 0.32 | [0.27, 0.39, 0.56, 0.72, 0.95, 1.27, 1.7, 2.24, 2.9] |  | N[237] |  |  |  |  |  | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor) cells [Ratio] in Blood |
| 10041 | -diffi |  |  | 787 | 674 | 100% | name | 100 |  |  | N[361] |  |  |  |  |  | Cell differential panel |
| 10042 | atopobiumvaginae |  |  | 131 | 120 | 100% | name | 100 |  |  | N[61];A[61] | NEG 51% |  |  |  |  | Atopobium vaginae [Presence] in Vaginal fluid |
| 10043 | b-acinetobactercalcoaceticus-baumannii |  |  | 375 | 314 | 100% | name | 100 |  |  | N[9] |  |  |  | Blood |  | Acinetobacter calcoaceticus-baumannii complex [Presence] in Blood |
| 10044 | b-bacteroidesfragilis |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] | NEG 98% |  |  | Blood |  | Bacteroides fragilis [Presence] in Blood |
| 10045 | b-diffi-o |  |  | 169 | 142 | 100% | name | 100 |  |  |  |  |  |  | Blood | Qualitative test (also semi-quantitative) | Leukocyte differential panel - Blood |
| 10046 | b-enterobacterales |  |  | 377 | 313 | 100% | name | 100 |  |  | N[8];A[10] | POS 3%, NEG 55% |  |  | Blood |  | Enterobacterales [Presence] in Blood |
| 10047 | b-enterobactercloacaecomplex |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] | NEG 98% |  |  | Blood |  | Enterobacter cloacae complex [Presence] in Blood |
| 10048 | b-enterococcusfaecalis |  |  | 371 | 310 | 100% | name | 100 |  |  | A[9] | NEG 97% |  |  | Blood |  | Enterococcus faecalis [Presence] in Blood |
| 10049 | b-enterococcusfaecium |  |  | 373 | 312 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Enterococcus faecium [Presence] in Blood |
| 10050 | b-finngen |  |  | 736 | 733 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 10051 | b-listeriamonocytogenes |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Listeria monocytogenes [Presence] in Blood |
| 10052 | b-serratiamarcescens |  |  | 370 | 310 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Blood |  | Serratia marcescens [Presence] in Blood |
| 10053 | f-enve-o |  |  | 1227 | 792 | 100% | name | 100 |  |  | N[188];A[14] | NEG 24% | F -Enterobius vermicularis (kval) |  | Feces | Qualitative test (also semi-quantitative) | Enterobius vermicularis [Presence] in Stool |
| 10054 | fs-bkarot | umol/l | umol/l | 318 | 259 | 94% | name+unit+values | 0 | [0.24, 0.45, 0.59, 0.76, 0.87, 1.06, 1.29, 1.6, 2.2] |  | N[318] |  | fS-Beetakaroteeni |  | Fasting serum |  | Beta carotene [Moles/volume] in Serum or Plasma --fasting |
| 10055 | nielunag(strepa+adeno) |  |  | 470 | 455 | 100% | name | 100 |  |  |  |  |  |  |  |  | Streptococcus pyogenes and Adenovirus Ag panel - Throat |
| 10056 | nk-solujenosuus(määritettynäcd3-/cd16+/cd56+-soluina) | % | % | 947 | 431 | 100% | name+unit+values | 0 | [4, 8, 10, 13, 15, 17, 21, 27, 37] |  | N[686];A[261] |  |  |  |  |  | CD3-CD16+CD56+ (Natural killer) cells/100 cells in Blood |
| 10057 | otettujenpurkkien/putkienlkm | u | u | 34426 | 23998 | 100% | name+unit+values | 0 | [1, 1, 1, 1, 1, 2, 3, 3, 4] |  |  |  |  |  |  |  |  |
| 10058 | p-mitotan | mg/l | mg/l | 269 | 16 | 94% | name+unit | 0 |  |  | N[16];A[95];L[54] |  | P -Mitotaani (Lysodren) |  | Plasma |  | Mitotane [Mass/volume] in Serum or Plasma |
| 10059 | perus-screen |  |  | 463 | 286 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 10060 | punasolujenerittelylaskenta |  |  | 563 | 381 | 90% | name+values | 6.22 | [12, 12, 12, 13, 13, 13, 13, 14, 14] |  | A[59] |  |  |  |  |  | Erythrocyte morphology panel - Blood |
| 10061 | punasolujenesiasteet(erytroblastit) | e9/l | e9/l | 1221 | 838 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[1206] |  |  |  |  |  | Nucleated erythrocytes [#/volume] in Blood |
| 10062 | s-etane | mg/l | mg/l | 274 | 210 | 84% | name+unit+values | 2.55 | [0.6, 1, 1.2, 1.4, 1.6, 1.9, 2.1, 2.4, 3.2] |  | N[30];A[46] |  | S -Etanersepti |  | Serum |  | Etanercept [Mass/volume] in Serum or Plasma |
| 10063 | se-diffi |  |  | 217 | 86 | 100% | name | 100 |  |  |  |  |  | Solut, erittelylaskenta; Leukosyytit, erittelylaskenta | Secretion |  | Cell differential panel - Body fluid |
| 10064 | t-auttajasolujenosuus(määritettynäcd3+cd4+soluina) | % | % | 947 | 431 | 100% | name+unit+values | 0 | [14, 18, 21, 25, 30, 36, 44, 50, 59] |  | N[405];A[542] |  |  |  | Thrombocyte |  | CD3+CD4+ (T4 helper) cells/100 cells in Blood |
| 10065 | t-estäjäsolujenosuus(määritettynäcd3+cd8+soluina) | % | % | 947 | 431 | 100% | name+unit+values | 0 | [14, 20, 24, 28, 33, 38, 45, 52, 65] |  | N[533];A[414] |  |  |  | Thrombocyte |  | CD3+CD8+ (T8 suppressor) cells/100 cells in Blood |
| 10066 | thoraxinröntgen |  |  | 118 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | XR Chest |
| 10067 | u-diffi |  |  | 1269 | 1049 | 98% | name | 100 |  |  | N[46] | POS <1% | U -Solut, erittelylaskenta |  | Urine |  | Cell differential panel - Urine |
| 10068 | u-partikkelienperuslaskenta,koneellinen |  |  | 16093 | 6866 | 100% | name | 100 |  |  | N[389] |  |  |  | Urine |  | Urinalysis sediment panel - Urine by Automated count |
| 10069 | u-solut,partikkelienperuslaskenta=u-sakka |  |  | 128 | 90 | 100% | name | 100 |  |  | N[25] |  |  |  | Urine |  | Urinalysis sediment panel - Urine |
| 10070 | u-solut,peruslaskenta |  |  | 3078 | 1394 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Cell count panel - Urine |
| 10071 | virtsanpartikkelienlaskenta(solut) |  |  | 3892 | 1779 | 100% | name | 100 |  |  |  |  |  |  |  |  | Urinalysis sediment panel - Urine |
| 10072 | virtsanpartikkelienperuslaskenta |  |  | 10265 | 3293 | 100% | name | 100 |  |  | N[34] |  |  |  |  |  | Urinalysis sediment panel - Urine |
| 10073 | vitascreen |  |  | 850 | 620 | 100% | name | 100 |  |  | N[514];A[6] |  |  |  |  |  |  |
| 10074 | vitascreen,paketti |  |  | 103 | 90 | 100% | name | 100 |  |  | N[103] |  |  |  |  |  |  |

