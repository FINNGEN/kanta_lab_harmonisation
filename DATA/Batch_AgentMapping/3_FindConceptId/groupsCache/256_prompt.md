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
Here is group 256.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 1.000 | 10,283,980 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 11,072,790 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 107,300,520 |
| 3018738 | Hemoglobin F/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 990,390 |
| 3005081 | Hemoglobin S/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 485,630 |
| 3035941 | MCH [Entitic mass] | LOINC | TRUE | pg | 1.000 | 347,881,280 |
| 3020277 | Hemoglobin F1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.969 | 0 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.948 | 124,890 |
| 3016251 | Hemoglobin.gastrointestinal [Presence] in Stool | LOINC | TRUE |  | 0.945 | 11,360,700 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.939 | 45,060 |
| 3029071 | Hemoglobin F/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.923 | 18,170 |
| 3045807 | Hemoglobin S/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.921 | 2,280 |
| 3030612 | Hemoglobin S/Hemoglobin.total in Blood by Electrophoresis | LOINC | TRUE | % | 0.920 | 55,480 |
| 3024867 | Hemoglobin F/Hemoglobin.total in Blood from Newborn | LOINC | TRUE | % | 0.919 | 0 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.912 | 3,919,530 |
| 1092073 | Hemoglobin.gastrointestinal.lower [Presence] in Stool | LOINC | TRUE |  | 0.911 | 0 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.904 | 765,260 |
| 3007339 | Hemoglobin H/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.903 | 0 |
| 3045405 | Hemoglobin F/Hemoglobin.total in Blood by Electrophoresis | LOINC | TRUE | % | 0.902 | 108,140 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.899 | 39,235,080 |
| 37208988 | Haemoglobin presence in urine | SNOMED | TRUE |  | 0.898 | 0 |
| 21490721 | Hemoglobin [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.896 | 242,730 |
| 40762531 | MCH [Entitic substance] | LOINC | TRUE | fmol | 0.895 | 71,840 |
| 3006239 | Hemoglobin [Mass/volume] in Arterial blood by Oximetry | LOINC | TRUE | g/L | 0.890 | 934,310 |
| 42869612 | Hemoglobin S/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.890 | 0 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3018663 | Hemoglobin F/Hemoglobin.total in Amniotic fluid | LOINC | TRUE | % | 0.884 | 0 |
| 40759597 | Hemoglobin S/Hemoglobin.total in DBS | LOINC | TRUE | % | 0.879 | 0 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.879 | 754,820 |
| 3040832 | Hemoglobin G/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.877 | 0 |
| 3024098 | Hemoglobin.gastrointestinal [Presence] in Stool --1st specimen | LOINC | TRUE |  | 0.877 | 7,808,600 |
| 3001258 | Hemoglobin C/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.876 | 421,520 |
| 3012471 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.875 | 8,500,280 |
| 42869613 | Hemoglobin S/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.872 | 0 |
| 645703 | Hemoglobin [Measurement] in Arterial blood | LOINC | FALSE |  | 0.871 | 0 |
| 646927 | Hemoglobin [Measurement] in Stool from gastrointestinal | LOINC | FALSE |  | 0.870 | 0 |
| 42869619 | Hemoglobin F/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.869 | 0 |
| 3005872 | Hemoglobin [Presence] in Blood | LOINC | TRUE |  | 0.867 | 143,870 |
| 3033173 | Hemoglobin [Presence] in Specimen | LOINC | TRUE |  | 0.862 | 153,620 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.861 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3028134 | Hemoglobin.gastrointestinal [Presence] in Stool --5th specimen | LOINC | TRUE |  | 0.857 | 0 |
| 3020784 | Hemoglobin A2/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.857 | 751,980 |
| 3005720 | Hemoglobin.gastrointestinal [Presence] in Stool --6th specimen | LOINC | TRUE |  | 0.854 | 0 |
| 21492860 | Hemoglobin.gastrointestinal [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.854 | 3,160 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3028874 | Hemoglobin [Presence] in Body fluid | LOINC | TRUE |  | 0.852 | 0 |
| 3031973 | Hemoglobin A/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.851 | 37,940 |
| 3011473 | Hemoglobin.gastrointestinal [Presence] in Stool --3rd specimen | LOINC | TRUE |  | 0.851 | 5,801,040 |
| 3002719 | Hemoglobin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.849 | 2,338,500 |
| 3024622 | Hemoglobin.gastrointestinal [Presence] in Stool --2nd specimen | LOINC | TRUE |  | 0.849 | 5,044,910 |
| 3002957 | Hemoglobin A3/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.848 | 0 |
| 40762352 | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol | LOINC | TRUE | % | 0.847 | 2,545,970 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 40765129 | Hemoglobin A1c/Hemoglobin.total in Blood by JDS/JSCC protocol | LOINC | TRUE | % | 0.841 | 0 |
| 3029461 | Hemoglobin [Mass/volume] in Arterial cord blood by calculation | LOINC | TRUE | g/L | 0.818 | 5,240 |
| 3012030 | MCH [Entitic mass] by Automated count | LOINC | TRUE | pg | 0.817 | 223,843,360 |
| 3051341 | MCH [Entitic mass] in Cord blood | LOINC | TRUE | pg | 0.807 | 11,720 |
| 3011470 | Myoglobin [Presence] in Urine | LOINC | TRUE |  | 0.806 | 6,480 |
| 36659666 | Hemoglobin panel - Blood by HPLC | LOINC | TRUE |  | 0.806 | 0 |
| 36659964 | Hemoglobin HPLC and electrophoresis panel - Blood | LOINC | TRUE |  | 0.787 | 0 |
| 3032868 | Hemoglobin electrophoresis panel in Blood | LOINC | TRUE |  | 0.778 | 48,250 |
| 3003309 | Hemoglobin A1c/Hemoglobin.total in Blood by Electrophoresis | LOINC | TRUE | % | 0.777 | 22,940 |
| 3001643 | Hemoglobin and Hematocrit panel - Blood | LOINC | TRUE |  | 0.769 | 9,436,140 |
| 36032094 | Hemoglobin A1c/Hemoglobin.total in DBS | LOINC | TRUE | % | 0.765 | 23,240 |
| 40765004 | MCH [Entitic mass] in Fetus by Automated count | LOINC | TRUE | pg | 0.724 | 0 |
| 3003338 | MCHC [Entitic Mass/volume] in Red Blood Cells | LOINC | TRUE | g/L | 0.715 | 412,003,450 |
| 2212388 | Hemoglobin fractionation and quantitation; chromatography (eg, A2, S, C, and/or F) | CPT4 | TRUE |  | 0.712 | 5,186,380 |
| 37398674 | MCH - Mean corpuscular haemoglobin | SNOMED | TRUE |  | 0.703 | 10,513,270 |
| 1989112 | Hemoglobinopathy panel | LOINC | TRUE |  | 0.703 | 0 |
| 36305192 | Free hemoglobin and oxyhemoglobin panel - Plasma | LOINC | TRUE |  | 0.702 | 0 |
| 1260092 | Basic metabolic with hemoglobin and hematocrit panel - Blood | LOINC | TRUE |  | 0.702 | 0 |
| 3024731 | MCV [Entitic mean volume] in Red Blood Cells | LOINC | TRUE | fL | 0.700 | 360,858,490 |
| 3048591 | Protein fractions 3 panel - Serum or Plasma | LOINC | TRUE |  | 0.700 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11020 | ab-hemoglobiini,kokonais- | g/l | g/l | 259 | 121 | 100% | name+unit+values | 0 | [93, 100, 109, 115, 120, 127, 135, 144, 152] |  | A[168] |  |  |  | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 11021 | b-hb-f | % | % | 645 | 135 | 53% | name+unit+values | 1.09 | [0, 0.8, 2, 5.5, 12.4, 22, 25, 27, 30] |  | N[206];A[88];H[322] |  | B -Hemoglobiini, fetaali |  | Blood |  | Hemoglobin F/Hemoglobin.total in Blood |
| 11022 | b-hb-f |  |  | 575 | 271 | 47% | name | 100 |  |  | N[433] | BELOW 97% | B -Hemoglobiini, fetaali |  | Blood |  | Hemoglobin F/Hemoglobin.total in Blood |
| 11023 | b-hb-fr |  |  | 413 | 380 | 100% | name | 100 |  |  | N[82] |  | B -Hemoglobiini, fraktiot |  | Blood | Fractions | Hemoglobin fractions panel - Blood |
| 11024 | b-hba1c | % | % | 848 | 629 | 0% | name+unit+values | 0 | [5.3, 5.6, 5.8, 5.9, 6.1, 6.4, 6.8, 7.4, 8.5] | AF[4,6] AM[4,6] | N[21];A[320];H[57] |  | B -Hemoglobiini-A1c |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 11025 | b-hba1c | mmol | mmol | 1357 | 649 | 0% | name+unit+values | 0 | [34, 36, 38, 39, 41, 43, 46, 51, 61] | AF[20,42] AM[20,42] | A[438] |  | B -Hemoglobiini-A1c |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11026 | b-hba1c | mmol/l | mmol/l | 194 | 139 | 0% | name+unit+values | 0.52 | [32, 34, 35, 36, 37, 38, 39, 41, 43] | AF[20,42] AM[20,42] | N[169];H[10] |  | B -Hemoglobiini-A1c |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11027 | b-hba1c | mmol/ml | mmol/ml | 230 | 158 | 0% | name+unit+values | 0 | [32, 34, 35, 36, 37, 38, 40, 41, 45] | AF[20,42] AM[20,42] | N[195] |  | B -Hemoglobiini-A1c |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11028 | b-hba1c | mmol/mol | mmol/mol | 2160569 | 405478 | 94% | name+unit+values | 0 | [33, 35, 37, 38, 40, 42, 45, 50, 60] | AF[20,42] AM[20,42] MF[20,42] MM[20,42] | N[413656];A[502076];L[154];H[317096] |  | B -Hemoglobiini-A1c |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11029 | b-hba1c |  |  | 140698 | 68255 | 6% | name | 100 |  | AF[20,42] AM[20,42] MF[20,42] MM[20,42] | N[1291];A[1470];L[789];H[328] | ABOVE <1%, BELOW <1% | B -Hemoglobiini-A1c |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11030 | b-hba1c-o |  |  | 337 | 134 | 100% | name+values | 36.5 | [6.1, 6.4, 6.8, 7.3, 7.9, 10.1, 38, 49, 61] |  |  |  |  |  | Blood | Qualitative test (also semi-quantitative) | Hemoglobin A1c/Hemoglobin.total in Blood |
| 11031 | b-hbs | % | % | 193 | 6 | 100% | name+unit | 0 |  |  |  |  | B -Hemoglobiini S, osuus |  | Blood |  | Hemoglobin S/Hemoglobin.total in Blood |
| 11032 | b-hemoglobiini(oma) | g/l | g/l | 2852 | 1982 | 100% | name+unit+values | 0 | [102, 114, 121, 127, 131, 135, 139, 144, 151] | AF[117,155] AM[134,167] | N[1859];L[897];LL[40];H[56] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 11033 | b-hemoglobiini-a1c | mmol/mol | mmol/mol | 112723 | 69273 | 100% | name+unit+values | 0 | [33, 35, 37, 38, 39, 41, 44, 48, 57] | AF[20,42] AM[20,42] MF[20,42] MM[20,42] | N[44084];A[24562];H[14561] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11034 | b-hemoglobiini-a1c |  |  | 473 | 369 | 0% | name | 90.7 |  | AF[20,42] AM[20,42] | N[34];A[14];H[6] | ABOVE 3% |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11035 | b-hemoglobiinipvk:nosana | g/l | g/l | 336 | 236 | 100% | name+unit+values | 0 | [128, 132, 135, 137, 139, 143, 145, 149, 155] | AF[117,155] AM[134,167] | N[325];A[11] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 11036 | e-hemoglobiini(massa) | pg | pg | 115376 | 16506 | 100% | name+unit+values | 0 | [28, 29, 30, 30, 31, 31, 31, 32, 33] | AF[27,33] AM[27,33] MF[27,33] | N[4064];A[17259] |  |  |  | Erythrocyte |  | MCH [Entitic mass] |
| 11037 | e-hemoglobiini,keskimassa | pg | pg | 108774 | 45272 | 100% | name+unit+values | 0 | [28, 29, 29, 30, 30, 31, 31, 32, 33] | AF[27,33] AM[27,33] MF[25,33] MM[25,33] | N[98106];A[3635];L[3433];H[3303] |  |  |  | Erythrocyte |  | MCH [Entitic mass] |
| 11038 | e-hemoglobiini,keskimassa |  |  | 294 | 259 | 0% | name | 100 |  | AF[27,33] AM[27,33] | N[119] |  |  |  | Erythrocyte |  | MCH [Entitic mass] |
| 11039 | e-hemoglobiinikeskimassa | pg | pg | 173 | 142 | 100% | name+unit+values | 2.89 | [28, 29, 29, 30, 30, 30, 31, 31, 32] | AF[27,33] |  |  |  |  | Erythrocyte |  | MCH [Entitic mass] |
| 11040 | e-mch | fl | fl | 772 | 636 | 0% | name+unit+values | 0 | [29, 29, 30, 30, 30, 31, 31, 32, 32] |  | N[749] |  | E -Hemoglobiini, keskimassa |  | Erythrocyte |  | MCH [Entitic mass] |
| 11041 | e-mch | g/l | g/l | 118 | 80 | 0% | name+unit+values | 0 | [27.6, 28.6, 29, 29.9, 30.4, 30.7, 31.2, 31.9, 312] | AF[27,33] AM[27,33] | N[8] |  | E -Hemoglobiini, keskimassa |  | Erythrocyte |  | MCH [Entitic mass] |
| 11042 | e-mch | pg | pg | 11775191 | 477026 | 99% | name+unit+values | 0.02 | [28, 29, 29, 30, 30, 31, 31, 32, 33] | AF[27,33] AM[27,33] MF[25,33] MM[25,33] | N[2896991];A[965546];L[240610];H[302934] |  | E -Hemoglobiini, keskimassa |  | Erythrocyte |  | MCH [Entitic mass] |
| 11043 | e-mch | pg/cell | pg/cell | 21295 | 2115 | 0% | name+unit+values | 0 | [27.4, 28.6, 29.2, 29.8, 30.2, 30.7, 31, 31.7, 32.4] | AF[27,33] | N[18633];A[2662] |  | E -Hemoglobiini, keskimassa |  | Erythrocyte |  | MCH [Entitic mass] |
| 11044 | e-mch |  |  | 97379 | 44253 | 1% | name | 100 |  | AF[27,33] AM[27,33] MF[27,33] MM[27,33] | N[2904];A[7637];L[223];H[25] |  | E -Hemoglobiini, keskimassa |  | Erythrocyte |  | MCH [Entitic mass] |
| 11045 | f-hb-o |  |  | 2083 | 1054 | 100% | name | 100 |  |  | N[263];A[188] | POS 25%, NEG 68%, BELOW <1% | F -Hemoglobiini (kval) |  | Feces | Qualitative test (also semi-quantitative) | Hemoglobin.gastrointestinal [Presence] in Stool |
| 11046 | f-hemoglobiini(kval)(ko) |  |  | 113 | 42 | 100% | name | 100 |  |  | N[113] | POS 12%, NEG 88% |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool |
| 11047 | hba1c |  |  | 2372 | 935 | 100% | name | 100 |  |  |  |  |  | Hemoglobiini-A1c |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 11048 | hemoglobiini,keskimassa | pg | pg | 1360 | 1054 | 100% | name+unit+values | 0 | [28, 29, 30, 30, 30, 31, 31, 32, 32] | AF[27,33] | N[1278];A[82] |  |  |  |  |  | MCH [Entitic mass] |
| 11049 | hemoglobiini,pikatesti | g/l | g/l | 530 | 298 | 100% | name+unit+values | 0 | [114, 123, 129, 133, 137, 141, 145, 150, 158] |  | A[164] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 11050 | hemoglobiini,pikatesti,veri | g/l | g/l | 402 | 365 | 79% | name+unit+values | 0 | [113, 121, 128, 133, 136, 141, 144, 149, 156] |  | A[84];L[20] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 11051 | hemoglobiini,pikatesti,veri |  |  | 106 | 73 | 21% | name+values | 2.83 | [87, 98, 107, 115, 119, 123, 129, 137, 143] |  | N[14] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 11052 | hemoglobiini,tk:ntekemä |  |  | 131 | 118 | 100% | name+values | 0 | [104, 112, 117, 123, 127, 131, 136, 143, 152] |  | N[35] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 11053 | hemoglobiini-a1c | mmol/mol | mmol/mol | 535 | 472 | 60% | name+unit+values | 0 | [33, 35, 36, 37, 38, 40, 41, 44, 49] | AF[20,42] AM[20,42] | N[395];A[140] |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11054 | hemoglobiini-a1c |  |  | 361 | 342 | 40% | name | 100 |  |  | N[73] |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 11055 | hemoglobiininpikamittaus | g/l | g/l | 157 | 125 | 100% | name+unit+values | 0 | [82, 95, 106, 115, 121, 127, 133, 140, 152] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 11056 | u-hb-o | form | estimate | 3871 | 2713 | 1% | name+unit+values | 0 | [1, 1, 1, 1, 1, 2, 2, 2, 3] |  | N[88];A[606] | POS 81% | U -Hemoglobiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Hemoglobin [Presence] in Urine |
| 11057 | u-hb-o |  |  | 380771 | 99995 | 99% | name | 100 |  | AF[0,0] AM[0,0] MM[0,0] | N[116476];A[55154] | POS 28%, NEG 70% | U -Hemoglobiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Hemoglobin [Presence] in Urine |
| 11058 | u-hemoglobiini(kval) |  |  | 17664 | 9015 | 100% | name+values | 98.14 | [1, 1, 1, 2, 2, 2, 3, 3, 3] |  | N[1438];A[5164] | POS 32%, NEG 66% |  |  | Urine |  | Hemoglobin [Presence] in Urine |

