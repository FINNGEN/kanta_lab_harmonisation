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
Here is group 191.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 1.000 | 30,113,660 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 72,776,170 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 1.000 | 220,360 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.970 | 1,518,890 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.937 | 0 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.933 | 702,620 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.898 | 0 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.896 | 3,020 |
| 3042436 | aPTT in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.894 | 0 |
| 40766287 | aPTT actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.889 | 0 |
| 3045509 | PT and aPTT panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.882 | 160,480 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.874 | 0 |
| 3052968 | aPTT in Platelet poor plasma by Coagulation assay --after addition of APC | LOINC | TRUE | s | 0.870 | 10,610 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.870 | 359,320 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.867 | 795,060 |
| 3041133 | Prothrombin time (PT) in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.834 | 0 |
| 46237003 | Prothrombin activity [Units/volume] in Platelet poor plasma by Coagulation assay --immediately after addition of factor II depleted plasma | LOINC | TRUE | 10*3.[iU]/L | 0.832 | 0 |
| 1091858 | Prothrombin time (PT) factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE |  | 0.824 | 0 |
| 3039326 | INR in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | 1 | 0.823 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.822 | 192,170 |
| 40763951 | Prothrombin time (PT) in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | s | 0.820 | 0 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.811 | 7,810 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.798 | 7,649,810 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.699 | 0 |
| 3042392 | Prothrombin time (PT) PIVKA insensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.698 | 0 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.683 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8332 | b-inr-vt |  |  | 689 | 119 | 100% | name+values | 2.76 | [1.6, 2, 2.1, 2.3, 2.4, 2.6, 2.7, 2.9, 3.4] |  | A[575];H[14] |  | B -Tromboplastiiniaika, vieritutkimus |  | Blood |  | INR in Blood by Coagulation assay |
| 8333 | b-tromboplastiiniaika,pikamittaus,inr |  |  | 166 | 161 | 100% | name+values | 5.42 | [1, 1, 1, 1, 1, 1.1, 1.1, 1.1, 1.3] |  | A[30] |  |  |  | Blood |  | INR in Blood by Coagulation assay |
| 8334 | cb-inr-vt |  |  | 164 | 19 | 100% | name | 0 |  |  |  |  |  | Tromboplastiiniaika, vieritutkimus | Capillary blood |  | INR in Capillary blood by Coagulation assay |
| 8335 | cb-tt-inr | inr | inr | 1073 | 55 | 89% | name+unit | 0.28 |  |  | A[429] |  | cB-Tromboplastiiniaika ihopistosnäytteestä |  | Capillary blood |  | INR in Capillary blood by Coagulation assay |
| 8336 | cb-tt-inr |  |  | 133 | 39 | 11% | name | 3.01 |  |  | A[47] |  | cB-Tromboplastiiniaika ihopistosnäytteestä |  | Capillary blood |  | INR in Capillary blood by Coagulation assay |
| 8337 | cp-tromboplastiiniaika,ihopistosnäyte,vieritesti |  |  | 424 | 67 | 100% | name+values | 0.24 | [1.5, 2, 2.2, 2.4, 2.5, 2.6, 2.9, 3.2, 3.6] |  |  |  |  |  |  |  | INR in Capillary blood by Coagulation assay |
| 8338 | p-aptt | s | s | 152220 | 69071 | 98% | name+unit+values | 0.05 | [24.6, 26, 27, 28, 30, 31, 33, 36, 45] | AF[25,37] AM[25,37] MF[28,37] MM[28,37] | N[29753];A[35081];L[7881];H[10291] |  | P -Tromboplastiiniaika, aktivoitu, partiaalinen |  | Plasma |  | aPTT in Platelet poor plasma by Coagulation assay |
| 8339 | p-aptt |  |  | 3262 | 2381 | 2% | name | 100 |  | AF[25,31] AM[25,31] MF[28,37] MM[28,37] | N[155];A[1251];L[24];H[169] | ABOVE 15%, BELOW 10% | P -Tromboplastiiniaika, aktivoitu, partiaalinen |  | Plasma |  | aPTT in Platelet poor plasma by Coagulation assay |
| 8340 | p-inr-vt | inr | inr | 1439 | 970 | 14% | name+unit+values | 0 | [1, 1, 1, 1, 1.1, 1.3, 1.9, 2.4, 2.9] | AF[2,3] AM[2,3] | N[42];A[953] |  |  | Tromboplastiiniaika, vieritutkimus | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8341 | p-inr-vt |  |  | 8921 | 1688 | 86% | name+values | 4.63 | [1.3, 1.7, 2, 2.1, 2.3, 2.4, 2.6, 2.9, 3.3] | AF[2,3] AM[2,3] | N[2384];A[1627] | ABOVE <1% |  | Tromboplastiiniaika, vieritutkimus | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8342 | p-tromboblastiiniaika | % | % | 1006 | 656 | 99% | name+unit+values | 0 | [49, 63, 70, 77, 85, 93, 101, 110, 122] | AF[70,130] | A[362] |  |  |  | Plasma |  | Prothrombin time (PT) [Relative activity] in Platelet poor plasma by Coagulation assay |
| 8343 | p-tromboplastiiniaika | % | % | 3875 | 2411 | 85% | name+unit+values | 0 | [55, 67, 75, 82, 88, 94, 101, 108, 119] | AF[70,130] AM[70,130] | N[133];A[991];L[17] |  |  |  | Plasma |  | Prothrombin time (PT) [Relative activity] in Platelet poor plasma by Coagulation assay |
| 8344 | p-tromboplastiiniaika |  |  | 685 | 286 | 15% | name+values | 46.86 | [1.2, 1.8, 2, 2.2, 2.3, 2.5, 2.7, 2.9, 3.3] | AF[70,130] AM[70,130] | N[232];A[47] | ABOVE 6% |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8345 | p-tromboplastiiniaika,aktivoitu,partiaalinen | s | s | 2586 | 1910 | 95% | name+unit+values | 0 | [24, 25, 26, 26, 27, 29, 30, 32, 36] | AF[23,33] AM[23,33] | N[52];A[395] |  |  |  | Plasma |  | aPTT in Platelet poor plasma by Coagulation assay |
| 8346 | p-tromboplastiiniaika,aktivoitu,partiaalinen |  |  | 137 | 112 | 5% | name | 100 |  |  | A[11] | BELOW 6% |  |  | Plasma |  | aPTT in Platelet poor plasma by Coagulation assay |
| 8347 | p-tromboplastiiniaika,inr |  |  | 429 | 90 | 91% | name+values | 1.17 | [1.2, 1.8, 2.1, 2.3, 2.5, 2.6, 2.9, 3.1, 3.6] |  | N[18];A[199] |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8348 | p-tromboplastiiniaika,inr,tt |  |  | 12438 | 1450 | 100% | name+values | 0.88 | [1.1, 1.5, 2, 2.2, 2.4, 2.5, 2.7, 2.9, 3.3] | AF[2,3.5] AM[2,3.5] | L[3642];H[781];HH[16] | BELOW <1% |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8349 | p-tromboplastiiniaika,inr-tulos | 1 | 1 | 21875 | 1245 | 63% | name+unit+values | 0.01 | [1.8, 2, 2.2, 2.3, 2.5, 2.6, 2.8, 3, 3.4] | AF[2,3.5] AM[2,3.5] | N[14280];A[919];L[2752];H[1344];HH[29] |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8350 | p-tromboplastiiniaika,inr-tulos | inr | inr | 11781 | 2987 | 34% | name+unit+values | 0 | [1, 1.1, 1.1, 1.4, 1.9, 2.2, 2.4, 2.7, 3] | AF[0.9,1.2] AM[0.9,1.2] | A[7127] |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8351 | p-tromboplastiiniaika,inr-tulos |  |  | 826 | 404 | 2% | name | 100 |  | AF[0.9,1.2] AM[0.9,1.2] | A[28];L[26];HH[6] | ABOVE 3%, BELOW 7% |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8352 | p-tromboplastiiniaika,inr-tulostus | inr | inr | 52589 | 7834 | 98% | name+unit+values | 0 | [1.1, 1.3, 1.9, 2.1, 2.3, 2.5, 2.7, 2.9, 3.3] | AF[2,3] AM[2,3] | N[6601];A[20849];L[209];H[158] |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8353 | p-tromboplastiiniaika,inr-tulostus |  |  | 1134 | 612 | 2% | name | 100 |  | AF[2,3.5] AM[2,3.5] | N[20];A[117] | ABOVE 1%, BELOW 9% |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8354 | p-tromboplastiiniaika,inr-tulostus,pikatutkimus | inr | inr | 242 | 124 | 94% | name+unit+values | 0 | [1, 1.1, 1.4, 1.9, 2.2, 2.5, 2.7, 3.1, 3.5] |  | N[80];A[8];L[71];H[48] |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8355 | p-tromboplastiiniaika,inr-tulostus,vieritutkimus | inr | inr | 124 | 113 | 35% | name+unit+values | 0 | [1, 1, 1, 1, 1.1, 1.1, 1.2, 1.3, 2.1] |  | N[11];A[101] |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8356 | p-tromboplastiiniaika,inr-tulostus,vieritutkimus |  |  | 231 | 49 | 65% | name | 5.19 |  |  | N[37];A[66] |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8357 | p-tromboplastiiniaika,inrtulostus |  |  | 201 | 25 | 100% | name | 0 |  |  | N[201] |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8358 | p-tromboplastiiniaika,normotest | % | % | 130 | 116 | 92% | name+unit+values | 0 | [46, 66, 74, 79, 83, 93, 100, 105, 117] |  | A[28] |  |  |  | Plasma |  | Prothrombin time (PT) [Relative activity] in Platelet poor plasma by Coagulation assay |
| 8359 | p-tromboplastiiniaika-pika,inrpika-tulos |  |  | 491 | 460 | 100% | name+values | 2.44 | [1, 1, 1, 1, 1.1, 1.1, 1.2, 1.4, 2] |  | N[33];A[299] | BELOW 2% |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8360 | p-tt | % | % | 505490 | 115981 | 99% | name+unit+values | 0.01 | [51, 65, 74, 82, 88, 95, 102, 110, 122] | AF[70,130] AM[70,130] MF[70,130] MM[70,130] | N[188017];A[65803];L[71086];H[13937] |  | P -Tromboplastiiniaika |  | Plasma |  | Prothrombin time (PT) [Relative activity] in Platelet poor plasma by Coagulation assay |
| 8361 | p-tt |  |  | 4857 | 3727 | 1% | name | 100 |  | AF[70,130] AM[70,130] MF[70,130] MM[70,130] | N[263];A[1250];L[162];H[735] | ABOVE 62%, BELOW 5% | P -Tromboplastiiniaika |  | Plasma |  | Prothrombin time (PT) [Relative activity] in Platelet poor plasma by Coagulation assay |
| 8362 | p-tt-inr | inr | inr | 1436496 | 169184 | 95% | name+unit+values | 0.05 | [1, 1.1, 1.2, 1.5, 1.9, 2.2, 2.4, 2.7, 3.1] | AF[0.9,1.2] AM[0.9,1.2] MF[2,3] MM[2,3] | N[180131];A[640849];AA[29];L[105212];H[103117];HH[360] |  | P -Tromboplastiiniaika, INR-tulostus |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8363 | p-tt-inr | form | inr | 24200 | 752 | 2% | name+unit+values | 0.01 | [1.8, 2, 2.1, 2.3, 2.4, 2.5, 2.7, 2.9, 3.2] | AF[2,3] AM[2,3] | N[21822];A[1734];L[214];H[84] |  | P -Tromboplastiiniaika, INR-tulostus |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8364 | p-tt-inr |  |  | 52410 | 19762 | 3% | name | 100 |  | AF[2,3] AM[0.9,1.2] MF[2,3] | N[2721];A[26105];AA[6];L[123];H[179];HH[158] | ABOVE 2%, BELOW 6% | P -Tromboplastiiniaika, INR-tulostus |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 8365 | p-tt-inr-o |  |  | 199 | 87 | 100% | name+values | 0 | [1.2, 1.6, 1.8, 2.1, 2.3, 2.5, 2.8, 3.1, 3.6] |  |  |  |  |  | Plasma | Qualitative test (also semi-quantitative) | INR in Platelet poor plasma by Coagulation assay |
| 8366 | tromboplastiiniaika | % | % | 201 | 180 | 95% | name+unit+values | 0 | [64, 79, 86, 92, 96, 101, 108, 116, 126] | AF[75,123] | N[7];A[45] |  |  |  |  |  | Prothrombin time (PT) [Relative activity] in Platelet poor plasma by Coagulation assay |
| 8367 | tromboplastiiniaika,aktivoitu,partiaalinen,plasma | s | s | 635 | 478 | 87% | name+unit+values | 0 | [28, 30, 31, 32, 33, 35, 36, 39, 44] |  | A[125] |  |  |  |  |  | aPTT in Platelet poor plasma by Coagulation assay |
| 8368 | tromboplastiiniaika,aktivoitu,partiaalinen.plasma | s | s | 887 | 612 | 98% | name+unit+values | 0 | [27, 28, 29, 30, 31, 32, 33, 35, 39] |  | N[13];A[66];H[57] |  |  |  |  |  | aPTT in Platelet poor plasma by Coagulation assay |
| 8369 | tromboplastiiniaika,hus | % | % | 146 | 139 | 100% | name+unit+values | 0 | [69, 82, 90, 94, 99, 106, 114, 128, 139] | AF[70,130] AM[70,130] | N[29];A[36] |  |  |  |  |  | Prothrombin time (PT) [Relative activity] in Platelet poor plasma by Coagulation assay |
| 8370 | tromboplastiiniaika,inr-tulos | inr | inr | 2730 | 383 | 94% | name+unit+values | 0 | [1.1, 1.7, 2, 2.2, 2.4, 2.5, 2.7, 3, 3.3] | AM[0.9,1.2] | N[61];A[2368] |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 8371 | tromboplastiiniaika,inr-tulos |  |  | 186 | 59 | 6% | name | 100 |  | AF[0.9,1.2] AM[0.9,1.2] | N[94] |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 8372 | tromboplastiiniaika,inr-tulostu | inr | inr | 509 | 42 | 100% | name+unit | 0 |  | AF[0.9,1.2] AM[0.9,1.2] | N[9];A[500] |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 8373 | tromboplastiiniaika,inr-tulostus | 1 | 1 | 723 | 128 | 4% | name+unit+values | 0 | [1.8, 2, 2.2, 2.4, 2.5, 2.7, 2.8, 3.1, 3.4] | AF[2,3] AM[2,3] | N[431];L[132] |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 8374 | tromboplastiiniaika,inr-tulostus | inr | inr | 14781 | 3196 | 84% | name+unit+values | 0 | [1, 1.1, 1.2, 1.7, 2.1, 2.3, 2.5, 2.8, 3.2] | AF[0.9,1.2] AM[0.9,1.2] | N[24];A[8952] |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 8375 | tromboplastiiniaika,inr-tulostus |  |  | 2187 | 787 | 12% | name | 100 |  | AF[0.9,1.2] AM[0.9,1.2] | A[14] | ABOVE <1%, BELOW 3% |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 8376 | tromboplastiiniaika,inr-tulostus,kapillaariverestä |  |  | 877 | 100 | 100% | name+values | 0.68 | [1.8, 2, 2.2, 2.3, 2.5, 2.7, 2.9, 3.1, 3.5] |  |  |  |  |  |  |  | INR in Capillary blood by Coagulation assay |
| 8377 | tromboplastiiniaika,inr-tulostus,laaduntarkkailu | inr | inr | 129 | 32 | 100% | name+unit | 0 |  |  | A[129] |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 8378 | tromboplastiiniaika,inr-tulostus,plasma | inr | inr | 14065 | 3217 | 98% | name+unit+values | 0 | [1, 1, 1.1, 1.1, 1.3, 1.7, 2.2, 2.6, 3] | AF[0.9,1.2] AM[0.9,1.2] MF[0.9,1.2] | N[49];A[4167];L[31];H[3069] |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 8379 | tromboplastiiniaika,inr-tulostus,plasma |  |  | 276 | 200 | 2% | name | 91.3 |  | AF[0.9,1.2] AM[0.9,1.2] | A[20] | ABOVE 6% |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 8380 | tromboplastiiniaika,inr-tulostus,plasmasta | inr | inr | 22193 | 4580 | 91% | name+unit+values | 0 | [1, 1, 1.1, 1.5, 2, 2.2, 2.5, 2.7, 3.2] | AF[2,3] AM[2,3] | A[13488];L[239];H[78] |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 8381 | tromboplastiiniaika,inr-tulostus,plasmasta |  |  | 2323 | 765 | 9% | name | 100 |  | AF[2,3] AM[2,3] | A[39] | ABOVE 2% |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 8382 | tromboplastiiniaika,inr-tulostusjahoitotasapaino |  |  | 141 | 102 | 100% | name | 100 |  |  |  |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 8383 | tromboplastiiniaika,pikamääritys,plasmasta | inr | inr | 169 | 163 | 87% | name+unit+values | 0 | [1, 1, 1, 1, 1.1, 1.1, 1.1, 1.2, 1.4] |  | A[17] |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 8384 | tromboplastiiniaika,pikatesti,veri | inr | inr | 395 | 381 | 74% | name+unit+values | 0 | [1, 1, 1, 1, 1.1, 1.1, 1.1, 1.1, 1.2] | AF[0.9,1.2] AM[0.9,1.2] | N[46];A[30] |  |  |  |  |  | INR in Blood by Coagulation assay |
| 8385 | tromboplastiiniaika,pikatesti,veri |  |  | 137 | 115 | 26% | name | 75.18 |  |  |  |  |  |  |  |  | INR in Blood by Coagulation assay |
| 8386 | tromboplastiiniaika,plasma | % | % | 881 | 613 | 92% | name+unit+values | 0 | [59, 72, 81, 88, 94, 102, 108, 115, 127] | AF[75,123] AM[75,123] | N[19];A[205];L[13];H[17] |  |  |  |  |  | Prothrombin time (PT) [Relative activity] in Platelet poor plasma by Coagulation assay |

