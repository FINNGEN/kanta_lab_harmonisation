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
Here is group 83.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3027946 | Carbon dioxide [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 30,284,470 |
| 3013290 | Carbon dioxide [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 1.000 | 14,704,950 |
| 3023024 | Carbon dioxide [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 1.000 | 1,363,370 |
| 3021447 | Carbon dioxide [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 1,584,440 |
| 1616989 | Carbon dioxide [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 0 |
| 1616654 | Oxygen [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 0 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 3,880,820 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 30,240,600 |
| 3027315 | Oxygen [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 1.000 | 2,596,140 |
| 3028626 | Oxygen [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 1.000 | 682,270 |
| 3004097 | Oxygen content in Capillary blood | LOINC | TRUE | mol/L | 1.000 | 29,550 |
| 3021901 | Oxygen saturation in Capillary blood | LOINC | TRUE |  | 1.000 | 682,180 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 1.000 | 682,320 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 1.000 | 1,537,530 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.922 | 0 |
| 3021513 | Carbon dioxide [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.921 | 278,560 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.920 | 1,178,870 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.918 | 0 |
| 40762366 | Oxygen capacity [Volume Fraction] in Arterial blood | LOINC | TRUE | % | 0.904 | 98,620 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.903 | 1,080,290 |
| 4160052 | Capillary oxygen content | SNOMED | TRUE |  | 0.901 | 0 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.899 | 24,690 |
| 3038071 | Oxygen [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.898 | 416,130 |
| 3004559 | Base deficit in Venous blood | LOINC | TRUE | mmol/L | 0.897 | 232,970 |
| 3027480 | Carbon dioxide [Partial pressure] in Body fluid | LOINC | TRUE | mm[Hg] | 0.895 | 1,440 |
| 3007696 | Carbon dioxide [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.893 | 149,390 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.890 | 0 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.888 | 0 |
| 1617445 | Oxygen content in Central venous blood | LOINC | TRUE | mol/L | 0.887 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.886 | 0 |
| 3003932 | Carbon dioxide [Partial pressure] in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.884 | 103,860 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.883 | 409,190 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.879 | 0 |
| 40483539 | Capillary oxygen saturation | SNOMED | TRUE |  | 0.879 | 0 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.877 | 2,069,150 |
| 40767503 | Oxygen content in Capillary blood by calculation | LOINC | TRUE | % | 0.877 | 0 |
| 3026677 | Oxygen [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.877 | 117,690 |
| 3010251 | Oxygen [Partial pressure] in Body fluid | LOINC | TRUE | mm[Hg] | 0.874 | 0 |
| 3029797 | Carbon dioxide [Partial pressure] in Capillary blood by Transcutaneous CO2 monitor | LOINC | TRUE |  | 0.874 | 0 |
| 3002142 | Oxygen [Partial pressure] in Gas | LOINC | TRUE | mm[Hg] | 0.874 | 0 |
| 3001938 | Carbon dioxide [Partial pressure] (8 hour minimum) in Capillary blood | LOINC | TRUE |  | 0.874 | 0 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.873 | 0 |
| 1616289 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.872 | 0 |
| 3025516 | Carbon dioxide [Partial pressure] in Capillary blood --pre XXX treatment | LOINC | TRUE |  | 0.871 | 0 |
| 3013932 | Carbon dioxide [Partial pressure] in Blood Postductal | LOINC | TRUE |  | 0.870 | 0 |
| 21490848 | Carbon dioxide [Partial pressure] in Pulmonary artery | LOINC | TRUE |  | 0.869 | 0 |
| 3036839 | Oxygen [Partial pressure] in Capillary blood --pre treatment | LOINC | TRUE |  | 0.867 | 0 |
| 3003892 | Carbon dioxide [Partial pressure] in Capillary blood --pre bronchodilation | LOINC | TRUE |  | 0.865 | 0 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.861 | 32,190 |
| 3044904 | Oxygen content in Blood | LOINC | TRUE | mol/L | 0.861 | 655,970 |
| 3034758 | Carbon dioxide [Partial pressure] in Blood Preductal | LOINC | TRUE |  | 0.859 | 0 |
| 3011972 | Carbon dioxide [Partial pressure] in Cord blood | LOINC | TRUE | mm[Hg] | 0.855 | 86,160 |
| 1616922 | Base excess in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.851 | 0 |
| 3035968 | Oxygen [Partial pressure] in Capillary blood --post treatment | LOINC | TRUE |  | 0.850 | 0 |
| 3021706 | Oxygen [Partial pressure] in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.850 | 151,370 |
| 42869606 | Oxygen saturation [Pure mass fraction] in Capillary blood | LOINC | TRUE | % | 0.847 | 1,070 |
| 3030327 | pH of Capillary blood from Fetus | LOINC | TRUE | [pH] | 0.845 | 0 |
| 1616373 | Oxygen saturation in Central venous blood | LOINC | TRUE | % | 0.844 | 0 |
| 3017553 | Oxygen [Partial pressure] (8 hour minimum) in Capillary blood | LOINC | TRUE |  | 0.844 | 0 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.843 | 417,580 |
| 3022670 | pH of Venous cord blood | LOINC | TRUE | [pH] | 0.841 | 114,270 |
| 3023001 | Base excess in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.840 | 275,340 |
| 3007435 | Base excess in Venous cord blood by calculation | LOINC | TRUE | mmol/L | 0.840 | 114,250 |
| 3041290 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.839 | 404,140 |
| 3045156 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.838 | 3,062,850 |
| 4048220 | Blood oxygen pressure | SNOMED | TRUE |  | 0.837 | 0 |
| 37175121 | PO2 (partial pressure of oxygen) in arterial blood | SNOMED | TRUE |  | 0.835 | 0 |
| 3028646 | Oxygen [Partial pressure] in Cord blood | LOINC | TRUE | mm[Hg] | 0.834 | 111,720 |
| 3021002 | Oxygen [Partial pressure] in Inhaled gas | LOINC | TRUE | mm[Hg] | 0.834 | 0 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.831 | 0 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.830 | 0 |
| 3016798 | Oxygen [Partial pressure] saturation adjusted to 0.5 in Venous blood | LOINC | TRUE | mm[Hg] | 0.829 | 187,720 |
| 3010329 | Base excess standard in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.827 | 0 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.824 | 207,270 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 0.824 | 3,100,570 |
| 1617274 | Carbon dioxide, total [Moles/volume] in Central venous blood | LOINC | TRUE | mmol/L | 0.820 | 0 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.819 | 2,836,020,740 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.818 | 55,160 |
| 4030799 | Blood gases, capillary measurement | SNOMED | TRUE |  | 0.817 | 7,160 |
| 1617238 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.814 | 0 |
| 44806428 | pH of umbilical cord venous blood | SNOMED | TRUE |  | 0.811 | 0 |
| 40763791 | Oxygen content in Venous blood by calculation | LOINC | TRUE | % | 0.807 | 7,280 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.806 | 3,403,090 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 0.805 | 554,540 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.805 | 3,170,000 |
| 3040135 | pH of Capillary blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.804 | 0 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.802 | 232,970 |
| 4095045 | Capillary oxygen saturation measurement | SNOMED | TRUE |  | 0.801 | 7,127,730 |
| 3019230 | Fractional oxyhemoglobin in Venous blood | LOINC | TRUE | % | 0.798 | 855,820 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.796 | 544,310 |
| 42869601 | Oxygen saturation [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.796 | 0 |
| 3039986 | Oxygen saturation Calculated from oxygen partial pressure in Capillary blood | LOINC | TRUE | % | 0.793 | 544,030 |
| 3022806 | Fractional oxyhemoglobin in Capillary blood | LOINC | TRUE | % | 0.791 | 50,250 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 0.791 | 28,990,570 |
| 40762365 | Oxygen content in Arterial blood by calculation | LOINC | TRUE | % | 0.789 | 3,191,940 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.787 | 0 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.786 | 0 |
| 42869587 | Hematocrit [Pure volume fraction] of Arterial blood by calculation | LOINC | TRUE |  | 0.784 | 0 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.784 | 0 |
| 3014007 | Fractional oxyhemoglobin in Arterial blood | LOINC | TRUE | % | 0.783 | 6,721,360 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 3044023 | Electrolytes 1998 and Venous pH panel - Serum or Plasma + Blood venous | LOINC | TRUE |  | 0.779 | 0 |
| 40762495 | Oxygen capacity [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.777 | 28,970 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.776 | 2,080,280 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.769 | 0 |
| 40484161 | Measurement of blood gases in venous cord blood | SNOMED | TRUE |  | 0.763 | 37,530 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.762 | 0 |
| 606776 | Finding of venous blood pH | SNOMED | TRUE |  | 0.756 | 0 |
| 3006598 | pH of Arterial cord blood | LOINC | TRUE | [pH] | 0.755 | 1,096,240 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.752 | 1,655,540 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.748 | 1,095,870 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.747 | 2,300,850 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.747 | 0 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.743 | 404,160 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.731 | 5,934,010 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3815 | ab-happiosapaine | kpa | kpa | 503 | 360 | 99% | name+unit+values | 0 | [6.5, 7.3, 8, 8.6, 9.2, 10.2, 11.1, 12.8, 18.1] | AF[10,13] AM[10,13] | N[27];A[336];L[19];H[6] |  |  |  | Arterial blood |  | Oxygen [Partial pressure] in Arterial blood |
| 3816 | ab-happoemästase,laajapaketti |  |  | 663 | 403 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas and electrolytes panel - Arterial blood |
| 3817 | ab-het-ion |  |  | 4940 | 2728 | 100% | name | 100 |  |  | N[1064];A[8] |  |  | Happoemästase ja elektrolyytit | Arterial blood | Ionized | Blood gas and electrolytes panel - Arterial blood |
| 3818 | ab-hiilidioksidiosapaine | kpa | kpa | 503 | 360 | 99% | name+unit+values | 0 | [4.2, 4.6, 4.9, 5.1, 5.3, 5.6, 5.8, 6.3, 7] | AF[4.5,6] AM[4.5,6] | N[81];A[193];L[15];H[8] |  |  |  | Arterial blood |  | Carbon dioxide [Partial pressure] in Arterial blood |
| 3819 | ab-o2-sis | % | % | 5629 | 2464 | 84% | name+unit+values | 0 | [11.6, 12.6, 13.5, 14.4, 15.4, 16.3, 17.3, 18.5, 19.9] | AF[18,23] AM[18,23] | N[185];A[2560];L[419] |  | aB-Happisisältö |  | Arterial blood | Content | Oxygen content [Volume Fraction] in Arterial blood |
| 3820 | ab-o2-sis |  |  | 697 | 584 | 10% | name | 100 |  | AF[18,23] AM[18,23] |  |  | aB-Happisisältö |  | Arterial blood | Content | Oxygen content [Volume Fraction] in Arterial blood |
| 3821 | ab-pco2 | kpa | kpa | 429283 | 52761 | 98% | name+unit+values | 0 | [4.1, 4.5, 4.7, 5, 5.2, 5.4, 5.6, 5.9, 6.5] | AF[4.5,6] AM[4.5,6] MF[4.6,6] MM[4.6,6] | N[181931];A[51222];L[57712];LL[190];H[49515];HH[1490] |  | aB-Hiilidioksidiosapaine |  | Arterial blood |  | Carbon dioxide [Partial pressure] in Arterial blood |
| 3822 | ab-pco2 |  |  | 10305 | 2806 | 2% | name | 100 |  | AF[4.5,6] AM[4.5,6] MM[4.5,6] | N[50];A[3180] | ABOVE <1% | aB-Hiilidioksidiosapaine |  | Arterial blood |  | Carbon dioxide [Partial pressure] in Arterial blood |
| 3823 | ab-po2 | kpa | kpa | 428650 | 52730 | 98% | name+unit+values | 0 | [8.1, 9.1, 9.9, 10.6, 11.4, 12.5, 13.8, 16.2, 21.6] | AF[9.7,12.7] AM[9.7,12.7] MF[12,14] MM[12,14] | N[105565];A[91960];L[63015];LL[1531];H[121832];HH[387] |  | aB-Happiosapaine |  | Arterial blood |  | Oxygen [Partial pressure] in Arterial blood |
| 3824 | ab-po2 |  |  | 10304 | 2816 | 2% | name | 100 |  | AF[11,13] AM[11,13] MM[11,13] | N[56];A[7019] | BELOW <1% | aB-Happiosapaine |  | Arterial blood |  | Oxygen [Partial pressure] in Arterial blood |
| 3825 | b-pco2 | kpa | kpa | 35552 | 9169 | 97% | name+unit+values | 1.79 | [4.2, 4.5, 4.7, 4.9, 5.1, 5.3, 5.6, 5.9, 6.6] | AF[4.5,6] AM[4.5,6] MF[4.5,6] | A[12569] |  |  | Hiilidioksidiosapaine | Blood |  | Carbon dioxide [Partial pressure] in Blood |
| 3826 | b-pco2 |  |  | 1250 | 797 | 3% | name+values | 53.44 | [4.2, 4.5, 4.7, 4.9, 5.1, 5.4, 5.7, 6.2, 6.9] | AF[4.5,6] AM[4.5,6] MM[4.5,6] | A[251] |  |  | Hiilidioksidiosapaine | Blood |  | Carbon dioxide [Partial pressure] in Blood |
| 3827 | b-po2 | kpa | kpa | 35845 | 9220 | 97% | name+unit+values | 1.78 | [6.2, 7, 7.6, 8, 8.5, 8.9, 9.5, 10.2, 11.3] | AF[10,14.7] AM[10,14.7] MF[10,14.7] MM[10,14.7] | A[27367] |  |  | Happiosapaine | Blood |  | Oxygen [Partial pressure] in Blood |
| 3828 | b-po2 |  |  | 1253 | 797 | 3% | name+values | 53.63 | [6.2, 6.8, 7.2, 7.6, 8, 8.4, 8.9, 9.5, 10.3] | AF[10,14.7] AM[10,14.7] MM[10,14.7] | A[526] |  |  | Happiosapaine | Blood |  | Oxygen [Partial pressure] in Blood |
| 3829 | cb-het-ion |  |  | 18714 | 1915 | 100% | name | 100 |  |  | N[4152] |  | cB-Happoemästase ja elektrolyytit |  | Capillary blood | Ionized | Blood gas and electrolytes panel - Capillary blood |
| 3830 | cb-o2-sis | % | % | 7736 | 3214 | 90% | name+unit+values | 0 | [11.8, 13.2, 14.3, 15.2, 16, 16.9, 17.8, 18.8, 20.2] |  |  |  | cB-Happisisältö |  | Capillary blood | Content | Oxygen content [Volume Fraction] in Capillary blood |
| 3831 | cb-pco2 | kpa | kpa | 124716 | 31008 | 99% | name+unit+values | 0 | [4.2, 4.5, 4.8, 4.93, 5.1, 5.3, 5.6, 5.9, 6.6] | AF[4.5,6] AM[4.5,6] MF[4.6,6] MM[4.6,6] | N[16884];A[39372];L[3064];H[2640] |  | cB-Hiilidioksidiosapaine |  | Capillary blood |  | Carbon dioxide [Partial pressure] in Capillary blood |
| 3832 | cb-pco2 |  |  | 1672 | 1330 | 1% | name | 100 |  | AF[4.5,6] AM[4.5,6] MF[4.5,6] MM[4.5,6] | N[68];A[87] |  | cB-Hiilidioksidiosapaine |  | Capillary blood |  | Carbon dioxide [Partial pressure] in Capillary blood |
| 3833 | cb-po2 | kpa | kpa | 51879 | 12604 | 98% | name+unit+values | 0 | [6.3, 7, 7.6, 8.2, 8.7, 9.3, 9.9, 10.7, 11.9] | AF[9,14] AM[9,14] MF[11.3,13.3] MM[11.3,13.3] | N[5757];A[5097];L[89];LL[93];H[10] |  | cB-Happiosapaine |  | Capillary blood |  | Oxygen [Partial pressure] in Capillary blood |
| 3834 | cb-po2 |  |  | 1063 | 892 | 2% | name | 100 |  | AF[9,14] AM[9,14] | N[12];A[57] | BELOW 5% | cB-Happiosapaine |  | Capillary blood |  | Oxygen [Partial pressure] in Capillary blood |
| 3835 | emäsylimäärä,laskimoverestä,pikatesti | mmol/l | mmol/l | 528 | 386 | 53% | name+unit+values | 0 | [0, 1, 1, 2, 2, 3, 4, 5, 8] |  | A[251] |  |  |  |  |  | Base excess in Venous blood |
| 3836 | happamusaste,kapillaariverestä,pikatesti |  |  | 1506 | 614 | 100% | name+values | 0.4 | [7.35, 7.37, 7.39, 7.4, 7.41, 7.42, 7.44, 7.45, 7.47] | AF[7.35,7.45] AM[7.35,7.45] | A[419] |  |  |  |  |  | pH of Capillary blood |
| 3837 | happamuusaste,kapillaariveri | ph | ph | 2142 | 908 | 97% | name+unit+values | 0.05 | [7.34, 7.36, 7.38, 7.39, 7.41, 7.42, 7.43, 7.44, 7.46] | AF[7.35,7.45] AM[7.35,7.45] MF[7.35,7.45] MM[7.35,7.45] | N[16];A[470];L[66];H[35] |  |  |  |  |  | pH of Capillary blood |
| 3838 | happamuusaste,laskimoverestä,pikatesti |  |  | 999 | 660 | 100% | name+values | 1.4 | [7.3, 7.34, 7.36, 7.37, 7.39, 7.4, 7.41, 7.43, 7.45] |  | A[354] |  |  |  |  |  | pH of Venous blood |
| 3839 | happikyllästeisyys(hemoglobiini),kapillaariverestä,pikatesti | % | % | 1501 | 612 | 100% | name+unit+values | 0 | [76, 81, 85, 87, 89, 90, 91, 93, 95] |  |  |  |  |  |  |  | Oxygen saturation in Capillary blood |
| 3840 | happiosapaine,kapillaariverestä,pikatesti | kpa | kpa | 1501 | 612 | 100% | name+unit+values | 0 | [6, 6, 7, 7, 7, 8, 8, 9, 10] |  |  |  |  |  |  |  | Oxygen [Partial pressure] in Capillary blood |
| 3841 | happiosapaine,kapillaariveri | kpa | kpa | 596 | 296 | 96% | name+unit+values | 0 | [6, 6.5, 7, 7.5, 7.9, 8.4, 8.8, 9.4, 10.5] |  | N[8] |  |  |  |  |  | Oxygen [Partial pressure] in Capillary blood |
| 3842 | happiosapaine,koneveri | kpa | kpa | 501 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Oxygen [Partial pressure] in Blood |
| 3843 | happiosapaine,laskimoveri | kpa | kpa | 3165 | 1600 | 95% | name+unit+values | 0 | [2.7, 3.1, 3.5, 3.8, 4.2, 4.7, 5.2, 6, 7.4] | AF[4,6.7] AM[4,6.7] | A[1774] |  |  |  |  |  | Oxygen [Partial pressure] in Venous blood |
| 3844 | happisisältö,kapillaariveri | % | % | 7457 | 2836 | 94% | name+unit+values | 0 | [11.8, 13.1, 14.2, 15.1, 16, 16.9, 17.8, 18.9, 20.3] |  | N[21] |  |  |  |  |  | Oxygen content [Volume Fraction] in Capillary blood |
| 3845 | happisisältö,kapillaariveri |  |  | 507 | 371 | 6% | name | 100 |  |  |  |  |  |  |  |  | Oxygen content in Capillary blood |
| 3846 | happisisältö,laskimoveri | % | % | 7621 | 3786 | 95% | name+unit+values | 0 | [4.2, 5.6, 6.9, 8.3, 9.5, 10.8, 12.2, 13.8, 15.8] | AF[13,18] AM[13,18] MM[13,18] | A[5880] |  |  |  |  |  | Oxygen content [Volume Fraction] in Venous blood |
| 3847 | happisisältö,valtimoveri | % | % | 1009 | 556 | 92% | name+unit+values | 0 | [12.2, 13.5, 14.6, 15.5, 16.2, 17, 17.8, 18.7, 19.8] |  | A[592] |  |  |  |  |  | Oxygen content [Volume Fraction] in Arterial blood |
| 3848 | happoemästase,laskimoverestä |  |  | 2250 | 545 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas panel - Venous blood |
| 3849 | happoemästasejahappi,kapillaariverestä |  |  | 1899 | 697 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas panel - Capillary blood |
| 3850 | happoemästasejahappi,laskimoverestä,pikatesti |  |  | 872 | 603 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas panel - Venous blood |
| 3851 | hiilidioksidiosapaine,kapillaariveri | kpa | kpa | 596 | 296 | 96% | name+unit+values | 0 | [4.2, 4.5, 4.8, 4.9, 5.1, 5.3, 5.6, 5.9, 6.7] |  | A[207] |  |  |  |  |  | Carbon dioxide [Partial pressure] in Capillary blood |
| 3852 | hiilidioksidiosapaine,koneveri | kpa | kpa | 503 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Carbon dioxide [Partial pressure] in Blood |
| 3853 | hiilidioksidiosapaine,laskimoverestä,pikatesti | kpa | kpa | 985 | 653 | 99% | name+unit+values | 0 | [4.3, 4.7, 5, 5.2, 5.5, 5.7, 6, 6.4, 7] |  | A[595] |  |  |  |  |  | Carbon dioxide [Partial pressure] in Venous blood |
| 3854 | hiilidioksidiosapaine,laskimoveri | kpa | kpa | 3171 | 1602 | 95% | name+unit+values | 0 | [4.6, 5, 5.2, 5.5, 5.7, 5.9, 6.2, 6.4, 6.8] | AF[5.3,7.3] AM[5.3,7.3] | A[1103] |  |  |  |  |  | Carbon dioxide [Partial pressure] in Venous blood |
| 3855 | vb-happiosapaine | kpa | kpa | 2124 | 1064 | 100% | name+unit+values | 0 | [2.5, 3, 3.4, 3.8, 4.3, 4.8, 5.4, 6.2, 7.6] | AF[4,6.7] AM[4,6.7] MF[4,6.7] | N[75];A[1114];L[106];H[31] |  |  |  | Venous blood |  | Oxygen [Partial pressure] in Venous blood |
| 3856 | vb-het-ion |  |  | 16881 | 3596 | 100% | name | 100 |  |  | N[4225] |  | vB-Happoemästase ja elektrolyytit |  | Venous blood | Ionized | Blood gas and electrolytes panel - Venous blood |
| 3857 | vb-hiilidioksidiosapaine | kpa | kpa | 2384 | 1099 | 100% | name+unit+values | 0 | [4.8, 5.1, 5.4, 5.7, 5.9, 6.1, 6.4, 6.8, 7.4] | AF[5.3,7.3] AM[5.3,7.3] MF[5.3,7.3] | N[112];A[806];L[81];H[20] |  |  |  | Venous blood |  | Carbon dioxide [Partial pressure] in Venous blood |
| 3858 | vb-o2-sis | % | % | 15043 | 5549 | 47% | name+unit+values | 0 | [4.7, 6.3, 7.6, 8.8, 10, 11.2, 12.6, 14, 15.8] | AF[13,18] AM[13,18] MF[13,18] MM[13,18] | N[103];A[2458];L[119] |  | vB-Happisisältö |  | Venous blood | Content | Oxygen content [Volume Fraction] in Venous blood |
| 3859 | vb-o2-sis | ml/l | ml/l | 15632 | 5642 | 49% | name+unit+values | 0 | [8.1, 12, 18.5, 56, 77, 94, 111, 130, 152] |  |  |  | vB-Happisisältö |  | Venous blood | Content | Oxygen content [Volume Fraction] in Venous blood |
| 3860 | vb-o2-sis |  |  | 1037 | 857 | 3% | name | 98.46 |  | AF[13,18] AM[13,18] |  |  | vB-Happisisältö |  | Venous blood | Content | Oxygen content [Volume Fraction] in Venous blood |
| 3861 | vb-pco2 | kpa | kpa | 208104 | 49733 | 99% | name+unit+values | 0 | [4.7, 5.1, 5.3, 5.6, 5.8, 6, 6.3, 6.6, 7.1] | AF[5.3,7.3] AM[5.3,7.3] MF[5.3,7.3] MM[5.3,7.3] | N[53439];A[45267];L[24878];LL[10];H[6062];HH[312] |  | vB-Hiilidioksidiosapaine |  | Venous blood |  | Carbon dioxide [Partial pressure] in Venous blood |
| 3862 | vb-pco2 |  |  | 2660 | 1801 | 1% | name | 100 |  | AF[5.3,7.3] AM[5.3,7.3] MF[5.3,7.3] MM[5.3,7.3] | N[148];A[26] | ABOVE <1% | vB-Hiilidioksidiosapaine |  | Venous blood |  | Carbon dioxide [Partial pressure] in Venous blood |
| 3863 | vb-po2 | kpa | kpa | 151068 | 41887 | 99% | name+unit+values | 0 | [2.8, 3.4, 3.8, 4.3, 4.7, 5.1, 5.7, 6.5, 8.2] | AF[4,6.7] AM[4,6.7] MF[4,6.7] MM[4,6.7] | N[28928];A[45794];L[17651];LL[376];H[12199];HH[78] |  | vB-Happiosapaine |  | Venous blood |  | Oxygen [Partial pressure] in Venous blood |
| 3864 | vb-po2 |  |  | 1543 | 1290 | 1% | name | 100 |  | AF[4,6.7] AM[4,6.7] MF[4,6.7] MM[4,6.7] | N[67];A[41] | BELOW 2% | vB-Happiosapaine |  | Venous blood |  | Oxygen [Partial pressure] in Venous blood |
| 3865 | zb-pco2 | kpa | kpa | 4840 | 734 | 82% | name+unit+values | 0 | [5.1, 5.5, 5.7, 5.9, 6.1, 6.3, 6.5, 6.8, 7.1] | AF[5,6.7] AM[5,6.7] | N[125];A[1152];H[32] |  | zB-Hiilidioksidiosapaine |  | Central blood |  | Carbon dioxide [Partial pressure] in Central venous blood |
| 3866 | zb-pco2 |  |  | 1066 | 143 | 18% | name | 100 |  |  |  |  | zB-Hiilidioksidiosapaine |  | Central blood |  | Carbon dioxide [Partial pressure] in Central venous blood |
| 3867 | zb-po2 | kpa | kpa | 4857 | 734 | 82% | name+unit+values | 0 | [3.8, 4.2, 4.4, 4.7, 4.9, 5.2, 5.4, 5.8, 6.4] | AF[4,6.1] AM[4,6.1] | N[72];A[1147];H[87] |  | zB-Happiosapaine |  | Central blood |  | Oxygen [Partial pressure] in Central venous blood |
| 3868 | zb-po2 |  |  | 1066 | 144 | 18% | name | 100 |  |  |  |  | zB-Happiosapaine |  | Central blood |  | Oxygen [Partial pressure] in Central venous blood |

