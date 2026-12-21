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
Here is group 128.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3027946 | Carbon dioxide [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 30,284,470 |
| 3021447 | Carbon dioxide [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 1,584,440 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 6,720,790 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 4,788,950 |
| 3009035 | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 175,910 |
| 3005629 | Inhaled oxygen flow rate | LOINC | TRUE |  | 1.000 | 172,450,490 |
| 3000185 | Iron saturation [Mass Fraction] in Serum or Plasma | LOINC | TRUE | % | 1.000 | 9,230,980 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 1.000 | 30,240,600 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 1.000 | 52,179,580 |
| 3021901 | Oxygen saturation in Capillary blood | LOINC | TRUE |  | 1.000 | 682,180 |
| 3018465 | Oxygen saturation in Mixed venous blood | LOINC | TRUE |  | 1.000 | 2,218,670 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 1.000 | 3,100,570 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 1.000 | 28,990,570 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 1.000 | 1,537,530 |
| 3007461 | Platelets [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 67,064,170 |
| 3009814 | Iron saturation [Molar fraction] in Serum or Plasma | LOINC | TRUE | % | 0.941 | 308,110 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.931 | 1,125,480 |
| 3006297 | Platelets [#/volume] in Plasma | LOINC | TRUE | 10*9/L | 0.925 | 55,200 |
| 3021513 | Carbon dioxide [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.921 | 278,560 |
| 3000593 | Cobalamin (Vitamin B12) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 25,971,160 |
| 43054903 | Holo-transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.920 | 0 |
| 3013290 | Carbon dioxide [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 0.918 | 14,704,950 |
| 1616989 | Carbon dioxide [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.918 | 0 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.916 | 55,160 |
| 1761323 | Chloride [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.908 | 0 |
| 40762499 | Oxygen saturation in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.907 | 430,503,000 |
| 3027315 | Oxygen [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 0.906 | 2,596,140 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.905 | 534,400 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.902 | 18,074,310 |
| 3023024 | Carbon dioxide [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.895 | 1,363,370 |
| 3000192 | Neutrophils.hypersegmented [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.894 | 9,670 |
| 3007696 | Carbon dioxide [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.893 | 149,390 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.891 | 78,560 |
| 21490587 | Arterial blood temperature | LOINC | TRUE |  | 0.889 | 0 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.889 | 350,670 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.888 | 0 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.888 | 394,272,380 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.887 | 18,073,290 |
| 3024929 | Platelets [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.886 | 220,887,590 |
| 3003932 | Carbon dioxide [Partial pressure] in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.884 | 103,860 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.883 | 409,190 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.882 | 1,178,870 |
| 40483539 | Capillary oxygen saturation | SNOMED | TRUE |  | 0.879 | 0 |
| 3004097 | Oxygen content in Capillary blood | LOINC | TRUE | mol/L | 0.878 | 29,550 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.878 | 1,080,290 |
| 3010834 | Platelets [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.874 | 296,530 |
| 3004809 | Band form neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.874 | 19,107,730 |
| 40757507 | Cobalamin (Vitamin B12) [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.873 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.872 | 16,730,830 |
| 21490848 | Carbon dioxide [Partial pressure] in Pulmonary artery | LOINC | TRUE |  | 0.869 | 0 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.869 | 24,690 |
| 1259622 | Giardia lamblia cysts [Presence] in Stool by Microscopy | LOINC | TRUE |  | 0.866 | 0 |
| 3003396 | Base excess in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.866 | 25,185,360 |
| 3018086 | Chloride [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.865 | 28,740 |
| 43055555 | Base excess.100% oxygenated [Moles/volume] standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.865 | 2,069,150 |
| 43055557 | Base excess.100% oxygenated [Moles/volume] standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.864 | 0 |
| 3031586 | Platelets [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.863 | 9,187,420 |
| 3027515 | Transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.863 | 0 |
| 3028626 | Oxygen [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.861 | 682,270 |
| 3006598 | pH of Arterial cord blood | LOINC | TRUE | [pH] | 0.855 | 1,096,240 |
| 40759002 | Hydroxocobalamin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.854 | 0 |
| 3030960 | Fetal nuchal translucency measured by US | LOINC | TRUE |  | 0.854 | 0 |
| 42869601 | Oxygen saturation [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.853 | 0 |
| 3004559 | Base deficit in Venous blood | LOINC | TRUE | mmol/L | 0.853 | 232,970 |
| 40757509 | Cobalamin (Vitamin B12) [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.851 | 0 |
| 3021421 | Base excess standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.851 | 142,410 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.851 | 282,512,310 |
| 3021706 | Oxygen [Partial pressure] in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.850 | 151,370 |
| 3038071 | Oxygen [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.850 | 416,130 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.847 | 7,427,620 |
| 1616373 | Oxygen saturation in Central venous blood | LOINC | TRUE | % | 0.847 | 0 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.847 | 278,180,760 |
| 3027480 | Carbon dioxide [Partial pressure] in Body fluid | LOINC | TRUE | mm[Hg] | 0.846 | 1,440 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.845 | 3,880,820 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.845 | 34,820 |
| 4141684 | Delivered oxygen flow rate | SNOMED | TRUE |  | 0.845 | 20,019,860 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 1,267,800 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.844 | 0 |
| 3005937 | Neutrophils.hypersegmented [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.843 | 6,020 |
| 3009864 | Neutrophils.hypersegmented/Leukocytes in Blood | LOINC | TRUE | % | 0.841 | 220,180 |
| 3022670 | pH of Venous cord blood | LOINC | TRUE | [pH] | 0.841 | 114,270 |
| 37208683 | Iron saturation in serum | SNOMED | TRUE |  | 0.840 | 0 |
| 3006096 | Cobalamin (Vitamin B12).unsaturated Binding Capacity [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.840 | 2,550 |
| 3016682 | Platelets [#/volume] in Plasma by Automated count | LOINC | TRUE | 10*9/L | 0.840 | 368,958,620 |
| 1616298 | Platelets [#/volume] in Blood by Automated count.optical | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 3014204 | Oxygen saturation in Venous cord blood | LOINC | TRUE | % | 0.839 | 104,540 |
| 3019355 | Segmented neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.839 | 330,410 |
| 3041290 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.839 | 404,140 |
| 3045156 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.838 | 3,062,850 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.836 | 2,836,020,740 |
| 40483108 | Venous oxygen saturation | SNOMED | TRUE |  | 0.836 | 0 |
| 37175121 | PO2 (partial pressure of oxygen) in arterial blood | SNOMED | TRUE |  | 0.835 | 0 |
| 40483579 | Arterial oxygen saturation | SNOMED | TRUE |  | 0.835 | 140,470 |
| 3017161 | Band form neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.835 | 614,200 |
| 3011152 | Cobalamin (Vitamin B12) [Mass/volume] in Blood | LOINC | TRUE | ng/L | 0.833 | 96,780 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.833 | 10,781,090 |
| 3032663 | Fractional oxyhemoglobin in Mixed venous blood | LOINC | TRUE | % | 0.833 | 97,900 |
| 3022005 | Segmented neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.833 | 680,130 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.833 | 32,190 |
| 42869606 | Oxygen saturation [Pure mass fraction] in Capillary blood | LOINC | TRUE | % | 0.831 | 1,070 |
| 3002142 | Oxygen [Partial pressure] in Gas | LOINC | TRUE | mm[Hg] | 0.829 | 0 |
| 3027270 | Segmented neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.828 | 482,080 |
| 3009577 | Iron binding capacity [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 308,110 |
| 37208684 | Iron saturation in plasma | SNOMED | TRUE |  | 0.827 | 0 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.827 | 325,230 |
| 646144 | Platelets [Measurement] in Blood | LOINC | FALSE |  | 0.826 | 0 |
| 3039827 | Platelets [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.826 | 11,552,610 |
| 1616922 | Base excess in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.825 | 0 |
| 3023548 | Base deficit in Arterial blood | LOINC | TRUE | mmol/L | 0.825 | 3,191,980 |
| 3051319 | Platelets [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.823 | 0 |
| 3007591 | Band form neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.823 | 6,906,650 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.821 | 0 |
| 3021311 | Cobalt [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.820 | 0 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.819 | 1,240,060 |
| 3025887 | Neutrophils.hypersegmented/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.819 | 5,010 |
| 649150 | Giardia sp [Presence] in Stool by Light microscopy | LOINC | FALSE |  | 0.818 | 0 |
| 3022648 | Aquacobalamin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.816 | 0 |
| 4148855 | Vitamin B12 binding capacity measurement | SNOMED | TRUE |  | 0.816 | 39,320 |
| 3021002 | Oxygen [Partial pressure] in Inhaled gas | LOINC | TRUE | mm[Hg] | 0.816 | 0 |
| 44806434 | pH of umbilical cord arterial blood | SNOMED | TRUE |  | 0.815 | 0 |
| 3023017 | Iron/Transferrin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | /10*6 | 0.815 | 166,840 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.814 | 324,020 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.814 | 142,440,150 |
| 3023001 | Base excess in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.814 | 275,340 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.813 | 417,580 |
| 44806428 | pH of umbilical cord venous blood | SNOMED | TRUE |  | 0.811 | 0 |
| 3007435 | Base excess in Venous cord blood by calculation | LOINC | TRUE | mmol/L | 0.811 | 114,250 |
| 3005033 | Fetal Nuchal fold Thickness US | LOINC | TRUE |  | 0.809 | 160,580 |
| 40484911 | Mixed venous oxygen saturation | SNOMED | TRUE |  | 0.809 | 0 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.809 | 1,050,440 |
| 3020716 | Inhaled oxygen concentration | LOINC | TRUE |  | 0.808 | 527,455,540 |
| 40762302 | Transcobalamin I+Transcobalamin III [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.807 | 0 |
| 3014295 | Oxygen saturation in Arterial cord blood | LOINC | TRUE | % | 0.807 | 248,660 |
| 3017647 | Transcobalamin [Mass/volume] in Serum | LOINC | TRUE |  | 0.807 | 0 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.806 | 3,403,090 |
| 43054900 | Apo-transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.805 | 0 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 1259712 | Giardia lamblia trophozoites [Presence] in Stool by Microscopy | LOINC | TRUE |  | 0.805 | 0 |
| 43055554 | Base excess.100% oxygenated [Moles/volume] standard in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.804 | 0 |
| 43054901 | Apo-transcobalamin I [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.803 | 0 |
| 40767502 | Oxygen content in Mixed venous blood by calculation | LOINC | TRUE | % | 0.803 | 0 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.802 | 17,170,840 |
| 4095045 | Capillary oxygen saturation measurement | SNOMED | TRUE |  | 0.801 | 7,127,730 |
| 3023894 | Epithelial cells [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.799 | 0 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.799 | 0 |
| 3025222 | Cobalamin (Vitamin B12).unsaturated Binding Capacity [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.798 | 15,250 |
| 3028938 | Iron [Mass/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | ug/L | 0.797 | 0 |
| 36303967 | Iron saturation goal Serum or Plasma | LOINC | TRUE |  | 0.796 | 105,460 |
| 4030916 | Base excess | SNOMED | TRUE |  | 0.796 | 0 |
| 3030523 | Basophils.band form/Leukocytes in Bone marrow | LOINC | TRUE | % | 0.796 | 0 |
| 3004959 | Base excess in Arterial cord blood by calculation | LOINC | TRUE | mmol/L | 0.794 | 378,200 |
| 3023500 | Segmented neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.794 | 71,460 |
| 3006844 | Transcobalamin I [Mass/volume] in Serum | LOINC | TRUE |  | 0.793 | 0 |
| 3039986 | Oxygen saturation Calculated from oxygen partial pressure in Capillary blood | LOINC | TRUE | % | 0.793 | 544,030 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.792 | 5,898,250 |
| 4096222 | Measurement of oxygen dissolved in mixed venous blood | SNOMED | TRUE |  | 0.791 | 0 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.791 | 14,850 |
| 3012501 | Base excess in Blood by calculation | LOINC | TRUE | mmol/L | 0.791 | 2,510,070 |
| 4160052 | Capillary oxygen content | SNOMED | TRUE |  | 0.790 | 0 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.787 | 474,580 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.786 | 682,320 |
| 3031201 | Segmented neutrophils [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.785 | 0 |
| 3048559 | Fetal Nuchal fold [Multiple of the median] Thickness US | LOINC | TRUE |  | 0.785 | 145,370 |
| 40767503 | Oxygen content in Capillary blood by calculation | LOINC | TRUE | % | 0.784 | 0 |
| 3019230 | Fractional oxyhemoglobin in Venous blood | LOINC | TRUE | % | 0.783 | 855,820 |
| 3014725 | Band form neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.781 | 141,640 |
| 3042845 | Band form neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.780 | 0 |
| 37173114 | Unsaturated vitamin B12 binding capacity mass concentration in serum | SNOMED | TRUE |  | 0.777 | 0 |
| 3032269 | Mucus [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.776 | 0 |
| 3002532 | Iron binding capacity.unsaturated [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.774 | 36,850 |
| 40762508 | Oxygen saturation in Arterial blood by Pulse oximetry --resting | LOINC | TRUE |  | 0.774 | 0 |
| 44782836 | Delivered oxygen flow rate to non ventilated lung | SNOMED | TRUE |  | 0.771 | 0 |
| 40762501 | Oxygen saturation in Arterial blood by Pulse oximetry --on room air | LOINC | TRUE |  | 0.769 | 0 |
| 3021044 | Iron binding capacity [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.767 | 14,666,370 |
| 3042694 | Eosinophils [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.767 | 80,410 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.763 | 3,062,840 |
| 3014908 | Yeast [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.761 | 0 |
| 4064992 | Respiratory flow rate | SNOMED | TRUE |  | 0.758 | 0 |
| 3020213 | Oxygen gas flow setting Oxymiser | LOINC | TRUE |  | 0.756 | 10,080 |
| 606776 | Finding of venous blood pH | SNOMED | TRUE |  | 0.756 | 0 |
| 646871 | Iron binding capacity [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.754 | 0 |
| 1469660 | pH of Arterial cord blood by calculation adjusted to eucapnic level | LOINC | TRUE | [pH] | 0.753 | 0 |
| 3021831 | Starch granules [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.750 | 1,020 |
| 3015370 | Fetal Nuchal fold Study observation US | LOINC | TRUE |  | 0.749 | 0 |
| 3014441 | Leukocytes [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.746 | 699,120 |
| 3040455 | Lymphocytes [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.744 | 0 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.743 | 404,160 |
| 3014080 | Oxygen gas flow Oxygen delivery system | LOINC | TRUE |  | 0.739 | 16,422,080 |
| 3044243 | Oxygen gas flow Oxygen delivery system --resting | LOINC | TRUE |  | 0.725 | 0 |
| 3001951 | Fetal Crown Rump length US | LOINC | TRUE |  | 0.725 | 160,500 |
| 3008803 | Fetal Nuchal fold Narrative Study observation US | LOINC | TRUE |  | 0.716 | 0 |
| 3046005 | Fetal Spine Length from T6 to L3 US | LOINC | TRUE |  | 0.716 | 0 |
| 3002155 | Fetal Femur diaphysis [Length] US | LOINC | TRUE |  | 0.706 | 0 |
| 4089495 | Extracorporeal gas exchange flow rate | SNOMED | TRUE |  | 0.705 | 0 |
| 3010441 | Fetal Femur length/Abdominal circumference derived by US | LOINC | TRUE |  | 0.703 | 0 |
| 3040332 | Fetal Nasal bone diaphysis [Length] US | LOINC | TRUE |  | 0.702 | 5,940 |
| 3000022 | Inhaled oxygen mechanism Dose | LOINC | TRUE |  | 0.690 | 36,200 |
| 3030109 | pH of Arterial cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.680 | 0 |
| 3022803 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.669 | 3,062,860 |
| 21490586 | Blood temperature | LOINC | TRUE |  | 0.657 | 0 |
| 4298391 | Arterial blood pressure | SNOMED | TRUE |  | 0.637 | 415,320 |
| 40762372 | US Heart Transthoracic | LOINC | TRUE |  | 0.520 | 11,020 |
| 36769336 | Heart | Cancer Modifier | TRUE |  | 0.513 | 0 |
| 36203319 | US Heart Transesophageal | LOINC | TRUE |  | 0.505 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5832 | -nt | mm | mm | 16998 | 11640 | 95% | name+unit+values | 0 | [0.8, 1, 1.03, 1.1, 1.2, 1.3, 1.4, 1.6, 1.8] |  | N[4071] |  |  |  |  |  | Nuchal translucency [Length] in Fetus by US |
| 5833 | -nt |  |  | 988 | 945 | 5% | name | 100 |  |  | N[180] |  |  |  |  |  | Nuchal translucency [Length] in Fetus by US |
| 5834 | ab-be-vt |  |  | 214 | 139 | 83% | name+values | 0.47 | [-4.7, -3, -1.9, -1.2, -0.6, -0.1, 0.5, 1.6, 3.7] |  | A[77] |  |  |  | Arterial blood |  | Base excess [Moles/volume] in Arterial blood |
| 5835 | ab-hb02sat | % | % | 749 | 283 | 99% | name+unit+values | 0 | [90, 93, 95, 96.2, 97.3, 98, 98.9, 99, 99.7] |  | A[424] |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 5836 | ab-o2sat | % | % | 270140 | 19523 | 100% | name+unit+values | 0 | [92.2, 94.3, 95.5, 96.4, 97.2, 97.8, 98.5, 99, 99.7] | AF[95,98.5] AM[95,98.5] MF[95,98.5] MM[95,98.5] | N[126066];A[835];L[66530];H[76190] |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 5837 | ab-o2sat |  |  | 297 | 239 | 0% | name+values | 56.23 | [79.8, 86.7, 90, 91.9, 93.9, 94.9, 95.9, 96.5, 97.6] | AF[95,98.5] AM[95,98.5] | N[78];A[15];L[66] |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 5838 | ab-pco2-vt |  |  | 175 | 111 | 66% | name+values | 1.14 | [3.63, 4, 4.3, 4.56, 4.79, 4.97, 5.22, 5.51, 6.42] |  | A[82] |  |  |  | Arterial blood |  | Carbon dioxide [Partial pressure] in Arterial blood |
| 5839 | ab-ph-vt |  |  | 266 | 160 | 100% | name+values | 0 | [7.356, 7.392, 7.413, 7.424, 7.434, 7.444, 7.453, 7.47, 7.502] |  | A[102] |  |  |  | Arterial blood |  | pH of Arterial blood |
| 5840 | ab-po2-vt |  |  | 184 | 119 | 66% | name+values | 1.09 | [6.37, 7.08, 8, 8.6, 9.64, 10.43, 11.11, 12.3, 13.91] |  | A[121] |  |  |  | Arterial blood |  | Oxygen [Partial pressure] in Arterial blood |
| 5841 | ab-t | °c | °c | 4064 | 938 | 98% | name+unit+values | 0 | [36.2, 36.5, 36.7, 37, 37, 37, 37.2, 37.5, 37.9] |  |  |  |  |  | Arterial blood |  | Temperature of Arterial blood |
| 5842 | b-cl-vt | mmol/l | mmol/l | 26055 | 3633 | 100% | name+unit+values | 0 | [98, 102, 104, 105, 106, 108, 109, 110, 112] | AF[99,111] AM[99,111] MM[99,111] | N[20046];L[2712];H[3297] |  |  |  | Blood |  | Chloride [Moles/volume] in Blood |
| 5843 | b-lt | e9/l | e9/l | 1314 | 534 | 100% | name+unit+values | 0 | [1.93, 2.34, 2.74, 3.1, 3.51, 3.92, 4.42, 5.25, 6.61] |  | N[672];A[65];L[26];H[70] |  |  |  | Blood |  | Neutrophils.segmented [#/volume] in Blood |
| 5844 | cb-o2sat | % | % | 655 | 336 | 98% | name+unit+values | 0 | [85, 90, 92, 93, 94, 95, 96, 96, 97] |  |  |  |  |  | Capillary blood |  | Oxygen saturation in Capillary blood |
| 5845 | cbhbo2satp | % | % | 1695 | 710 | 100% | name+unit+values | 0 | [78, 83, 86, 88, 90, 91, 93, 94, 95] | AF[95,98] AM[95,98] | A[1359] |  |  |  |  |  | Oxygen saturation in Capillary blood |
| 5846 | f-kystat |  |  | 7018 | 3779 | 100% | name | 100 |  |  | N[460];A[363] | NEG 2% |  |  | Feces |  | Protozoa cysts [Presence] in Stool by Light microscopy |
| 5847 | fp-tffesat | % | % | 1121 | 322 | 98% | name+unit+values | 0 | [11, 15, 20, 24, 27, 30, 33, 38, 45] |  |  |  |  |  | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 5848 | l-nlt | % | % | 9646 | 3084 | 100% | name+unit+values | 0 | [22, 35, 44, 51, 57, 63, 69, 76, 83] | AF[41,81] AM[41,81] | N[128];A[3592] |  |  |  | Leukocyte |  | Neutrophils.segmented/100 leukocytes in Blood |
| 5849 | l-nst | % | % | 9164 | 2985 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 5] | AF[0,5] AM[0,5] | N[125];A[761] |  |  |  | Leukocyte |  | Neutrophils.band form/100 leukocytes in Blood |
| 5850 | l-nst |  |  | 144 | 93 | 2% | name | 100 |  | AF[0,6] AM[0,6] | N[131] |  |  |  | Leukocyte |  | Neutrophils.band form/100 leukocytes in Blood |
| 5851 | mb-hbo2sat | % | % | 2509 | 51 | 96% | name+unit | 0 |  |  |  |  |  | Happikyllästeisyys (hemoglobiini) |  |  | Oxygen saturation in Mixed venous blood |
| 5852 | mb-hbo2sat |  |  | 103 | 29 | 4% | name | 100 |  |  |  |  |  | Happikyllästeisyys (hemoglobiini) |  |  | Oxygen saturation in Mixed venous blood |
| 5853 | mb-o2sat | % | % | 620 | 226 | 100% | name+unit+values | 0 | [54, 59.7, 63.1, 65.3, 67.6, 69.8, 71.9, 74.7, 78.1] |  | N[498] |  |  |  |  |  | Oxygen saturation in Mixed venous blood |
| 5854 | nlt | % | % | 5883 | 2213 | 100% | name+unit+values | 0 | [21, 36, 45, 50.7, 55.9, 60.7, 66, 72, 80] | AF[41,81] AM[41,81] | N[7];A[1946] |  |  |  |  |  | Neutrophils.segmented/100 leukocytes in Blood |
| 5855 | nst | % | % | 4683 | 1713 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 5] | AF[0,5] AM[0,5] | N[8];A[437] |  |  |  |  |  | Neutrophils.band form/100 leukocytes in Blood |
| 5856 | o2-virt |  |  | 324 | 255 | 67% | name+values | 48.77 | [0, 0, 0, 1, 1.5, 2, 3, 4, 8] |  |  |  |  |  |  |  | Inhaled oxygen flow rate |
| 5857 | p-b12-bc | pmol/l | pmol/l | 129 | 126 | 64% | name+unit+values | 0 | [48, 59, 64, 73, 83, 88, 97, 108, 119] |  |  |  |  |  | Plasma | Binding capacity | Vitamin B12 binding capacity [Moles/volume] in Serum or Plasma |
| 5858 | p-tffesat | % | % | 2969 | 1611 | 94% | name+unit+values | 0 | [9, 13, 16, 19, 22, 25, 29, 33, 40] | AF[12,61] AM[14,59] | A[216];L[395];H[41] |  |  |  | Plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 5859 | p-tffesat |  |  | 176 | 113 | 6% | name | 75 |  |  |  |  |  |  | Plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 5860 | plt | e9/l | e9/l | 3108 | 564 | 100% | name+unit+values | 0 | [172, 196, 213, 227, 243, 260, 280, 305, 350] | AF[150,360] AM[150,360] | A[412] |  |  |  |  |  | Platelets [#/volume] in Blood |
| 5861 | pt-aiv-pet |  |  | 106 | 102 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | PET Brain |
| 5862 | pt-fdg-pet |  |  | 2425 | 1831 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | PET 18F-FDG |
| 5863 | pt-fdgvpet |  |  | 735 | 432 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | PET Whole body 18F-FDG |
| 5864 | pt-som-pet |  |  | 448 | 351 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | PET Whole body Somatostatin receptor |
| 5865 | pt-syd-pet |  |  | 270 | 230 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | PET Heart |
| 5866 | s-b12-akt | pmol/l | pmol/l | 3424 | 1989 | 91% | name+unit+values | 0 | [63, 78, 92, 104, 118, 133, 148, 171, 210] | AF[50,] AM[50,] | A[129] |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5867 | s-b12-akt |  |  | 325 | 238 | 9% | name | 100 |  | AF[50,] AM[50,] |  |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5868 | s-b12t-c2 | pmol/l | pmol/l | 132 | 81 | 40% | name+unit+values | 0 | [56.6, 72.5, 83.2, 90.1, 100.9, 108.5, 116.7, 123.7, 134.5] |  | A[7] |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5869 | s-b12t-c2 |  |  | 200 | 129 | 60% | name | 100 |  |  |  | ABOVE 100% |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 5870 | s-b12vit | pmol/l | pmol/l | 147 | 127 | 100% | name+unit+values | 0 | [201, 244, 289, 330, 359, 427, 505, 594, 877] |  | A[27] |  |  |  | Serum |  | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma |
| 5871 | s-nt | mm | mm | 987 | 857 | 100% | name+unit+values | 0 | [1, 1.2, 1.3, 1.39, 1.42, 1.5, 1.6, 1.79, 1.9] |  |  |  |  |  | Serum |  | Nuchal translucency [Length] in Fetus by US |
| 5872 | tffesat | % | % | 3996 | 2697 | 87% | name+unit+values | 0 | [7.7, 10.9, 14, 17, 19.8, 22.9, 26.3, 30.6, 37.1] |  |  |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 5873 | tffesat |  |  | 575 | 442 | 13% | name | 100 |  |  |  |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 5874 | transf-sat | % | % | 1644 | 689 | 99% | name+unit+values | 0 | [9, 12, 15, 18, 21, 23, 26, 31, 37] | AF[15,50] AM[15,50] | A[504] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 5875 | vb-be-vt | mmol/l | mmol/l | 399 | 300 | 38% | name+unit+values | 0 | [-2, -1, 0, 0.6, 1.1, 1.8, 2.5, 3.5, 5] |  | N[30];A[67] |  |  |  | Venous blood |  | Base excess [Moles/volume] in Venous blood |
| 5876 | vb-be-vt |  |  | 649 | 422 | 62% | name+values | 0.92 | [-3.3, -2, -1.2, -0.6, -0.2, 0.4, 1.2, 1.8, 3.2] |  | A[159] |  |  |  | Venous blood |  | Base excess [Moles/volume] in Venous blood |
| 5877 | vb-cl-vt |  |  | 114 | 98 | 100% | name+values | 0 | [98, 100, 102, 103, 104, 105, 106, 107, 108] |  |  |  |  |  | Venous blood |  | Chloride [Moles/volume] in Venous blood |
| 5878 | vb-o2sat | % | % | 40241 | 11951 | 98% | name+unit+values | 0 | [39.5, 52.9, 60.5, 65.9, 70.3, 74.8, 80, 87.4, 94.5] | AF[65,80] AM[65,80] MF[65,80] MM[65,80] | N[12067];A[1488];L[14571];H[11301] |  |  |  | Venous blood |  | Oxygen saturation in Venous blood |
| 5879 | vb-o2sat |  |  | 908 | 653 | 2% | name+values | 7.93 | [35.7, 44.1, 51.1, 58.5, 64.9, 71.8, 77.7, 84.1, 91] | AF[65,80] AM[65,80] | N[27];A[61];L[376];H[213] |  |  |  | Venous blood |  | Oxygen saturation in Venous blood |
| 5880 | vb-pco2-vt | kpa | kpa | 335 | 236 | 29% | name+unit+values | 0 | [4.29, 4.68, 4.94, 5.22, 5.4, 5.59, 5.89, 6.12, 6.61] |  | N[22];A[132] |  |  |  | Venous blood |  | Carbon dioxide [Partial pressure] in Venous blood |
| 5881 | vb-pco2-vt |  |  | 817 | 605 | 70% | name+values | 1.47 | [4.42, 4.83, 5.17, 5.45, 5.66, 5.93, 6.38, 7.17, 24] |  | A[187] |  |  |  | Venous blood |  | Carbon dioxide [Partial pressure] in Venous blood |
| 5882 | vb-ph-vt |  |  | 1058 | 647 | 98% | name+values | 0.38 | [7.345, 7.368, 7.379, 7.39, 7.4, 7.413, 7.422, 7.438, 7.457] |  | N[30];A[219] |  |  |  | Venous blood |  | pH of Venous blood |

