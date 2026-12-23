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
Here is group 200.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3013603 | Prostate specific Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 64,853,740 |
| 3001784 | Prostate Specific Ag Free/Prostate specific Ag.total in Serum or Plasma | LOINC | TRUE | % | 0.970 | 2,174,130 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.960 | 1,397,470 |
| 42529229 | Prostate specific Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.934 | 470,000 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.933 | 73,930 |
| 3037249 | Prostate specific Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 0 |
| 3001138 | Prostate Specific Ag Free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.910 | 109,040 |
| 42529562 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.909 | 33,990 |
| 3042793 | Prostate specific Ag.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.903 | 35,240 |
| 3039443 | Prostate specific Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.898 | 219,780 |
| 43055410 | Prostate Specific Ag Free/Prostate specific Ag.total [Pure mass fraction] in Serum or Plasma | LOINC | TRUE |  | 0.896 | 0 |
| 40762330 | Prostate Specific Ag Free [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.896 | 817,280 |
| 3036349 | Prostate Specific Ag Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.894 | 7,430 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.894 | 0 |
| 649172 | Prostate Specific Ag Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.894 | 0 |
| 3032915 | Prostate specific Ag [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3038011 | Prostate specific Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.884 | 0 |
| 3052038 | Prostate specific Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.884 | 385,950 |
| 3037098 | Prostate Specific Ag Free [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.882 | 0 |
| 40762329 | Prostate Specific Ag Free/Prostate specific Ag.total in Body fluid | LOINC | TRUE | % | 0.861 | 3,770 |
| 40762328 | Prostate Specific Ag Free/Prostate specific Ag.total in Pleural fluid | LOINC | TRUE | % | 0.834 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8795 | p-prostataspesifantigeeni,sms-viestillätulos | ug/l | ug/l | 490 | 122 | 61% | name+unit+values | 0 | [0.07, 0.11, 0.16, 0.21, 0.3, 0.41, 0.62, 1.32, 4.8] |  | A[48] |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8796 | p-prostataspesifantigeeni,sms-viestillätulos |  |  | 316 | 78 | 39% | name | 100 |  |  |  | BELOW 100% |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8797 | p-prostataspesifinenantigeeni | ug/l | ug/l | 10259 | 5634 | 90% | name+unit+values | 0.06 | [0.21, 0.43, 0.68, 0.98, 1.37, 1.92, 2.9, 4.48, 7.98] | AM[0,6.5] | N[804];A[1640] |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8798 | p-prostataspesifinenantigeeni |  |  | 1137 | 486 | 10% | name | 99.03 |  | AM[0,6.5] | N[14] | BELOW 93% |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8799 | p-prostataspesifinenantigeeni,kokonais | ug/l | ug/l | 726 | 569 | 100% | name+unit+values | 0 | [0, 0.3, 0.6, 0.9, 1.3, 1.9, 2.7, 4, 6.8] |  | N[66];A[8];H[89] |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8800 | p-prostataspesifinenantigeeni,plasmasta | ug/l | ug/l | 126 | 124 | 95% | name+unit+values | 0 | [0.24, 0.46, 0.63, 0.84, 1.06, 1.24, 1.94, 2.41, 5.1] | AM[0,6.5] | N[117];H[9] |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8801 | p-prostataspesifinenantigeeni,suh.sis.paketin |  |  | 152 | 90 | 88% | name | 100 |  |  | N[152] |  |  |  | Plasma |  | Prostate specific Ag and Prostate specific Ag.free panel - Serum or Plasma |
| 8802 | p-prostataspesifinenantigeeni,suhde | % | % | 1671 | 1074 | 51% | name+unit+values | 0 | [10.1, 13, 16, 18.6, 21.2, 24.3, 27.5, 31.4, 38.3] | AM[26,100] | N[180];A[129];L[70] |  |  |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8803 | p-prostataspesifinenantigeeni,suhde |  |  | 1621 | 1103 | 49% | name | 100 |  | AM[26,100] | N[435] |  |  |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8804 | p-prostataspesifinenantigeeni,suhde,plasmasta | % | % | 520 | 390 | 28% | name+unit+values | 0 | [12, 16, 20, 23, 26, 29, 33, 37, 44] |  | A[87] |  |  |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8805 | p-prostataspesifinenantigeeni,suhde,plasmasta |  |  | 1307 | 1058 | 72% | name | 100 |  |  |  |  |  |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8806 | p-prostataspesifinenantigeeni,vapaa | ug/l | ug/l | 1819 | 1224 | 41% | name+unit+values | 0 | [0.4, 0.5, 0.6, 0.7, 0.8, 1, 1.1, 1.35, 1.7] |  | N[118] |  |  |  | Plasma |  | Prostate specific Ag.free [Mass/volume] in Serum or Plasma |
| 8807 | p-prostataspesifinenantigeeni,vapaa |  |  | 2659 | 2268 | 59% | name+values | 77.62 | [0.38, 0.52, 0.62, 0.7, 0.8, 0.93, 1.1, 1.3, 1.6] |  | N[286] |  |  |  | Plasma |  | Prostate specific Ag.free [Mass/volume] in Serum or Plasma |
| 8808 | p-prostataspesifinenantigeeni,vapaa,osuus | % | % | 319 | 242 | 33% | name+unit+values | 0 | [13, 17, 19, 22, 25, 28, 32, 36, 42] |  | A[50] |  |  |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8809 | p-prostataspesifinenantigeeni,vapaa,osuus |  |  | 657 | 549 | 67% | name | 100 |  |  | N[19] |  |  |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8810 | p-prostataspesifinenantigeeni,vapaajakokonais |  |  | 1563 | 1496 | 99% | name+values | 2.56 | [0.3, 0.59, 0.84, 1.1, 1.5, 2, 2.8, 4.1, 6.4] | AM[,6.5] | N[1370];A[187] | BELOW 3% |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8811 | p-prostataspesifinenantigeenivapaa/kokonais-suh |  |  | 653 | 517 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8812 | p-prostataspesifinenantigeenivapaanjakok.psa: | % | % | 185 | 146 | 100% | name+unit+values | 0 | [9, 11, 14, 16, 19, 22, 25, 28, 34] |  | A[7];L[62] |  |  |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8813 | p-psa | ug/l | ug/l | 469764 | 94516 | 88% | name+unit+values | 0.19 | [0.26, 0.53, 0.82, 1.2, 1.7, 2.47, 3.6, 5.6, 9.64] | AM[0,6.5] | N[101761];A[59291];H[27798];HH[27] |  | P -Prostataspesifinen antigeeni |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8814 | p-psa |  |  | 66771 | 18537 | 12% | name | 100 |  | AM[0,6.5] | N[18461];A[68] | ABOVE <1%, BELOW 68% | P -Prostataspesifinen antigeeni |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8815 | p-psa-suh | % | % | 122704 | 34466 | 49% | name+unit+values | 0.01 | [8, 11, 14, 16.1, 19, 21.9, 25, 29, 35] | AM[15,] | N[14696];A[10711];L[2526];H[1787] |  | P -Prostataspesifinen antigeeni, suhde |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8816 | p-psa-suh | form | form | 1066 | 375 | 0% | name+unit+values | 0 | [10, 13, 15, 17, 20, 22, 25, 29, 35] | AM[18,] | N[666];A[387] |  | P -Prostataspesifinen antigeeni, suhde |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8817 | p-psa-suh | ug/l | ug/l | 253 | 133 | 0% | name+unit+values | 0 | [0.19, 0.3, 0.39, 0.51, 0.69, 1.03, 1.33, 1.81, 2.72] |  | H[11] |  | P -Prostataspesifinen antigeeni, suhde |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8818 | p-psa-suh |  |  | 126447 | 39655 | 50% | name | 100 |  | AM[15,] | N[14278];A[12];L[135] | BELOW <1% | P -Prostataspesifinen antigeeni, suhde |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8819 | p-psa-v | ug/l | ug/l | 158627 | 49035 | 87% | name+unit+values | 0.01 | [0.23, 0.34, 0.45, 0.56, 0.69, 0.8, 1, 1.2, 1.7] | AM[0,4.5] | N[26029];A[16] |  | P -Prostataspesifinen antigeeni, vapaa |  | Plasma | Free or unconjugated | Prostate specific Ag.free [Mass/volume] in Serum or Plasma |
| 8820 | p-psa-v |  |  | 24278 | 12360 | 13% | name | 100 |  |  | N[2833] | ABOVE <1%, BELOW 34% | P -Prostataspesifinen antigeeni, vapaa |  | Plasma | Free or unconjugated | Prostate specific Ag.free [Mass/volume] in Serum or Plasma |
| 8821 | prostataspesifinenantigeeni | ug/l | ug/l | 5107 | 3703 | 95% | name+unit+values | 0 | [0.33, 0.57, 0.81, 1.1, 1.5, 1.9, 2.5, 3.5, 5.4] | AM[,6.5] | N[4627];H[403] |  |  |  |  |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8822 | prostataspesifinenantigeeni |  |  | 284 | 188 | 5% | name | 100 |  | AM[0,6.5] | N[214] | BELOW 68% |  |  |  |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8823 | prostataspesifinenantigeeni,kokonais | ug/l | ug/l | 178 | 122 | 100% | name+unit+values | 0 | [0.5, 0.6, 0.8, 0.9, 1.2, 1.4, 1.9, 2.9, 4.5] |  | N[149] |  |  |  |  |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8824 | prostataspesifinenantigeeni,osatutkimus | ug/l | ug/l | 363 | 271 | 88% | name+unit+values | 0 | [0.2, 0.5, 0.7, 1, 1.3, 1.7, 2.4, 3.9, 6] |  | A[41] |  |  |  |  |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8825 | prostataspesifinenantigeeni,osuus | % | % | 111 | 59 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8826 | prostataspesifinenantigeeni,suhde | % | % | 2853 | 2026 | 60% | name+unit+values | 0 | [11.3, 15, 17.5, 20, 22.5, 25.2, 28.1, 32.3, 37.8] | AM[26,100] |  |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8827 | prostataspesifinenantigeeni,suhde |  |  | 1871 | 1454 | 40% | name | 100 |  |  |  |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8828 | prostataspesifinenantigeeni,totaali | ug/l | ug/l | 109 | 72 | 100% | name+unit+values | 0 | [0.5, 0.7, 0.8, 0.8, 1, 1.1, 1.4, 2, 3.3] |  | N[100];A[9] |  |  |  |  |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8829 | prostataspesifinenantigeeni,vapaa | ug/l | ug/l | 303 | 238 | 75% | name+unit+values | 0 | [0.23, 0.3, 0.4, 0.5, 0.56, 0.7, 0.8, 0.9, 1.2] |  | N[281] |  |  |  |  |  | Prostate specific Ag.free [Mass/volume] in Serum or Plasma |
| 8830 | prostataspesifinenantigeeni,vapaa(4900p-psa-v) | ug/l | ug/l | 113 | 62 | 100% | name+unit+values | 0 | [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.2, 1.3] |  | N[113] |  |  |  |  |  | Prostate specific Ag.free [Mass/volume] in Serum or Plasma |
| 8831 | prostataspesifinenantigeeni,vapaa(p-psa-v) | ug/l | ug/l | 113 | 65 | 100% | name+unit+values | 0 | [0.4, 0.5, 0.5, 0.6, 0.6, 0.7, 0.8, 0.9, 1.3] |  | N[113] |  |  |  |  |  | Prostate specific Ag.free [Mass/volume] in Serum or Plasma |
| 8832 | prostataspesifinenantigeeni,vapaa,osuus,seerumista |  |  | 2087 | 850 | 100% | name | 100 |  |  | N[140] |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8833 | prostataspesifinenantigeeni,vapaa/kokonais-suhde,osatutk.4637eikiinnit. | % | % | 242 | 118 | 100% | name+unit+values | 0 | [9, 13, 16, 18, 20, 23, 27, 31, 38] |  | A[17];L[40] |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8834 | prostataspesifinenantigeeni,vapaanosuus(vainlaboratorionkäytössä) | % | % | 1664 | 712 | 100% | name+unit+values | 0 | [10, 13, 16, 19, 21, 24, 26, 29, 35] |  |  |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8835 | prostataspesifinenantigeenivapaa/kokonaispitois | % | % | 144 | 97 | 100% | name+unit+values | 0 | [10.6, 13.6, 16.4, 20.3, 22.2, 23.8, 26.9, 32.6, 37.9] |  |  |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8836 | s-prostataspesifinenantigeeni | ug/l | ug/l | 101 | 84 | 20% | name+unit+values | 0 | [0.5, 0.7, 0.83, 0.98, 1.1, 1.3, 1.7, 2.5, 3.3] | AM[0,3.8] | N[91];A[10] |  |  |  | Serum |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8837 | s-prostataspesifinenantigeeni |  |  | 414 | 311 | 80% | name+values | 12.32 | [0.3, 0.5, 0.7, 1, 1.3, 1.7, 2, 3.1, 5.3] | AM[,6.5] | N[367];A[33] | BELOW 9% |  |  | Serum |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8838 | s-prostataspesifinenantigeeni,kokonais | ug/l | ug/l | 8455 | 4334 | 86% | name+unit+values | 0.05 | [0.3, 0.5, 0.8, 1.1, 1.6, 2.2, 3.2, 4.9, 8] | AM[,6.5] | N[1720];A[1075];H[427] |  |  |  | Serum |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8839 | s-prostataspesifinenantigeeni,kokonais |  |  | 1402 | 569 | 14% | name+values | 95.15 | [0.3, 0.6, 0.7, 0.9, 1.2, 1.7, 2.3, 3.4, 5.3] | AM[,6.5] | N[387] | BELOW 94% |  |  | Serum |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8840 | s-prostataspesifinenantigeeni,vapaa | ug/l | ug/l | 1262 | 816 | 94% | name+unit+values | 0 | [0.39, 0.49, 0.6, 0.69, 0.8, 0.97, 1.1, 1.3, 1.8] |  | N[704] |  |  |  | Serum |  | Prostate specific Ag.free [Mass/volume] in Serum or Plasma |
| 8841 | s-prostataspesifinenantigeeni,vapaa,osuus |  |  | 4299 | 2945 | 100% | name | 100 |  |  | N[112] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8842 | s-prostataspesifinenantigeeni,vapaa,osuus(ko) |  |  | 306 | 153 | 100% | name | 100 |  |  | N[306] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8843 | s-prostataspesifinenantigeeni,vapaa/kokonais-su | % | % | 832 | 603 | 100% | name+unit+values | 0 | [13, 16, 18, 21, 24, 28, 31, 35, 42] |  | A[131] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8844 | s-prostataspesifinenantigeeni,vapaa/kokonais-suhde | % | % | 1719 | 913 | 95% | name+unit+values | 0.06 | [10, 13, 15, 18, 20, 23, 26, 31, 37] | AM[15,] | N[528];A[274];L[155] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8845 | s-prostataspesifinenantigeeni,vapaa/totaali | % | % | 5329 | 2539 | 89% | name+unit+values | 0 | [7.9, 10.4, 12.9, 15, 17.6, 20.3, 23.6, 27.7, 34] |  | N[1564] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8846 | s-prostataspesifinenantigeeni,vapaa/totaali |  |  | 640 | 586 | 11% | name+values | 7.19 | [10.8, 13.2, 16.3, 19.4, 21.6, 23.7, 26.2, 29, 32.6] |  |  |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8847 | s-prostataspesifinenantigeeni,vapaansuhde |  |  | 126 | 112 | 81% | name | 100 |  |  |  |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8848 | s-prostataspesifinenantigeenivap/tot-suhde | % | % | 522 | 304 | 100% | name+unit+values | 0 | [10, 13, 15, 17, 20, 22, 25, 30, 36] |  | N[7];A[176] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8849 | s-psa | ug/l | ug/l | 103374 | 44515 | 95% | name+unit+values | 0 | [0.39, 0.57, 0.75, 0.96, 1.24, 1.63, 2.26, 3.3, 5.4] | AM[,4.5] | N[30083];A[3829];AA[13];H[7924];HH[24] |  | S -Prostataspesifinen antigeeni |  | Serum |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8850 | s-psa |  |  | 5115 | 2118 | 5% | name | 100 |  | AM[,6.5] | N[752];A[17];AA[16];L[6] | ABOVE <1%, BELOW 51% | S -Prostataspesifinen antigeeni |  | Serum |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8851 | s-psa-suh | % | % | 16800 | 8352 | 15% | name+unit+values | 0.01 | [11.19, 14.35, 17, 19, 21.02, 24, 27, 30.93, 37] | AM[15,] | N[3616];A[397];L[3343];H[173] |  | S -Prostataspesifinen antigeeni, vapaa, osuus; S -Prostataspesifinen antigeeni, suhde |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8852 | s-psa-suh | ug/l | ug/l | 137 | 95 | 0% | name+unit+values | 0 | [0.39, 0.57, 0.75, 0.99, 1.1, 1.39, 1.7, 2.1, 2.9] |  | N[64] |  | S -Prostataspesifinen antigeeni, vapaa, osuus; S -Prostataspesifinen antigeeni, suhde |  | Serum |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 8853 | s-psa-suh |  |  | 97294 | 32235 | 85% | name+values | 99.28 | [0.33, 8, 10, 11, 13, 14, 15, 20, 28] | AM[15,] | N[10263];A[385];L[1516] |  | S -Prostataspesifinen antigeeni, vapaa, osuus; S -Prostataspesifinen antigeeni, suhde |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 8854 | s-psa-v | ug/l | ug/l | 24580 | 11128 | 36% | name+unit+values | 0 | [0.4, 0.5, 0.588, 0.67, 0.767, 0.88, 1, 1.2, 1.59] |  | N[2409] |  | S -Prostataspesifinen antigeeni, vapaa |  | Serum | Free or unconjugated | Prostate specific Ag.free [Mass/volume] in Serum or Plasma |
| 8855 | s-psa-v |  |  | 43048 | 23686 | 64% | name+values | 99.69 | [0.2, 0.26, 0.35, 0.45, 0.55, 0.65, 0.81, 1.09, 1.67] |  | N[6361] | BELOW <1% | S -Prostataspesifinen antigeeni, vapaa |  | Serum | Free or unconjugated | Prostate specific Ag.free [Mass/volume] in Serum or Plasma |

