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
Here is group 1160.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 233,686,740 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 11,270 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 17,390 |
| 3002069 | Alkaline phosphatase.bone/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 1.000 | 107,140 |
| 3035062 | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 2,690 |
| 3036185 | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 44,200 |
| 3015054 | Lactate dehydrogenase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE |  | 1.000 | 31,940 |
| 3008581 | Lactate dehydrogenase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE |  | 1.000 | 14,500 |
| 3016436 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 11,396,950 |
| 3012110 | Lysozyme [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 16,840 |
| 40758047 | Lysozyme [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 1.000 | 0 |
| 3036955 | Alkaline phosphatase.liver/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 1.000 | 100,890 |
| 3044539 | Alkaline phosphatase.intestinal [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 40759057 | Lysozyme [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 1.000 | 0 |
| 3028564 | Alkaline phosphatase isoenz panel - Serum or Plasma | LOINC | TRUE |  | 0.978 | 1,180 |
| 3005783 | Lactate dehydrogenase 1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.964 | 1,060 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.960 | 64,100 |
| 3017861 | Lactate dehydrogenase 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.959 | 21,760 |
| 42870305 | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.956 | 0 |
| 42870306 | Alkaline phosphatase.intestinal 3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.951 | 0 |
| 3006769 | Lactate dehydrogenase 3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.949 | 0 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.948 | 136,230 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.946 | 16,160 |
| 3025124 | Lactate dehydrogenase 4 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.945 | 0 |
| 3022250 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma by Lactate to pyruvate reaction | LOINC | TRUE | U/L | 0.944 | 16,976,410 |
| 3026942 | Alkaline phosphatase.liver 2/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.944 | 2,620 |
| 3027010 | Lactate dehydrogenase 5 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.942 | 0 |
| 3012481 | Lactate dehydrogenase 5/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.941 | 26,680 |
| 3021434 | Alkaline phosphatase.liver 1/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.938 | 2,710 |
| 40770975 | Lactate dehydrogenase [Enzymatic activity/volume] in Peritoneal fluid by Lactate to pyruvate reaction | LOINC | TRUE | U/L | 0.936 | 46,950 |
| 40763082 | Lactate dehydrogenase [Enzymatic activity/volume] in Pleural fluid by Lactate to pyruvate reaction | LOINC | TRUE | U/L | 0.934 | 41,890 |
| 3006898 | Lactate dehydrogenase 1/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.933 | 39,460 |
| 3022529 | Lysozyme [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.932 | 0 |
| 40763080 | Lactate dehydrogenase [Enzymatic activity/volume] in Peritoneal fluid by Pyruvate to lactate reaction | LOINC | TRUE | U/L | 0.931 | 0 |
| 3005225 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma by Pyruvate to lactate reaction | LOINC | TRUE | U/L | 0.929 | 404,010 |
| 3009876 | Amylase isoenzyme 3 panel - Serum or Plasma | LOINC | TRUE |  | 0.929 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.928 | 871,840 |
| 3044478 | Alkaline phosphatase.intestinal+renal [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.922 | 0 |
| 648076 | Lactate dehydrogenase [Measurement] in Peritoneal fluid | LOINC | FALSE |  | 0.921 | 0 |
| 3007869 | Lactate dehydrogenase [Enzymatic activity/volume] in Specimen | LOINC | TRUE | U/L | 0.921 | 150,490 |
| 3001110 | Alkaline phosphatase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.918 | 1,880,530 |
| 3042545 | Alkaline phosphatase.bile/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.917 | 0 |
| 3004740 | Lysozyme [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.917 | 0 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 0 |
| 3020233 | Acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 8,620 |
| 3018910 | Alkaline phosphatase.bone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.912 | 55,160 |
| 40763081 | Lactate dehydrogenase [Enzymatic activity/volume] in Pleural fluid by Pyruvate to lactate reaction | LOINC | TRUE | U/L | 0.911 | 105,650 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.905 | 0 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.903 | 0 |
| 3021222 | Alkaline phosphatase.renal/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.903 | 0 |
| 646689 | Lactate dehydrogenase [Measurement] in Pleural fluid | LOINC | FALSE |  | 0.903 | 0 |
| 3016213 | Lactate dehydrogenase 2 [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.902 | 0 |
| 3043712 | Lactate dehydrogenase [Enzymatic activity/volume] in Pericardial fluid | LOINC | TRUE |  | 0.901 | 1,980 |
| 649285 | Lysozyme [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.897 | 0 |
| 3028089 | Alkaline phosphatase isoenzyme [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.895 | 1,647,520 |
| 3020990 | Alkaline phosphatase.intestinal/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.892 | 103,530 |
| 3003139 | Lactate dehydrogenase [Enzymatic activity/volume] in Red Blood Cells | LOINC | TRUE | 10*3.U/L | 0.890 | 0 |
| 42870307 | Alkaline phosphatase.placental 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.890 | 0 |
| 3028993 | Alkaline phosphatase.macro/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.889 | 0 |
| 645900 | Alkaline phosphatase.bone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 3023919 | Lactate dehydrogenase 2/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.888 | 26,350 |
| 1091713 | Lactate dehydrogenase 1/Lactate dehydrogenase.total in Urine | LOINC | TRUE | % | 0.885 | 0 |
| 3008338 | Lactate dehydrogenase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE |  | 0.884 | 166,890 |
| 3017210 | Lactate dehydrogenase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.882 | 0 |
| 3007858 | Lactate dehydrogenase 3/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.881 | 26,380 |
| 3037466 | Alkaline phosphatase.placental/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.880 | 36,740 |
| 3034550 | Alkaline phosphatase.macrohepatic/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.880 | 23,920 |
| 21493427 | Lactate dehydrogenase [Enzymatic activity/volume] in Peritoneal dialysis fluid by Lactate to pyruvate reaction | LOINC | TRUE | U/L | 0.879 | 0 |
| 3024830 | Lactate dehydrogenase 4/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.876 | 26,420 |
| 3033598 | Amylase isoenzymes [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.872 | 0 |
| 3038812 | Alkaline phosphatase.liver 1 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.872 | 0 |
| 3000235 | Alkaline phosphatase.placental [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.872 | 11,240 |
| 3046505 | Aldolase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.870 | 0 |
| 3010114 | Amylase isoenzyme 7 panel - Serum | LOINC | TRUE |  | 0.868 | 0 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.868 | 0 |
| 3042572 | Alkaline phosphatase.liver 2 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 0 |
| 3037712 | Alkaline phosphatase.regan/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.867 | 0 |
| 3043944 | Alkaline phosphatase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.866 | 0 |
| 3016675 | Lactate dehydrogenase [Enzymatic activity/volume] in Synovial fluid | LOINC | TRUE |  | 0.866 | 0 |
| 3045996 | Lipase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.865 | 105,730 |
| 40757622 | Alanine aminotransferase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.864 | 0 |
| 3044715 | Alkaline phosphatase.liver [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 0 |
| 3042479 | Alkaline phosphatase.bone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 2,200 |
| 3009347 | Lactate dehydrogenase isoenzymes [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.861 | 8,190 |
| 3017761 | Creatine kinase isoenzymes [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.861 | 152,760 |
| 3037908 | Alkaline phosphatase isoenzymes [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.858 | 3,590 |
| 3014754 | Lactate dehydrogenase 5/Lactate dehydrogenase.total in Urine by Electrophoresis | LOINC | TRUE | % | 0.854 | 0 |
| 43055237 | Amylase and triacylglycerol lipase panel - Serum or Plasma | LOINC | TRUE |  | 0.853 | 0 |
| 3012683 | Lysozyme [Mass/volume] in Body fluid | LOINC | TRUE | kg/L | 0.853 | 1,040 |
| 3048752 | Lipase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.849 | 1,500 |
| 3039488 | Alkaline phosphatase.intestinal 2/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.837 | 0 |
| 3008343 | Lysozyme [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.836 | 0 |
| 3039730 | Alkaline phosphatase.intestinal 3/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.834 | 0 |
| 3047120 | Alkaline phosphatase.liver+bone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.834 | 0 |
| 3015237 | Lactate dehydrogenase 1/Lactate dehydrogenase.total in Urine by Electrophoresis | LOINC | TRUE | % | 0.832 | 0 |
| 3039697 | Lactate dehydrogenase 5/Lactate dehydrogenase.total in Pleural fluid by Electrophoresis | LOINC | TRUE | % | 0.830 | 0 |
| 37208811 | Lactate dehydrogenase 5 enzyme activity in serum | SNOMED | TRUE |  | 0.828 | 0 |
| 4220699 | Alkaline phosphatase isoenzymes measurement | SNOMED | TRUE |  | 0.821 | 287,460 |
| 3048259 | Amylase isoenzymes [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.821 | 0 |
| 3008278 | IgA [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.817 | 2,310 |
| 3036604 | Creatine kinase isoenzymes [Interpretation] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.815 | 2,520 |
| 3007220 | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.814 | 25,107,120 |
| 1092102 | Creatine, guanidinoacetate and creatinine panel - Serum or Plasma | LOINC | TRUE |  | 0.813 | 0 |
| 647812 | Lactate dehydrogenase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.813 | 0 |
| 3019473 | Protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.811 | 750,640 |
| 3049516 | Lactate dehydrogenase isoenzymes [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.809 | 0 |
| 3039092 | Lactate dehydrogenase 1/Lactate dehydrogenase.total in Pleural fluid by Electrophoresis | LOINC | TRUE | % | 0.809 | 0 |
| 3049181 | Alkaline phosphatase isoenzymes [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.807 | 0 |
| 3016311 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.803 | 829,190 |
| 3049867 | Creatine kinase isoenzymes [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.801 | 0 |
| 3024862 | Lysine [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.798 | 0 |
| 3042382 | Hyaluronate [Mass/volume] in Pleural fluid | LOINC | TRUE | ug/L | 0.798 | 0 |
| 3044293 | Lysozyme [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.798 | 0 |
| 21492524 | Creatine and guanidinoacetate panel - Serum or Plasma | LOINC | TRUE |  | 0.797 | 0 |
| 1617210 | Lysozyme IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.797 | 0 |
| 4004875 | Amylase isoenzyme measurement | SNOMED | TRUE |  | 0.797 | 423,890 |
| 3048252 | Creatine kinase.MiMi/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.796 | 0 |
| 3003434 | Protein [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 0.795 | 140,500 |
| 3008558 | Creatine kinase.MM/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.793 | 5,890 |
| 3019734 | Amylase.pancreatic/Amylase.total in Serum or Plasma | LOINC | TRUE | % | 0.790 | 0 |
| 3965096 | Lactate and pyruvate panel - Serum, Plasma or Blood | LOINC | TRUE |  | 0.788 | 0 |
| 3015401 | Amylase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.786 | 49,570 |
| 3007368 | IgG [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.786 | 25,880 |
| 3044460 | Amylase and Creatinine clearance panel - Urine and Serum or Plasma | LOINC | TRUE |  | 0.785 | 0 |
| 40759160 | Lysozyme [Units/volume] in Urine | LOINC | TRUE | [arb'U]/L | 0.785 | 0 |
| 3005184 | Globulin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.783 | 0 |
| 3006706 | IgM [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.781 | 1,390 |
| 3043435 | Alkaline phosphatase isoenzymes [Enzymatic activity/volume] in Serum or Plasma by Levamisole inhibition | LOINC | TRUE | U/L | 0.775 | 0 |
| 4195340 | Serum alkaline phosphatase liver isoenzyme measurement | SNOMED | TRUE |  | 0.774 | 0 |
| 3026724 | Macroamylase/Amylase.total in Serum or Plasma | LOINC | TRUE | % | 0.773 | 0 |
| 4197973 | Alkaline phosphatase bone isoenzyme measurement, serum | SNOMED | TRUE |  | 0.771 | 0 |
| 3021952 | Alkaline phosphatase isoenzymes [Enzymatic activity/volume] in Serum or Plasma by Heat stability | LOINC | TRUE | U/L | 0.769 | 6,650 |
| 37208510 | Alkaline phosphatase enzyme activity in serum | SNOMED | TRUE |  | 0.768 | 0 |
| 37155833 | Alkaline phosphatase liver isoenzyme enzyme activity in serum | SNOMED | TRUE |  | 0.765 | 0 |
| 4156813 | Serum alkaline phosphatase measurement | SNOMED | TRUE |  | 0.761 | 236,050 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7009 | -ld | u/l | u/l | 106 | 101 | 87% | name+unit+values | 0 | [117, 150, 172, 199, 246, 293, 566, 1215, 2377] |  | N[17] |  |  |  |  |  | Lactate dehydrogenase [Enzymatic activity/volume] |
| 7010 | alkalinenfosfataasi,isoentsyymit,seerumista |  |  | 118 | 92 | 100% | name | 100 |  |  |  |  |  |  |  |  | Alkaline phosphatase isoenzymes panel - Serum |
| 7011 | alkalinenfosfataasi,kokonaispitoisuus | u/l | u/l | 107 | 103 | 100% | name+unit+values | 0 | [93, 101, 106, 111, 117, 121, 125, 131, 141] | AF[35,105] AM[40,130] | H[58] |  |  |  |  |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 7012 | alkalinenfosfataasi,luustoperäinenisoentsyymi | % | % | 103 | 99 | 100% | name+unit+values | 0 | [14.1, 19.7, 22.3, 26, 30.5, 34.4, 38.2, 42.9, 55.1] | AF[20,74] AM[23,75] | N[77] |  |  |  |  |  | Alkaline phosphatase.bone/Alkaline phosphatase.total in Serum or Plasma |
| 7013 | alkalinenfosfataasi,maksaperäinenisoentsyymi | % | % | 103 | 99 | 100% | name+unit+values | 0 | [30, 45.4, 54.6, 58.4, 61.7, 65.4, 72.2, 76.9, 82.5] | AF[19,86] AM[16,80] | N[92] |  |  |  |  |  | Alkaline phosphatase.liver/Alkaline phosphatase.total in Serum or Plasma |
| 7014 | as-ld | u/l | u/l | 136 | 132 | 86% | name+unit+values | 2.21 | [40, 53, 67, 78.1, 95, 113, 147, 225, 459] |  | N[12] |  | As-Laktaattidehydrogenaasi |  | Ascitic fluid |  | Lactate dehydrogenase [Enzymatic activity/volume] in Peritoneal fluid |
| 7015 | laktaattidehydrogenaasi | u/l | u/l | 176 | 157 | 95% | name+unit+values | 0 | [167, 179, 193, 203, 217, 230, 246, 270, 327] | AF[115,255] | N[117];H[48] |  |  |  |  |  | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma |
| 7016 | li-lzm | mg/l | mg/l | 165 | 155 | 82% | name+unit+values | 0.61 | [0.02, 0.02, 0.03, 0.03, 0.04, 0.04, 0.05, 0.06, 0.1] |  | A[16] |  | Li-Lysotsyymi |  | Cerebrospinal fluid |  | Lysozyme [Mass/volume] in Cerebral spinal fluid |
| 7017 | luustoisoentsyymi | u/l | u/l | 125 | 119 | 83% | name+unit+values | 0 | [30, 38, 44, 48, 54, 61, 64, 78, 132] | AF[0,66] AM[0,77] | N[79];A[19];H[8] |  |  |  |  |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 7018 | maksa-1-isoentsyymi | u/l | u/l | 136 | 130 | 94% | name+unit+values | 0 | [33, 45, 51, 60, 66, 81, 92, 110, 172] | AF[0,68] AM[0,67] | N[62];A[27];H[28] |  |  |  |  |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 7019 | maksa-2-isoentsyymi | u/l | u/l | 119 | 113 | 94% | name+unit+values | 0 | [4, 6, 7, 9, 10, 17, 24, 50, 76] | AF[0,12] AM[0,12] | N[58];A[27];H[23] |  |  |  |  |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 7020 | p-laktaattidehydrogenaasi | u/l | u/l | 5474 | 1534 | 96% | name+unit+values | 0 | [164, 179, 191, 204, 218, 233, 255, 287, 373] | AF[115,255] AM[115,255] | N[16];A[1905] |  |  |  | Plasma |  | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma |
| 7021 | p-laktaattidehydrogenaasi |  |  | 212 | 169 | 4% | name+values | 58.96 | [165, 177, 188, 193, 200, 220, 244, 268, 289] | AF[115,255] AM[115,255] | N[64];A[25] |  |  |  | Plasma |  | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma |
| 7022 | pf-ld | u/l | u/l | 5239 | 4019 | 93% | name+unit+values | 0.15 | [73, 95, 121, 153, 194, 250, 337, 496, 885.5] |  | N[880];A[21] |  | Pf-Laktaattidehydrogenaasi |  | Pleural fluid |  | Lactate dehydrogenase [Enzymatic activity/volume] in Pleural fluid |
| 7023 | pf-ld |  |  | 419 | 376 | 7% | name | 93.32 |  |  | N[20] | ABOVE 14% | Pf-Laktaattidehydrogenaasi |  | Pleural fluid |  | Lactate dehydrogenase [Enzymatic activity/volume] in Pleural fluid |
| 7024 | pf-lzm | mg/l | mg/l | 387 | 334 | 93% | name+unit+values | 0.52 | [1.1, 1.4, 2.1, 7, 9.8, 11.2, 13, 16, 20.1] |  | N[33] |  | Pf-Lysotsyymi |  | Pleural fluid |  | Lysozyme [Mass/volume] in Pleural fluid |
| 7025 | s-afos-is | u/l | u/l | 109 | 31 | 1% | name+unit | 0 |  | AF[0,66] | N[96] |  | S -Alkalinen fosfataasi, isoentsyymit |  | Serum | Isoenzymes | Alkaline phosphatase.isoenzymes [Enzymatic activity/volume] in Serum or Plasma |
| 7026 | s-afos-is |  |  | 9621 | 7565 | 99% | name | 100 |  |  | N[1525] |  | S -Alkalinen fosfataasi, isoentsyymit |  | Serum | Isoenzymes | Alkaline phosphatase isoenzymes panel - Serum or Plasma |
| 7027 | s-afosluu | u/l | u/l | 106 | 97 | 62% | name+unit+values | 0 | [26, 31, 36, 40, 42, 51, 60, 70, 98] |  | A[21] |  | S -Alkalinen fosfataasi, luuspesifinen |  | Serum |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 7028 | s-amyl-is |  |  | 448 | 369 | 97% | name | 100 |  |  | N[69] |  | S -Amylaasi, isoentsyymit |  | Serum | Isoenzymes | Amylase isoenzymes panel - Serum or Plasma |
| 7029 | s-ck-is |  |  | 331 | 293 | 100% | name | 100 |  |  | N[64] |  | S -Kreatiinikinaasi, isoentsyymit |  | Serum | Isoenzymes | Creatine kinase isoenzymes panel - Serum or Plasma |
| 7030 | s-ld-1 | % | % | 217 | 208 | 92% | name+unit+values | 2.3 | [16.5, 19.3, 20.9, 22.2, 23.5, 24.9, 26.8, 28.1, 32.9] | AF[16,32] AM[16,32] | N[37];A[30] |  | S -Laktaattidehydrogenaasi, isoentsyymi 1 |  | Serum |  | Lactate dehydrogenase 1/Lactate dehydrogenase.total in Serum or Plasma |
| 7031 | s-ld-5 | % | % | 215 | 206 | 91% | name+unit+values | 1.86 | [5, 6.1, 7, 7.6, 8.6, 9.5, 10.8, 12.1, 15.3] | AF[3,17] AM[3,17] | N[40];A[14];H[6] |  | S -Laktaattidehydrogenaasi, isoentsyymi 5 |  | Serum |  | Lactate dehydrogenase 5/Lactate dehydrogenase.total in Serum or Plasma |
| 7032 | s-ld-is |  |  | 247 | 233 | 100% | name | 100 |  |  | N[32] |  | S -Laktaattidehydrogenaasi, isoentsyymit |  | Serum | Isoenzymes | Lactate dehydrogenase isoenzymes panel - Serum or Plasma |
| 7033 | s-luustoisoentsyymi | u/l | u/l | 111 | 97 | 41% | name+unit+values | 0 | [33, 36, 43, 46, 52, 60, 69, 83, 105] |  | A[22] |  |  |  | Serum |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 7034 | s-luustoisoentsyymi |  |  | 162 | 152 | 59% | name+values | 43.21 | [27, 31, 39, 46, 50, 58, 67, 77, 92] |  | N[31];A[23];H[22] |  |  |  | Serum |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 7035 | s-luustoisoentsyymi(afos) | u/l | u/l | 330 | 305 | 95% | name+unit+values | 0 | [28, 33, 38, 44, 50, 56, 64, 75, 106] | AF[,66] AM[,77] | N[236];A[85] |  |  |  | Serum |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 7036 | s-lysotsyymi | mg/l | mg/l | 286 | 228 | 95% | name+unit+values | 0 | [11, 13, 15, 15.8, 16, 17, 19, 20, 24] | AF[,12] AM[,12] | N[8];A[231];H[15] |  |  |  | Serum |  | Lysozyme [Mass/volume] in Serum or Plasma |
| 7037 | s-lzm | mg/l | mg/l | 27437 | 12861 | 99% | name+unit+values | 0.02 | [1.9, 8.3, 10, 11.3, 12.6, 14, 15, 17, 20] | AF[0,12] AM[0,12] MF[0.4,12] MM[,12] | N[1729];A[11287];H[4759] |  | S -Lysotsyymi |  | Serum |  | Lysozyme [Mass/volume] in Serum or Plasma |
| 7038 | s-lzm |  |  | 336 | 286 | 1% | name | 100 |  | AF[0,12] AM[0,12] | A[126];H[59] | ABOVE 48% | S -Lysotsyymi |  | Serum |  | Lysozyme [Mass/volume] in Serum or Plasma |
| 7039 | s-maksa-1-isoentsyymi | u/l | u/l | 303 | 279 | 92% | name+unit+values | 0.33 | [30, 42, 51, 58, 67, 75, 90, 110, 174] |  | N[21];A[102];H[30] |  |  |  | Serum |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 7040 | s-maksa-1-isoentsyymi(afos) | u/l | u/l | 335 | 309 | 95% | name+unit+values | 0 | [31, 42, 53, 63, 72, 83, 96, 110, 158] | AF[,68] AM[,67] | N[154];A[175] |  |  |  | Serum |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 7041 | s-maksa-2-isoentsyymi | u/l | u/l | 301 | 277 | 92% | name+unit+values | 0 | [4, 5, 6, 8, 10, 13, 19, 29, 53] |  | N[27];A[97];H[24] |  |  |  | Serum |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 7042 | s-maksa-2-isoentsyymi(afos) | u/l | u/l | 335 | 309 | 95% | name+unit+values | 0 | [4, 5, 6, 8, 10, 12, 19, 30, 56] | AF[,12] AM[,12] | N[184];A[142] |  |  |  | Serum |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 7043 | s-suolistoisoentsyymi | u/l | u/l | 182 | 167 | 51% | name+unit+values | 0 | [2, 3, 4, 6, 9, 13, 15, 22, 31] |  | N[12];A[59];H[13] |  |  |  | Serum |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 7044 | s-suolistoisoentsyymi |  |  | 156 | 143 | 44% | name | 100 |  |  |  | NEG 76%, BELOW 6% |  |  | Serum |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 7045 | s-suolistoisoentsyymi(afos) | u/l | u/l | 200 | 186 | 58% | name+unit+values | 0 | [2, 4, 5, 7, 9, 11, 13, 18, 33] | AF[,12] AM[,12] | N[127] |  |  |  | Serum |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 7046 | s-suolistoisoentsyymi(afos) |  |  | 146 | 137 | 42% | name | 100 |  |  | N[133] | NEG 85% |  |  | Serum |  | Alkaline phosphatase.intestinal [Presence] in Serum or Plasma |

