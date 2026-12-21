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
Here is group 27.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020358 | CD16+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 206,390 |
| 3015455 | CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 1.000 | 206,110 |
| 3037816 | CD4+CD8+ cells/cells in Blood | LOINC | TRUE | % | 1.000 | 33,660 |
| 3022551 | Methylenedioxymethamphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 157,010 |
| 3016228 | CD19 cells/cells in Blood | LOINC | TRUE | % | 0.992 | 204,270 |
| 3009722 | CD16C+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.988 | 0 |
| 3022533 | CD3 cells/cells in Blood | LOINC | TRUE | % | 0.983 | 793,800 |
| 3012302 | CD16C+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.983 | 1,380 |
| 3019724 | CD34 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.982 | 8,190 |
| 3011412 | CD3 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.978 | 521,710 |
| 646597 | MDA5 Ab [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.975 | 0 |
| 3031244 | CD138 cells/cells in Bone marrow | LOINC | TRUE | % | 0.962 | 1,790 |
| 36303864 | CD3+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.959 | 0 |
| 3023256 | CD34 cells/cells in Blood | LOINC | TRUE | % | 0.958 | 25,530 |
| 3047173 | CD3+TCR cells/cells in Blood | LOINC | TRUE | % | 0.957 | 0 |
| 40760026 | CD3+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.952 | 0 |
| 1469934 | Homologous recombination deficiency status analysis [Presence] in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.949 | 0 |
| 36306113 | CD3-CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.945 | 0 |
| 36305673 | CD3-CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.945 | 0 |
| 1175426 | CD3 cells/Lymphocytes in Blood | LOINC | TRUE | % | 0.941 | 0 |
| 3032842 | CD3+CD16+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.941 | 13,460 |
| 648852 | MDA5 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.936 | 0 |
| 3032382 | CD3+TCR alpha beta+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.935 | 24,740 |
| 40763812 | Methylenedioxyethylamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.934 | 338,020 |
| 3041060 | Methylenedioxymethamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 25,560 |
| 3031121 | CD3+CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.929 | 13,480 |
| 3014144 | CD3+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.928 | 14,330 |
| 3003048 | CD16+CD56+ cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.928 | 0 |
| 3013936 | CD3+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.927 | 14,500 |
| 3032371 | CD3+TCR alpha beta+ cells/cells in Blood | LOINC | TRUE | % | 0.927 | 0 |
| 3029115 | Methylenedioxyamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.926 | 49,500 |
| 3003136 | CD3+DR+ cells/cells in Blood | LOINC | TRUE | % | 0.926 | 0 |
| 3008741 | CD16+CD56+ cells/cells in Body fluid | LOINC | TRUE | % | 0.923 | 0 |
| 3000599 | CD19+CD23+ cells/cells in Blood | LOINC | TRUE | % | 0.923 | 0 |
| 3010533 | CD16+CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.922 | 0 |
| 40762236 | CD19+CD38+ cells/cells in Blood | LOINC | TRUE | % | 0.921 | 0 |
| 3028595 | CD16-CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.920 | 0 |
| 3024830 | Lactate dehydrogenase 4/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.920 | 26,420 |
| 3005432 | CD16+CD56+ cells/cells in Specimen | LOINC | TRUE | % | 0.920 | 3,320 |
| 42529582 | MDA5 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.919 | 4,740 |
| 3019424 | CD4+CD45+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.917 | 0 |
| 3007858 | Lactate dehydrogenase 3/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.917 | 26,380 |
| 3025271 | CD3-CD16+CD56+ (Natural killer) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.916 | 105,780 |
| 3028167 | CD3+CD4+ (T4 helper) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.916 | 1,335,590 |
| 3040665 | CD19+CD103+ cells/cells in Blood | LOINC | TRUE | % | 0.915 | 0 |
| 3019082 | CD3+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.915 | 0 |
| 3024506 | CD3-CD7+cells/cells in Blood | LOINC | TRUE | % | 0.915 | 0 |
| 3029929 | CD19+CD43+ cells/cells in Blood | LOINC | TRUE | % | 0.915 | 0 |
| 3010226 | CD19+Kappa+ cells/cells in Blood | LOINC | TRUE | % | 0.914 | 7,310 |
| 1761654 | CD3 cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.914 | 0 |
| 3030157 | CD56+CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.913 | 0 |
| 3023919 | Lactate dehydrogenase 2/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.912 | 26,350 |
| 3020993 | Methylenedioxymethamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.912 | 113,380 |
| 3002148 | Methylenedioxymethamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.911 | 113,560 |
| 3038807 | Methylenedioxymethamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.910 | 7,380 |
| 3026757 | CD56 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.910 | 29,340 |
| 3035120 | CD16 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.910 | 7,450 |
| 1092118 | CD19 cells/Lymphocytes in Blood | LOINC | TRUE | % | 0.908 | 0 |
| 3011065 | CD19+Lambda+ cells/cells in Blood | LOINC | TRUE | % | 0.908 | 7,240 |
| 1091126 | MDA5 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.U/L | 0.908 | 0 |
| 3000713 | CD3+IL2R1+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.907 | 0 |
| 44816730 | CD34 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.906 | 8,440 |
| 3045389 | CD34 cells [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*6/L | 0.906 | 4,080 |
| 3018500 | CD3-CD16+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 37174054 | CD4/CD8 ratio in blood | SNOMED | TRUE |  | 0.905 | 0 |
| 3006245 | CD3-CD19+ cells/cells in Blood | LOINC | TRUE | % | 0.903 | 144,040 |
| 3002234 | CD8+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.903 | 3,720 |
| 3017295 | CD8+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.902 | 9,240 |
| 3026471 | CD8+CD11b+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 3006178 | CD8+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.898 | 0 |
| 40760513 | CD4+CD8+ cells/cells in Body fluid | LOINC | TRUE | % | 0.897 | 0 |
| 3035854 | CD4+CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.897 | 2,340 |
| 3034801 | CD8+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.897 | 15,560 |
| 3019203 | CD3+CD26+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.896 | 0 |
| 3016761 | CD8+CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.894 | 2,960 |
| 3003410 | CD8+CD28+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.894 | 0 |
| 40763883 | CD8-CD57+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.894 | 29,500 |
| 40762032 | CD34 cells [#/volume] in Body fluid | LOINC | TRUE | 10*6/L | 0.894 | 14,500 |
| 3035479 | CD8+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.893 | 0 |
| 3022312 | CD3+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.892 | 14,100 |
| 645265 | Methylenedioxymethamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 3965484 | CD3 cells [#/volume] in Blood from Donor | LOINC | TRUE | 10*6/L | 0.890 | 0 |
| 3005533 | CD34+DR+ cells/cells in Blood | LOINC | TRUE | % | 0.890 | 0 |
| 3035964 | CD8+CD38+ cells/cells in Blood | LOINC | TRUE | % | 0.889 | 9,310 |
| 3036482 | CD8+CD11b+ cells/cells in Blood | LOINC | TRUE | % | 0.887 | 0 |
| 3035506 | CD8+CD95+ cells/cells in Blood | LOINC | TRUE | % | 0.886 | 0 |
| 3026022 | CD4+HLA-DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.884 | 0 |
| 3047764 | CD33+CD34+ cells/cells in Blood | LOINC | TRUE | % | 0.883 | 0 |
| 40757349 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.883 | 1,059,540 |
| 40760512 | CD34 cells/cells in Bone marrow | LOINC | TRUE | % | 0.883 | 20,210 |
| 3014037 | CD3+CD4+ (T4 helper) cells/cells in Blood | LOINC | TRUE | % | 0.881 | 1,379,560 |
| 42870546 | LDLR gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.881 | 0 |
| 3035607 | CD8+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.881 | 0 |
| 3026340 | CD5+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.881 | 0 |
| 40763813 | Methylenedioxyethylamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.880 | 5,550 |
| 3042388 | CD3+CD4-CD8-CD45+ cells/cells in Blood | LOINC | TRUE | % | 0.879 | 2,010 |
| 3001728 | CD8+CD25+ cells/cells in Blood | LOINC | TRUE | % | 0.877 | 0 |
| 36203590 | CD3+CD8+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.876 | 0 |
| 3026696 | CD34 cells/cells in Specimen | LOINC | TRUE | % | 0.875 | 18,560 |
| 40763882 | CD8-CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.875 | 29,450 |
| 40762905 | Methylenedioxyethylamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.874 | 9,980 |
| 3031831 | CD138 cells/cells in Blood | LOINC | TRUE | % | 0.874 | 1,780 |
| 36204491 | CD8+CD45RA+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.873 | 0 |
| 3030044 | CD34 cells/cells in Blood from Blood product unit | LOINC | TRUE | % | 0.872 | 0 |
| 3035314 | CD8+CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.871 | 3,060 |
| 3035441 | CD4+HLA-DR+ cells/cells in Blood | LOINC | TRUE | % | 0.871 | 0 |
| 3045776 | CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.871 | 1,500 |
| 42528691 | MDA5 IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.871 | 0 |
| 21492329 | Cells.CD3+CD4+CD8+ (Double positive)/cells in Blood | LOINC | TRUE | % | 0.865 | 15,700 |
| 3006898 | Lactate dehydrogenase 1/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.863 | 39,460 |
| 3024672 | CD33 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.863 | 0 |
| 1633488 | Minimal residual disease | Cancer Modifier | TRUE |  | 0.862 | 0 |
| 3008270 | Lactate dehydrogenase 4/Lactate dehydrogenase.total in Urine by Electrophoresis | LOINC | TRUE | % | 0.861 | 0 |
| 1091713 | Lactate dehydrogenase 1/Lactate dehydrogenase.total in Urine | LOINC | TRUE | % | 0.861 | 0 |
| 1260067 | MDA5 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.860 | 0 |
| 3016307 | Lactate dehydrogenase 3/Lactate dehydrogenase.total in Urine by Electrophoresis | LOINC | TRUE | % | 0.860 | 0 |
| 40760533 | CD34 cells/cells in Body fluid | LOINC | TRUE | % | 0.859 | 15,050 |
| 3034458 | CD4+CD45RA+ cells/CD8 Cells [# Ratio] in Blood | LOINC | TRUE |  | 0.858 | 0 |
| 36203592 | CD3+CD4+CD45RO+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.858 | 0 |
| 3019342 | CD16-CD34+ cells/cells in Blood | LOINC | TRUE | % | 0.857 | 0 |
| 3025183 | CD4+CD25+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.854 | 6,570 |
| 3015475 | Lactate dehydrogenase 2/Lactate dehydrogenase.total in Urine by Electrophoresis | LOINC | TRUE | % | 0.854 | 0 |
| 40763512 | CD4+ CD26- Cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 3035166 | CD4+CD95+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 3036131 | CD4+CD95+ cells/cells in Blood | LOINC | TRUE | % | 0.852 | 0 |
| 3033993 | CD4+CD28+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 1176451 | LDLR gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.850 | 0 |
| 36032071 | CD34 cells [#] in Blood product unit | LOINC | TRUE | 10*6 | 0.850 | 0 |
| 3012481 | Lactate dehydrogenase 5/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.850 | 26,680 |
| 3031504 | CD7+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.848 | 0 |
| 36306115 | MDA5 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.845 | 11,590 |
| 1761320 | CD3+CD4+ (T4 helper) cells/cells in Blood mononuclear cells | LOINC | TRUE |  | 0.843 | 0 |
| 40762014 | CD4+CD45RO+ cells/CD3+CD4+ (T4 helper) cells [# Ratio] in Blood | LOINC | TRUE | % | 0.842 | 0 |
| 21494814 | CD8 cells/Lymphocytes in Specimen | LOINC | TRUE | % | 0.842 | 74,250 |
| 37173111 | CD34 positive count in blood | SNOMED | TRUE |  | 0.841 | 0 |
| 21494815 | CD4 cells/Lymphocytes in Specimen | LOINC | TRUE | % | 0.840 | 10,020 |
| 3011211 | CD41 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.839 | 0 |
| 3034660 | CD4+CD45RO+ cells/cells in Blood | LOINC | TRUE | % | 0.839 | 4,280 |
| 3023834 | CD24 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.839 | 0 |
| 3033713 | CD138 cells/cells in Body fluid | LOINC | TRUE | % | 0.839 | 0 |
| 3011715 | CD34 blasts/Blasts in Blood | LOINC | TRUE | % | 0.836 | 0 |
| 3000810 | CD4+CD25+ cells/cells in Blood | LOINC | TRUE | % | 0.834 | 0 |
| 3039118 | Lactate dehydrogenase 4/Lactate dehydrogenase.total in Pleural fluid by Electrophoresis | LOINC | TRUE | % | 0.834 | 0 |
| 3035242 | CD138 cells/cells in Tissue | LOINC | TRUE | % | 0.830 | 0 |
| 3042126 | Lactate dehydrogenase 2/Lactate dehydrogenase.total in Pleural fluid by Electrophoresis | LOINC | TRUE | % | 0.830 | 0 |
| 3042406 | Lactate dehydrogenase 3/Lactate dehydrogenase.total in Pleural fluid by Electrophoresis | LOINC | TRUE | % | 0.830 | 0 |
| 1470003 | CD3 cells [#/volume] in Hematopoietic progenitor cells from Blood product unit | LOINC | TRUE | 10*6/L | 0.829 | 0 |
| 37208810 | Lactate dehydrogenase 4 enzyme activity in serum | SNOMED | TRUE |  | 0.827 | 0 |
| 37208809 | Lactate dehydrogenase 3 enzyme activity in serum | SNOMED | TRUE |  | 0.827 | 0 |
| 3029722 | CD38+CD138+ cells/cells in Blood | LOINC | TRUE | % | 0.823 | 0 |
| 3032740 | LMNA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.820 | 0 |
| 3007449 | CD3+CD8+ (T8 suppressor) cells/cells in Blood | LOINC | TRUE | % | 0.819 | 1,055,440 |
| 3014859 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Body fluid | LOINC | TRUE |  | 0.818 | 0 |
| 37392800 | CD4/CD8 ratio | SNOMED | TRUE |  | 0.816 | 0 |
| 37208808 | Lactate dehydrogenase 2 enzyme activity in serum | SNOMED | TRUE |  | 0.815 | 0 |
| 3030715 | CD138 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.814 | 0 |
| 42870547 | LDLR gene deletion and duplication mutation analysis in Blood or Tissue by MLPA | LOINC | TRUE |  | 0.812 | 0 |
| 40758494 | CD138+Kappa+ Cells/cells in Blood | LOINC | TRUE | % | 0.811 | 0 |
| 3029733 | CD138 cells/cells in Specimen | LOINC | TRUE | % | 0.810 | 9,340 |
| 36032412 | CD3 cells [#] in Blood product unit | LOINC | TRUE | 10*6 | 0.808 | 0 |
| 3025124 | Lactate dehydrogenase 4 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.808 | 0 |
| 40763545 | LCA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.807 | 0 |
| 3041326 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Tissue | LOINC | TRUE |  | 0.806 | 0 |
| 3050912 | CILD2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.803 | 0 |
| 3010993 | CD3 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.803 | 5,610 |
| 645775 | Hypercholesterolemia multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.802 | 0 |
| 647458 | Viable cells.CD34 [#] in Blood product unit | LOINC | FALSE |  | 0.800 | 0 |
| 3002717 | M1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.799 | 0 |
| 3020073 | CD3+CD4+ (T4 helper) cells/CD3+CD8+ (T8 suppressor cells) cells [# Ratio] in Specimen | LOINC | TRUE |  | 0.798 | 71,700 |
| 3044610 | GLA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.797 | 0 |
| 3047843 | CD2+CD3+ cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.794 | 0 |
| 40763402 | Viable CD34 cells [#/volume] in Body fluid | LOINC | TRUE | 10*6/L | 0.793 | 5,960 |
| 21494283 | HSD17B4 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.791 | 3,480 |
| 3038894 | ABCD1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.787 | 0 |
| 36660486 | Leukocytes [#/volume] in Stem cell product | LOINC | TRUE | 10*9/L | 0.785 | 0 |
| 3965536 | Acute myeloid leukemia minimal residual disease in Bone marrow by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.784 | 0 |
| 46236971 | CD34 dose in hematopoietic progenitor cell transfusion [#/mass] per recipient body mass | LOINC | TRUE | 10*6/kg | 0.782 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.775 | 2,250 |
| 21493667 | Viable CD34 cells/CD34 cells in Hematopoietic progenitor cells from Blood product unit | LOINC | TRUE | % | 0.774 | 0 |
| 1091032 | Multiple myeloma minimal residual disease analysis [Presence] in Bone marrow by NAA with non-probe detection | LOINC | TRUE |  | 0.769 | 0 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.768 | 0 |
| 3012528 | Ribosomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.767 | 190,160 |
| 649098 | B-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.766 | 0 |
| 648479 | CLL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.766 | 0 |
| 3001694 | CD3+CD4+ (T4 helper) cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.762 | 38,810 |
| 3012292 | CD4+CD29+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.757 | 0 |
| 3038211 | CD3+CD8+ (T8 suppressor) cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.757 | 10,690 |
| 36306039 | CD3+CD8+CD28+HLA DR+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.752 | 0 |
| 645216 | T-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.752 | 0 |
| 4004235 | Carbohydrate deficient transferrin measurement | SNOMED | TRUE |  | 0.750 | 16,300 |
| 3965853 | B-Cell lymphoblastic leukemia monitoring minimal residual disease detection in Blood or Marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.748 | 0 |
| 3040026 | Transferrin.carbohydrate deficient panel - Serum or Plasma | LOINC | TRUE |  | 0.744 | 0 |
| 648549 | B-Cell lymphoblastic leukemia monitoring minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.738 | 0 |
| 1175924 | Transferrin.carbohydrate deficient and Apolipoprotein C-III panel - Serum or Plasma | LOINC | TRUE |  | 0.736 | 0 |
| 37020917 | Transferrin.carbohydrate deficient.disialo/Transferrin.total standardized per IFCC-RMP for CDT in Serum or Plasma | LOINC | TRUE | % | 0.736 | 0 |
| 648844 | B-ALL minimal residual disease detection in Blood by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.732 | 0 |
| 3017312 | HC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.729 | 2,600 |
| 3052708 | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.729 | 5,860 |
| 3003031 | Transferrin.carbohydrate deficient.disialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.727 | 10,830 |
| 3034154 | Transferrin.carbohydrate deficient.trisialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.721 | 0 |
| 3034238 | Transferrin.carbohydrate deficient.disialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.721 | 5,460 |
| 3032340 | Malignant cells/Leukocytes in Blood | LOINC | TRUE | % | 0.717 | 0 |
| 3005268 | Transferrin.carbohydrate deficient [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.715 | 17,440 |
| 3038215 | Transferrin.carbohydrate deficient.tetrasialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.714 | 0 |
| 40763629 | HC gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.709 | 7,310 |
| 3014662 | BRCA2 gene c.6174delT [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.708 | 0 |
| 3017425 | TCRD gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.701 | 0 |
| 3017962 | TCRG gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.699 | 7,120 |
| 46236485 | PCDH15 gene c.733C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.697 | 0 |
| 46235518 | HTR2C gene c.-759C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.695 | 0 |
| 46235516 | HTR2C gene c.796G>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.691 | 0 |
| 3035480 | NSD1 gene deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.691 | 0 |
| 3036413 | Transferrin.carbohydrate deficient.asialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.690 | 1,040 |
| 3043266 | Transferrin.carbohydrate deficient.asialo/Transferrin.carbohydrate deficient.disialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.689 | 0 |
| 3013727 | Leukocytes other/Leukocytes in Blood | LOINC | TRUE | % | 0.686 | 75,710 |
| 3028861 | Malignant cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.685 | 0 |
| 40758562 | Immature cells/Leukocytes in Blood | LOINC | TRUE | % | 0.673 | 7,261,480 |
| 40770966 | Leukocytes.disintegrated/Leukocytes in Blood | LOINC | TRUE | % | 0.672 | 0 |
| 3025159 | Blasts/Leukocytes in Blood | LOINC | TRUE | % | 0.667 | 7,261,480 |
| 3004649 | Leukocytes other/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.666 | 236,770 |
| 3040925 | Mesothelial cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.663 | 0 |
| 3045253 | Malignant cells/cells in Bone marrow | LOINC | TRUE | % | 0.663 | 0 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.663 | 7,261,480 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.662 | 8,706,620 |
| 44786698 | BCR-ABL1 p210 Major Molecular Response (MMR) [Presence] in Blood or Tissue by Molecular genetics method --post treatment | LOINC | TRUE |  | 0.656 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1258 | -mda5 |  |  | 874 | 765 | 100% | name | 100 |  |  |  |  |  |  |  |  | MDA5 Ab [Presence] in Serum |
| 1259 | b-cd16/56 | e9/l | e9/l | 2606 | 1297 | 96% | name+unit+values | 0.65 | [0.06, 0.09, 0.12, 0.15, 0.18, 0.22, 0.26, 0.33, 0.44] | AF[0.07,0.56] AM[0.07,0.56] MM[0.07,0.56] | A[455] |  |  |  | Blood |  | CD16+CD56+ cells [#/volume] in Blood |
| 1260 | b-cd16/56 |  |  | 108 | 95 | 4% | name | 88.89 |  | AF[0.07,0.56] AM[0.07,0.56] |  |  |  |  | Blood |  | CD16+CD56+ cells [#/volume] in Blood |
| 1261 | b-cd16/cd56 | e9/l | e9/l | 427 | 295 | 93% | name+unit+values | 0 | [0.09, 0.11, 0.15, 0.17, 0.21, 0.24, 0.29, 0.36, 0.43] | AF[0.11,0.68] AM[0.11,0.68] | N[135];A[64];L[18] |  |  |  | Blood |  | CD16+CD56+ cells [#/volume] in Blood |
| 1262 | b-cd3 | e6/l | e6/l | 3908 | 1264 | 55% | name+unit+values | 0.03 | [325, 521, 700, 895, 1104, 1348, 1599, 1885, 2337] | AF[690,2540] AM[690,2540] | A[1500] |  |  |  | Blood |  | CD3+ cells [#/volume] in Blood |
| 1263 | b-cd3 | e9/l | e9/l | 3032 | 1465 | 42% | name+unit+values | 0.56 | [0.33, 0.46, 0.58, 0.7, 0.85, 1.04, 1.29, 1.56, 1.96] | AF[0.86,2.25] AM[0.86,2.25] MF[0.86,2.25] MM[0.86,2.25] | N[65];A[1617];L[47] |  |  |  | Blood |  | CD3+ cells [#/volume] in Blood |
| 1264 | b-cd3 |  |  | 220 | 182 | 3% | name | 76.36 |  | AF[0.86,2.25] AM[0.86,2.25] | A[29] |  |  |  | Blood |  | CD3+ cells [#/volume] in Blood |
| 1265 | b-cd34 | e6/l | e6/l | 193 | 118 | 88% | name+unit+values | 0 | [5.5, 13.8, 19.7, 29.4, 37.5, 50, 64.5, 92.9, 156.8] |  |  |  |  |  | Blood |  | CD34+ cells [#/volume] in Blood |
| 1266 | b-cd4 | e6/l | e6/l | 3909 | 1264 | 55% | name+unit+values | 0 | [134, 214, 283, 383, 505, 648, 821, 1042, 1332] | AF[410,1590] AM[410,1590] | A[1909] |  |  |  | Blood |  | CD4+ cells [#/volume] in Blood |
| 1267 | b-cd4 | e9/l | e9/l | 3034 | 1466 | 43% | name+unit+values | 0.56 | [0.15, 0.2, 0.26, 0.33, 0.41, 0.51, 0.63, 0.81, 1.08] | AF[0.52,1.47] AM[0.52,1.47] MF[0.52,1.47] MM[0.52,1.47] | N[57];A[1806];L[52] |  |  |  | Blood |  | CD4+ cells [#/volume] in Blood |
| 1268 | b-cd4 |  |  | 188 | 158 | 3% | name | 72.34 |  | AF[0.52,1.47] AM[0.52,1.47] | A[30] |  |  |  | Blood |  | CD4+ cells [#/volume] in Blood |
| 1269 | b-cd8 | e6/l | e6/l | 3908 | 1264 | 55% | name+unit+values | 0 | [118, 200, 277, 352, 433, 544, 672, 850, 1213] | AF[190,1140] AM[190,1140] | A[1139] |  |  |  | Blood |  | CD8+ cells [#/volume] in Blood |
| 1270 | b-cd8 | e9/l | e9/l | 3034 | 1466 | 43% | name+unit+values | 0.56 | [0.11, 0.16, 0.23, 0.29, 0.36, 0.46, 0.57, 0.73, 1.01] | AF[0.21,0.92] AM[0.21,0.92] MF[0.21,0.92] MM[0.21,0.92] | N[126];A[1050];L[16];H[7] |  |  |  | Blood |  | CD8+ cells [#/volume] in Blood |
| 1271 | b-cd8 |  |  | 188 | 158 | 3% | name | 72.34 |  | AF[0.21,0.92] AM[0.21,0.92] | A[24] |  |  |  | Blood |  | CD8+ cells [#/volume] in Blood |
| 1272 | b-ldlre-4 |  |  | 136 | 133 | 72% | name | 100 |  |  | N[7] |  |  |  | Blood |  | LDLR gene targeted mutation analysis in Blood by Molecular genetics method |
| 1273 | b-t-cd3 | e6/l | e6/l | 1195 | 616 | 28% | name+unit+values | 0 | [368, 548, 733, 932, 1096, 1271, 1486, 1753, 2255] | AF[742,2750] AM[742,2750] MM[742,2750] | A[422] |  |  |  | Blood |  | CD3+ cells [#/volume] in Blood |
| 1274 | b-t-cd3 | e9/l | e9/l | 2800 | 1226 | 65% | name+unit+values | 0.07 | [0.43, 0.68, 0.87, 1.06, 1.26, 1.47, 1.71, 2.04, 2.61] | AF[0.7,2.1] | N[750];A[377];L[122];H[63] |  |  |  | Blood |  | CD3+ cells [#/volume] in Blood |
| 1275 | b-t-cd3 |  |  | 304 | 232 | 7% | name | 82.24 |  | AF[742,2750] AM[742,2750] | N[8];A[50] |  |  |  | Blood |  | CD3+ cells [#/volume] in Blood |
| 1276 | bm-cd138ex |  |  | 345 | 194 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | CD138+ cells in Bone marrow |
| 1277 | bm-mrd-all |  |  | 432 | 61 | 100% | name | 100 |  |  | N[119] |  |  |  | Bone marrow |  | Minimal residual disease [Presence] in Bone marrow |
| 1278 | bm-mrd-vs |  |  | 666 | 185 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Minimal residual disease [Presence] in Bone marrow by Flow cytometry |
| 1279 | cd4 | % | % | 1036 | 473 | 34% | name+unit+values | 0 | [17, 21, 25, 31, 38, 44, 49, 54, 61] |  |  |  |  |  |  |  | CD4+ cells/100 cells in Blood |
| 1280 | cd4 | %/lymf | %/lymf | 1920 | 761 | 62% | name+unit+values | 0 | [14, 19, 25, 30, 35, 41, 46, 51, 58] |  | A[136] |  |  |  |  |  | CD4+ cells/Lymphocytes in Blood |
| 1281 | cd4 |  |  | 132 | 103 | 4% | name | 67.42 |  |  |  |  |  |  |  |  | CD4+ cells in Blood |
| 1282 | gt-cdt-ind |  |  | 8713 | 4738 | 100% | name+values | 5.35 | [2.7, 3, 3.3, 3.5, 3.8, 4, 4.3, 4.7, 5.3] | AF[,3.5] AM[,4] | N[63];A[3195];H[682] |  |  |  |  | Index | Gamma glutamyl transferase and Carbohydrate deficient transferrin index in Serum or Plasma |
| 1283 | l-cd34 | % | % | 500 | 311 | 92% | name+unit+values | 0 | [0.05, 0.08, 0.1, 0.13, 0.17, 0.2, 0.26, 0.32, 0.65] |  | N[181] |  |  |  | Leukocyte |  | CD34+ cells/100 leukocytes in Blood |
| 1284 | l-mdx | % | % | 127 | 120 | 100% | name+unit+values | 0 | [4.3, 6, 7, 8, 9, 10, 11, 12, 15] |  | H[14] |  |  |  | Leukocyte |  | Mdx/100 leukocytes in Blood |
| 1285 | la-cd34 | e6/kg | e6/kg | 156 | 72 | 27% | name+unit+values | 0 | [0.6, 0.9, 1.2, 1.4, 1.7, 2.1, 2.5, 3.4, 4.9] |  |  |  |  |  |  |  | CD34+ cells [#/mass] in Leukapheresis product |
| 1286 | la-cd34 | e9/l | e9/l | 412 | 304 | 73% | name+unit+values | 0 | [0.352, 0.494, 0.662, 0.816, 1.025, 1.258, 1.498, 2.03, 2.978] |  | N[148] |  |  |  |  |  | CD34+ cells [#/volume] in Leukapheresis product |
| 1287 | la-cd34-ks |  |  | 414 | 305 | 100% | name | 100 |  |  | N[148] |  |  |  |  |  | CD34+ cells [#] in Leukapheresis product |
| 1288 | la-cd34-os | % | % | 412 | 304 | 100% | name+unit+values | 0 | [0.22, 0.3, 0.39, 0.49, 0.59, 0.7, 0.87, 1.17, 1.75] |  | N[148] |  |  |  |  |  | CD34+ cells/100 leukocytes in Leukapheresis product |
| 1289 | la-t-cd3 | e9/l | e9/l | 167 | 135 | 100% | name+unit+values | 0 | [27.67, 34.96, 38.43, 42.18, 45.58, 48.74, 51.18, 56.11, 60.55] |  | N[68] |  |  |  |  |  | CD3+ cells [#/volume] in Leukapheresis product |
| 1290 | la-t-cd4 | e9/l | e9/l | 167 | 135 | 100% | name+unit+values | 0 | [15.35, 18.56, 20.97, 23.41, 26.15, 28.6, 30.72, 33.81, 37.07] |  | N[68] |  |  | Lymfosyytit, T-auttajasolujen osuus |  |  | CD4+ cells [#/volume] in Leukapheresis product |
| 1291 | la-t-cd8 | e9/l | e9/l | 167 | 135 | 100% | name+unit+values | 0 | [10.77, 13.29, 14.59, 15.5, 16.78, 17.92, 19.4, 22.17, 25.95] |  | N[68] |  |  | Lymfosyytit, T-estäjäsolujen osuus |  |  | CD8+ cells [#/volume] in Leukapheresis product |
| 1292 | ly-cd16/56 | % | % | 3462 | 1700 | 97% | name+unit+values | 0.49 | [5, 8, 10, 12, 15, 18, 22, 26, 33] | AF[4,27] AM[4,27] MM[4,27] | A[788] |  |  |  | Lymphocyte |  | CD16+CD56+ cells/100 cells in Blood |
| 1293 | ly-cd16/56 |  |  | 107 | 94 | 3% | name | 91.59 |  | AF[4,27] AM[4,27] |  |  |  |  | Lymphocyte |  | CD16+CD56+ cells/100 cells in Blood |
| 1294 | ly-cd16/cd56 | % | % | 426 | 295 | 93% | name+unit+values | 0 | [5, 8, 10, 13, 15, 18, 21, 27, 36] | AF[5,30] AM[5,30] | N[128];A[78];L[7];H[17] |  |  |  | Lymphocyte |  | CD16+CD56+ cells/100 cells in Blood |
| 1295 | ly-cd19-b | % | % | 2656 | 1269 | 99% | name+unit+values | 0 | [0, 0, 1, 4, 7, 10, 13, 17, 25] |  | N[714];A[220];L[504];H[36] |  |  |  | Lymphocyte |  | CD19+ cells/100 cells in Blood |
| 1296 | ly-cd3 | % | % | 3890 | 1869 | 97% | name+unit+values | 0.44 | [52, 61, 67, 71, 75, 79, 82, 85, 90] | AF[58,84] AM[58,84] MF[58,84] MM[58,84] | N[102];A[1441];L[16];H[26] |  |  |  | Lymphocyte |  | CD3+ cells/100 cells in Blood |
| 1297 | ly-cd3 |  |  | 138 | 118 | 3% | name | 93.48 |  | AF[58,84] AM[58,84] |  |  |  |  | Lymphocyte |  | CD3+ cells/100 cells in Blood |
| 1298 | ly-cd4 | % | % | 3890 | 1869 | 97% | name+unit+values | 0.44 | [16, 23, 28, 33, 37, 42, 47, 52, 59] | AF[34,65] AM[34,65] MF[34,65] MM[34,65] | N[101];A[1700];L[29] |  |  |  | Lymphocyte |  | CD4+ cells/100 cells in Blood |
| 1299 | ly-cd4 |  |  | 138 | 118 | 3% | name | 93.48 |  | AF[34,65] AM[34,65] |  |  |  |  | Lymphocyte |  | CD4+ cells/100 cells in Blood |
| 1300 | ly-cd4+cd8+ |  |  | 188 | 156 | 100% | name | 100 |  |  |  |  |  |  | Lymphocyte |  | CD4+CD8+ cells/100 cells in Blood |
| 1301 | ly-cd4-8- | % | % | 207 | 119 | 73% | name+unit+values | 8.21 | [7, 8, 8, 9, 10, 11, 12, 14, 16] |  | A[189] |  |  |  | Lymphocyte |  | CD4-CD8- cells/100 cells in Blood |
| 1302 | ly-cd4-cd8- |  |  | 171 | 144 | 84% | name | 100 |  |  |  |  |  |  | Lymphocyte |  | CD4-CD8- cells/100 cells in Blood |
| 1303 | ly-cd4-t | % | % | 4823 | 2126 | 97% | name+unit+values | 0.06 | [15.2, 21.9, 27.3, 31.5, 35.6, 39.3, 43.4, 48.4, 54.8] | AF[33,58] AM[33,58] | N[1251];A[1106];L[742];H[150] |  |  |  | Lymphocyte |  | CD4+ cells/100 cells in Blood |
| 1304 | ly-cd4-t |  |  | 171 | 151 | 3% | name+values | 23.39 | [17.6, 21.9, 24.8, 29.1, 33.5, 38.6, 41.6, 47.1, 52.2] | AF[33,58] AM[33,58] | N[21];A[55] |  |  |  | Lymphocyte |  | CD4+ cells/100 cells in Blood |
| 1305 | ly-cd4/cd8suhde |  |  | 458 | 303 | 100% | name+values | 6.77 | [0.45, 0.68, 0.9, 1.12, 1.41, 1.73, 2.1, 2.45, 3.69] |  | N[109];A[118];L[22];H[7] |  |  |  | Lymphocyte |  | CD4+ cells/CD8+ cells [Ratio] in Blood |
| 1306 | ly-cd8 | % | % | 3889 | 1869 | 97% | name+unit+values | 0.44 | [14, 19, 23, 26, 30, 35, 40, 47, 56] | AF[13,38] AM[13,38] MF[13,38] MM[13,38] | N[117];A[1436];H[30] |  |  |  | Lymphocyte |  | CD8+ cells/100 cells in Blood |
| 1307 | ly-cd8 |  |  | 138 | 118 | 3% | name | 93.48 |  | AF[13,38] AM[13,38] |  |  |  |  | Lymphocyte |  | CD8+ cells/100 cells in Blood |
| 1308 | ly-t-cd3 | % | % | 4056 | 1868 | 94% | name+unit+values | 0 | [56, 65, 70, 74, 78, 81, 84, 88, 92] | AF[56,86] AM[56,86] MM[56,86] | N[746];A[804];L[36];H[149] |  |  |  | Lymphocyte |  | CD3+ cells/100 cells in Blood |
| 1309 | ly-t-cd3 |  |  | 264 | 199 | 6% | name | 100 |  | AF[56,86] AM[56,86] | N[9];A[72] |  |  |  | Lymphocyte |  | CD3+ cells/100 cells in Blood |
| 1310 | ly-t-cd4. | % | % | 1461 | 513 | 98% | name+unit+values | 0 | [19, 26, 33, 37, 41, 46, 51, 56, 63] | AF[28,57] AM[28,57] | A[537];L[42];H[8] |  |  |  | Lymphocyte |  | CD4+ cells/100 cells in Blood |
| 1311 | ly-t-cd4/8 | ratio | ratio | 1838 | 797 | 89% | name+unit+values | 0 | [0.5, 0.8, 1.1, 1.3, 1.5, 1.8, 2.1, 2.6, 3.6] | AF[0.6,2.8] AM[0.6,2.8] MM[0.6,2.8] | A[518];L[13] |  |  |  | Lymphocyte |  | CD4+ cells/CD8+ cells [Ratio] in Blood |
| 1312 | ly-t-cd4/8 |  |  | 224 | 162 | 11% | name | 100 |  | AF[0.6,2.8] AM[0.6,2.8] | A[61] |  |  |  | Lymphocyte |  | CD4+ cells/CD8+ cells [Ratio] in Blood |
| 1313 | ly-tcd4/8. |  |  | 2287 | 1113 | 100% | name+values | 0.79 | [0.5, 0.7, 0.9, 1.2, 1.4, 1.6, 1.9, 2.4, 3.2] |  | N[751];A[328];L[123];H[58] |  |  |  | Lymphocyte |  | CD4+ cells/CD8+ cells [Ratio] in Blood |
| 1314 | ly-tt-cd8 | % | % | 1219 | 630 | 100% | name+unit+values | 0 | [13, 18, 21, 24, 28, 31, 36, 43, 53] |  | A[218] |  |  |  | Lymphocyte |  | CD8+ cells/100 cells in Blood |
| 1315 | mda5 |  |  | 1433 | 1286 | 100% | name | 100 |  |  | N[26] | NEG 91% |  |  |  |  | MDA5 Ab [Presence] in Serum |
| 1316 | mdma |  |  | 253 | 72 | 100% | name | 100 |  |  |  | NEG 93% |  |  |  |  | Methylenedioxymethamphetamine [Presence] in Urine |
| 1317 | s-gt-cdt |  |  | 2806 | 1288 | 100% | name+values | 3.31 | [2.6, 2.9, 3, 3.2, 3.4, 3.7, 4, 4.3, 4.8] |  | A[649] |  |  |  | Serum |  | Gamma glutamyl transferase and Carbohydrate deficient transferrin index in Serum |
| 1318 | s-ld-2 | % | % | 200 | 192 | 92% | name+unit+values | 1 | [31.2, 33, 34, 35.1, 36.5, 37.5, 38.6, 39.5, 41.4] | AF[29,42] AM[29,42] | N[33];A[18] |  |  |  | Serum |  | Lactate dehydrogenase 2/Lactate dehydrogenase.total in Serum |
| 1319 | s-ld-3 | % | % | 198 | 190 | 91% | name+unit+values | 1.01 | [16.7, 18.6, 20, 20.8, 21.5, 22.4, 23.4, 24.4, 25.8] | AF[17,26] AM[17,26] | N[25];A[28];H[7] |  |  |  | Serum |  | Lactate dehydrogenase 3/Lactate dehydrogenase.total in Serum |
| 1320 | s-ld-4 | % | % | 195 | 189 | 91% | name+unit+values | 1.03 | [5.6, 6.8, 7.4, 8.1, 8.5, 9.3, 10, 10.9, 12.2] | AF[6,12] AM[6,12] | N[29];A[33];H[6] |  |  |  | Serum |  | Lactate dehydrogenase 4/Lactate dehydrogenase.total in Serum |
| 1321 | s-mda5-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] | NEG 99% |  |  | Serum | Qualitative test (also semi-quantitative) | MDA5 Ab [Presence] in Serum |
| 1322 | so-t-cd3 | % | % | 167 | 135 | 100% | name+unit+values | 0 | [17.2, 20, 21.9, 23.5, 24.8, 27.5, 29.2, 32.4, 48.5] |  | N[68] |  |  |  |  |  | CD3+ cells/100 leukocytes in Blood |
| 1323 | so-t-cd4 | % | % | 167 | 135 | 100% | name+unit+values | 0 | [9.4, 11.1, 12.3, 13.3, 14.7, 16, 17.2, 19.5, 23.2] |  | N[68] |  |  | Lymfosyytit, T-auttajasolujen osuus |  |  | CD4+ cells/100 leukocytes in Blood |
| 1324 | so-t-cd8 | % | % | 167 | 135 | 100% | name+unit+values | 0 | [6.1, 7, 7.9, 8.5, 9.6, 10.6, 12.1, 13.9, 19.9] |  | N[68] |  |  | Lymfosyytit, T-estäjäsolujen osuus |  |  | CD8+ cells/100 leukocytes in Blood |
| 1325 | ts-hrd-d |  |  | 137 | 126 | 100% | name | 100 |  |  | N[88] |  |  |  | Tissue | DNA test | Homologous recombination deficiency [Presence] in Tissue by Molecular genetics method |

