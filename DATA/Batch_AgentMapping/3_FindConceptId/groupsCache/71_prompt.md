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
Here is group 71.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3040808 | Maximum clot firmness [Length] in Blood by Thromboelastography | LOINC | TRUE | mm | 0.960 | 72,680 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.934 | 82,760 |
| 3039607 | Maximum clot firmness.extrinsic coagulation system activated [Length] in Blood by Rotational TEG | LOINC | TRUE | mm | 0.903 | 29,870 |
| 3040527 | Maximum clot firmness.extrinsic coagulation system activated.fibrinolysis suppressed [Length] in Blood by Rotational TEG | LOINC | TRUE | mm | 0.895 | 3,900 |
| 3040782 | Maximum clot firmness.extrinsic coagulation system activated.platelets inhibited [Length] in Blood by Rotational TEG | LOINC | TRUE | mm | 0.890 | 12,250 |
| 3039870 | Maximum clot firmness.intrinsic coagulation system activated [Length] in Blood by Rotational TEG | LOINC | TRUE | mm | 0.888 | 6,880 |
| 40769415 | Maximum clot firmness [Length] in Blood by Thromboelastography --after addition of heparinase | LOINC | TRUE | mm | 0.877 | 3,490 |
| 3041106 | Extrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.872 | 11,540 |
| 3039596 | Maximum lysis [Length fraction] in Blood by Thromboelastography | LOINC | TRUE | % | 0.867 | 1,560 |
| 3041078 | Clot formation [Time] in Blood by Thromboelastography | LOINC | TRUE | s | 0.865 | 69,820 |
| 3041678 | Intrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.859 | 11,540 |
| 3039879 | Maximum clot firmness.intrinsic coagulation system activated.heparin insensitive [Length] in Blood by Rotational TEG | LOINC | TRUE | mm | 0.855 | 2,640 |
| 3041105 | Maximum lysis.extrinsic coagulation system activated [Length fraction] in Blood by Rotational TEG | LOINC | TRUE | % | 0.849 | 14,440 |
| 3040555 | Clot formation.extrinsic coagulation system activated [Time] in Blood by Rotational TEG | LOINC | TRUE | s | 0.832 | 18,480 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.831 | 0 |
| 3041664 | Maximum lysis.intrinsic coagulation system activated [Length fraction] in Blood by Rotational TEG | LOINC | TRUE | % | 0.831 | 5,040 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.822 | 0 |
| 3039615 | Maximum lysis.extrinsic coagulation system activated.fibrinolysis suppressed [Length fraction] in Blood by Rotational TEG | LOINC | TRUE | % | 0.822 | 0 |
| 3020891 | Body temperature | LOINC | TRUE |  | 0.816 | 1,936,061,220 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.815 | 1,655,540 |
| 3039594 | Extrinsic coagulation system with fibrinolysis inhibition thromboelastography panel - Blood | LOINC | TRUE |  | 0.810 | 1,090 |
| 3041952 | Clot initiation [Time] in Blood by Thromboelastography | LOINC | TRUE | s | 0.804 | 71,040 |
| 3041650 | Intrinsic coagulation system with heparin inhibition thromboelastography panel - Blood | LOINC | TRUE |  | 0.802 | 0 |
| 21490587 | Arterial blood temperature | LOINC | TRUE |  | 0.800 | 0 |
| 42870551 | Thromboelastography after addtion of heparinase panel - Blood | LOINC | TRUE |  | 0.800 | 23,590 |
| 3039621 | Maximum lysis.intrinsic coagulation system activated.heparin insensitive [Length fraction] in Blood by Rotational TEG | LOINC | TRUE | % | 0.798 | 0 |
| 3041411 | Thromboelastography without activation panel - Blood | LOINC | TRUE |  | 0.797 | 0 |
| 645351 | Global Hemostasis with heparin neutralization (HN) panel - Blood by Resonance TEG | LOINC | FALSE |  | 0.797 | 0 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.795 | 0 |
| 36203618 | Clot formation+Clotting time of Blood by Thromboelastography | LOINC | TRUE | min | 0.795 | 26,640 |
| 3041070 | Clot formation.extrinsic coagulation system activated.fibrinolysis suppressed [Time] in Blood by Rotational TEG | LOINC | TRUE | s | 0.794 | 1,960 |
| 648878 | Global Hemostasis panel - Blood by Resonance TEG | LOINC | FALSE |  | 0.791 | 0 |
| 1761896 | Clot formation.extrinsic coagulation system activated.platelets inhibited [Time] in Blood by Rotational TEG | LOINC | TRUE | s | 0.791 | 0 |
| 3039622 | Clot formation.intrinsic coagulation system activated [Time] in Blood by Rotational TEG | LOINC | TRUE | s | 0.790 | 9,820 |
| 40769414 | Clot firmness [Length fraction] in Blood by Thromboelastography --30 min p max clot amplitude + heparinase | LOINC | TRUE | % | 0.790 | 0 |
| 1616646 | Clot formation kaolin+tissue factor induced [Time] in Blood | LOINC | TRUE | min | 0.785 | 0 |
| 647894 | Global Hemostasis with Lysis panel - Blood by Resonance TEG | LOINC | FALSE |  | 0.778 | 0 |
| 21490769 | Venous blood temperature | LOINC | TRUE |  | 0.777 | 0 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.774 | 0 |
| 1989214 | Clot formation.kaolin induced [Time] in Blood by Resonance TEG | LOINC | TRUE | min | 0.771 | 0 |
| 3041111 | Clotting time.extrinsic coagulation system activated of Blood by Rotational TEG | LOINC | TRUE | s | 0.769 | 20,530 |
| 40769418 | Clot firmness reduction [Length fraction] in Blood by Thromboelastography --60M post maximum clot amplitude | LOINC | TRUE | % | 0.768 | 3,630 |
| 645283 | Maximum clot strength amplitude [Length] in Blood by Thromboelastography.extrinsic coagulation system activated | LOINC | FALSE |  | 0.767 | 0 |
| 645492 | Maximum clot strength amplitude [Length] in Blood by Thromboelastography.extrinsic coagulation system activated.fibrinolysis | LOINC | FALSE |  | 0.767 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.766 | 48,240 |
| 40769405 | Clot Lysis [Length fraction] in Blood by Thromboelastography --30 minutes post maximum clot amplitude | LOINC | TRUE | % | 0.763 | 49,040 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.762 | 5,934,010 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.757 | 2,300,850 |
| 40769413 | Clot formation [Time] in Blood by Thromboelastography --after addition of heparinase | LOINC | TRUE | min | 0.755 | 3,460 |
| 1617473 | Clot initiation.kaolin+tissue factor induced [Time] in Blood | LOINC | TRUE | min | 0.753 | 0 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.750 | 3,770 |
| 21490586 | Blood temperature | LOINC | TRUE |  | 0.748 | 0 |
| 1616701 | Thrombin generation test panel - Platelet poor plasma | LOINC | TRUE |  | 0.746 | 0 |
| 3031674 | Blood coagulation device panel | LOINC | TRUE |  | 0.741 | 0 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.734 | 1,095,870 |
| 3025926 | Body temperature - Core | LOINC | TRUE |  | 0.731 | 0 |
| 3022803 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.722 | 3,062,860 |
| 645703 | Hemoglobin [Measurement] in Arterial blood | LOINC | FALSE |  | 0.717 | 0 |
| 3004529 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.707 | 194,680 |
| 37164002 | Core body temperature measured in blood | SNOMED | TRUE |  | 0.702 | 0 |
| 1617238 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.701 | 0 |
| 37019573 | Body temperature - Brain | LOINC | TRUE |  | 0.699 | 0 |
| 4082632 | Body temperature medium | SNOMED | TRUE |  | 0.690 | 0 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.688 | 3,062,840 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.687 | 30,240,600 |
| 648264 | Glucose [Measurement] in Arterial blood | LOINC | FALSE |  | 0.687 | 0 |
| 40769417 | Clot lysis estimate [Percentile] by Thromboelastography | LOINC | TRUE | % | 0.684 | 75,600 |
| 649284 | Hemoglobin [Measurement] in Venous blood | LOINC | FALSE |  | 0.684 | 0 |
| 3004750 | Body temperature 10 hour | LOINC | TRUE |  | 0.684 | 0 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.682 | 404,160 |
| 3033254 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial cord blood | LOINC | TRUE | mm[Hg] | 0.681 | 13,990 |
| 3030441 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.679 | 22,460 |
| 3034260 | Hydrogen ion [Moles/volume] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | nmol/L | 0.678 | 0 |
| 3045156 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.678 | 3,062,850 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.674 | 3,880,820 |
| 3041290 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.672 | 404,140 |
| 1616289 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Central venous blood | LOINC | TRUE | mm[Hg] | 0.672 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.672 | 10,283,980 |
| 3017614 | Body temperature 1 hour | LOINC | TRUE |  | 0.669 | 0 |
| 1988377 | Body temperature - Hand surface | LOINC | TRUE |  | 0.665 | 0 |
| 3007846 | Body temperature 12 hour | LOINC | TRUE |  | 0.661 | 0 |
| 4174894 | Core body temperature | SNOMED | TRUE |  | 0.650 | 1,367,330 |
| 648811 | Hemoglobin [Measurement] in Blood | LOINC | FALSE |  | 0.642 | 0 |
| 3019281 | Histamine [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.639 | 8,590 |
| 646334 | Glucose [Measurement] in Blood | LOINC | FALSE |  | 0.638 | 0 |
| 648546 | Calcium [Measurement] in Blood | LOINC | FALSE |  | 0.636 | 0 |
| 3032503 | Calcium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.632 | 172,730 |
| 645869 | Thallium [Measurement] in Blood | LOINC | FALSE |  | 0.630 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3179 | -extem/a10 | mm | mm | 243 | 150 | 100% | name+unit+values | 2.47 | [41, 46, 50, 52, 55, 57, 59, 61, 65] | AF[40,62] AM[40,62] | N[10];A[55] |  |  |  |  |  | Clot firmness at 10 minutes [Length] in Blood by EXTEM thromboelastometry |
| 3180 | -extem/a15 | mm | mm | 243 | 150 | 100% | name+unit+values | 2.47 | [47, 51, 55, 57, 60, 61, 63, 65, 69] | AF[44,66] AM[44,66] | N[11];A[49] |  |  |  |  |  | Clot firmness at 15 minutes [Length] in Blood by EXTEM thromboelastometry |
| 3181 | -extem/a5 | mm | mm | 243 | 150 | 100% | name+unit+values | 2.47 | [30, 35, 38, 40, 43, 45, 47, 49, 54] | AF[31,53] AM[31,53] | N[9];A[50] |  |  |  |  |  | Clot firmness at 5 minutes [Length] in Blood by EXTEM thromboelastometry |
| 3182 | -extem/cft | s | s | 243 | 150 | 100% | name+unit+values | 2.47 | [72, 82, 92, 99, 109, 115, 127, 147, 178] | AF[34,159] AM[34,159] | N[14];A[33] |  |  |  |  |  | Clot formation time [Time] in Blood by EXTEM thromboelastometry |
| 3183 | -extem/ct | s | s | 243 | 150 | 100% | name+unit+values | 2.47 | [48, 52, 54, 57, 59, 62, 65, 69, 77] | AF[38,79] AM[38,79] | N[14];A[21] |  |  |  |  |  | Clotting time [Time] in Blood by EXTEM thromboelastometry |
| 3184 | -extem/mcf | mm | mm | 243 | 150 | 100% | name+unit+values | 2.47 | [52, 56, 58, 60, 63, 64, 66, 68, 72] | AF[50,72] AM[50,72] | N[13];A[35] |  |  |  |  |  | Maximum clot firmness [Length] in Blood by EXTEM thromboelastometry |
| 3185 | -extem/ml | % | % | 225 | 134 | 100% | name+unit+values | 2.67 | [2, 4, 5, 6, 7, 8, 9, 10, 13] |  | A[12] |  |  |  |  |  | Maximum lysis [Ratio] in Blood by EXTEM thromboelastometry |
| 3186 | ab-temp | °c | °c | 3691 | 1666 | 90% | name+unit+values | 0 | [36.5, 36.9, 37, 37, 37, 37, 37, 37.2, 37.7] |  |  |  |  |  | Arterial blood |  | Temperature [Temperature] in Arterial blood |
| 3187 | ab-temp |  |  | 413 | 348 | 10% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Temperature [Temperature] in Arterial blood |
| 3188 | ab-vkteho |  |  | 57639 | 8569 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas panel - Arterial blood |
| 3189 | ab-vktemp |  |  | 2410 | 533 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Temperature [Temperature] in Arterial blood |
| 3190 | b-aptem |  |  | 286 | 180 | 100% | name | 100 |  |  | N[54] |  |  |  | Blood |  | APTEM thromboelastometry panel - Blood |
| 3191 | b-extem |  |  | 859 | 575 | 100% | name | 100 |  |  | N[129] |  |  |  | Blood |  | EXTEM thromboelastometry panel - Blood |
| 3192 | b-fibtem |  |  | 858 | 574 | 100% | name | 100 |  |  | N[129] |  |  |  | Blood |  | FIBTEM thromboelastometry panel - Blood |
| 3193 | b-heptem |  |  | 348 | 257 | 100% | name | 100 |  |  | N[50] |  |  |  | Blood |  | HEPTEM thromboelastometry panel - Blood |
| 3194 | b-intem |  |  | 671 | 463 | 100% | name | 100 |  |  | N[131] |  |  |  | Blood |  | INTEM thromboelastometry panel - Blood |
| 3195 | b-rotem |  |  | 357 | 273 | 100% | name | 100 |  |  | N[47] |  |  |  | Blood |  | Thromboelastometry (ROTEM) panel - Blood |
| 3196 | b-tem |  |  | 1212 | 705 | 100% | name | 100 |  |  | N[507] |  |  |  | Blood |  | Thromboelastometry panel - Blood |
| 3197 | b-temp | °c | °c | 5254 | 1663 | 95% | name+unit+values | 3.1 | [36.7, 37, 37, 37, 37, 37, 37, 37.2, 37.7] |  |  |  |  |  | Blood |  | Temperature [Temperature] in Blood |
| 3198 | b-temp |  |  | 291 | 230 | 5% | name | 76.98 |  |  |  |  |  |  | Blood |  | Temperature [Temperature] in Blood |
| 3199 | fibtem/a10 | mm | mm | 240 | 146 | 96% | name+unit+values | 2.5 | [8, 9, 11, 12, 13, 15, 16, 18, 21] | AF[6,22] AM[6,22] | N[13];A[24] |  |  |  |  |  | Clot firmness at 10 minutes [Length] in Blood by FIBTEM thromboelastometry |
| 3200 | fibtem/a15 | mm | mm | 240 | 146 | 96% | name+unit+values | 2.5 | [9, 10, 12, 13, 14, 15, 17, 18, 22] | AF[6,22] AM[6,22] | N[13];A[26] |  |  |  |  |  | Clot firmness at 15 minutes [Length] in Blood by FIBTEM thromboelastometry |
| 3201 | fibtem/a5 | mm | mm | 240 | 146 | 96% | name+unit+values | 2.5 | [7, 8, 10, 11, 12, 13, 14, 15, 18] | AF[5,21] AM[5,21] | N[13];A[20] |  |  |  |  |  | Clot firmness at 5 minutes [Length] in Blood by FIBTEM thromboelastometry |
| 3202 | fibtem/mcf | mm | mm | 222 | 130 | 100% | name+unit+values | 2.7 | [9, 11, 13, 14, 15, 17, 18, 20, 23] |  | A[29] |  |  |  |  |  | Maximum clot firmness [Length] in Blood by FIBTEM thromboelastometry |
| 3203 | temp |  |  | 162 | 21 | 100% | name | 0.62 |  |  |  |  |  |  |  |  | Body temperature [Temperature] |
| 3204 | vb-temp | °c | °c | 18944 | 6043 | 96% | name+unit+values | 0 | [37, 37, 37, 37, 37, 37, 37, 37, 37] |  | N[10] |  |  |  | Venous blood |  | Temperature [Temperature] in Venous blood |
| 3205 | vb-temp |  |  | 696 | 559 | 4% | name | 98.13 |  |  |  |  |  |  | Venous blood |  | Temperature [Temperature] in Venous blood |

