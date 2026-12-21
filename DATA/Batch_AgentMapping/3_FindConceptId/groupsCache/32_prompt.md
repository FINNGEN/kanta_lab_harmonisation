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
Here is group 32.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3025817 | Bicarbonate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 1.000 | 275,350 |
| 1761323 | Chloride [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3021513 | Carbon dioxide [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 278,560 |
| 3038071 | Oxygen [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 416,130 |
| 3023081 | Carboxyhemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 1,158,940 |
| 3034030 | Carboxyhemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 1.000 | 11,410 |
| 3031282 | Methemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 1.000 | 2,840 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 1.000 | 545,330 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 1.000 | 156,950 |
| 3002719 | Hemoglobin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 2,338,500 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 11,072,790 |
| 3049862 | Hemoglobin pattern [Interpretation] in Blood by HPLC | LOINC | TRUE |  | 1.000 | 5,330 |
| 3027974 | Hepatitis B virus e Ag [Presence] in Serum | LOINC | TRUE |  | 1.000 | 238,660 |
| 3007930 | Methemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 785,300 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 1.000 | 409,190 |
| 3013945 | Hepatitis B virus e Ab [Presence] in Serum | LOINC | TRUE |  | 0.966 | 184,960 |
| 3038575 | Hepatitis B virus e Ag [Presence] in Specimen | LOINC | TRUE |  | 0.950 | 11,740 |
| 3022023 | Deoxyhemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 0.949 | 0 |
| 3023378 | Hepatitis B virus e Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.947 | 249,570 |
| 3028653 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.946 | 4,826,990 |
| 3012471 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.945 | 8,500,280 |
| 3016251 | Hemoglobin.gastrointestinal [Presence] in Stool | LOINC | TRUE |  | 0.945 | 11,360,700 |
| 3025412 | Methemoglobin/Hemoglobin.total in Red Blood Cells | LOINC | TRUE | % | 0.945 | 0 |
| 3006538 | Bicarbonate [Moles/volume] standard in Mixed venous blood | LOINC | TRUE | mmol/L | 0.940 | 0 |
| 3019108 | Free Hemoglobin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.940 | 0 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.939 | 45,060 |
| 3006217 | Methemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.936 | 4,375,210 |
| 3032260 | Hemoglobin pattern [Interpretation] in Blood by HPLC Narrative | LOINC | TRUE |  | 0.930 | 8,860 |
| 3023001 | Base excess in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.929 | 275,340 |
| 3024317 | Carboxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.929 | 4,530 |
| 3024889 | Methemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.928 | 331,590 |
| 21492860 | Hemoglobin.gastrointestinal [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.926 | 3,160 |
| 46234929 | Hepatitis B virus e Ag [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.924 | 0 |
| 3021447 | Carbon dioxide [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.921 | 1,584,440 |
| 3011724 | Hepatitis B virus e Ag [Presence] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE |  | 0.921 | 109,990 |
| 3040941 | Hepatitis B virus e IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.919 | 0 |
| 1092194 | Hemoglobin [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.919 | 0 |
| 3010517 | Carboxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.918 | 328,480 |
| 46235391 | Hemoglobin [Mass/volume] in Mixed venous blood by Oximetry | LOINC | TRUE | g/L | 0.917 | 0 |
| 3025543 | Methemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.916 | 4,740 |
| 646410 | Hepatitis B virus e Ag [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 1092073 | Hemoglobin.gastrointestinal.lower [Presence] in Stool | LOINC | TRUE |  | 0.911 | 0 |
| 3041682 | Base deficit in Mixed venous blood | LOINC | TRUE | mmol/L | 0.911 | 0 |
| 42869635 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.910 | 0 |
| 1616989 | Carbon dioxide [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.910 | 0 |
| 1091111 | Hemoglobin [Mass/volume] in Mixed venous blood by calculation | LOINC | TRUE | g/L | 0.910 | 0 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.908 | 4,788,950 |
| 3010329 | Base excess standard in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.908 | 0 |
| 3036806 | Hepatitis B virus e Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.907 | 201,370 |
| 42869640 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE |  | 0.905 | 0 |
| 3015697 | Hemoglobin pattern [Interpretation] in Blood | LOINC | TRUE |  | 0.905 | 385,130 |
| 3028755 | Hepatitis B virus e Ag [Titer] in Serum | LOINC | TRUE | 1 | 0.903 | 2,810 |
| 1616317 | Hemoglobin [Mass/volume] in Capillary blood by Oximetry | LOINC | TRUE | g/L | 0.903 | 0 |
| 1616670 | Carboxyhemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.902 | 0 |
| 649018 | Hemoglobin [Measurement] in Mixed venous blood | LOINC | FALSE |  | 0.901 | 0 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.899 | 39,235,080 |
| 37208988 | Haemoglobin presence in urine | SNOMED | TRUE |  | 0.898 | 0 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.898 | 3,880,820 |
| 1616557 | Methemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.897 | 0 |
| 1616654 | Oxygen [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.896 | 0 |
| 42869592 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE |  | 0.896 | 0 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.892 | 1,240,060 |
| 3053000 | Hemoglobin pattern [Interpretation] in Blood by Electrophoresis | LOINC | TRUE |  | 0.892 | 11,110 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.890 | 83,500 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 40761014 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay --1st specimen | LOINC | TRUE |  | 0.885 | 1,413,640 |
| 36305056 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.885 | 0 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.883 | 1,537,530 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.882 | 55,160 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.881 | 622,250 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 42869645 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.879 | 0 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.879 | 754,820 |
| 40761554 | Hemoglobin.gastrointestinal.lower [Mass/volume] in Stool by Immunoassay | LOINC | TRUE | ug/L | 0.878 | 389,550 |
| 1616794 | Bicarbonate [Moles/volume] in Central venous blood | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3024098 | Hemoglobin.gastrointestinal [Presence] in Stool --1st specimen | LOINC | TRUE |  | 0.877 | 7,808,600 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.875 | 0 |
| 42869638 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE | % | 0.874 | 0 |
| 3030267 | Hemoglobin [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.871 | 604,640 |
| 40759063 | Methemoglobin/Hemoglobin.total in Cord blood | LOINC | TRUE | % | 0.871 | 0 |
| 646927 | Hemoglobin [Measurement] in Stool from gastrointestinal | LOINC | FALSE |  | 0.870 | 0 |
| 21491353 | Hemoglobin pattern [Interpretation] in Blood by Capillary electrophoresis (CE) | LOINC | TRUE |  | 0.869 | 13,530 |
| 40766250 | Carboxyhemoglobin/Hemoglobin.total in Arterial cord blood | LOINC | TRUE | % | 0.869 | 0 |
| 3005872 | Hemoglobin [Presence] in Blood | LOINC | TRUE |  | 0.867 | 143,870 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.867 | 0 |
| 3033173 | Hemoglobin [Presence] in Specimen | LOINC | TRUE |  | 0.862 | 153,620 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 40759611 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay --2nd specimen | LOINC | TRUE |  | 0.861 | 135,490 |
| 3023024 | Carbon dioxide [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.859 | 1,363,370 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3007696 | Carbon dioxide [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.858 | 149,390 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 42869643 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Capillary blood | LOINC | TRUE |  | 0.858 | 0 |
| 3028134 | Hemoglobin.gastrointestinal [Presence] in Stool --5th specimen | LOINC | TRUE |  | 0.857 | 0 |
| 42869636 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Capillary blood | LOINC | TRUE | % | 0.855 | 0 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.855 | 0 |
| 3005720 | Hemoglobin.gastrointestinal [Presence] in Stool --6th specimen | LOINC | TRUE |  | 0.854 | 0 |
| 3029306 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.854 | 85,140 |
| 43055556 | Base excess.100% oxygenated [Moles/volume] standard in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.854 | 0 |
| 40759612 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay --3rd specimen | LOINC | TRUE |  | 0.852 | 135,560 |
| 1617100 | Bicarbonate [Moles/volume] standard in Central venous blood | LOINC | TRUE | mmol/L | 0.852 | 0 |
| 3028874 | Hemoglobin [Presence] in Body fluid | LOINC | TRUE |  | 0.852 | 0 |
| 40766251 | Carboxyhemoglobin/Hemoglobin.total in Venous cord blood | LOINC | TRUE | % | 0.851 | 0 |
| 3011473 | Hemoglobin.gastrointestinal [Presence] in Stool --3rd specimen | LOINC | TRUE |  | 0.851 | 5,801,040 |
| 3013290 | Carbon dioxide [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 0.851 | 14,704,950 |
| 3018465 | Oxygen saturation in Mixed venous blood | LOINC | TRUE |  | 0.850 | 2,218,670 |
| 3024622 | Hemoglobin.gastrointestinal [Presence] in Stool --2nd specimen | LOINC | TRUE |  | 0.849 | 5,044,910 |
| 3007628 | Bicarbonate [Moles/volume] standard in Venous blood | LOINC | TRUE | mmol/L | 0.847 | 1,034,110 |
| 3041392 | Hydrogen ion [Moles/volume] in Mixed venous blood | LOINC | TRUE | nmol/L | 0.846 | 0 |
| 3017333 | Oxygen [Partial pressure] saturation adjusted to 0.5 in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.846 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.844 | 1,178,870 |
| 3032663 | Fractional oxyhemoglobin in Mixed venous blood | LOINC | TRUE | % | 0.843 | 97,900 |
| 3027946 | Carbon dioxide [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.843 | 30,284,470 |
| 3053287 | Hemoglobin pattern [Interpretation] in Blood Narrative | LOINC | TRUE |  | 0.842 | 0 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.841 | 24,690 |
| 3034037 | Hematocrit [Volume Fraction] of Mixed venous blood by calculation | LOINC | TRUE | % | 0.837 | 2,510 |
| 42869634 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.837 | 0 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.835 | 0 |
| 1092148 | Glucose [Mass/volume] in Mixed venous blood | LOINC | TRUE | mg/L | 0.834 | 0 |
| 1617410 | Deoxyhemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.834 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.833 | 534,400 |
| 1616922 | Base excess in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.832 | 0 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.831 | 6,720,790 |
| 3018650 | Bicarbonate [Moles/volume] in Venous cord blood | LOINC | TRUE | mmol/L | 0.831 | 105,290 |
| 4133773 | Serum C1 esterase inhibitor antigen level | SNOMED | TRUE |  | 0.830 | 4,670 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.829 | 78,560 |
| 21490848 | Carbon dioxide [Partial pressure] in Pulmonary artery | LOINC | TRUE |  | 0.828 | 0 |
| 3026677 | Oxygen [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.827 | 117,690 |
| 3014482 | Hemoglobin pattern [Interpretation] in Blood by Electrophoresis Narrative | LOINC | TRUE |  | 0.826 | 122,430 |
| 3006278 | Deoxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.826 | 81,480 |
| 42869601 | Oxygen saturation [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.817 | 0 |
| 3049192 | Hemoglobin pattern [Interpretation] in Blood by Electrophesis citrate agar | LOINC | TRUE |  | 0.816 | 1,750 |
| 3028626 | Oxygen [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.816 | 682,270 |
| 3024004 | Hemopexin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.814 | 0 |
| 3011066 | Myoglobin [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.813 | 42,840 |
| 40492414 | Measurement of blood gases in mixed venous blood specimen | SNOMED | TRUE |  | 0.810 | 225,280 |
| 3030512 | Hemoglobin pattern [Interpretation] in Blood by Electrophoresis acid (pH 6.0) | LOINC | TRUE |  | 0.810 | 0 |
| 3031579 | Sodium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.808 | 229,070 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.807 | 0 |
| 3011470 | Myoglobin [Presence] in Urine | LOINC | TRUE |  | 0.806 | 6,480 |
| 3030238 | pH of Mixed venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.806 | 84,960 |
| 3041041 | Hemoglobin [Mass/volume] in Cord blood | LOINC | TRUE | g/L | 0.802 | 2,080 |
| 4289993 | C-1q esterase inhibitor assay | SNOMED | TRUE |  | 0.801 | 0 |
| 3031219 | Potassium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.801 | 228,640 |
| 3022670 | pH of Venous cord blood | LOINC | TRUE | [pH] | 0.799 | 114,270 |
| 1617420 | DNA mismatch repair in Cancer specimen by Immune stain Narrative | LOINC | TRUE |  | 0.784 | 0 |
| 3004979 | Hemoglobin pattern [Interpretation] in Blood by Electrophesis citrate agar Narrative | LOINC | TRUE |  | 0.784 | 9,980 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.783 | 207,270 |
| 44806428 | pH of umbilical cord venous blood | SNOMED | TRUE |  | 0.781 | 0 |
| 4018600 | Complement C1 esterase inhibitor, total measurement | SNOMED | TRUE |  | 0.778 | 0 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.777 | 0 |
| 36031181 | DNA mismatch repair protein Msh3 [Presence] in Cancer specimen by Immune stain | LOINC | TRUE |  | 0.763 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.761 | 682,320 |
| 36031552 | DNA mismatch repair protein Mlh3 [Presence] in Cancer specimen by Immune stain | LOINC | TRUE |  | 0.760 | 0 |
| 4041972 | Complement C1 esterase inhibitor antibody measurement | SNOMED | TRUE |  | 0.759 | 0 |
| 4133683 | Serum C1-esterase activity | SNOMED | TRUE |  | 0.756 | 0 |
| 3049801 | Complement C1 esterase inhibitor actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.753 | 6,300 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.743 | 0 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.741 | 0 |
| 40484161 | Measurement of blood gases in venous cord blood | SNOMED | TRUE |  | 0.741 | 37,530 |
| 3003245 | Complement C1 esterase inhibitor [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.738 | 28,390 |
| 646654 | Melanoma-associated antigen 4 panel - Tissue by Immune stain | LOINC | FALSE |  | 0.734 | 0 |
| 3023659 | Complement C1 esterase inhibitor.functional/Complement C1 esterase inhibitor.total in Serum or Plasma | LOINC | TRUE | % | 0.732 | 19,650 |
| 37174072 | Complement C1 esterase inhibitor mass concentration in plasma | SNOMED | TRUE |  | 0.722 | 0 |
| 3039655 | Complement C1 esterase inhibitor bound Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.721 | 0 |
| 4094586 | Measurement of mixed venous partial pressure of carbon dioxide | SNOMED | TRUE |  | 0.720 | 0 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.719 | 2,080,280 |
| 3000391 | Complement C1 esterase inhibitor.functional [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.716 | 1,780 |
| 3031903 | MSH-2 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.700 | 3,600 |
| 42870571 | ERCC1 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.689 | 0 |
| 3029042 | MSH-6 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.688 | 3,600 |
| 21493988 | Microsatellite instability marker panel - Cancer specimen | LOINC | TRUE |  | 0.686 | 0 |
| 40765594 | Microsatellite instability [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.682 | 0 |
| 3031597 | MLH-1 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.672 | 3,650 |
| 3034027 | BRCA2 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.667 | 0 |
| 3049172 | Sequence variation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.659 | 0 |
| 3040247 | DNA marker assessed panel | LOINC | TRUE |  | 0.656 | 0 |
| 45773613 | Mismatch repair microsatellite instability genetic test | SNOMED | TRUE |  | 0.649 | 0 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.642 | 0 |
| 3039428 | DNA marker analysis test coverage panel | LOINC | TRUE |  | 0.637 | 0 |
| 3041393 | DNA marker identified panel | LOINC | TRUE |  | 0.632 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1484 | b-hb-co. | % | % | 1009 | 238 | 99% | name+unit+values | 0 | [1, 1.4, 1.6, 1.8, 1.9, 2.1, 2.3, 2.5, 2.9] |  | A[74] |  |  |  | Blood |  | Carboxyhemoglobin/Hemoglobin.total in Blood |
| 1485 | b-hb-hoi |  |  | 230 | 94 | 100% | name+values | 3.91 | [104, 112, 118, 123, 127, 132, 136, 143, 149] |  |  |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 1486 | b-hb-met. | % | % | 1016 | 242 | 99% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1.1, 1.1, 1.2, 1.3, 1.4, 1.6] |  | A[111] |  |  |  | Blood |  | Methemoglobin/Hemoglobin.total in Blood |
| 1487 | b-hb-poc |  |  | 106 | 68 | 80% | name+values | 0.94 | [109, 115, 121, 126, 128, 131, 135, 137, 145] |  |  |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 1488 | b-hb-pt | g/l | g/l | 651 | 540 | 80% | name+unit+values | 0 | [100, 115, 122, 129, 134, 139, 144, 149, 155] | AF[117,155] AM[134,167] | N[274];A[228] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 1489 | b-hb-pt |  |  | 166 | 136 | 20% | name+values | 5.42 | [102, 109, 120, 127, 134, 138, 144, 152, 161] | AF[117,155] AM[134,167] | N[86];A[60] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 1490 | b-hb: | g/l | g/l | 625 | 280 | 100% | name+unit+values | 0 | [92, 100, 109, 115, 120, 125, 132, 139, 148] |  | A[385] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 1491 | b-hbhoi | g/l | g/l | 496 | 377 | 88% | name+unit+values | 0 | [98, 111, 120, 125, 130, 136, 144, 151, 159] |  | A[205] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 1492 | b-hbhplc |  |  | 323 | 314 | 100% | name | 100 |  |  | N[75] |  |  |  | Blood |  | Hemoglobin pattern [Interpretation] in Blood by HPLC |
| 1493 | b-hbp | g/l | g/l | 6698 | 4247 | 100% | name+unit+values | 0 | [122, 129, 133, 136, 140, 143, 147, 151, 158] | AF[117,155] AM[134,167] MF[117,155] | N[928];L[703];H[277] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 1494 | b-hbpoc | g/l | g/l | 639 | 342 | 100% | name+unit+values | 0 | [98, 107, 113, 118, 123, 127, 132, 139, 147] |  |  |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 1495 | cb-hb-hy | g/l | g/l | 1578 | 939 | 100% | name+unit+values | 0.19 | [99, 112, 119, 124, 129, 133, 138, 144, 153] |  | A[649] |  |  |  | Capillary blood |  | Hemoglobin [Mass/volume] in Capillary blood |
| 1496 | cb-hb-v |  |  | 312 | 233 | 100% | name+values | 0 | [96, 108, 116, 122, 130, 135, 139, 146, 153] |  | A[127] |  |  |  | Capillary blood | Free or unconjugated | Hemoglobin [Mass/volume] in Capillary blood |
| 1497 | f-hb-hum |  |  | 457 | 157 | 100% | name | 100 |  |  | A[202] | NEG 55% |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool by Immunoassay |
| 1498 | f-hb-o2 |  |  | 146 | 130 | 100% | name | 100 |  |  | A[26] | POS 18%, NEG 82% |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool |
| 1499 | f-hb-o3 |  |  | 125 | 113 | 100% | name | 100 |  |  | A[31] | NEG 73% |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool |
| 1500 | f-hhb-1 |  |  | 400 | 320 | 100% | name | 100 |  |  | N[400] | POS 11%, NEG 62% |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool by Immunoassay |
| 1501 | f-hhb-2 |  |  | 400 | 320 | 100% | name | 100 |  |  | N[400] | POS 12%, NEG 58% |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool by Immunoassay |
| 1502 | f-hhb-ox3 |  |  | 141 | 127 | 100% | name | 100 |  |  |  |  |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool by Immunoassay |
| 1503 | mb-ahco3 | mmol/l | mmol/l | 2772 | 161 | 96% | name+unit+values | 0 | [20.5, 22.1, 23, 23.7, 24.5, 25.1, 25.8, 26.5, 27.7] | AF[22,27] AM[22,27] | A[388] |  |  |  |  |  | Bicarbonate [Moles/volume] in Mixed venous blood |
| 1504 | mb-ahco3 |  |  | 122 | 45 | 4% | name | 100 |  | AF[22,27] AM[22,27] |  |  |  |  |  |  | Bicarbonate [Moles/volume] in Mixed venous blood |
| 1505 | mb-be | mmol/l | mmol/l | 2349 | 150 | 75% | name+unit+values | 0 | [-4.6, -3.1, -1.9, -0.8, 0.2, 0.7, 1.3, 2.2, 3.6] |  | N[153] |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä |  |  | Base excess in Mixed venous blood |
| 1506 | mb-be |  |  | 794 | 78 | 25% | name+values | 12.97 | [-5.1, -3.5, -2.7, -2.2, -1.7, -1.3, -1, -0.7, -0.4] |  |  |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä |  |  | Base excess in Mixed venous blood |
| 1507 | mb-cl | mmol/l | mmol/l | 2506 | 51 | 96% | name+unit | 0 |  |  |  |  |  | Kloridi |  | Clearance | Chloride [Moles/volume] in Mixed venous blood |
| 1508 | mb-cl |  |  | 105 | 29 | 4% | name | 100 |  |  |  |  |  | Kloridi |  | Clearance | Chloride [Moles/volume] in Mixed venous blood |
| 1509 | mb-hb | g/l | g/l | 3102 | 268 | 97% | name+unit+values | 0 | [90, 95, 100, 104, 107, 110, 114, 119, 127] |  | N[82];L[510] |  |  | Hemoglobiini; Hemoglobiini, kokonais |  |  | Hemoglobin [Mass/volume] in Mixed venous blood |
| 1510 | mb-hb |  |  | 105 | 31 | 3% | name | 100 |  |  |  |  |  | Hemoglobiini; Hemoglobiini, kokonais |  |  | Hemoglobin [Mass/volume] in Mixed venous blood |
| 1511 | mb-hb-co | % | % | 594 | 218 | 100% | name+unit+values | 0 | [0.8, 0.9, 1.1, 1.1, 1.2, 1.3, 1.4, 1.6, 1.8] |  | N[551] |  |  | Hemoglobiini, hiilimonoksidi |  |  | Carboxyhemoglobin/Hemoglobin.total in Mixed venous blood |
| 1512 | mb-hb-met | % | % | 594 | 218 | 100% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.1, 1.3] |  | N[576] |  |  | Methemoglobiini |  |  | Methemoglobin/Hemoglobin.total in Mixed venous blood |
| 1513 | mb-hbo2 | % | % | 594 | 218 | 100% | name+unit+values | 0 | [52.5, 58.1, 61.5, 63.4, 65.6, 68, 69.6, 72.2, 75.6] |  | N[472] |  |  | Oksihemoglobiini |  |  | Oxyhemoglobin/Hemoglobin.total in Mixed venous blood |
| 1514 | mb-pco2 | kpa | kpa | 3447 | 316 | 96% | name+unit+values | 0 | [4.7, 5, 5.2, 5.4, 5.6, 5.88, 6.2, 6.5, 6.74] |  | N[268];A[63];L[12];H[310] |  |  | Hiilidioksidiosapaine |  |  | Carbon dioxide [Partial pressure] in Mixed venous blood |
| 1515 | mb-pco2 |  |  | 141 | 48 | 4% | name | 74.47 |  |  |  |  |  | Hiilidioksidiosapaine |  |  | Carbon dioxide [Partial pressure] in Mixed venous blood |
| 1516 | mb-ph | ph | ph | 3745 | 426 | 97% | name+unit+values | 0 | [7.29, 7.32, 7.34, 7.36, 7.375, 7.39, 7.402, 7.419, 7.437] |  | N[474] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  | pH of Mixed venous blood |
| 1517 | mb-ph |  |  | 124 | 46 | 3% | name | 100 |  |  |  |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  | pH of Mixed venous blood |
| 1518 | mb-phhco3 |  |  | 1010 | 240 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas panel - Mixed venous blood |
| 1519 | mb-po2 | kpa | kpa | 3444 | 314 | 96% | name+unit+values | 0 | [4.4, 4.8, 5.3, 6, 9.1, 10.5, 11.5, 12.5, 13.8] |  | A[237];L[591] |  |  | Happiosapaine |  |  | Oxygen [Partial pressure] in Mixed venous blood |
| 1520 | mb-po2 |  |  | 142 | 49 | 4% | name | 74.65 |  |  | A[27] |  |  | Happiosapaine |  |  | Oxygen [Partial pressure] in Mixed venous blood |
| 1521 | p-hae |  |  | 465 | 326 | 100% | name | 100 |  |  | N[24] |  |  |  | Plasma |  | C1 esterase inhibitor panel - Plasma |
| 1522 | s-hae |  |  | 779 | 657 | 100% | name | 100 |  |  | N[220] |  |  |  | Serum |  | C1 esterase inhibitor panel - Serum |
| 1523 | s-hbe |  |  | 371 | 197 | 100% | name | 100 |  |  | N[80] |  |  |  | Serum |  | Hepatitis B virus e Ag [Presence] in Serum |
| 1524 | ts-hnpcc |  |  | 112 | 102 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | DNA mismatch repair panel - Tissue |
| 1525 | ts-hnpccih |  |  | 1515 | 1419 | 100% | name | 100 |  |  | N[84];A[25];AA[641] |  |  |  | Tissue |  | DNA mismatch repair proteins panel - Tissue by Immune stain |
| 1526 | u-hb-dec |  |  | 152 | 150 | 100% | name+values | 0 | [1035, 1048, 1065, 1082, 1117, 1183, 1369, 1697, 1914] |  |  |  |  |  | Urine |  | Hemoglobin [Mass/volume] in Urine |
| 1527 | u-hb-o. |  |  | 24394 | 10983 | 100% | name | 99.96 |  |  | N[6982] | POS 32%, NEG 67% |  |  | Urine |  | Hemoglobin [Presence] in Urine |

