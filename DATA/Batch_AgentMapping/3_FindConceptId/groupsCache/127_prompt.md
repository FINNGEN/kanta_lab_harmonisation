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
Here is group 127.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 535,060 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 19,218,720 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 124,044,480 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 1.000 | 125,016,930 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3051698 | Osmolality of Urine by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.986 | 18,180 |
| 3008295 | Osmolality of Serum or Plasma | LOINC | TRUE | mmol/kg | 0.973 | 39,991,130 |
| 3024316 | Viscosity of Plasma | LOINC | TRUE | cP | 0.971 | 12,140 |
| 3026782 | Osmolality of Urine | LOINC | TRUE | mmol/kg | 0.956 | 1,849,520 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.952 | 3,676,940 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.942 | 3,683,640 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.912 | 3,340 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 0.910 | 8,603,460 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 596,910 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.904 | 6,760,160 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.901 | 4,841,100 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.901 | 130,388,900 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.898 | 2,700 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.896 | 1,355,120 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.888 | 0 |
| 3014749 | Leukocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.886 | 4,275,810 |
| 3045414 | Leukocytes [Presence] in Urine | LOINC | TRUE |  | 0.885 | 1,498,510 |
| 3000348 | Leukocyte esterase [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.884 | 121,712,060 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 0.882 | 38,093,470 |
| 4218581 | Osmolality measurement, calculated | SNOMED | TRUE |  | 0.880 | 29,870 |
| 1092245 | Leukocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.875 | 0 |
| 3003453 | Glucose [Presence] in Urine by Test strip --30 minutes post dose glucose | LOINC | TRUE |  | 0.873 | 414,910 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.873 | 4,910 |
| 3019493 | Glucose [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.871 | 8,430 |
| 36031617 | aPTT.lupus sensitive.factor substitution in Platelet poor plasma by Coagulation assay --1H post incubation with 1:1 normal plasma | LOINC | TRUE | s | 0.870 | 0 |
| 3044947 | aPTT.lupus sensitive in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.870 | 11,420 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.866 | 0 |
| 3005589 | Glucose [Presence] in Urine by Test strip --1.5 hours post dose glucose | LOINC | TRUE |  | 0.865 | 0 |
| 36032410 | aPTT.lupus sensitive.factor substitution in Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE | s | 0.863 | 0 |
| 3040340 | Leukocytes [Presence] in Urine by Visual | LOINC | TRUE |  | 0.859 | 3,590 |
| 3006147 | Osmolality of 24 hour Urine | LOINC | TRUE | mmol/kg | 0.855 | 10,800 |
| 3045961 | aPTT in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.852 | 36,980 |
| 3042804 | Leukocyte esterase+Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.852 | 167,470 |
| 3030830 | pH of Body fluid by Test strip | LOINC | TRUE | [pH] | 0.851 | 0 |
| 3022547 | Leukocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.849 | 407,940 |
| 3040517 | Leukocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.849 | 379,610 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.848 | 73,560,830 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.848 | 30,113,660 |
| 37398646 | Urine osmolality | SNOMED | TRUE |  | 0.845 | 0 |
| 46235123 | aPTT.lupus sensitive with 1:1 PNP (LA mix) | LOINC | TRUE | s | 0.843 | 90,980 |
| 4193226 | Osmolality measurement, urine | SNOMED | TRUE |  | 0.843 | 5,086,180 |
| 40763086 | Leukocyte esterase [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.842 | 754,820 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.842 | 102,610 |
| 40761899 | Leukocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.837 | 94,940 |
| 46235122 | aPTT.lupus sensitive with 1:1 PNP actual/Normal (normalized LA mix) | LOINC | TRUE | % | 0.837 | 2,050 |
| 40758490 | Osmolality of Urine--baseline | LOINC | TRUE | mmol/kg | 0.836 | 0 |
| 43055234 | pH of Vaginal fluid by Test strip | LOINC | TRUE | [pH] | 0.836 | 0 |
| 3019174 | dRVVT (LA screen) | LOINC | TRUE | s | 0.834 | 330,650 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 0.833 | 15,315,560 |
| 1002269 | aPTT.lupus sensitive in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | s | 0.832 | 61,100 |
| 44806451 | Calculated osmolarity measurement | SNOMED | TRUE |  | 0.832 | 0 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.830 | 0 |
| 3034739 | Osmolality of Serum or Plasma by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.829 | 13,986,230 |
| 46235717 | Delta dRVVT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.829 | 0 |
| 3038606 | aPTT.lupus insensitive in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.828 | 0 |
| 40481511 | Asthma control test | SNOMED | TRUE |  | 0.825 | 538,060 |
| 40766287 | aPTT actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.822 | 0 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.822 | 0 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.822 | 702,620 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 3039363 | dRVVT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.816 | 0 |
| 44789157 | Calculated serum osmolarity | SNOMED | TRUE |  | 0.816 | 0 |
| 3009299 | Lupus anticoagulant neutralization platelet [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.813 | 58,100 |
| 3035484 | aPTT in Pooled Platelet poor plasma by Coagulation assay --1 hour post incubation | LOINC | TRUE | s | 0.813 | 1,530 |
| 1002376 | aPTT.lupus sensitive.excess phospholipid actual/normal in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | % | 0.811 | 0 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.811 | 1,410 |
| 3036634 | Albumin [Presence] in 24 hour Urine by Electrophoresis | LOINC | TRUE |  | 0.809 | 29,280 |
| 1002022 | Osmolality of Serum or Plasma--1 hour post fluid fast | LOINC | TRUE | mmol/kg | 0.808 | 0 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.808 | 0 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.808 | 39,235,080 |
| 1002308 | Osmolality of Serum or Plasma--3 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.807 | 0 |
| 1002018 | Osmolality of Serum or Plasma--4 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.806 | 0 |
| 1092350 | aPTT.factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE |  | 0.806 | 0 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 0.805 | 125,271,600 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.804 | 3,715,660 |
| 3965452 | Osmolality of Arterial blood by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.804 | 0 |
| 1002012 | Osmolality of Serum or Plasma--2 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.803 | 0 |
| 1002133 | Osmolality of Serum or Plasma--5 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.801 | 0 |
| 40760486 | Osmolality of 12 hour Urine | LOINC | TRUE | mmol/kg | 0.800 | 0 |
| 3027112 | dRVVT actual/normal [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.800 | 20,130 |
| 40771046 | pH of Peritoneal fluid by Test strip | LOINC | TRUE | [pH] | 0.800 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 1002040 | Osmolality of Serum or Plasma--6 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.799 | 0 |
| 4260822 | Osmolality measurement, serum | SNOMED | TRUE |  | 0.798 | 113,150 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.798 | 0 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.796 | 0 |
| 1002056 | dRVVT in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | s | 0.796 | 0 |
| 1091208 | aPTT.factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --immediately after addition of normal plasma | LOINC | TRUE |  | 0.795 | 0 |
| 4237146 | Osmolality | SNOMED | TRUE |  | 0.793 | 0 |
| 37392177 | Serum osmolality | SNOMED | TRUE |  | 0.792 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 3964627 | Osmolality of Venous blood by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.792 | 0 |
| 3042436 | aPTT in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.791 | 0 |
| 1002253 | dRVVT factor substitution in Platelet poor plasma by Coagulation assay --immediately after 1:1 addition of normal plasma and heparin neutralization | LOINC | TRUE | s | 0.790 | 0 |
| 46235126 | dRVVT with 1:1 PNP (LA mix) | LOINC | TRUE | s | 0.790 | 30,550 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.789 | 15,320 |
| 1002443 | aPTT.lupus sensitive.excess phospholipid in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | s | 0.787 | 0 |
| 3028160 | Osmolality of Specimen | LOINC | TRUE | mmol/kg | 0.786 | 30,430 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.786 | 2,313,390 |
| 40761558 | Sulfites [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.784 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 37174485 | Calculated serum osmolarity molar concentration in serum | SNOMED | TRUE |  | 0.776 | 0 |
| 36659836 | Osmolality of Urine from Fetus | LOINC | TRUE | mmol/kg | 0.775 | 0 |
| 46235125 | dRVVT with 1:1 PNP actual/normal (normalized LA mix) | LOINC | TRUE | % | 0.773 | 0 |
| 40770969 | pH of Synovial fluid by Test strip | LOINC | TRUE | [pH] | 0.772 | 0 |
| 1616395 | dRVVT/dRVVT.excess phospholipid [Ratio] normalized in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.770 | 0 |
| 44811605 | Childhood Asthma Control Test | SNOMED | TRUE |  | 0.770 | 0 |
| 40483854 | Asthma control questionnaire | SNOMED | TRUE |  | 0.769 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 36659978 | dRVVT in Platelet poor plasma by Coagulation assay --post DOAC neutralization | LOINC | TRUE | s | 0.764 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3010190 | Viscosity of Body fluid | LOINC | TRUE | cP | 0.740 | 8,520 |
| 4267527 | Plasma viscosity - finding | SNOMED | TRUE |  | 0.739 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 4058480 | Blood/plasma viscosimetry | SNOMED | TRUE |  | 0.732 | 0 |
| 3028652 | Viscosity of Blood | LOINC | TRUE | cP | 0.722 | 0 |
| 3010493 | Viscosity of Serum | LOINC | TRUE | cP | 0.717 | 27,540 |
| 1244074 | Asthma Therapy Assessment Questionnaire Adult | SNOMED | TRUE |  | 0.698 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 4153143 | Plasma viscosity measurement | SNOMED | TRUE |  | 0.680 | 0 |
| 1244075 | Asthma Therapy Assessment Questionnaire for children and adolescents | SNOMED | TRUE |  | 0.670 | 0 |
| 3042641 | Viscosity of Water | LOINC | TRUE | cP | 0.666 | 0 |
| 37159142 | Control of Allergic Rhinitis and Asthma Test | SNOMED | TRUE |  | 0.663 | 0 |
| 4193621 | Viscosity | SNOMED | TRUE |  | 0.658 | 59,160 |
| 4013086 | Plasma viscosity within reference range | SNOMED | TRUE |  | 0.650 | 0 |
| 36684442 | Chronic Obstructive Pulmonary Disease Assessment Test scale | SNOMED | TRUE |  | 0.630 | 0 |
| 44812277 | Symptom Assessment Scale - breathing problems score | SNOMED | TRUE |  | 0.604 | 0 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.604 | 0 |
| 44795853 | Royal College of Physicians asthma assessment | SNOMED | TRUE |  | 0.593 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5783 | astmatesti | u | u | 138 | 63 | 49% | name+unit+values | 0 | [14, 16, 18, 19, 20, 21, 22, 23, 24] |  |  |  |  |  |  |  | Asthma Control Test [Score] |
| 5784 | astmatesti |  |  | 144 | 116 | 51% | name+values | 0.69 | [12, 15, 17, 19, 20, 22, 23, 24, 25] |  |  |  |  |  |  |  | Asthma Control Test [Score] |
| 5785 | astmatesti,tk |  |  | 161 | 124 | 100% | name+values | 0 | [13, 17, 18, 19, 21, 21, 22, 23, 24] |  |  |  |  |  |  |  | Asthma Control Test [Score] |
| 5786 | omaastmat |  |  | 198 | 155 | 100% | name+values | 32.32 | [13, 15, 18, 19, 20, 21, 22, 23, 24] |  |  |  |  |  |  |  | Asthma Control Test [Score] |
| 5787 | omaastmatesti |  |  | 193 | 178 | 100% | name+values | 20.21 | [11, 13, 16, 17, 19, 20, 22, 23, 24] |  |  |  |  |  |  |  | Asthma Control Test [Score] |
| 5788 | osmolaliteetinestimaatti | mosm/kgh2o | mosm/kgh2o | 8791 | 5090 | 95% | name+unit+values | 0 | [197, 251, 295, 335, 378, 421, 476, 548, 656] | AF[50,1200] AM[50,1200] MF[50,1200] MM[50,1200] | N[8401] |  |  |  |  |  | Osmolality in Urine by calculation |
| 5789 | osmolaliteetinestimaatti |  |  | 471 | 416 | 5% | name | 100 |  |  | N[6] | BELOW 46% |  |  |  |  | Osmolality by calculation |
| 5790 | osmolaliteetti,seerumi | mosm/kgh2o | mosm/kgh2o | 177 | 129 | 95% | name+unit+values | 0 | [254, 263, 269, 276, 281, 287, 293, 297, 303] |  | A[119] |  |  |  |  |  | Osmolality in Serum or Plasma |
| 5791 | osmolaliteetti,seerumista | mosm/kgh2o | mosm/kgh2o | 104 | 81 | 100% | name+unit+values | 0 | [246, 252, 261, 267, 272, 280, 288, 295, 299] |  | A[71] |  |  |  |  |  | Osmolality in Serum or Plasma |
| 5792 | osmolaliteetti,virtsa | mosm/kgh2o | mosm/kgh2o | 456 | 363 | 96% | name+unit+values | 0 | [190, 232, 275, 310, 346, 390, 439, 505, 600] |  |  |  |  |  |  |  | Osmolality in Urine |
| 5793 | osmolaliteetti,virtsasta | mosm/kgh2o | mosm/kgh2o | 246 | 193 | 100% | name+unit+values | 0 | [167, 220, 255, 287, 322, 360, 401, 487, 564] |  | A[22] |  |  |  |  |  | Osmolality in Urine |
| 5794 | osmolaliteettiestimoitu | mosm/kgh2o | mosm/kgh2o | 213 | 163 | 81% | name+unit+values | 0 | [410, 480, 550, 630, 700, 740, 850, 920, 1000] |  | N[168];A[45] |  |  |  |  |  | Osmolality in Urine by calculation |
| 5795 | p-fs-mix |  |  | 1905 | 1519 | 100% | name+values | 95.7 | [28.6, 29, 29.6, 30, 30.6, 31, 31.9, 34, 37.6] |  | N[33] |  |  |  | Plasma |  | aPTT 1:1 mix [Time] in Platelet poor plasma by Coagulation assay |
| 5796 | p-fsl-mix |  |  | 1904 | 1517 | 100% | name+values | 89.55 | [27.7, 28.2, 29, 29.4, 30, 30, 31, 32, 34] |  | N[33] |  |  |  | Plasma |  | aPTT.lupus sensitive 1:1 mix [Time] in Platelet poor plasma by Coagulation assay |
| 5797 | p-la1-mix |  |  | 1904 | 1518 | 100% | name+values | 92.44 | [37, 38, 39, 40, 41, 41.7, 43, 44.7, 47] |  | N[33] |  |  |  | Plasma |  | dRVVT screen 1:1 mix [Time] in Platelet poor plasma by Coagulation assay |
| 5798 | p-la2-mix |  |  | 1903 | 1518 | 100% | name+values | 96.22 | [33.9, 34.6, 35.4, 36.6, 38, 40, 42, 43.7, 50] |  | N[33] |  |  |  | Plasma |  | dRVVT confirm 1:1 mix [Time] in Platelet poor plasma by Coagulation assay |
| 5799 | p-osmol | mosm/kgh2o | mosm/kgh2o | 1028 | 700 | 89% | name+unit+values | 0 | [255, 266, 276, 283, 289, 294, 298, 305, 321] |  | N[173];A[342];L[255];H[111] |  | P -Osmolaliteetti |  | Plasma |  | Osmolality in Serum or Plasma |
| 5800 | p-osmol |  |  | 131 | 121 | 11% | name+values | 3.82 | [252, 262, 267, 276, 279, 288, 292, 296, 299] | AF[285,300] AM[285,300] | L[63];H[12] |  | P -Osmolaliteetti |  | Plasma |  | Osmolality in Serum or Plasma |
| 5801 | p-viskos | mpas | mpas | 408 | 227 | 92% | name+unit+values | 0 | [1.29, 1.4, 1.48, 1.57, 1.71, 1.9, 2.17, 2.5, 3.27] |  | N[105];A[100];H[89] |  | P -Viskositeetti |  | Plasma |  | Viscosity in Plasma |
| 5802 | s-osmol | mosm/kgh2o | mosm/kgh2o | 5706 | 3865 | 87% | name+unit+values | 0.12 | [254, 264, 272, 279, 285, 289, 292, 296, 302] | AF[285,300] AM[285,300] MF[285,300] MM[285,300] | N[437];A[2770];L[333];H[94] |  | S -Osmolaliteetti |  | Serum |  | Osmolality in Serum or Plasma |
| 5803 | s-osmol |  |  | 815 | 675 | 12% | name+values | 19.39 | [255, 263, 267, 272, 277, 283, 288, 292, 297] | AF[280,300] AM[280,300] | N[30];A[321];L[108];H[27] |  | S -Osmolaliteetti |  | Serum |  | Osmolality in Serum or Plasma |
| 5804 | s-osmolaliteetti | mosm/kgh2o | mosm/kgh2o | 286 | 217 | 83% | name+unit+values | 0 | [257, 262, 269, 273, 278, 283, 288, 294, 305] |  | N[7];A[182];L[19] |  |  |  | Serum |  | Osmolality in Serum or Plasma |
| 5805 | sisäilmayhteydenotto |  |  | 193 | 127 | 100% | name+values | 12.44 | [1, 1, 1, 1, 1, 1, 1, 1, 1] |  |  |  |  |  |  |  |  |
| 5806 | u-alb-stix |  |  | 346 | 291 | 100% | name | 84.68 |  |  |  | POS 34%, NEG 42% |  |  | Urine |  | Albumin [Presence] in Urine by Test strip |
| 5807 | u-albstix |  |  | 989 | 728 | 100% | name+values | 76.04 | [1, 1, 1, 1, 2, 2, 2, 3, 5] |  |  | POS 32%, NEG 46% |  |  | Urine |  | Albumin [Presence] in Urine by Test strip |
| 5808 | u-glukstix |  |  | 1434 | 1006 | 100% | name+values | 92.05 | [2, 2, 3, 3, 3, 3, 4, 4, 50] |  |  | POS 13%, NEG 56% |  |  | Urine |  | Glucose [Presence] in Urine by Test strip |
| 5809 | u-leukstix |  |  | 1441 | 1010 | 100% | name+values | 72.1 | [1, 1, 2, 2, 3, 3, 3, 4, 25] |  |  | POS 48%, NEG 38% |  |  | Urine |  | Leukocytes [Presence] in Urine by Test strip |
| 5810 | u-nitrstix |  |  | 1443 | 1011 | 100% | name | 100 |  |  |  | POS 19%, NEG 67% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 5811 | u-niturstix |  |  | 1522 | 1016 | 100% | name | 100 |  |  | N[1061] | POS 16%, NEG 52% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 5812 | u-osmest | mosm/kgh2o | mosm/kgh2o | 100007 | 33720 | 98% | name+unit+values | 0.24 | [262, 327, 378, 425, 476, 526, 584, 660, 768] | AF[50,1200] AM[50,1200] MF[50,1200] MM[50,1200] | N[3091];A[90] |  |  |  | Urine |  | Osmolality in Urine by calculation |
| 5813 | u-osmest |  |  | 2326 | 1932 | 2% | name | 100 |  | AF[50,1200] AM[50,1200] MF[50,1200] MM[50,1200] | N[22] | BELOW 30% |  |  | Urine |  | Osmolality in Urine by calculation |
| 5814 | u-osmoe | mosm/kgh2o | mosm/kgh2o | 398 | 290 | 97% | name+unit+values | 0 | [309, 385, 439, 479, 530, 580, 642, 739, 848] | AF[100,900] | N[367];A[31] |  |  |  | Urine |  | Osmolality in Urine by calculation |
| 5815 | u-osmoest | e6/l | e6/l | 2426 | 581 | 5% | name+unit+values | 0 | [330, 380, 480, 520, 590, 660, 700, 810, 920] | AF[500,] AM[500,] | N[1767];A[659] |  |  |  | Urine |  | Osmolality in Urine by calculation |
| 5816 | u-osmoest | mosm/kgh2o | mosm/kgh2o | 31197 | 8629 | 63% | name+unit+values | 0 | [335, 440, 520, 550, 630, 700, 740, 850, 1000] | AF[500,] AM[500,] MF[500,] MM[500,] | N[9518];A[7922] |  |  |  | Urine |  | Osmolality in Urine by calculation |
| 5817 | u-osmoest | mosm/l | mosm/kgh2o | 14299 | 5124 | 29% | name+unit+values | 0.03 | [170, 300, 340, 380, 460, 550, 590, 720, 840] | AF[400,] AM[400,] | N[2032];A[6170] |  |  |  | Urine |  | Osmolality in Urine by calculation |
| 5818 | u-osmoest |  |  | 1464 | 1149 | 3% | name | 100 |  | AF[400,] AM[500,] | N[89];A[6] | BELOW <1% |  |  | Urine |  | Osmolality in Urine by calculation |
| 5819 | u-osmoet | mosm/kgh2o | mosm/kgh2o | 356 | 218 | 100% | name+unit+values | 0 | [170, 260, 300, 380, 420, 460, 590, 630, 800] | AF[400,] AM[400,] | N[184];A[172] |  |  |  | Urine |  | Osmolality in Urine by calculation |
| 5820 | u-osmoie | mosm/kgh2o | mosm/kgh2o | 281 | 129 | 47% | name+unit+values | 0 | [284, 353, 396, 429, 457, 508, 552, 619, 721] |  | A[11] |  |  |  | Urine |  | Osmolality in Urine by calculation |
| 5821 | u-osmoie |  |  | 323 | 260 | 53% | name+values | 13.93 | [402, 448, 508, 553, 597, 656, 711, 793, 944] | AF[300,900] AM[300,900] | N[52] |  |  |  | Urine |  | Osmolality in Urine by calculation |
| 5822 | u-osmol | mosm/kgh2o | mosm/kgh2o | 11357 | 8195 | 97% | name+unit+values | 0.09 | [172, 230, 278, 321, 367, 415, 471, 543, 642] | AF[50,1200] AM[50,1200] MF[50,1200] MM[50,1200] | N[2580];A[1086];L[45];LL[11] |  | U -Osmolaliteetti |  | Urine |  | Osmolality in Urine |
| 5823 | u-osmol |  |  | 350 | 288 | 3% | name | 100 |  | AF[50,1200] AM[50,1200] | N[13];A[57] |  | U -Osmolaliteetti |  | Urine |  | Osmolality in Urine |
| 5824 | u-osmolaliteetti | mosm/kgh2o | mosm/kgh2o | 5218 | 2852 | 94% | name+unit+values | 0 | [226, 280, 324, 366, 407, 447, 496, 562, 653] | AF[50,1200] AM[50,1200] | N[39];A[22] |  |  |  | Urine |  | Osmolality in Urine |
| 5825 | u-osmolaliteetti |  |  | 314 | 280 | 6% | name+values | 42.36 | [243, 288, 325, 355, 383, 429, 473, 544, 649] | AF[50,1200] AM[50,1200] | N[54];A[10] | BELOW 16% |  |  | Urine |  | Osmolality in Urine |
| 5826 | u-osmolaliteetti,estimoitu | mosm/kgh2o | mosm/kgh2o | 217 | 173 | 90% | name+unit+values | 0 | [388, 453, 498, 546, 597, 639, 704, 793, 913] |  | N[217] |  |  |  | Urine |  | Osmolality in Urine by calculation |
| 5827 | u-osmole | mosm/kgh2o | mosm/kgh2o | 84024 | 35853 | 90% | name+unit+values | 0 | [347, 419, 474, 525, 573, 628, 687, 762, 869] | AF[100,900] AM[100,900] MF[100,900] MM[100,900] | N[1170];A[267] |  |  |  | Urine |  | Osmolality in Urine by calculation |
| 5828 | u-osmole |  |  | 9240 | 6527 | 10% | name | 100 |  | AF[100,900] AM[100,900] | N[1059];A[12] | BELOW <1% |  |  | Urine |  | Osmolality in Urine by calculation |
| 5829 | u-phstix |  |  | 2895 | 1912 | 100% | name+values | 1.14 | [5, 5, 5.5, 6, 6, 6, 6.5, 6.5, 7] |  | N[1055] | NEG <1% |  |  | Urine |  | pH of Urine by Test strip |
| 5830 | u-sokeristix |  |  | 1522 | 1017 | 100% | name | 97.24 |  |  | N[1061] | POS 11%, NEG 56% |  |  | Urine |  | Glucose [Presence] in Urine by Test strip |
| 5831 | u-stix |  |  | 865 | 649 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |

