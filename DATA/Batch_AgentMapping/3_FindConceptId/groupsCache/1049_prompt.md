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
Here is group 1049.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3001079 | Blood group antibody screen [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 2,520,530 |
| 3021070 | Enterovirus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 0 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3038077 | Color of Cerebral spinal fluid | LOINC | TRUE |  | 1.000 | 162,900 |
| 3000809 | Color of Pleural fluid | LOINC | TRUE |  | 1.000 | 120,830 |
| 3036603 | Volume of Urine | LOINC | TRUE | mL | 1.000 | 621,310 |
| 42868497 | Enterovirus IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.950 | 0 |
| 3037431 | Blood group antibody screen.cell II [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.942 | 10,280 |
| 40762533 | Calcium.ionized [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.940 | 1,691,830 |
| 3020614 | Blood group antibody screen.cell I [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.938 | 0 |
| 3016351 | Blood group antibody screen [Presence] in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.934 | 1,444,220 |
| 3035851 | Transitional cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.933 | 2,001,330 |
| 42868498 | Enterovirus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.929 | 0 |
| 3016576 | Blood group antibody screen [Presence] in Serum or Plasma from Donor | LOINC | TRUE |  | 0.928 | 3,570 |
| 44817152 | Blood group antibody screen [Presence] in Serum or Plasma by GEL | LOINC | TRUE |  | 0.922 | 2,990 |
| 3016836 | Blood group antibody screen [Presence] in Serum or Plasma by Prewarmed | LOINC | TRUE |  | 0.920 | 0 |
| 42868499 | Enterovirus IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.917 | 0 |
| 3033086 | Enterovirus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.916 | 0 |
| 3033705 | Calcium.ionized [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.915 | 349,580 |
| 3008953 | Blood group antibody screen [Presence] in Serum or Plasma by Warm absorption | LOINC | TRUE |  | 0.913 | 0 |
| 3046011 | Blood group antibody screen [Presence] in Serum or Plasma by Saline method | LOINC | TRUE |  | 0.913 | 0 |
| 3014715 | Blood group antibody screen [Presence] in Serum or Plasma by Elution | LOINC | TRUE |  | 0.912 | 1,610 |
| 3016122 | Echovirus Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.908 | 0 |
| 3051227 | Blood [Presence] in Urine by Visual | LOINC | TRUE |  | 0.903 | 772,800 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 0.903 | 12,736,890 |
| 3031659 | Enterovirus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.903 | 0 |
| 3042936 | Bacteria identified in Isolate by Culture | LOINC | TRUE |  | 0.902 | 2,444,890 |
| 3964735 | Blood group antibody screen [Presence] in Blood from Newborn | LOINC | TRUE |  | 0.901 | 0 |
| 646767 | Enterovirus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.899 | 0 |
| 40771890 | Blood group antibody screen [Presence] in Cord blood | LOINC | TRUE |  | 0.899 | 1,410 |
| 3019415 | Bacteria identified in Food by Culture | LOINC | TRUE |  | 0.899 | 0 |
| 3008907 | Influenza virus A IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.898 | 1,300 |
| 3007101 | Color of Spun Cerebral spinal fluid | LOINC | TRUE |  | 0.897 | 71,770 |
| 3026128 | IgM IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.897 | 1,150 |
| 3036274 | Echovirus 1 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.897 | 0 |
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.896 | 71,435,870 |
| 42868500 | Enterovirus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.896 | 0 |
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 0.893 | 6,429,010 |
| 3014183 | Mumps virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.892 | 4,940 |
| 3012284 | Measles virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.892 | 8,000 |
| 3015023 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.891 | 3,211,370 |
| 3001460 | Echovirus 30 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.891 | 0 |
| 3020638 | Echovirus 3 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.890 | 0 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 1260114 | Color of Spun Pleural fluid | LOINC | TRUE |  | 0.887 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.886 | 7,019,740 |
| 37397937 | Urine volume | SNOMED | TRUE |  | 0.885 | 8,790 |
| 3001008 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.885 | 11,910,750 |
| 3036911 | Echovirus 4 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.883 | 0 |
| 3025941 | Bacteria identified in Stool by Culture | LOINC | TRUE |  | 0.881 | 307,380 |
| 3015037 | Echovirus 9 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.881 | 0 |
| 3044495 | Bacteria identified in Tissue by Culture | LOINC | TRUE |  | 0.881 | 3,220,380 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3002026 | Herpes virus 6 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.879 | 0 |
| 3039583 | Hepatitis C virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.878 | 0 |
| 3011922 | Hepatitis A virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.878 | 6,270 |
| 3017527 | Rubella virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.875 | 40,910 |
| 3015635 | Cytomegalovirus IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 367,900 |
| 3002236 | Herpes simplex virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 64,800 |
| 3032654 | Enterovirus IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.871 | 0 |
| 3042062 | Epithelial cells.non-squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.871 | 4,094,730 |
| 3011760 | Epithelial cells.extrarenal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.870 | 50,240 |
| 3046266 | Transitional cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.869 | 20,680 |
| 3004761 | Bacteria identified in Water by Culture | LOINC | TRUE |  | 0.869 | 0 |
| 3041671 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Venous blood | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 3036472 | Blood group antibodies identified in Serum or Plasma | LOINC | TRUE |  | 0.867 | 50,730 |
| 3007647 | Enterovirus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.866 | 0 |
| 1469525 | Bacteria identified in Pus by Culture | LOINC | TRUE |  | 0.863 | 0 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 0.863 | 598,290 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3023105 | Blood group antibodies identified in Blood product unit | LOINC | TRUE |  | 0.859 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 37394139 | Other urine volume | SNOMED | TRUE |  | 0.858 | 0 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.857 | 3,020 |
| 1091356 | Transitional cells [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.855 | 0 |
| 3043614 | Bacteria identified in Aspirate by Culture | LOINC | TRUE |  | 0.855 | 55,840 |
| 3033735 | Hepatitis A and B and C 7a panel - Serum | LOINC | TRUE |  | 0.855 | 0 |
| 3036242 | Adenovirus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.855 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 37172360 | Enterovirus IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.849 | 0 |
| 46235209 | Color of Cerebral spinal fluid--3rd tube | LOINC | TRUE |  | 0.848 | 0 |
| 3042175 | Mumps virus IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.847 | 0 |
| 3002222 | Hepatitis E virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.846 | 5,580 |
| 37172310 | Enterovirus IgM antibody in CSF qualitative result | SNOMED | TRUE |  | 0.846 | 0 |
| 3043366 | Epithelial cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.846 | 463,900 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3036426 | Calcium.ionized [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.845 | 24,992,550 |
| 3046825 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.845 | 0 |
| 3021660 | Color of Peritoneal fluid | LOINC | TRUE |  | 0.843 | 170,480 |
| 3032271 | Calcium.ionized [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.843 | 68,400 |
| 647213 | Calcium.ionized [Measurement] in Blood | LOINC | FALSE |  | 0.843 | 0 |
| 3030887 | Echovirus 7 Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.841 | 0 |
| 3030878 | Echovirus 4 Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.840 | 0 |
| 3005332 | Color of Pericardial fluid | LOINC | TRUE |  | 0.840 | 3,100 |
| 3014510 | Echovirus+Coxsackievirus IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.840 | 0 |
| 3017219 | Rubella virus IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.839 | 0 |
| 46235208 | Color of Cerebral spinal fluid--2nd tube | LOINC | TRUE |  | 0.837 | 0 |
| 3010739 | Spermatozoa Viable/Spermatozoa in Semen | LOINC | TRUE | % | 0.837 | 3,890 |
| 3033996 | Cytomegalovirus IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.837 | 0 |
| 37168531 | Presence of blood in urine | SNOMED | TRUE |  | 0.834 | 0 |
| 40762532 | Calcium.ionized [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.834 | 1,625,070 |
| 46235207 | Color of Cerebral spinal fluid--1st tube | LOINC | TRUE |  | 0.833 | 0 |
| 3035279 | Calcium.ionized [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.831 | 544,330 |
| 46235210 | Color of Cerebral spinal fluid--4th tube | LOINC | TRUE |  | 0.828 | 0 |
| 3021349 | Rotavirus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.827 | 0 |
| 40762535 | Calcium.ionized [Mass/volume] adjusted to pH 7.4 in Venous blood by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mg/L | 0.827 | 0 |
| 648132 | Enterovirus RNA [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.825 | 0 |
| 3012997 | Blood group antibodies identified in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.825 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.823 | 192,170 |
| 3021119 | Calcium.ionized [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.823 | 5,502,240 |
| 3011653 | Blood group antibodies identified in Serum or Plasma from Donor | LOINC | TRUE |  | 0.822 | 0 |
| 3023410 | Appearance of Cerebral spinal fluid | LOINC | TRUE |  | 0.821 | 117,320 |
| 4016792 | I blood group antibody identification | SNOMED | TRUE |  | 0.820 | 0 |
| 3012565 | Volume of 24 hour Urine | LOINC | TRUE | mL | 0.816 | 1,170,300 |
| 42869325 | Rabies virus Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.813 | 0 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.813 | 795,060 |
| 3014083 | Enterovirus RNA [Presence] in Cerebral spinal fluid by Probe | LOINC | TRUE |  | 0.813 | 0 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.811 | 10,082,680 |
| 3035456 | Hepatitis A virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.810 | 1,345,810 |
| 3041133 | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.809 | 0 |
| 3044287 | Blood group antibodies identified in Blood by Chromogenic method | LOINC | TRUE |  | 0.806 | 0 |
| 3023464 | Influenza virus A Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.806 | 0 |
| 42868412 | Herpes simplex virus 1 IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.804 | 0 |
| 40765960 | DNA double strand IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.804 | 0 |
| 3041329 | Measles virus IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.804 | 0 |
| 3038956 | Rubella virus IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.803 | 0 |
| 46237023 | Hepatitis B virus core and surface Ab and surface Ag panel - Serum | LOINC | TRUE |  | 0.803 | 0 |
| 3038803 | Rubella virus IgG Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.802 | 0 |
| 44787060 | Measles virus IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.801 | 0 |
| 42596485 | Discoloration of cerebrospinal fluid | SNOMED Veterinary | FALSE |  | 0.800 | 0 |
| 4145209 | Hourly urine volume | SNOMED | TRUE |  | 0.800 | 0 |
| 3045030 | Measles virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.799 | 22,580 |
| 3017157 | Echovirus 4 Ab [Presence] in Serum | LOINC | TRUE |  | 0.798 | 0 |
| 40760563 | CV2 Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.798 | 0 |
| 40763951 | Prothrombin time (PT) in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | s | 0.798 | 0 |
| 3022345 | Volume of 8 hour Urine | LOINC | TRUE | mL | 0.797 | 0 |
| 3020381 | Volume of 2 hour Urine | LOINC | TRUE | mL | 0.796 | 0 |
| 40763953 | Color of Pleural fluid from Fetus | LOINC | TRUE |  | 0.796 | 0 |
| 3015579 | Color of Body fluid | LOINC | TRUE |  | 0.796 | 1,978,170 |
| 1259679 | Color of Spun Pericardial fluid | LOINC | TRUE |  | 0.795 | 0 |
| 36660125 | Hepatitis B virus surface Ag and Hepatitis B virus e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.795 | 0 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.795 | 11,072,790 |
| 3014553 | Volume of 10 hour Urine | LOINC | TRUE | mL | 0.793 | 0 |
| 3017835 | Volume of 4 hour Urine | LOINC | TRUE | mL | 0.792 | 0 |
| 3015227 | Volume of 5 hour Urine | LOINC | TRUE | mL | 0.790 | 0 |
| 3046451 | Rubella virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.785 | 1,060 |
| 1175765 | Influenza virus A Ab/Positive control in Serum by Immunoassay | LOINC | TRUE | 1 | 0.784 | 0 |
| 3015789 | Blood group antigens present [Identifier] in Blood | LOINC | TRUE |  | 0.783 | 3,460 |
| 3014891 | Appearance of Pleural fluid | LOINC | TRUE |  | 0.782 | 117,490 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.781 | 0 |
| 4013279 | D blood group antibody identification | SNOMED | TRUE |  | 0.780 | 0 |
| 40762029 | Hepatitis E virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.779 | 0 |
| 3000168 | Bluetongue virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.777 | 0 |
| 3000590 | Rinderpest virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.777 | 0 |
| 3039653 | Herpes virus 6 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.777 | 0 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.776 | 0 |
| 3040469 | Prothrombin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.776 | 0 |
| 1259551 | Color of Spun Peritoneal fluid | LOINC | TRUE |  | 0.776 | 0 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.776 | 359,320 |
| 3033959 | Influenza virus A Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.776 | 0 |
| 36659896 | Hepatitis C virus Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.775 | 0 |
| 36660732 | Hepatitis B virus DNA panel - Serum or Plasma | LOINC | TRUE |  | 0.775 | 0 |
| 4016101 | H blood group antibody identification | SNOMED | TRUE |  | 0.774 | 0 |
| 36660589 | Hepatitis B virus core Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.774 | 0 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.774 | 45,060 |
| 37019903 | Hepatitis A and B and C virus immunity AndOr previous exposure panel - Serum or Plasma | LOINC | TRUE |  | 0.774 | 0 |
| 3001729 | Color of Synovial fluid | LOINC | TRUE |  | 0.774 | 149,080 |
| 4016659 | S blood group antibody identification | SNOMED | TRUE |  | 0.773 | 0 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.773 | 0 |
| 36660011 | Hepatitis B virus surface Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.772 | 0 |
| 1091858 | Prothrombin time (PT) factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE |  | 0.766 | 0 |
| 3043450 | Prothrombin time (PT) factor substitution in Platelet poor plasma by Coagulation assay --1H post incubation with 1:4 normal plasma | LOINC | TRUE | s | 0.757 | 0 |
| 3046608 | Prothrombin time (PT) factor substitution in Platelet poor plasma by Coagulation assay --1H post incubation with normal plasma | LOINC | TRUE | s | 0.757 | 5,340 |
| 3034426 | Prothrombin time (PT) | LOINC | TRUE | s | 0.756 | 241,198,140 |
| 3046589 | Prothrombin time (PT) factor substitution in Platelet poor plasma by Coagulation assay --2H post incubation with 1:4 normal plasma | LOINC | TRUE | s | 0.756 | 0 |
| 46237003 | Prothrombin activity [Units/volume] in Platelet poor plasma by Coagulation assay --immediately after addition of factor II depleted plasma | LOINC | TRUE | 10*3.[iU]/L | 0.753 | 0 |
| 4092643 | Urinary flow rate | SNOMED | TRUE |  | 0.744 | 0 |
| 4065661 | Cerebrospinal fluid appearance | SNOMED | TRUE |  | 0.743 | 0 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.741 | 1,355,120 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.740 | 38,093,470 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.734 | 0 |
| 3049954 | Spermatozoa Nonviable/Spermatozoa in Semen | LOINC | TRUE | % | 0.730 | 0 |
| 4090666 | Flow volume loop flow rate | SNOMED | TRUE |  | 0.723 | 157,940 |
| 3000606 | Spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.716 | 52,490 |
| 3017840 | Spermatozoa Motile/Spermatozoa in Semen | LOINC | TRUE | % | 0.714 | 34,470 |
| 4193645 | Gas flow rate (v) | SNOMED | TRUE |  | 0.713 | 0 |
| 3023258 | Spermatozoa Normal/Spermatozoa in Semen | LOINC | TRUE | % | 0.712 | 13,490 |
| 3029083 | Spermatozoa Motile [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.704 | 44,440 |
| 3018977 | Spermatozoa Progressive/Spermatozoa in Semen | LOINC | TRUE | % | 0.703 | 8,430 |
| 1259891 | Spermatozoa Viable/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.699 | 0 |
| 4064992 | Respiratory flow rate | SNOMED | TRUE |  | 0.693 | 0 |
| 44809215 | Maximum peak flow rate | SNOMED | TRUE |  | 0.644 | 0 |
| 4090801 | Average urinary flow rate | SNOMED | TRUE |  | 0.644 | 0 |
| 3030369 | Platelet associated IgG Ab/IgM Ab [Ratio] in Blood | LOINC | TRUE |  | 0.642 | 0 |
| 3039998 | Platelet aggregation arachidonate induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.637 | 28,290 |
| 4141684 | Delivered oxygen flow rate | SNOMED | TRUE |  | 0.636 | 20,019,860 |
| 3042234 | Platelet aggregation ADP induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.633 | 6,530 |
| 21491243 | Platelet aggregation thrombin receptor activating peptide-6 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.632 | 0 |
| 37174422 | Platelet/neutrophil count ratio in blood | SNOMED | TRUE |  | 0.630 | 0 |
| 3032078 | Adenosine triphosphate/Adenosine diphosphate [Mass Ratio] in Blood | LOINC | TRUE | 1 | 0.629 | 0 |
| 21491244 | Platelet aggregation adenosine diphosphate+prostaglandin E1 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.628 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.627 | 18,125,380 |
| 40488828 | Average peak flow rate | SNOMED | TRUE |  | 0.625 | 0 |
| 4197461 | Peak flow rate (respiratory) | SNOMED | TRUE |  | 0.622 | 214,050 |
| 45769787 | Substitution flow rate | SNOMED | TRUE |  | 0.621 | 0 |
| 43533700 | Adenosine triphosphate/Adenosine diphosphate [Entitic molar ratio] in Platelets | LOINC | TRUE | 1 | 0.617 | 0 |
| 4094433 | Platelet aggregation ratio measurement | SNOMED | TRUE |  | 0.615 | 0 |
| 3039856 | Temperature of Skin | LOINC | TRUE |  | 0.573 | 5,105,060 |
| 40763790 | Room temperature | LOINC | TRUE |  | 0.556 | 0 |
| 3020891 | Body temperature | LOINC | TRUE |  | 0.545 | 1,936,061,220 |
| 21490745 | Skin temperature setting Infant microenvironment | LOINC | TRUE |  | 0.543 | 0 |
| 21490788 | Temperature difference | LOINC | TRUE |  | 0.542 | 0 |
| 3016778 | Body temperature 24 hour minimum | LOINC | TRUE |  | 0.539 | 0 |
| 4082632 | Body temperature medium | SNOMED | TRUE |  | 0.536 | 0 |
| 3025926 | Body temperature - Core | LOINC | TRUE |  | 0.536 | 0 |
| 1988377 | Body temperature - Hand surface | LOINC | TRUE |  | 0.535 | 0 |
| 3009553 | Body temperature at First encounter | LOINC | TRUE |  | 0.534 | 155,010 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2132 | -vi |  |  | 110 | 98 | 100% | name | 100 |  |  |  |  |  |  |  | Culture | Bacteria identified by Culture |
| 2133 | b-vara |  |  | 256 | 195 | 100% | name | 100 |  |  | N[87] |  |  |  | Blood |  |  |
| 2134 | b-varaspr |  |  | 331 | 157 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 2135 | b-vasp | % | % | 173 | 165 | 71% | name+unit+values | 0.58 | [16, 23, 29, 35, 39, 50, 57, 62, 75] |  |  |  |  |  | Blood |  | Platelet VASP phosphorylation [Ratio] in Blood |
| 2136 | b-vrab-ne |  |  | 374 | 273 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Blood group antibody screen [Presence] in Blood |
| 2137 | b-vrabtnä |  |  | 118 | 84 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Blood group antibodies identified in Blood |
| 2138 | b-vrabtu |  |  | 248 | 122 | 100% | name | 100 |  |  | N[64];A[64] |  |  |  | Blood |  | Blood group antibodies identified in Blood |
| 2139 | b-vrabtu4 |  |  | 314 | 218 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Blood group antibodies identified in Blood |
| 2140 | b-vrabtus |  |  | 327 | 205 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Blood group antibodies identified in Blood |
| 2141 | hb-vieri |  |  | 396 | 229 | 100% | name+values | 0 | [97, 109, 118, 126, 131, 135, 140, 145, 152] | AF[117,168] | N[280];L[108];H[8] |  |  |  | Hemoglobin |  | Hemoglobin [Mass/volume] in Blood |
| 2142 | li-evirab |  |  | 140 | 130 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Enterovirus Ab in Cerebral spinal fluid |
| 2143 | li-evirabm |  |  | 313 | 283 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Cerebrospinal fluid |  | Enterovirus IgM Ab [Presence] in Cerebral spinal fluid |
| 2144 | li-varlikv |  |  | 111 | 96 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |  |
| 2145 | li-vireia |  |  | 173 | 164 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Virus Ab in Cerebral spinal fluid by Immunoassay |
| 2146 | li-väri |  |  | 162 | 135 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Color of Cerebral spinal fluid |
| 2147 | li-värinat |  |  | 393 | 254 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Color of Cerebral spinal fluid |
| 2148 | li-värisup |  |  | 139 | 113 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Color of Cerebral spinal fluid supernatant |
| 2149 | p-varmtr | s | s | 1488 | 1152 | 93% | name+unit+values | 0 | [17, 18, 19, 19, 20, 20, 21, 22, 23] |  | N[948] |  |  |  | Plasma |  | Prothrombin time (PT) in Serum or Plasma by Coagulation assay |
| 2150 | p-varmtr |  |  | 111 | 107 | 7% | name | 100 |  |  | N[65] | ABOVE 13% |  |  | Plasma |  | Prothrombin time (PT) in Serum or Plasma by Coagulation assay |
| 2151 | p-varmtt | % | % | 1494 | 1154 | 93% | name+unit+values | 0 | [41, 74, 84, 92, 99, 104, 111, 119, 131] |  | N[955] |  |  |  | Plasma |  | Prothrombin time (PT) [Relative activity] in Serum or Plasma by Coagulation assay |
| 2152 | p-varmtt |  |  | 105 | 103 | 7% | name | 100 |  |  | N[58] | ABOVE 11% |  |  | Plasma |  | Prothrombin time (PT) [Relative activity] in Serum or Plasma by Coagulation assay |
| 2153 | p-vrabne |  |  | 374 | 273 | 100% | name | 100 |  |  |  | NEG 94% |  |  | Plasma |  | Blood group antibody screen [Presence] in Serum or Plasma |
| 2154 | pf-väri |  |  | 163 | 119 | 100% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Color of Pleural fluid |
| 2155 | pt-vartspq |  |  | 144 | 141 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2156 | pt-warm |  |  | 282 | 121 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Warm detection threshold [Temperature] |
| 2157 | s-evirab |  |  | 156 | 150 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Enterovirus Ab in Serum |
| 2158 | s-evirabm |  |  | 241 | 227 | 100% | name | 100 |  |  |  | NEG 88% |  |  | Serum |  | Enterovirus IgM Ab [Presence] in Serum |
| 2159 | s-evircf | titre | titre | 416 | 360 | 39% | name+unit+values | 0 | [8, 8, 8, 8, 8, 16, 16, 16, 32] |  | N[7] |  |  |  | Serum |  | Enterovirus Ab [Titer] in Serum by Complement fixation |
| 2160 | s-evircf |  |  | 644 | 562 | 61% | name | 95.81 |  |  | N[31] | BELOW 91% |  |  | Serum |  | Enterovirus Ab [Titer] in Serum by Complement fixation |
| 2161 | s-vara |  |  | 469 | 358 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2162 | s-varah |  |  | 257 | 76 | 100% | name | 100 |  |  | N[7] |  |  |  | Serum |  |  |
| 2163 | s-verialt |  |  | 169 | 137 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | HIV and Hepatitis B and Hepatitis C panel - Serum |
| 2164 | s-vireia |  |  | 224 | 207 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Virus Ab in Serum by Immunoassay |
| 2165 | s-viseabm | au/ml | au/ml | 128 | 107 | 14% | name+unit+values | 0 | [7, 7, 8, 11, 12, 14, 15, 17, 23] |  | A[15] |  |  |  | Serum |  | Virus IgM Ab [Units/volume] in Serum |
| 2166 | s-viseabm |  |  | 765 | 601 | 86% | name+values | 63.66 | [8, 13, 17, 22, 25, 30, 34, 45, 73] | AF[,18] AM[,18] | N[88];A[154];H[76] | ABOVE 5%, BELOW 10% |  |  | Serum |  | Virus IgM Ab [Units/volume] in Serum |
| 2167 | sp-vital |  |  | 115 | 102 | 86% | name | 100 |  |  |  |  |  |  | Sperm / semen |  | Spermatozoa.viable/Spermatozoa.total in Semen |
| 2168 | tark4 |  |  | 427 | 387 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2169 | u-varabak |  |  | 206 | 133 | 100% | name | 100 |  |  |  |  |  |  | Urine |  |  |
| 2170 | u-veri-0 |  |  | 129 | 83 | 100% | name | 100 |  |  | A[24] | POS 19%, NEG 81% |  |  | Urine |  | Blood [Presence] in Urine |
| 2171 | u-väliepi | u/field | u/field | 194 | 155 | 93% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 1, 2] |  |  |  |  |  | Urine |  | Epithelial cells.transitional [#/area] in Urine sediment by Microscopy high power field |
| 2172 | u-välimep | u/field | u/field | 200 | 179 | 71% | name+unit+values | 4.5 | [1, 1, 1, 1, 1, 1, 1, 1, 2] |  |  |  |  |  | Urine |  | Epithelial cells.transitional [#/area] in Urine sediment by Microscopy high power field |
| 2173 | vb-veion |  |  | 160 | 50 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Calcium.ionized in Venous blood |
| 2174 | veri |  |  | 140 | 113 | 100% | name | 86.43 |  |  | N[57] | POS 6%, NEG 77% |  |  |  |  | Blood [Presence] in Urine |
| 2175 | veri-toim |  |  | 198 | 97 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2176 | vi | form | form | 101 | 85 | 29% | name+unit | 100 |  |  |  |  |  |  |  |  | Bacteria identified by Culture |
| 2177 | vi |  |  | 251 | 217 | 71% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified by Culture |
| 2178 | virtaus |  |  | 157 | 75 | 96% | name | 100 |  |  |  |  |  |  |  |  | Flow rate |
| 2179 | virtsam. | ml | ml | 1044 | 503 | 75% | name+unit+values | 0.48 | [460, 650, 900, 1100, 1500, 1700, 2000, 2400, 2900] |  | N[11] |  |  |  |  |  | Volume of Urine |
| 2180 | virtsam. |  |  | 348 | 209 | 25% | name+values | 12.07 | [300, 440, 510, 600, 700, 850, 1100, 1700, 2400] |  | N[312] |  |  |  |  |  | Volume of Urine |

