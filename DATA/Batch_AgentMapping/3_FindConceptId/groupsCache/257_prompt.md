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
Here is group 257.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3028653 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 1.000 | 4,826,990 |
| 3023081 | Carboxyhemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 1,158,940 |
| 3010517 | Carboxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 1.000 | 328,480 |
| 3011689 | Deoxyhemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 336,840 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 1.000 | 10,283,980 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 1.000 | 622,250 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 107,300,520 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.948 | 124,890 |
| 3012471 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.945 | 8,500,280 |
| 3032868 | Hemoglobin electrophoresis panel in Blood | LOINC | TRUE |  | 0.943 | 48,250 |
| 3024966 | Hemoglobin.gastrointestinal [Mass/mass] in Stool | LOINC | TRUE | /10*9 | 0.939 | 192,270 |
| 3024317 | Carboxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.929 | 4,530 |
| 36305056 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.927 | 0 |
| 21492860 | Hemoglobin.gastrointestinal [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.926 | 3,160 |
| 1616670 | Carboxyhemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.923 | 0 |
| 3007998 | Deoxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.918 | 0 |
| 3006278 | Deoxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.917 | 81,480 |
| 3004839 | Deoxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.914 | 555,650 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.912 | 3,919,530 |
| 3034030 | Carboxyhemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 0.912 | 11,410 |
| 40761554 | Hemoglobin.gastrointestinal.lower [Mass/volume] in Stool by Immunoassay | LOINC | TRUE | ug/L | 0.911 | 389,550 |
| 40766251 | Carboxyhemoglobin/Hemoglobin.total in Venous cord blood | LOINC | TRUE | % | 0.907 | 0 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.904 | 765,260 |
| 36659964 | Hemoglobin HPLC and electrophoresis panel - Blood | LOINC | TRUE |  | 0.904 | 0 |
| 40766250 | Carboxyhemoglobin/Hemoglobin.total in Arterial cord blood | LOINC | TRUE | % | 0.903 | 0 |
| 1091321 | Hemoglobin [Mass/volume] in Venous blood by calculation | LOINC | TRUE | g/L | 0.903 | 0 |
| 1002216 | Hemoglobin [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 21490721 | Hemoglobin [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.896 | 242,730 |
| 42869639 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Venous blood | LOINC | TRUE |  | 0.892 | 0 |
| 3006239 | Hemoglobin [Mass/volume] in Arterial blood by Oximetry | LOINC | TRUE | g/L | 0.890 | 934,310 |
| 46235392 | Hemoglobin [Mass/volume] in Venous blood by Oximetry | LOINC | TRUE | g/L | 0.889 | 97,550 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 40761014 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay --1st specimen | LOINC | TRUE |  | 0.885 | 1,413,640 |
| 42869644 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE |  | 0.883 | 0 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.881 | 156,950 |
| 3016251 | Hemoglobin.gastrointestinal [Presence] in Stool | LOINC | TRUE |  | 0.881 | 11,360,700 |
| 42869645 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.879 | 0 |
| 645703 | Hemoglobin [Measurement] in Arterial blood | LOINC | FALSE |  | 0.871 | 0 |
| 649284 | Hemoglobin [Measurement] in Venous blood | LOINC | FALSE |  | 0.868 | 0 |
| 3024098 | Hemoglobin.gastrointestinal [Presence] in Stool --1st specimen | LOINC | TRUE |  | 0.864 | 7,808,600 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.861 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 40759611 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay --2nd specimen | LOINC | TRUE |  | 0.861 | 135,490 |
| 1617410 | Deoxyhemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.860 | 0 |
| 1469947 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --1st specimen | LOINC | TRUE | ug/L | 0.859 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 42869643 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Capillary blood | LOINC | TRUE |  | 0.858 | 0 |
| 42869642 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial cord blood | LOINC | TRUE |  | 0.857 | 0 |
| 3020784 | Hemoglobin A2/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.857 | 751,980 |
| 40759612 | Hemoglobin.gastrointestinal.lower [Presence] in Stool by Immunoassay --3rd specimen | LOINC | TRUE |  | 0.852 | 135,560 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3026820 | Hemoglobin [Mass/volume] in Venous cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3031973 | Hemoglobin A/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.851 | 37,940 |
| 1092073 | Hemoglobin.gastrointestinal.lower [Presence] in Stool | LOINC | TRUE |  | 0.851 | 0 |
| 646927 | Hemoglobin [Measurement] in Stool from gastrointestinal | LOINC | FALSE |  | 0.850 | 0 |
| 42869640 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE |  | 0.849 | 0 |
| 3002957 | Hemoglobin A3/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.848 | 0 |
| 40762352 | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol | LOINC | TRUE | % | 0.847 | 2,545,970 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3007339 | Hemoglobin H/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.844 | 0 |
| 3028134 | Hemoglobin.gastrointestinal [Presence] in Stool --5th specimen | LOINC | TRUE |  | 0.843 | 0 |
| 40765129 | Hemoglobin A1c/Hemoglobin.total in Blood by JDS/JSCC protocol | LOINC | TRUE | % | 0.841 | 0 |
| 3022023 | Deoxyhemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 0.839 | 0 |
| 1470053 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --2nd specimen | LOINC | TRUE | ug/L | 0.839 | 0 |
| 1469504 | Hemoglobin.gastrointestinal [Mass/volume] in Stool --3rd specimen | LOINC | TRUE | ug/L | 0.836 | 0 |
| 36659666 | Hemoglobin panel - Blood by HPLC | LOINC | TRUE |  | 0.828 | 0 |
| 3051396 | Hemoglobin.other/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.824 | 9,130 |
| 3029461 | Hemoglobin [Mass/volume] in Arterial cord blood by calculation | LOINC | TRUE | g/L | 0.818 | 5,240 |
| 42869609 | Deoxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE |  | 0.816 | 0 |
| 36203863 | Transferrin.gastrointestinal [Mass/volume] in Stool by Immunoassay | LOINC | TRUE | ug/L | 0.806 | 0 |
| 1989112 | Hemoglobinopathy panel | LOINC | TRUE |  | 0.803 | 0 |
| 1469805 | Hemoglobin-haptoglobin complex [Mass/volume] in Stool | LOINC | TRUE | ug/L | 0.802 | 0 |
| 4016243 | Hemoglobin electrophoresis | SNOMED | TRUE |  | 0.779 | 23,880 |
| 3003309 | Hemoglobin A1c/Hemoglobin.total in Blood by Electrophoresis | LOINC | TRUE | % | 0.777 | 22,940 |
| 36032094 | Hemoglobin A1c/Hemoglobin.total in DBS | LOINC | TRUE | % | 0.765 | 23,240 |
| 3965023 | Alpha globin gene deletion panel - Blood | LOINC | TRUE |  | 0.760 | 0 |
| 3006988 | Hemoglobin I [Presence] in Blood by Electrophoresis alkaline (pH 8.9) | LOINC | TRUE |  | 0.755 | 0 |
| 40758364 | Abnormal hemoglobin gene panel - Blood by Molecular genetics method | LOINC | TRUE |  | 0.750 | 0 |
| 3001643 | Hemoglobin and Hematocrit panel - Blood | LOINC | TRUE |  | 0.743 | 9,436,140 |
| 3004673 | Hemoglobin I [Presence] in Blood by Electrophoresis acid (pH 6.3) | LOINC | TRUE |  | 0.738 | 0 |
| 3044927 | Protein electrophoresis panel - Urine | LOINC | TRUE |  | 0.735 | 10,820 |
| 37397919 | Haemoglobin electrophoresis | SNOMED | TRUE |  | 0.730 | 0 |
| 3017828 | Hemoglobin Hope [Presence] in Blood by Electrophoresis alkaline (pH 8.9) | LOINC | TRUE |  | 0.713 | 0 |
| 3017300 | Hemoglobin Hope [Presence] in Blood by Electrophoresis acid (pH 6.3) | LOINC | TRUE |  | 0.709 | 0 |
| 3038533 | Hemoglobin H [Mass/volume] in Blood by Electrophoresis | LOINC | TRUE | g/L | 0.707 | 0 |
| 3044997 | Hemoglobin A [Presence] in Blood by Electrophoresis | LOINC | TRUE |  | 0.706 | 11,890 |
| 3000429 | Cryoglobulin type [Identifier] in Serum by Electrophoresis | LOINC | TRUE |  | 0.705 | 0 |
| 3021969 | Hemoglobin Zurich [Presence] in Blood by Electrophoresis alkaline (pH 8.9) | LOINC | TRUE |  | 0.702 | 0 |
| 3008430 | Hemoglobin A region [Presence] in Blood by Electrophoresis alkaline (pH 8.9) | LOINC | TRUE |  | 0.702 | 0 |
| 4098352 | Hemoglobin H identification | SNOMED | TRUE |  | 0.700 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11059 | ab-hb-co | % | % | 316133 | 29488 | 100% | name+unit+values | 0 | [0.4, 0.7, 0.9, 1, 1.1, 1.3, 1.5, 1.7, 2.1] | AF[0.4,2] AM[0.4,2] MF[0.4,2] MM[0.4,2] | N[222782];A[286];L[25804];H[17556] |  |  | Hemoglobiini, hiilimonoksidi | Arterial blood |  | Carboxyhemoglobin/Hemoglobin.total in Arterial blood |
| 11060 | ab-hb-co |  |  | 639 | 461 | 0% | name | 86.07 |  | AF[0.4,2] AM[0.4,2] | N[78];A[76] | BELOW 17% |  | Hemoglobiini, hiilimonoksidi | Arterial blood |  | Carboxyhemoglobin/Hemoglobin.total in Arterial blood |
| 11061 | ab-hb-vt | g/l | g/l | 225 | 144 | 100% | name+unit+values | 0 | [112, 121, 131, 136, 140, 145, 151, 157, 167] |  | A[80] |  |  | Hemoglobiini, vieritutkimus | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 11062 | ab-hemoglobiini,hiilimonoksidi | % | % | 657 | 408 | 98% | name+unit+values | 0 | [0.8, 1, 1.1, 1.3, 1.4, 1.6, 1.8, 2.1, 2.7] |  | H[131] |  |  |  | Arterial blood |  | Carboxyhemoglobin/Hemoglobin.total in Arterial blood |
| 11063 | b-hb-a1c | % | % | 62555 | 36564 | 87% | name+unit+values | 0 | [5.3, 5.4, 5.6, 5.8, 5.9, 6.2, 6.5, 7, 7.8] | AF[4,6] AM[4,6] MF[4,6] MM[4,6] | N[5967];A[15680];H[12196] |  | B -Hemoglobiini-A1C, glykoitunut |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 11064 | b-hb-a1c | mmol/mol | mmol/mol | 7687 | 3578 | 11% | name+unit+values | 0 | [34, 36, 38, 39, 41, 43, 47, 52, 62] | AF[20,42] AM[20,42] MF[20,42] | N[1675];A[3310];H[68] |  | B -Hemoglobiini-A1C, glykoitunut |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11065 | b-hb-a1c |  |  | 1238 | 1143 | 2% | name | 100 |  | AF[4,6] AM[4,6] | N[73];A[13];L[25] |  | B -Hemoglobiini-A1C, glykoitunut |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 11066 | b-hb-co | % | % | 85107 | 17740 | 90% | name+unit+values | 0 | [0.9, 1.2, 1.4, 1.6, 1.7, 1.9, 2, 2.3, 2.6] | AF[,3] AM[,3] MF[,2.3] MM[,2.3] | N[3389];A[5208];H[117] |  | B -Hemoglobiini, hiilimonoksidi |  | Blood |  | Carboxyhemoglobin/Hemoglobin.total in Blood |
| 11067 | b-hb-co |  |  | 9351 | 2377 | 10% | name+values | 97.66 | [-0.4, -0.2, -0.2, -0.1, 0, 1, 1, 1, 2] | AF[,3] AM[,3] MF[,3] MM[,3] | A[273] |  | B -Hemoglobiini, hiilimonoksidi |  | Blood |  | Carboxyhemoglobin/Hemoglobin.total in Blood |
| 11068 | b-hb-ef |  |  | 140 | 136 | 100% | name | 100 |  |  | N[41] |  | B -Hemoglobiini, elektroforeesi, verestä |  | Blood |  | Hemoglobin electrophoresis panel - Blood |
| 11069 | b-hb-ief |  |  | 298 | 287 | 97% | name | 100 |  |  | N[45] |  | B -Hemoglobiini, isoelektrinen fokusointi |  | Blood | Isoelectric focusing | Hemoglobin [Identifier] in Blood by Isoelectric focusing |
| 11070 | b-hb-vt | g/l | g/l | 6685 | 3535 | 100% | name+unit+values | 0 | [103, 113, 120, 126, 130, 135, 140, 146, 154] | AF[117,155] AM[134,167] | N[396];A[182];L[164];H[29] |  | B -Hemoglobiini, vieritutkimus |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 11071 | b-hba1cvt | % | % | 7633 | 1183 | 32% | name+unit+values | 0 | [5.8, 6.1, 6.4, 6.6, 6.9, 7.2, 7.6, 8, 8.7] | AF[4,6] AM[4,6] | N[930];A[5127] |  | B -Hemoglobiini-A1c, vieritutkimus |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 11072 | b-hba1cvt | mmol/mol | mmol/mol | 15288 | 3739 | 65% | name+unit+values | 0.01 | [42, 46, 49, 52, 56, 59, 63, 68, 77] | AF[20,42] AM[20,42] MF[20,42] MM[20,42] | N[1660];A[7039];H[1213] |  | B -Hemoglobiini-A1c, vieritutkimus |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11073 | b-hba1cvt |  |  | 594 | 292 | 3% | name | 100 |  | AF[20,41] AM[20,41] | N[79];A[84] | ABOVE 4% | B -Hemoglobiini-A1c, vieritutkimus |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11074 | b-hemoglobiini,poc-tutkimus | g/l | g/l | 528 | 148 | 100% | name+unit+values | 0 | [116, 128, 132, 135, 138, 142, 145, 148, 155] | AF[117,155] AM[134,167] | N[398];L[107];H[23] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 11075 | b-hemoglobiini,vieritutkimus |  |  | 510 | 355 | 87% | name+values | 0.2 | [97, 108, 117, 124, 129, 134, 141, 147, 155] |  |  |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 11076 | b-hemoglobiini-a1c,glykoitunut | % | % | 455 | 397 | 56% | name+unit+values | 0 | [5.2, 5.3, 5.4, 5.5, 5.6, 5.7, 5.9, 6, 6.5] | AF[4,6] AM[4,6] | N[353];A[92] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 11077 | b-hemoglobiini-a1c,glykoitunut | mmol/mol | mmol/mol | 271 | 197 | 34% | name+unit+values | 0 | [32, 34, 35, 36, 38, 39, 41, 43, 49] | AF[20,42] AM[20,42] | N[208];A[63] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11078 | b-hemoglobiini-a1c,verestä | mmol/mol | mmol/mol | 202 | 118 | 100% | name+unit+values | 0 | [34, 36, 38, 40, 42, 46, 48, 52, 60] | AF[20,42] AM[20,42] | N[74];A[96] |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11079 | b-hemoglobiini-a1c,vieritesti | mmol/mol | mmol/mol | 176 | 112 | 42% | name+unit+values | 0 | [41, 43, 45, 48, 50, 53, 57, 62, 71] |  |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11080 | b-hemoglobiini-a1c,vieritesti |  |  | 245 | 197 | 58% | name+values | 0.82 | [45, 49, 52, 54, 57, 60, 64, 70, 79] |  |  |  |  |  | Blood |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11081 | b-hhb | % | % | 580 | 265 | 93% | name+unit+values | 0 | [0.4, 0.8, 1.3, 1.9, 2.5, 3.4, 4.5, 6.2, 9.3] |  |  |  |  | Hemoglobiini, ihmisen (kvant) | Blood |  | Deoxyhemoglobin/Hemoglobin.total in Blood |
| 11082 | f-hemoglobiini,ihmisen(kval) |  |  | 667 | 521 | 100% | name | 100 |  |  | N[86];A[49] | POS 23%, NEG 73% |  |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool by Immunoassay |
| 11083 | f-hemoglobiini,ihmisen(kvan) |  |  | 109 | 79 | 100% | name | 100 |  |  | N[109] |  |  |  | Feces |  | Hemoglobin.gastrointestinal [Mass/mass] in Stool by Immunoassay |
| 11084 | f-hemoglobiini,ihmisen(kvant) |  |  | 3089 | 2164 | 100% | name | 100 |  |  | N[47] | NEG 3%, ABOVE 8%, BELOW 65% |  |  | Feces |  | Hemoglobin.gastrointestinal [Mass/mass] in Stool by Immunoassay |
| 11085 | f-hemoglobiini,uloste(kvant) |  |  | 760 | 364 | 100% | name | 100 |  |  |  | BELOW 53% |  |  | Feces |  | Hemoglobin.gastrointestinal [Mass/mass] in Stool |
| 11086 | f-hhb | ug/g | ug/g | 408 | 322 | 4% | name+unit+values | 0 | [16, 17, 20, 23, 29, 40, 56.6, 87, 129] | AF[,15] AM[,15] | N[14];A[7];H[352] |  | F -Hemoglobiini, ihmisen (kvant) |  | Feces |  | Hemoglobin.gastrointestinal [Mass/mass] in Stool by Immunoassay |
| 11087 | f-hhb |  |  | 9523 | 6762 | 96% | name | 100 |  | AF[,15] AM[,15] | N[501] | NEG 5%, ABOVE 4%, BELOW 79% | F -Hemoglobiini, ihmisen (kvant) |  | Feces |  | Hemoglobin.gastrointestinal [Mass/mass] in Stool by Immunoassay |
| 11088 | f-hhb-o | estimate | estimate | 106 | 50 | 0% | name+unit | 100 |  |  |  |  | F -Hemoglobiini, ihmisen (kval) |  | Feces | Qualitative test (also semi-quantitative) | Hemoglobin.gastrointestinal [Presence] in Stool by Immunoassay |
| 11089 | f-hhb-o |  |  | 52417 | 22026 | 100% | name | 100 |  |  | N[9209];A[4224] | POS 25%, NEG 70%, BELOW <1% | F -Hemoglobiini, ihmisen (kval) |  | Feces | Qualitative test (also semi-quantitative) | Hemoglobin.gastrointestinal [Presence] in Stool by Immunoassay |
| 11090 | f-hhbseul |  |  | 19209 | 19182 | 100% | name | 100 |  |  |  | POS 5%, NEG 95% | F-Hemoglobiini, ihmisen, seulontatutkimus |  | Feces |  | Hemoglobin.gastrointestinal [Presence] in Stool by Immunoassay |
| 11091 | hemoglobiini(kval)ulosteesta(f-hhb-o) |  |  | 124 | 65 | 100% | name | 100 |  |  | N[124] | NEG 72% |  |  |  |  | Hemoglobin.gastrointestinal [Presence] in Stool by Immunoassay |
| 11092 | hemoglobiini,arteriaverestä,osatutk | g/l | g/l | 141 | 73 | 100% | name+unit+values | 0 | [99, 114, 122, 127, 133, 140, 145, 154, 168] |  | A[71] |  |  |  |  |  | Hemoglobin [Mass/volume] in Arterial blood |
| 11093 | hemoglobiini,hiilimonoksidi, | % | % | 410 | 161 | 87% | name+unit+values | 0 | [0.7, 0.9, 1, 1.1, 1.2, 1.3, 1.5, 1.6, 1.9] |  | N[61];A[28] |  |  |  |  |  | Carboxyhemoglobin/Hemoglobin.total in Blood |
| 11094 | hemoglobiini,hiilimonoksidi,veri | % | % | 7839 | 3951 | 95% | name+unit+values | 0.01 | [0.8, 1, 1.1, 1.1, 1.2, 1.3, 1.5, 1.6, 2] | AF[,2.3] AM[,2.3] MF[,2.3] MM[,2.3] | N[221];A[547];H[26] |  |  |  |  |  | Carboxyhemoglobin/Hemoglobin.total in Blood |
| 11095 | hemoglobiini,hiilimonoksidi,veri |  |  | 380 | 324 | 5% | name | 91.84 |  | AF[,2.3] AM[,2.3] |  |  |  |  |  |  | Carboxyhemoglobin/Hemoglobin.total in Blood |
| 11096 | hemoglobiini,ihmisen(kval),uloste |  |  | 187 | 134 | 100% | name | 100 |  |  | N[12] | POS 21%, NEG 75% |  |  |  |  | Hemoglobin.gastrointestinal [Presence] in Stool by Immunoassay |
| 11097 | hemoglobiini,ihmisen(kval),ulosteesta |  |  | 146 | 97 | 100% | name | 100 |  |  | A[35] | POS 24%, NEG 66% |  |  |  |  | Hemoglobin.gastrointestinal [Presence] in Stool by Immunoassay |
| 11098 | hemoglobiini,ihmisen(kvant.),ulosteesta |  |  | 250 | 143 | 100% | name | 100 |  |  |  | BELOW 56% |  |  |  |  | Hemoglobin.gastrointestinal [Mass/mass] in Stool by Immunoassay |
| 11099 | hemoglobiini,uloste(kvant) |  |  | 135 | 84 | 100% | name | 100 |  |  |  | BELOW 58% |  |  |  |  | Hemoglobin.gastrointestinal [Mass/mass] in Stool |
| 11100 | hemoglobiini,venaverestä,osatutk | g/l | g/l | 115 | 49 | 100% | name+unit | 0 |  |  | A[66] |  |  |  |  |  | Hemoglobin [Mass/volume] in Venous blood |
| 11101 | hemoglobiini,verestä,vieritesti | g/l | g/l | 828 | 621 | 100% | name+unit+values | 0 | [90, 101, 111, 119, 125, 130, 137, 143, 152] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 11102 | hemoglobiini,vieritutkimus | g/l | g/l | 176 | 122 | 79% | name+unit+values | 0 | [97, 108, 120, 127, 135, 140, 144, 149, 157] | AF[117,155] | N[112] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 11103 | hemoglobiini-a1c,glykoitunut(6128b-hba1c) | mmol/mol | mmol/mol | 754 | 522 | 100% | name+unit+values | 0 | [34, 36, 37, 38, 39, 40, 42, 44, 48] | AF[20,42] AM[20,42] | N[560];A[194] |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11104 | hemoglobiini-a1c,glykoitunut(b-hba1c) | mmol/mol | mmol/mol | 1452 | 796 | 98% | name+unit+values | 0 | [33, 35, 36, 37, 38, 39, 41, 44, 50] | AM[20,42] | N[1109];A[343] |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11105 | hemoglobiini-a1c,verestä | mmol/mol | mmol/mol | 1766 | 1278 | 99% | name+unit+values | 0 | [33, 35, 36, 38, 39, 42, 45, 50, 58] | AF[20,42] AM[20,42] | A[658] |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 11106 | vb-hb-co | % | % | 66974 | 21473 | 99% | name+unit+values | 0 | [0.3, 0.6, 0.8, 0.9, 1.1, 1.2, 1.4, 1.7, 2.2] | AF[0.4,2] AM[0.4,2] MF[0.4,2] MM[0.4,2] | N[26299];A[198];L[6813];H[2469] |  |  | Hemoglobiini, hiilimonoksidi | Venous blood |  | Carboxyhemoglobin/Hemoglobin.total in Venous blood |
| 11107 | vb-hb-co |  |  | 433 | 392 | 1% | name+values | 65.36 | [-0.6, -0.4, -0.2, -0.1, 0.3, 0.9, 1.2, 1.5, 2.3] | AF[0.4,2] AM[0.4,2] | N[18];A[13] | BELOW 5% |  | Hemoglobiini, hiilimonoksidi | Venous blood |  | Carboxyhemoglobin/Hemoglobin.total in Venous blood |
| 11108 | vb-hb-vt | g/l | g/l | 789 | 483 | 62% | name+unit+values | 0 | [111, 125, 132, 138, 143, 147, 152, 159, 166] |  | A[289] |  |  | Hemoglobiini, vieritutkimus | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |
| 11109 | vb-hb-vt |  |  | 417 | 334 | 33% | name+values | 0.24 | [109, 122, 129, 133, 136, 139, 144, 150, 156] |  |  |  |  | Hemoglobiini, vieritutkimus | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |
| 11110 | vb-hemoglobiini,hiilimonoksidi | % | % | 1362 | 561 | 98% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1, 1.1, 1.2, 1.4, 1.6, 2.2] |  |  |  |  |  | Venous blood |  | Carboxyhemoglobin/Hemoglobin.total in Venous blood |

