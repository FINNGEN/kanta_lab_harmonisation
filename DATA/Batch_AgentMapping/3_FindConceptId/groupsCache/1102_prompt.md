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
Here is group 1102.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3008364 | Apolipoprotein A-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 472,610 |
| 3014791 | Apolipoprotein B [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 559,670 |
| 3011912 | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 42,660 |
| 3048689 | Calprotectin [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 1.000 | 327,940 |
| 3965143 | Calprotectin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 0 |
| 3021584 | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 14,170 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 79,800 |
| 3020876 | Protein [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 1.000 | 1,339,360 |
| 3019473 | Protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 1.000 | 750,640 |
| 3033926 | Protein [Mass/volume] in Peritoneal dialysis fluid | LOINC | TRUE | g/L | 1.000 | 19,610 |
| 3002331 | Protein [Mass/volume] in Peritoneal fluid | LOINC | TRUE | g/L | 1.000 | 101,760 |
| 3003434 | Protein [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 1.000 | 140,500 |
| 3005029 | Protein [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 1.000 | 485,620 |
| 3020630 | Protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 233,663,530 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 18,259,490 |
| 40758310 | Human epididymis protein 4 [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 52,560 |
| 3028348 | Apolipoprotein A-I/Apolipoprotein B [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.968 | 15,930 |
| 3034387 | Apolipoprotein B-100 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.965 | 78,440 |
| 3018876 | Apolipoprotein A [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.958 | 1,910 |
| 42529010 | Calprotectin [Mass/volume] in Stool | LOINC | TRUE | mg/L | 0.949 | 11,860 |
| 3051741 | Pregnancy associated plasma protein A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.947 | 77,660 |
| 36031680 | Human epididymis protein 4 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.947 | 0 |
| 3011705 | Protein [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.941 | 1,065,270 |
| 3033812 | Protein [Mass/time] in 12 hour Urine | LOINC | TRUE | g/(24.h) | 0.937 | 0 |
| 3013320 | Apolipoprotein B-48 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.935 | 0 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.933 | 0 |
| 40762085 | Protein [Mass/time] in 18 hour Urine | LOINC | TRUE | g/(24.h) | 0.931 | 0 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 1,509,540 |
| 3040816 | Protein [Mass/time] in 1 hour Urine | LOINC | TRUE | g/(24.h) | 0.929 | 0 |
| 3015201 | Protein [Mass/volume] in Dialysis fluid | LOINC | TRUE | g/L | 0.928 | 1,150 |
| 46234768 | Apolipoprotein A-I [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 0 |
| 3022452 | Apolipoprotein B-150 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.923 | 0 |
| 42529228 | Prolactin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*-3.[iU]/L | 0.922 | 0 |
| 37174200 | Protein mass concentration in pleural fluid | SNOMED | TRUE |  | 0.919 | 0 |
| 46234767 | Apolipoprotein B [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.919 | 0 |
| 3028250 | Protein [Mass/time] in 6 hour Urine | LOINC | TRUE | g/(24.h) | 0.916 | 151,250 |
| 3016568 | Apolipoprotein C-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.915 | 0 |
| 3033561 | Apolipoprotein A-II [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.915 | 0 |
| 3017756 | Protein [Units/volume] in Urine | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 999,130 |
| 40759157 | Apolipoprotein B/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.914 | 0 |
| 3018796 | Apolipoprotein A-III [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.910 | 0 |
| 3035074 | Protein [Mass/volume] in Peritoneal dialysis fluid --3rd specimen | LOINC | TRUE | g/L | 0.908 | 0 |
| 3013150 | Protein [Mass/volume] in Peritoneal dialysis fluid --6th specimen | LOINC | TRUE | g/L | 0.908 | 0 |
| 3013861 | Lipoprotein a [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 263,010 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.906 | 0 |
| 3009348 | Protein [Mass/volume] in Peritoneal dialysis fluid --5th specimen | LOINC | TRUE | g/L | 0.906 | 0 |
| 3019982 | Protein [Mass/volume] in Peritoneal dialysis fluid --4th specimen | LOINC | TRUE | g/L | 0.903 | 0 |
| 3034774 | Protein [Mass/volume] in Peritoneal dialysis fluid --2nd specimen | LOINC | TRUE | g/L | 0.899 | 0 |
| 44816844 | Macroprolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.899 | 0 |
| 3035433 | Protein [Mass/volume] in Peritoneal dialysis fluid --8th specimen | LOINC | TRUE | g/L | 0.897 | 0 |
| 3017810 | Protein [Mass/volume] in Peritoneal dialysis fluid --7th specimen | LOINC | TRUE | g/L | 0.897 | 0 |
| 46234960 | Protein [Mass/volume] in Cerebral spinal fluid --3rd tube | LOINC | TRUE | kg/L | 0.892 | 0 |
| 40758853 | Apolipoprotein A-I and A-II and B and C panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.891 | 1,360 |
| 3003969 | Apolipoprotein C [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.890 | 0 |
| 3027225 | Protein nitrogen [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.889 | 0 |
| 3039271 | Protein [Mass/time] in 12 hour Urine --resting | LOINC | TRUE | g/(24.h) | 0.889 | 0 |
| 46234959 | Protein [Mass/volume] in Cerebral spinal fluid --2nd tube | LOINC | TRUE | kg/L | 0.887 | 0 |
| 37208677 | Protein mass concentration in urine | SNOMED | TRUE |  | 0.886 | 0 |
| 3001237 | Protein [Mass/volume] in 12 hour Urine | LOINC | TRUE | mg/L | 0.885 | 39,890 |
| 1469680 | Protein [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.885 | 0 |
| 3045121 | Protein [Mass/volume] in Pericardial fluid | LOINC | TRUE | g/L | 0.885 | 5,120 |
| 3040443 | Protein [Mass/time] in 12 hour Urine --upright | LOINC | TRUE | g/(24.h) | 0.884 | 0 |
| 37171137 | Protein mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.883 | 0 |
| 3022976 | Prolactin [Units/volume] in Serum or Plasma by 3rd IS | LOINC | TRUE |  | 0.882 | 0 |
| 3051671 | S100 calcium binding protein B [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.881 | 7,010 |
| 3035511 | Protein [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.881 | 154,850 |
| 46235202 | Protein [Mass/volume] in Cerebral spinal fluid --4th tube | LOINC | TRUE | kg/L | 0.880 | 0 |
| 3045368 | Cholesterol in LDL/Apolipoprotein B [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.880 | 0 |
| 646651 | Prolactin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 40759156 | Apolipoprotein A-I/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.879 | 0 |
| 46234958 | Protein [Mass/volume] in Cerebral spinal fluid --1st tube | LOINC | TRUE | g/L | 0.878 | 0 |
| 3017661 | Apolipoprotein C-II [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.877 | 2,430 |
| 3007675 | Apolipoprotein E [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.877 | 0 |
| 37208505 | Apolipoprotein B mass concentration in serum | SNOMED | TRUE |  | 0.876 | 0 |
| 647761 | Protein [Measurement] in Urine | LOINC | FALSE |  | 0.876 | 0 |
| 3005897 | Protein [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.875 | 129,934,090 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.875 | 9,380 |
| 3020287 | Protein C actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.874 | 80,090 |
| 3015481 | Prolactin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.874 | 97,750 |
| 3026692 | Albumin [Mass/volume] in Peritoneal fluid | LOINC | TRUE | g/L | 0.874 | 117,040 |
| 3036669 | Protein S actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.869 | 118,250 |
| 3002997 | Globulin [Mass/volume] in Peritoneal fluid | LOINC | TRUE | g/L | 0.867 | 0 |
| 3046664 | Lipoprotein a [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.864 | 278,610 |
| 37173256 | Pregnancy associated plasma protein A mass concentration in plasma | SNOMED | TRUE |  | 0.863 | 0 |
| 37173297 | Pregnancy associated plasma protein A molar concentration in serum | SNOMED | TRUE |  | 0.862 | 0 |
| 3020057 | Protein [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.861 | 1,940 |
| 37169939 | Calprotectin mass content in faeces | SNOMED | TRUE |  | 0.858 | 0 |
| 37169147 | Protein, total mass concentration in CSF | SNOMED | TRUE |  | 0.856 | 0 |
| 3045800 | Lipoprotein.beta/Lipoprotein.alpha [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 13,400 |
| 3029872 | Protein [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.853 | 1,383,240 |
| 3037384 | Protein C actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.849 | 29,520 |
| 3027984 | Protein [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.845 | 26,960 |
| 3000242 | Tau protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.845 | 0 |
| 3045768 | Protein and Glucose panel [Mass/volume] - Cerebral spinal fluid | LOINC | TRUE |  | 0.844 | 0 |
| 3014064 | Pregnancy associated plasma protein A [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.844 | 77,850 |
| 3005184 | Globulin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.843 | 0 |
| 1175184 | Apolipoprotein CIII-0/Apolipoprotein CIII-2 [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.842 | 0 |
| 37208676 | Protein mass concentration in serum | SNOMED | TRUE |  | 0.842 | 0 |
| 3000187 | Globulin [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 0.842 | 0 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.841 | 58,160 |
| 1001530 | Calprotectin [Mass/volume] in Synovial fluid | LOINC | TRUE | mg/L | 0.841 | 0 |
| 3052634 | Cholesterol/Apolipoprotein B [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.840 | 0 |
| 3011544 | Albumin [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 0.839 | 41,740 |
| 1176197 | Apolipoprotein CIII-1/Apolipoprotein CIII-2 [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.839 | 0 |
| 3019599 | Protein S actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.838 | 19,870 |
| 3036416 | Protein.monoclonal [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.836 | 40,520 |
| 3036670 | Protein [Mass/volume] in Synovial fluid | LOINC | TRUE | g/L | 0.835 | 65,100 |
| 36031644 | S100 calcium binding protein B [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | ug/L | 0.835 | 0 |
| 3002022 | Protein C Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.834 | 40,750 |
| 3023752 | Lipoprotein.alpha [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.834 | 1,124,400 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.832 | 246,772,240 |
| 46235831 | Pregnancy associated plasma protein A [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.830 | 35,050 |
| 3037201 | Protein S Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.830 | 48,140 |
| 3035774 | Cholesterol. in Lipoprotein (a) [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.830 | 78,400 |
| 40763399 | Lipoprotein a/total Lipoprotein in Serum or Plasma | LOINC | TRUE | % | 0.828 | 0 |
| 37393614 | Protein C level | SNOMED | TRUE |  | 0.826 | 24,840 |
| 37208675 | Protein mass concentration in plasma | SNOMED | TRUE |  | 0.825 | 0 |
| 1001548 | Glycocholate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.824 | 0 |
| 37208688 | Lipoprotein(a) mass concentration in serum | SNOMED | TRUE |  | 0.823 | 0 |
| 3020629 | Protein S Free Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.822 | 41,160 |
| 3035817 | Triglyceride in Lipoprotein a [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.821 | 0 |
| 42528887 | GlycA [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.820 | 1,470 |
| 3025313 | Albumin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.813 | 529,700 |
| 46284961 | Serum pregnancy associated plasma protein A concentration measurement | SNOMED | TRUE |  | 0.812 | 0 |
| 1091125 | Protein.monoclonal [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.811 | 0 |
| 1761544 | S100 calcium binding protein B [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.810 | 0 |
| 3017785 | Apolipoprotein LPA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.806 | 0 |
| 37161900 | Protein S arbitrary concentration in plasma | SNOMED | TRUE |  | 0.805 | 0 |
| 37208687 | Lipoprotein(a) mass concentration in plasma | SNOMED | TRUE |  | 0.803 | 0 |
| 3022756 | Ceruloplasmin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.802 | 426,670 |
| 37171531 | Free protein S/total protein S ratio in plasma | SNOMED | TRUE |  | 0.802 | 0 |
| 3014714 | Pregnancy specific protein 1 [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.801 | 0 |
| 4232703 | Measurement of pregnancy associated plasma protein A concentration | SNOMED | TRUE |  | 0.801 | 0 |
| 3001510 | Protein [Mass/volume] in Amniotic fluid | LOINC | TRUE | g/L | 0.799 | 1,190 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.799 | 2,326,960 |
| 3008575 | Glycine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.794 | 30,640 |
| 3046279 | Procalcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.794 | 3,378,780 |
| 3007399 | Protein C Ag [Mass/volume] in Platelet poor plasma | LOINC | TRUE |  | 0.790 | 1,930 |
| 37172551 | Protein C arbitrary concentration in plasma | SNOMED | TRUE |  | 0.789 | 0 |
| 3050659 | S100 calcium binding protein B [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ug/L | 0.788 | 0 |
| 4306578 | Plasma total protein S measurement | SNOMED | TRUE |  | 0.787 | 0 |
| 1002116 | Glycohyodeoxycholate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.784 | 0 |
| 3030030 | Alpha-1-acid glycoprotein [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.783 | 0 |
| 44816954 | Glycerate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.782 | 0 |
| 3030970 | Complement C1s actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.781 | 0 |
| 3049801 | Complement C1 esterase inhibitor actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.781 | 6,300 |
| 3034356 | Lactoferrin [Mass/volume] in Stool | LOINC | TRUE | kg/L | 0.780 | 29,140 |
| 21490950 | Glycylproline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.779 | 0 |
| 21492585 | N-alpha acetyllysine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.777 | 0 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.777 | 17,170,840 |
| 3025189 | Lactoferrin [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.774 | 31,620 |
| 3010316 | Galactose [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.773 | 0 |
| 40758955 | Cathepsin S [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.773 | 0 |
| 3044175 | Glycerol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.772 | 0 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.772 | 0 |
| 4198874 | Plasma apolipoprotein A-I measurement | SNOMED | TRUE |  | 0.763 | 0 |
| 3007164 | IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.756 | 4,188,400 |
| 44807245 | Pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.756 | 0 |
| 3013558 | Glutathione [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.754 | 0 |
| 4195202 | Serum apolipoprotein A-I measurement | SNOMED | TRUE |  | 0.753 | 0 |
| 3042044 | Coproporphyrin [Mass/mass] in Stool | LOINC | TRUE |  | 0.751 | 0 |
| 40759632 | Porphyrins [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 0.750 | 0 |
| 3010428 | Serine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.750 | 31,910 |
| 40484574 | Quantitative measurement of calprotectin in stool specimen | SNOMED | TRUE |  | 0.749 | 15,820 |
| 3051707 | Protein [Mass/volume] in Stool | LOINC | TRUE | g/L | 0.747 | 0 |
| 1175924 | Transferrin.carbohydrate deficient and Apolipoprotein C-III panel - Serum or Plasma | LOINC | TRUE |  | 0.745 | 0 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.743 | 2,660 |
| 1617233 | Macrophage inflammatory protein 1 alpha [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.708 | 0 |
| 3027923 | C peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.706 | 25,620 |
| 3021997 | Mannose-binding protein [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.704 | 3,170 |
| 3029400 | C peptide [Moles/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | nmol/L | 0.704 | 0 |
| 40758355 | Pancreatic polypeptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.702 | 0 |
| 3020806 | Estrogen binding protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.695 | 0 |
| 40761106 | Matrix metallopeptidase 9 [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.694 | 0 |
| 40758664 | ePHEDrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.693 | 0 |
| 43055059 | 4-Hydroxyphenylpyruvate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.691 | 0 |
| 3032660 | Eicosapentaenoate (C20:5w3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.690 | 4,070 |
| 40759780 | Myelin basic protein [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.672 | 0 |
| 44817186 | Chemokine (C-C motif) ligand 18 [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.667 | 0 |
| 3027045 | Alpha 1 antitrypsin MS [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.663 | 0 |
| 3049126 | Amyloid A [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.660 | 8,840 |
| 3051245 | Myoglobin [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.658 | 9,000 |
| 3006018 | Alpha 1 antitrypsin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.657 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4538 | -calpro | mg/l | mg/l | 368 | 226 | 86% | name+unit+values | 0 | [0.1, 0.28, 0.83, 2.6, 7.09, 15.39, 36.48, 72.7, 215.8] |  | N[39] |  |  |  |  |  | Calprotectin [Mass/volume] in Serum or Plasma |
| 4539 | as-prot | g/l | g/l | 1040 | 799 | 72% | name+unit+values | 0.1 | [7.1, 11.9, 16.6, 23.6, 28, 32.6, 36.5, 39.3, 44] | AF[0,30] AM[0,30] | N[262];A[179] |  | As-Proteiini |  | Ascitic fluid |  | Protein [Mass/volume] in Peritoneal fluid |
| 4540 | as-prot |  |  | 409 | 302 | 28% | name | 83.62 |  | AF[,30] AM[,30] | N[148];A[9] | BELOW 73% | As-Proteiini |  | Ascitic fluid |  | Protein [Mass/volume] in Peritoneal fluid |
| 4541 | b-mxa | ug/l | ug/l | 440 | 336 | 55% | name+unit+values | 0.91 | [40, 100, 210, 300, 420, 500, 580, 650, 730] |  | N[20] |  | B -MxA -proteiini |  | Blood |  | Myxovirus resistance protein A [Mass/volume] in Blood |
| 4542 | b-mxa |  |  | 358 | 310 | 45% | name | 97.77 |  |  | N[11] | ABOVE 79%, BELOW 15% | B -MxA -proteiini |  | Blood |  | Myxovirus resistance protein A [Mass/volume] in Blood |
| 4543 | du-prot | g | g/24h | 6031 | 2567 | 27% | name+unit+values | 0.96 | [0.12, 0.2, 0.34, 0.5, 0.8, 1.19, 1.7, 2.52, 4.11] | AF[,0.1] AM[,0.1] | N[55];A[5251];H[131] |  | dU-Proteiini |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 4544 | du-prot | g/24h | g/24h | 147 | 98 | 1% | name+unit+values | 0 | [0.09, 0.14, 0.19, 0.25, 0.47, 0.78, 1.02, 1.66, 2.9] |  | A[48];H[63] |  | dU-Proteiini |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 4545 | du-prot | mg | mg | 11113 | 4279 | 49% | name+unit+values | 0 | [99, 153, 252, 412, 652, 1007, 1580, 2523, 4354] | AF[0,140] AM[0,140] | N[217];A[7283];H[2015];HH[29] |  | dU-Proteiini |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 4546 | du-prot | mg/24h | mg/24h | 204 | 97 | 1% | name+unit+values | 0 | [78, 113, 237, 384, 598, 968, 1308, 1719, 3427] | AF[,100] AM[,100] | N[13];A[132];H[22] |  | dU-Proteiini |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 4547 | du-prot |  |  | 4980 | 2574 | 22% | name | 100 |  | AF[0,100] AM[0,100] | N[314];A[735];H[53] | ABOVE <1%, BELOW 31% | dU-Proteiini |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 4548 | du-proteiini | g | g | 277 | 137 | 41% | name+unit+values | 0 | [0.12, 0.23, 0.41, 0.72, 0.98, 1.46, 2.18, 3.32, 4.48] |  | A[243] |  |  |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 4549 | du-proteiini | mg | mg | 270 | 174 | 40% | name+unit+values | 0 | [109, 176, 285, 424, 673, 1170, 1593, 2900, 4700] | AF[0,140] AM[0,140] | N[32];A[175];H[54] |  |  |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 4550 | du-proteiini |  |  | 131 | 102 | 19% | name | 100 |  |  | A[8] | BELOW 14% |  |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 4551 | f-kalprotektiini | ug/g | ug/g | 1704 | 1246 | 91% | name+unit+values | 0 | [18, 27, 39, 56, 75, 104, 157, 249, 503] | AF[0,100] AM[0,100] | N[457];A[457];H[240] |  |  |  | Feces |  | Calprotectin [Mass/mass] in Stool |
| 4552 | f-kalprotektiini |  |  | 161 | 152 | 9% | name | 100 |  | AF[0,100] AM[0,100] | N[129];H[6] | ABOVE 6%, BELOW 88% |  |  | Feces |  | Calprotectin [Mass/mass] in Stool |
| 4553 | f-projekti |  |  | 476 | 149 | 100% | name | 100 |  |  | N[47] |  |  |  | Feces |  |  |
| 4554 | fs-lipo(a) | mg/l | mg/l | 1013 | 906 | 85% | name+unit+values | 0.3 | [30, 50, 70, 92, 131, 193, 320, 516, 790] | AF[,300] AM[,300] | N[421];A[35];H[173] |  | fS-Lipoproteiini (a) |  | Fasting serum |  | Lipoprotein (a) [Mass/volume] in Serum or Plasma --fasting |
| 4555 | fs-lipo(a) |  |  | 176 | 166 | 15% | name | 96.02 |  |  | N[45] | BELOW 81% | fS-Lipoproteiini (a) |  | Fasting serum |  | Lipoprotein (a) [Mass/volume] in Serum or Plasma --fasting |
| 4556 | li-prot | g/l | g/l | 233 | 206 | 1% | name+unit+values | 0 | [0.25, 0.29, 0.33, 0.36, 0.4, 0.48, 0.54, 0.64, 1.03] |  | A[100] |  | Li-Proteiini |  | Cerebrospinal fluid |  | Protein [Mass/volume] in Cerebral spinal fluid |
| 4557 | li-prot | mg/l | mg/l | 16561 | 12108 | 94% | name+unit+values | 0.1 | [215, 270, 315, 357, 400, 453, 526, 637, 920] | AF[250,450] AM[250,620] MF[150,450] MM[150,450] | N[2823];A[4241];L[272];H[991] |  | Li-Proteiini |  | Cerebrospinal fluid |  | Protein [Mass/volume] in Cerebral spinal fluid |
| 4558 | li-prot |  |  | 769 | 675 | 4% | name+values | 56.44 | [242, 288, 330, 371, 408, 435, 507, 593, 790] | AF[150,450] AM[200,600] | N[9];A[136];L[9];H[23] | ABOVE 2%, BELOW 1% | Li-Proteiini |  | Cerebrospinal fluid |  | Protein [Mass/volume] in Cerebral spinal fluid |
| 4559 | li-proteiini | mg/l | mg/l | 171 | 162 | 96% | name+unit+values | 0 | [289, 322, 355, 388, 432, 478, 549, 666, 827] |  | A[37] |  |  |  | Cerebrospinal fluid |  | Protein [Mass/volume] in Cerebral spinal fluid |
| 4560 | p-lipoa1 | g/l | g/l | 446 | 439 | 100% | name+unit+values | 0.22 | [1.23, 1.34, 1.44, 1.52, 1.6, 1.68, 1.76, 1.87, 2.05] | AF[1.4,] AM[1.2,] | N[301];A[32];L[27] |  | P -Lipoproteiini, apo A1 |  | Plasma |  | Apolipoprotein A-I [Mass/volume] in Serum or Plasma |
| 4561 | p-lipoproteiinienbjaa1-suhde |  |  | 252 | 251 | 100% | name+values | 1.98 | [0.32, 0.38, 0.42, 0.46, 0.5, 0.55, 0.61, 0.66, 0.76] |  | N[191] |  |  |  | Plasma |  | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma |
| 4562 | p-prl | mu/l | mu/l | 10969 | 6514 | 98% | name+unit+values | 0 | [139, 185, 223, 260, 305, 361, 435, 568, 902] | AF[102,496] AM[86,324] MF[102,496] | N[872];A[3035];L[63];H[441];HH[29] |  | P -Prolaktiini |  | Plasma |  | Prolactin [Units/volume] in Serum or Plasma |
| 4563 | p-prl |  |  | 173 | 132 | 2% | name | 100 |  | AF[102,496] | A[52] | BELOW 39% | P -Prolaktiini |  | Plasma |  | Prolactin [Units/volume] in Serum or Plasma |
| 4564 | p-prolaktiini | mu/l | mu/l | 462 | 377 | 100% | name+unit+values | 0 | [130, 166, 214, 245, 281, 326, 399, 519, 826] | AF[102,496] AM[86,324] | N[150];A[104];L[8];H[39] |  |  |  | Plasma |  | Prolactin [Units/volume] in Serum or Plasma |
| 4565 | p-prot | g/l | g/l | 378 | 191 | 98% | name+unit+values | 0 | [55, 60, 63, 66, 67, 69, 70, 73, 78] | AF[62,78] AM[62,78] | N[81];A[139] |  |  | Proteiini | Plasma |  | Protein [Mass/volume] in Serum or Plasma |
| 4566 | p-proteiinic | % | % | 217 | 208 | 96% | name+unit+values | 0 | [86, 96, 103, 108, 113, 117, 124, 138, 146] |  | N[9];A[44] |  |  |  | Plasma |  | Protein C actual/normal in Serum or Plasma |
| 4567 | p-ps | % | % | 1650 | 1581 | 79% | name+unit+values | 0.06 | [65, 77, 83, 90, 96, 101, 109, 116, 130] | AF[57,103] AM[72,139] MF[57,103] | N[20];A[468];L[9];H[18] |  | P -Proteiini S |  | Plasma | Basic screening | Protein S actual/normal in Serum or Plasma |
| 4568 | p-ps |  |  | 443 | 425 | 21% | name+values | 28.67 | [68, 79, 88, 94, 100, 107, 113, 121, 132] | AF[57,103] AM[72,139] | A[119];L[30];H[16] |  | P -Proteiini S |  | Plasma | Basic screening | Protein S actual/normal in Serum or Plasma |
| 4569 | pd-prot | g/l | g/l | 718 | 137 | 87% | name+unit+values | 0.56 | [0.38, 0.5, 0.65, 0.82, 1.12, 1.57, 2.5, 2.9, 3.8] |  | A[198] |  | Pd-Proteiini |  | Peritoneal dialysis fluid |  | Protein [Mass/volume] in Peritoneal dialysis fluid |
| 4570 | pd-prot |  |  | 103 | 42 | 13% | name | 100 |  |  | N[16] | BELOW 77% | Pd-Proteiini |  | Peritoneal dialysis fluid |  | Protein [Mass/volume] in Peritoneal dialysis fluid |
| 4571 | pf-proteiini | g/l | g/l | 114 | 87 | 75% | name+unit+values | 0 | [21.8, 25.9, 28, 31.8, 35, 38, 40.5, 45.7, 49] |  | A[35] |  |  |  | Pleural fluid |  | Protein [Mass/volume] in Pleural fluid |
| 4572 | projekti1 |  |  | 160 | 30 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 4573 | prolaktiini | mu/l | mu/l | 158 | 129 | 100% | name+unit+values | 0 | [155, 210, 241, 276, 315, 380, 521, 725, 1235] | AF[102,496] AM[86,324] | N[35];A[47];H[12] |  |  |  |  |  | Prolactin [Units/volume] in Serum or Plasma |
| 4574 | s-apolipoproteiinia1 | g/l | g/l | 267 | 245 | 100% | name+unit+values | 0 | [1.3, 1.4, 1.4, 1.5, 1.6, 1.6, 1.7, 1.8, 2] | AF[1.3,2.1] AM[1.1,2.1] | N[248];L[11];H[8] |  |  |  | Serum |  | Apolipoprotein A-I [Mass/volume] in Serum or Plasma |
| 4575 | s-apolipoproteiinib | g/l | g/l | 267 | 245 | 100% | name+unit+values | 0 | [0.6, 0.7, 0.7, 0.8, 0.8, 0.9, 0.9, 1, 1.1] | AF[0.6,1.3] AM[0.6,1.4] | N[250] |  |  |  | Serum |  | Apolipoprotein B [Mass/volume] in Serum or Plasma |
| 4576 | s-glykoproteiininasetylaatio | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.75, 0.79, 0.81, 0.83, 0.85, 0.88, 0.9, 0.93, 1.01] | AF[0.5,1.1] AM[0.5,1.1] | N[261];H[6] |  |  |  | Serum |  | Glycoprotein acetyls [Moles/volume] in Serum or Plasma |
| 4577 | s-he4proteiini | pmol/l | pmol/l | 424 | 352 | 100% | name+unit+values | 0 | [41, 48, 54, 61, 67, 77, 95, 122, 286] |  | N[104] |  |  |  | Serum |  | Human epididymis protein 4 [Moles/volume] in Serum or Plasma |
| 4578 | s-lipoa1 | g/l | g/l | 23142 | 20971 | 99% | name+unit+values | 0 | [1.2, 1.3, 1.4, 1.4, 1.5, 1.5, 1.6, 1.7, 1.8] | AF[1.3,2.1] AM[1.1,2.1] | N[21576];L[1060];H[360] |  | S -Lipoproteiini, apo A1 |  | Serum |  | Apolipoprotein A-I [Mass/volume] in Serum or Plasma |
| 4579 | s-lipoa1 |  |  | 137 | 128 | 1% | name | 100 |  |  |  |  | S -Lipoproteiini, apo A1 |  | Serum |  | Apolipoprotein A-I [Mass/volume] in Serum or Plasma |
| 4580 | s-lipob | g/l | g/l | 23143 | 20972 | 99% | name+unit+values | 0 | [0.6, 0.7, 0.7, 0.8, 0.8, 0.9, 1, 1, 1.2] | AF[0.6,1.3] AM[0.6,1.4] | N[21552];L[1065];H[380] |  | S -Lipoproteiini, apo B |  | Serum |  | Apolipoprotein B [Mass/volume] in Serum or Plasma |
| 4581 | s-lipob |  |  | 137 | 128 | 1% | name | 100 |  |  |  |  | S -Lipoproteiini, apo B |  | Serum |  | Apolipoprotein B [Mass/volume] in Serum or Plasma |
| 4582 | s-lipoprota1,b,b/a1 |  |  | 192 | 176 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Apolipoprotein A-I and Apolipoprotein B and B/A-I panel - Serum or Plasma |
| 4583 | s-plasmaproteiinia | mu/l | mu/l | 368 | 346 | 100% | name+unit+values | 0 | [226, 383, 525, 634, 761, 910, 1121, 1432, 2177] |  |  |  |  |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 4584 | s-proteiini | g/l | g/l | 2108 | 1125 | 95% | name+unit+values | 0 | [57, 60.4, 63.5, 66, 67.5, 69, 71, 73, 77] | AF[62,78] AM[62,78] | N[291];A[600];L[53];H[17] |  |  |  | Serum |  | Protein [Mass/volume] in Serum or Plasma |
| 4585 | s-proteiini |  |  | 105 | 101 | 5% | name+values | 2.86 | [62, 64, 66, 68, 68, 70, 72, 73, 74] | AF[62,78] | N[87] |  |  |  | Serum |  | Protein [Mass/volume] in Serum or Plasma |
| 4586 | s-s100 | ug/l | ug/l | 277 | 118 | 94% | name+unit+values | 0.72 | [0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.11, 0.16, 0.26] |  | N[28];A[67];H[11] |  | S -Proteiini S100 |  | Serum |  | S100 protein [Mass/volume] in Serum or Plasma |
| 4587 | se-prot | g/l | g/l | 196 | 149 | 78% | name+unit+values | 0 | [19.1, 23.2, 25.5, 27.2, 29.3, 33.1, 36.7, 42.1, 46.7] |  | N[47] |  | Se-Proteiini |  | Secretion |  | Protein [Mass/volume] in Body fluid |
| 4588 | u-proteiini | mg/l | mg/l | 525 | 140 | 63% | name+unit+values | 0 | [76, 92, 112, 133, 157, 194, 237, 312, 512] | AF[0,200] | N[19];A[199] |  |  |  | Urine |  | Protein [Mass/volume] in Urine |
| 4589 | u-proteiini |  |  | 247 | 97 | 30% | name | 100 |  | AF[,0.1] | N[41] | NEG 11%, BELOW 24% |  |  | Urine |  | Protein [Mass/volume] in Urine |

