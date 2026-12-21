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
Here is group 133.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3025159 | Blasts/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3025698 | Blasts/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 1,010 |
| 3010503 | CD19 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 208,520 |
| 3011412 | CD3 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 521,710 |
| 1175426 | CD3 cells/Lymphocytes in Blood | LOINC | TRUE | % | 1.000 | 0 |
| 3016228 | CD19 cells/cells in Blood | LOINC | TRUE | % | 0.963 | 204,270 |
| 3022533 | CD3 cells/cells in Blood | LOINC | TRUE | % | 0.956 | 793,800 |
| 1092118 | CD19 cells/Lymphocytes in Blood | LOINC | TRUE | % | 0.941 | 0 |
| 3008833 | Blasts/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.937 | 53,160 |
| 36303864 | CD3+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.935 | 0 |
| 36305673 | CD3-CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.927 | 0 |
| 36304682 | CD19+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.922 | 0 |
| 36304345 | CD19+21- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.920 | 0 |
| 3026596 | Blasts/Leukocytes in Body fluid | LOINC | TRUE | % | 0.919 | 1,060 |
| 3032382 | CD3+TCR alpha beta+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.918 | 24,740 |
| 40762240 | CD19+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.913 | 0 |
| 3023643 | Blasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.912 | 903,970 |
| 40763489 | CD19+CD103+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.912 | 0 |
| 3028167 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.911 | 1,335,590 |
| 3010993 | CD3 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.910 | 5,610 |
| 36303696 | CD19+CD27+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 3019424 | CD4+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 3025815 | CD19 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.907 | 187,610 |
| 3034793 | CD19 cells [#/volume] in Bone marrow | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 3965484 | CD3 cells [#/volume] in Blood from Donor | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 3013936 | CD3+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.905 | 14,500 |
| 40760026 | CD3+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.901 | 0 |
| 3047173 | CD3+TCR cells/cells in Blood | LOINC | TRUE | % | 0.901 | 0 |
| 37174054 | CD4/CD8 ratio in blood | SNOMED | TRUE |  | 0.901 | 0 |
| 3011065 | CD19+Lambda+ cells/cells in Blood | LOINC | TRUE | % | 0.901 | 7,240 |
| 36305810 | CD19+CD27+IgD+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 1761654 | CD3 cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.900 | 0 |
| 36303232 | CD19+CD38+IgM- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.899 | 0 |
| 36306113 | CD3-CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.896 | 0 |
| 3026471 | CD8+CD11b+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.896 | 0 |
| 3018500 | CD3-CD16+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.894 | 0 |
| 3013191 | CD2 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.890 | 15,270 |
| 3000713 | CD3+IL2R1+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.888 | 0 |
| 40757349 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.886 | 1,059,540 |
| 3000599 | CD19+CD23+ cells/cells in Blood | LOINC | TRUE | % | 0.883 | 0 |
| 3035479 | CD8+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.882 | 0 |
| 3013368 | CD19 cells/cells in Body fluid | LOINC | TRUE | % | 0.881 | 6,220 |
| 3010226 | CD19+Kappa+ cells/cells in Blood | LOINC | TRUE | % | 0.880 | 7,310 |
| 3017295 | CD8+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.880 | 9,240 |
| 3029929 | CD19+CD43+ cells/cells in Blood | LOINC | TRUE | % | 0.879 | 0 |
| 40763883 | CD8-CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.878 | 29,500 |
| 3006178 | CD8+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 0 |
| 3035854 | CD4+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.876 | 2,340 |
| 3002234 | CD8+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 3,720 |
| 21494814 | CD8 cells/Lymphocytes in Specimen | LOINC | TRUE | % | 0.875 | 74,250 |
| 3014144 | CD3+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.875 | 14,330 |
| 40762236 | CD19+CD38+ cells/cells in Blood | LOINC | TRUE | % | 0.874 | 0 |
| 3040665 | CD19+CD103+ cells/cells in Blood | LOINC | TRUE | % | 0.873 | 0 |
| 3032371 | CD3+TCR alpha beta+ cells/cells in Blood | LOINC | TRUE | % | 0.872 | 0 |
| 3016761 | CD8+CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 2,960 |
| 3026022 | CD4+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.872 | 0 |
| 3007300 | CD1 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 3003410 | CD8+CD28+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 21494815 | CD4 cells/Lymphocytes in Specimen | LOINC | TRUE | % | 0.865 | 10,020 |
| 3045776 | CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.864 | 1,500 |
| 3034226 | Lambda lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.864 | 11,540 |
| 3014037 | CD3+CD4+ (T4 helper) cells/cells in Blood | LOINC | TRUE | % | 0.858 | 1,379,560 |
| 3009992 | Blasts/cells in Bone marrow | LOINC | TRUE | % | 0.855 | 79,400 |
| 3007708 | Blasts/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.854 | 25,430 |
| 3025271 | CD3-CD16+CD56+ (Natural killer) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 105,780 |
| 3035166 | CD4+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 3036482 | CD8+CD11b+ cells/cells in Blood | LOINC | TRUE | % | 0.852 | 0 |
| 36203592 | CD3+CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 43055349 | Blasts/Leukocytes [Pure number fraction] in Cerebral spinal fluid by Manual count | LOINC | TRUE |  | 0.850 | 0 |
| 40763512 | CD4+ CD26- Cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 3025183 | CD4+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.848 | 6,570 |
| 3035607 | CD8+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.847 | 0 |
| 3034458 | CD4+CD45RA+ cells/CD8 Cells [# Ratio] in Blood | LOINC | TRUE |  | 0.847 | 0 |
| 3034801 | CD8+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.846 | 15,560 |
| 3026340 | CD5+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.846 | 0 |
| 44787098 | Blasts/Leukocytes in Cord blood | LOINC | TRUE | % | 0.842 | 0 |
| 37021413 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood by Rapid immunoassay | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 3035441 | CD4+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.841 | 0 |
| 3037816 | CD4+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.839 | 33,660 |
| 44787103 | Blasts/Leukocytes in Blood from Fetus | LOINC | TRUE | % | 0.839 | 0 |
| 3001728 | CD8+CD25+ cells/cells in Blood | LOINC | TRUE | % | 0.838 | 0 |
| 40762014 | CD4+CD45RO+ cells/CD3+CD4+ (T4 helper) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.836 | 0 |
| 3036234 | Promyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.836 | 0 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.834 | 4,810 |
| 40763882 | CD8-CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.832 | 29,450 |
| 3035314 | CD8+CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.832 | 3,060 |
| 21493682 | TCR alpha beta cells/Cells.CD3 in Blood | LOINC | TRUE | % | 0.831 | 0 |
| 3028907 | Blasts/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.830 | 0 |
| 3035506 | CD8+CD95+ cells/cells in Blood | LOINC | TRUE | % | 0.830 | 0 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.828 | 68,730 |
| 3028880 | Blasts/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.827 | 0 |
| 3034660 | CD4+CD45RO+ cells/cells in Blood | LOINC | TRUE | % | 0.825 | 4,280 |
| 1761320 | CD3+CD4+ (T4 helper) cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.824 | 0 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.823 | 280,827,340 |
| 3014859 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Body fluid | LOINC | TRUE |  | 0.819 | 0 |
| 3026757 | CD56 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.818 | 29,340 |
| 3020358 | CD16+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.816 | 206,390 |
| 3000810 | CD4+CD25+ cells/cells in Blood | LOINC | TRUE | % | 0.816 | 0 |
| 3036131 | CD4+CD95+ cells/cells in Blood | LOINC | TRUE | % | 0.815 | 0 |
| 37392800 | CD4/CD8 ratio | SNOMED | TRUE |  | 0.813 | 0 |
| 3041326 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Tissue | LOINC | TRUE |  | 0.809 | 0 |
| 3039219 | CD3-CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.809 | 1,330 |
| 3045467 | Natural killer cell function [Units/volume] in Blood | LOINC | TRUE | [arb'U] | 0.808 | 1,890 |
| 3019082 | CD3+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.806 | 0 |
| 3012302 | CD16C+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.802 | 1,380 |
| 3032842 | CD3+CD16+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.800 | 13,460 |
| 3027831 | CD3-CD16+CD56+ (Natural killer) cells/cells in Blood | LOINC | TRUE | % | 0.796 | 115,280 |
| 3018718 | Plasma cells/Leukocytes in Blood | LOINC | TRUE | % | 0.795 | 5,924,140 |
| 3020073 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Specimen | LOINC | TRUE |  | 0.792 | 71,700 |
| 3036099 | CD158 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.790 | 0 |
| 3028079 | Lymphocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.790 | 1,809,660 |
| 3010083 | CD3-CD16+CD56+ (Natural killer) cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.784 | 29,130 |
| 3031759 | Lymphoblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.783 | 0 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.781 | 412,020 |
| 3022878 | CD20 cells/cells in Blood | LOINC | TRUE | % | 0.779 | 37,980 |
| 3007357 | Lymphoma cells/Leukocytes in Blood | LOINC | TRUE | % | 0.778 | 0 |
| 1260044 | Lambda lymphocytes/Lymphocytes in Bone marrow | LOINC | TRUE | % | 0.776 | 0 |
| 40762135 | TCR gamma delta cells/cells in Tissue | LOINC | TRUE | % | 0.772 | 0 |
| 3005460 | CD56 cells/cells in Blood | LOINC | TRUE | % | 0.770 | 73,510 |
| 40758220 | CD3-CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.767 | 2,240 |
| 3030157 | CD56+CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.767 | 0 |
| 3003466 | CD3+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.766 | 18,590 |
| 3015455 | CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.763 | 206,110 |
| 3002095 | CD94 cells/cells in Blood | LOINC | TRUE | % | 0.759 | 0 |
| 3007672 | Kappa lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.753 | 13,510 |
| 3009722 | CD16C+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.750 | 0 |
| 21493683 | TCR gamma delta cells/Cells.CD3 in Blood | LOINC | TRUE | % | 0.744 | 0 |
| 3046045 | TCR gamma delta cells/cells in Specimen | LOINC | TRUE | % | 0.712 | 0 |
| 40760541 | CD3+TCR gamma delta+ cells/cells in Body fluid | LOINC | TRUE | % | 0.697 | 0 |
| 3052184 | TCR gamma delta Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.676 | 0 |
| 3036444 | CD3+TCR gamma delta+ cells/cells in Specimen | LOINC | TRUE | % | 0.654 | 0 |
| 3029686 | TCR gamma delta cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.642 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6087 | b-b-cd19,b-solut | e9/l | e9/l | 130 | 100 | 94% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.03, 0.13, 0.25] |  | N[17];A[89];L[14] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 6088 | b-nk | e6/l | e6/l | 6324 | 2178 | 67% | name+unit+values | 0 | [59, 99, 134, 167, 202, 243, 293, 363, 504] | AF[90,590] AM[90,590] MM[84,724] | N[737];A[1475];L[26] |  | B -NK-solut |  | Blood |  | NK cells [#/volume] in Blood |
| 6089 | b-nk | e9/l | e9/l | 2764 | 1217 | 29% | name+unit+values | 0 | [0.05, 0.08, 0.11, 0.14, 0.18, 0.22, 0.27, 0.34, 0.46] |  | N[806];A[216];L[99];H[12] |  | B -NK-solut |  | Blood |  | NK cells [#/volume] in Blood |
| 6090 | b-nk |  |  | 376 | 293 | 4% | name+values | 73.4 | [0.06, 0.15, 0.21, 0.31, 0.47, 0.73, 87, 153, 233] | AF[84,724] AM[84,724] | N[12];A[71] |  | B -NK-solut |  | Blood |  | NK cells [#/volume] in Blood |
| 6091 | b-nk,nk-solut | e9/l | e9/l | 131 | 101 | 100% | name+unit+values | 0 | [0.09, 0.12, 0.16, 0.2, 0.23, 0.28, 0.36, 0.42, 0.59] |  | N[81];A[24] |  |  |  | Blood |  | NK cells [#/volume] in Blood |
| 6092 | b-solujenosuus | % | % | 1037 | 471 | 100% | name+unit+values | 0 | [0, 0, 0, 2, 5, 9, 12, 16, 25] |  | N[339];A[668] |  |  |  | Blood |  | B cells/100 lymphocytes in Blood |
| 6093 | b-t-cd3,t-solut | e9/l | e9/l | 135 | 103 | 100% | name+unit+values | 0 | [0.64, 0.96, 1.17, 1.29, 1.47, 1.7, 2, 2.23, 2.5] |  | N[72];A[34];L[7];H[8] |  |  |  | Blood |  | CD3 cells [#/volume] in Blood |
| 6094 | b-t-cd4 | e6/l | e6/l | 1652 | 762 | 19% | name+unit+values | 0 | [168, 248, 331, 427, 547, 668, 813, 956, 1243] | AF[404,1612] AM[404,1612] MM[404,1612] | A[687] |  |  | Lymfosyytit, T-auttajasolujen osuus | Blood |  | CD4 cells [#/volume] in Blood |
| 6095 | b-t-cd4 | e9/l | e9/l | 6350 | 2605 | 75% | name+unit+values | 0 | [0.168, 0.26, 0.354, 0.45, 0.559, 0.679, 0.815, 0.991, 1.306] | AF[0.4,1.61] AM[0.4,1.61] | N[1506];A[1314];L[598];H[91] |  |  | Lymfosyytit, T-auttajasolujen osuus | Blood |  | CD4 cells [#/volume] in Blood |
| 6096 | b-t-cd4 |  |  | 478 | 362 | 6% | name+values | 70.29 | [0.203, 0.258, 0.333, 0.429, 0.565, 0.688, 0.804, 0.961, 1.247] | AF[404,1612] AM[404,1612] | N[19];A[119];L[9] |  |  | Lymfosyytit, T-auttajasolujen osuus | Blood |  | CD4 cells [#/volume] in Blood |
| 6097 | b-t-cd4,t-auttajasolut | e9/l | e9/l | 359 | 244 | 97% | name+unit+values | 0 | [0.19, 0.28, 0.38, 0.48, 0.61, 0.72, 0.85, 1.07, 1.4] |  | N[213];A[100];L[12];H[9] |  |  |  | Blood |  | CD4 cells [#/volume] in Blood |
| 6098 | b-t-cd8 | e6/l | e6/l | 1195 | 616 | 27% | name+unit+values | 0 | [142, 210, 285, 364, 448, 526, 636, 792, 1174] | AF[220,1129] AM[220,1129] MM[220,1129] | A[378] |  |  | Lymfosyytit, T-estäjäsolujen osuus | Blood |  | CD8 cells [#/volume] in Blood |
| 6099 | b-t-cd8 | e9/l | e9/l | 2861 | 1249 | 65% | name+unit+values | 0 | [0.15, 0.23, 0.3, 0.37, 0.46, 0.56, 0.69, 0.87, 1.14] |  | N[759];A[332];L[102];H[86] |  |  | Lymfosyytit, T-estäjäsolujen osuus | Blood |  | CD8 cells [#/volume] in Blood |
| 6100 | b-t-cd8 |  |  | 312 | 240 | 7% | name | 79.49 |  | AF[220,1129] AM[220,1129] | N[9];A[54] |  |  | Lymfosyytit, T-estäjäsolujen osuus | Blood |  | CD8 cells [#/volume] in Blood |
| 6101 | b-t-cd8,t-estäjäsolut | e9/l | e9/l | 135 | 103 | 100% | name+unit+values | 0 | [0.19, 0.27, 0.33, 0.37, 0.47, 0.56, 0.74, 0.9, 1.17] |  | N[74];A[32];L[7] |  |  |  | Blood |  | CD8 cells [#/volume] in Blood |
| 6102 | blastit | % | % | 2042 | 779 | 7% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[0,0] AM[0,0] | N[1595];A[37];H[370] |  |  | Blastisolut; Blastiosuus morfologisesti arvioituna luuytimestä |  |  | Blasts/100 leukocytes in Blood |
| 6103 | blastit |  |  | 26508 | 9314 | 93% | name | 99.92 |  | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[1281] |  |  | Blastisolut; Blastiosuus morfologisesti arvioituna luuytimestä |  |  | Blasts/100 leukocytes in Blood |
| 6104 | l-blastit | % | % | 28141 | 7760 | 15% | name+unit+values | 1.06 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[4263];A[3466];H[488] |  |  | Blastisolut; Blastiosuus morfologisesti arvioituna luuytimestä | Leukocyte |  | Blasts/100 leukocytes in Blood |
| 6105 | l-blastit |  |  | 165520 | 35492 | 85% | name+values | 99.68 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[1770];A[13];H[12] |  |  | Blastisolut; Blastiosuus morfologisesti arvioituna luuytimestä | Leukocyte |  | Blasts/100 leukocytes in Blood |
| 6106 | la-t-solut |  |  | 160 | 133 | 100% | name | 100 |  |  | N[61] |  |  | T-solureseptori gamma/delta-positiiviset solut ohutsuolen pintaepiteelissä |  |  | T cells.gamma delta in Small intestine |
| 6107 | li-blastit |  |  | 1401 | 548 | 100% | name | 100 |  |  | N[367] | NEG 3% | Li-Blastisolut |  | Cerebrospinal fluid |  | Blasts/100 leukocytes in Cerebral spinal fluid |
| 6108 | ly-b-cd19,b-solujenosuus | % | % | 129 | 102 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 4, 11] |  | N[11];A[91];L[17] |  |  |  | Lymphocyte |  | CD19 cells/100 lymphocytes in Blood |
| 6109 | ly-lymfosyytit,b-cd19-solujenosuus | % | % | 218 | 162 | 56% | name+unit+values | 0 | [2, 3, 5, 7, 9, 12, 15, 19, 24] |  | N[41];A[65];L[17] |  |  |  | Lymphocyte |  | CD19 cells/100 lymphocytes in Blood |
| 6110 | ly-lymfosyytit,b-cd19-solujenosuus |  |  | 172 | 93 | 44% | name | 100 |  |  | A[62] | BELOW 36% |  |  | Lymphocyte |  | CD19 cells/100 lymphocytes in Blood |
| 6111 | ly-lymfosyytit,nk-solujenosuus | % | % | 385 | 217 | 96% | name+unit+values | 0 | [4, 7, 9, 11, 12, 15, 18, 22, 28] |  | N[79];A[59];L[10];H[9] |  |  |  | Lymphocyte |  | NK cells/100 lymphocytes in Blood |
| 6112 | ly-lymfosyytit,t-cd3-solujenosuus | % | % | 377 | 209 | 96% | name+unit+values | 0 | [58, 66, 72, 76, 80, 84, 87, 89, 92] |  | N[55];A[123];L[11];H[34] |  |  |  | Lymphocyte |  | CD3 cells/100 lymphocytes in Blood |
| 6113 | ly-lymfosyytit,t-estäjäsolujenosuus | % | % | 291 | 175 | 97% | name+unit+values | 0 | [16, 20, 24, 28, 31, 34, 39, 46, 57] |  | A[96] |  |  |  | Lymphocyte |  | CD8 cells/100 lymphocytes in Blood |
| 6114 | ly-nk | % | % | 4021 | 1860 | 94% | name+unit+values | 0 | [4, 6, 8, 9, 11, 14, 17, 21, 29] | AF[5,26] AM[5,26] MM[5,26] | N[779];A[603];L[88];H[52] |  |  | NK-solut | Lymphocyte |  | NK cells/100 lymphocytes in Blood |
| 6115 | ly-nk |  |  | 252 | 190 | 6% | name | 97.22 |  | AF[5,26] AM[5,26] | N[10];A[48] |  |  | NK-solut | Lymphocyte |  | NK cells/100 lymphocytes in Blood |
| 6116 | ly-nk,nk-solujenosuus | % | % | 132 | 102 | 95% | name+unit+values | 0 | [5, 7, 9, 13, 14, 17, 19, 21, 30] |  | N[69];A[34] |  |  |  | Lymphocyte |  | NK cells/100 lymphocytes in Blood |
| 6117 | ly-t-auttajasojenosuus | % | % | 353 | 243 | 98% | name+unit+values | 0 | [17, 24, 32, 36, 42, 47, 50, 55, 63] |  | N[183];A[124];L[12];H[12] |  |  |  | Lymphocyte |  | CD4 cells/100 lymphocytes in Blood |
| 6118 | ly-t-cd3,t-solujenosuus | % | % | 135 | 103 | 100% | name+unit+values | 0 | [63, 73, 77, 79, 82, 83, 86, 89, 93] |  | N[53];A[55];H[7] |  |  |  | Lymphocyte |  | CD3 cells/100 lymphocytes in Blood |
| 6119 | ly-t-cd4 | % | % | 2121 | 976 | 34% | name+unit+values | 0.05 | [19, 25, 30, 34.6, 39, 43, 48, 52, 58] | AF[33,58] AM[33,58] MM[33,58] | N[93];A[887];L[32] |  | Ly-Lymfosyytit, T-auttajasolujen osuus |  | Lymphocyte |  | CD4 cells/100 lymphocytes in Blood |
| 6120 | ly-t-cd4 |  |  | 4093 | 1815 | 66% | name | 100 |  | AF[33,58] AM[33,58] | N[849];A[110] |  | Ly-Lymfosyytit, T-auttajasolujen osuus |  | Lymphocyte |  | CD4 cells/100 lymphocytes in Blood |
| 6121 | ly-t-cd4/cd8,t-auttaja/estäjäsolujensuhde |  |  | 130 | 100 | 100% | name+values | 3.08 | [0.9, 1.2, 1.3, 1.6, 1.9, 2.1, 2.7, 3.1, 4.3] |  | N[72];A[30];H[6] |  |  |  | Lymphocyte |  | CD4 cells/CD8 cells [Ratio] in Blood |
| 6122 | ly-t-cd8 | % | % | 3097 | 1451 | 93% | name+unit+values | 0 | [15, 19, 23, 27, 30, 34, 38, 44, 53] | AF[13,39] AM[13,39] MM[13,39] | N[877];A[552];L[36];H[210] |  | Ly-Lymfosyytit, T-estäjäsolujen osuus |  | Lymphocyte |  | CD8 cells/100 lymphocytes in Blood |
| 6123 | ly-t-cd8 |  |  | 249 | 186 | 7% | name | 100 |  | AF[13,39] AM[13,39] | N[10];A[75] |  | Ly-Lymfosyytit, T-estäjäsolujen osuus |  | Lymphocyte |  | CD8 cells/100 lymphocytes in Blood |
| 6124 | t-solujenosuus | % | % | 1037 | 471 | 100% | name+unit+values | 0 | [47, 56, 65, 70, 75, 80, 83, 87, 92] |  | N[439];A[546] |  |  |  | Thrombocyte |  | T cells/100 lymphocytes in Blood |

