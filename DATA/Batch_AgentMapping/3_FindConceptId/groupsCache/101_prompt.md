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
Here is group 101.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3016436 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 11,396,950 |
| 3003577 | Lead [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 23,430 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 85,270 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 1.000 | 102,610 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,420 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 58,800 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 88,370 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 36,910 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 48,290 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,120 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 18,073,290 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3005783 | Lactate dehydrogenase 1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.964 | 1,060 |
| 3017861 | Lactate dehydrogenase 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.959 | 21,760 |
| 3018977 | Spermatozoa Progressive/Spermatozoa in Semen | LOINC | TRUE | % | 0.954 | 8,430 |
| 3028597 | Spermatozoa Immotile/Spermatozoa in Semen | LOINC | TRUE | % | 0.950 | 8,410 |
| 1092008 | Casts [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.949 | 0 |
| 3006769 | Lactate dehydrogenase 3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.949 | 0 |
| 3035848 | Granulocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.948 | 53,320 |
| 3023099 | Granulocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.947 | 28,640 |
| 3017840 | Spermatozoa Motile/Spermatozoa in Semen | LOINC | TRUE | % | 0.946 | 34,470 |
| 3025124 | Lactate dehydrogenase 4 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.945 | 0 |
| 3022250 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma by Lactate to pyruvate reaction | LOINC | TRUE | U/L | 0.944 | 16,976,410 |
| 3020853 | Mononuclear cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.944 | 48,480 |
| 3037429 | Mononuclear cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.943 | 26,140 |
| 3027010 | Lactate dehydrogenase 5 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.942 | 0 |
| 3034152 | Mononuclear cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.941 | 16,830 |
| 3009490 | Mononuclear cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.941 | 33,060 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 25,690 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.934 | 7,427,620 |
| 3022005 | Segmented neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.933 | 680,130 |
| 42868524 | Mononuclear cells/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 3036468 | Granulocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.932 | 19,520 |
| 42868526 | Granulocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 42868525 | Granulocytes/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.931 | 0 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 3005225 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma by Pyruvate to lactate reaction | LOINC | TRUE | U/L | 0.929 | 404,010 |
| 3014043 | Spermatozoa Nonprogressive/Spermatozoa in Semen | LOINC | TRUE | % | 0.927 | 2,840 |
| 42868549 | Mononuclear cells/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.927 | 0 |
| 40768448 | T-cell subsets CD4 and CD8 panel - Blood | LOINC | TRUE |  | 0.927 | 21,710 |
| 42868550 | Granulocytes/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.923 | 0 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.922 | 10,781,090 |
| 42868528 | Mononuclear cells/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.920 | 0 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.920 | 20,300 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.919 | 23,920 |
| 3004905 | Lipase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.919 | 23,907,220 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.918 | 27,380 |
| 3007869 | Lactate dehydrogenase [Enzymatic activity/volume] in Specimen | LOINC | TRUE | U/L | 0.917 | 150,490 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.913 | 2,660 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.911 | 68,730 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.909 | 2,680 |
| 3002285 | Spermatozoa Slow/Spermatozoa in Semen | LOINC | TRUE | % | 0.906 | 6,890 |
| 3000919 | Neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.906 | 79,580 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 143,776,910 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.904 | 919,580 |
| 3001951 | Fetal Crown Rump length US | LOINC | TRUE |  | 0.902 | 160,500 |
| 3016213 | Lactate dehydrogenase 2 [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.902 | 0 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 483,130 |
| 3033483 | Monocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.899 | 28,960 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.899 | 3,280 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.897 | 20,710 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 3037577 | Monocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.892 | 68,730 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.890 | 67,960 |
| 3000292 | Spermatozoa Rapid/Spermatozoa in Semen | LOINC | TRUE | % | 0.887 | 1,760 |
| 3020331 | Lead [Mass/volume] in Blood | LOINC | TRUE |  | 0.887 | 485,840 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 3,885,950 |
| 3037285 | Segmented neutrophils/cells in Bone marrow | LOINC | TRUE | % | 0.886 | 22,720 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 14,850 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 11,070 |
| 3043387 | Monocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.885 | 78,870 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.882 | 13,205,110 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.882 | 28,650 |
| 3031467 | Mononuclear cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 3030884 | Polymorphonuclear cells [#/volume] in Cerebral spinal fluid | LOINC | FALSE |  | 0.876 | 53,660 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 3019580 | Neutrophils/Leukocytes in Cerebral spinal fluid by Microscopy | LOINC | TRUE | % | 0.874 | 0 |
| 40768447 | T-cell helper (CD4) subset panel - Blood | LOINC | TRUE |  | 0.874 | 14,730 |
| 3042424 | Monocytoid cells/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.873 | 17,060 |
| 3030619 | Spermatozoa Progressive [Presence] in Semen | LOINC | TRUE |  | 0.873 | 2,410 |
| 3023500 | Segmented neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.872 | 71,460 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 3006776 | Lead [Moles/volume] in Red Blood Cells | LOINC | TRUE | umol/L | 0.871 | 0 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.870 | 0 |
| 3030345 | Segmented neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.869 | 0 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.869 | 4,810 |
| 3033815 | Lead [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.868 | 0 |
| 3021855 | Mononuclear cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.865 | 4,680 |
| 3026397 | Monocytes+Macrophages/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.865 | 40,970 |
| 3017900 | Segmented neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.864 | 6,520 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.861 | 2,326,960 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.861 | 375,926,800 |
| 1175604 | T-cell regulatory (Treg) subsets panel - Blood | LOINC | TRUE |  | 0.858 | 0 |
| 3002480 | Lead [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.857 | 0 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 40759126 | Platelet aggregation ADP induced in Blood --5 umol/L | LOINC | TRUE |  | 0.853 | 0 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.852 | 0 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 5,898,250 |
| 46234782 | Granulocytes [#] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 1 | 0.846 | 0 |
| 40771878 | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting | LOINC | TRUE | U/L | 0.844 | 0 |
| 3003624 | Lipids [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.843 | 282,740 |
| 3026842 | Granulocytes [Presence] in Cerebral spinal fluid by Wright stain | LOINC | TRUE |  | 0.843 | 0 |
| 3050452 | Leukogram panel - Blood | LOINC | TRUE |  | 0.842 | 0 |
| 40759127 | Platelet aggregation ADP induced in Blood --10 umol/L | LOINC | TRUE |  | 0.841 | 3,830 |
| 3030467 | Casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.840 | 211,150 |
| 3023221 | Lipoprotein lipase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.839 | 274,120 |
| 40761995 | Spermatozoa Progressive [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 21493687 | Lymphocyte TCR gamma delta and alpha beta subsets panel - Blood | LOINC | TRUE |  | 0.833 | 0 |
| 21495041 | Spermatozoa Nonprogressive [#] in Semen by Microscopy | LOINC | TRUE | 10*6 | 0.828 | 1,000 |
| 21493690 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Blood | LOINC | TRUE |  | 0.827 | 0 |
| 37208812 | Lipase enzyme activity in serum | SNOMED | TRUE |  | 0.825 | 0 |
| 40771460 | Spermatozoa Progressive/Spermatozoa in Semen --post concentration | LOINC | TRUE | % | 0.824 | 0 |
| 36304468 | Casts [Presence] in Urine | LOINC | TRUE |  | 0.824 | 11,270 |
| 36303515 | Broad casts [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.823 | 0 |
| 36031400 | T-cell naive and memory and activated subsets panel - Blood | LOINC | TRUE |  | 0.823 | 0 |
| 1260004 | Spermatozoa.progressive.slow/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.822 | 0 |
| 3048281 | Spermatozoa Immature/Spermatozoa in Semen | LOINC | TRUE | % | 0.822 | 0 |
| 46236017 | Lead [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.821 | 142,170 |
| 3031160 | Spermatozoa Immotile [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.821 | 0 |
| 21491244 | Platelet aggregation adenosine diphosphate+prostaglandin E1 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.820 | 0 |
| 3025839 | Triglyceride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.820 | 3,225,460 |
| 21493685 | T-cell activated (CD38+HLA-DR+) subsets panel - Blood | LOINC | TRUE |  | 0.818 | 0 |
| 4172711 | Crown rump length of fetus | SNOMED | TRUE |  | 0.817 | 0 |
| 646616 | Lead [Measurement] in Blood | LOINC | FALSE |  | 0.817 | 0 |
| 3042234 | Platelet aggregation ADP induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.816 | 6,530 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 3026286 | Lipase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.814 | 30,930 |
| 3006469 | Lipase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.814 | 4,020 |
| 3002435 | Spermatozoa Motile [Presence] in Semen by Light microscopy | LOINC | TRUE |  | 0.814 | 34,210 |
| 1259741 | Spermatozoa.progressive.rapid/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.813 | 0 |
| 3017055 | Platelet aggregation ADP induced in Platelet rich plasma | LOINC | TRUE | % | 0.813 | 8,060 |
| 3045874 | Casts [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.813 | 221,840 |
| 3029083 | Spermatozoa Motile [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.812 | 44,440 |
| 3035037 | Phospholipid [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.812 | 0 |
| 645540 | Spermatozoa Motile [#] in Semen | LOINC | FALSE |  | 0.811 | 0 |
| 40761508 | Leukocyte morphology panel - Blood | LOINC | TRUE |  | 0.810 | 0 |
| 3013678 | Triglyceride [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.810 | 4,620 |
| 40760558 | Spermatozoa Immotile/Spermatozoa in Semen --post concentration | LOINC | TRUE | % | 0.809 | 0 |
| 3016103 | Fatty acids [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.808 | 3,620 |
| 1092199 | Hyaline casts [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.808 | 0 |
| 3019038 | Triglyceride [Moles/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mmol/L | 0.808 | 0 |
| 3044018 | Lead [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.806 | 0 |
| 3023411 | Lipase [Enzymatic activity/volume] in 24 hour Urine | LOINC | TRUE | U/L | 0.805 | 0 |
| 1176291 | B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.805 | 0 |
| 3014833 | Spermatozoa Motile/Spermatozoa in Semen --1 hour post ejaculation | LOINC | TRUE | % | 0.804 | 5,260 |
| 1259705 | Spermatozoa.progressive.slow+rapid/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.803 | 0 |
| 3048139 | Spermatozoa Progressive Grade 3/Spermatozoa in Semen | LOINC | TRUE | % | 0.803 | 0 |
| 40759123 | Platelet aggregation ADP induced ATP secretion in Blood --5 umol/L | LOINC | TRUE |  | 0.803 | 0 |
| 1092319 | Casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.801 | 0 |
| 3016252 | Lead [Presence] in Blood | LOINC | TRUE |  | 0.801 | 52,990 |
| 3049954 | Spermatozoa Nonviable/Spermatozoa in Semen | LOINC | TRUE | % | 0.801 | 0 |
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.801 | 3,139,390 |
| 40759132 | Platelet aggregation ADP induced ATP secretion in Blood --10 umol/L | LOINC | TRUE |  | 0.800 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 21493689 | T-cell naive and memory and effector (CD27 and CD45RA) subsets panel - Blood | LOINC | TRUE |  | 0.800 | 0 |
| 3039976 | Spermatozoa Slow/Spermatozoa in Semen --1 hour post ejaculation | LOINC | TRUE | % | 0.800 | 0 |
| 43055237 | Amylase and triacylglycerol lipase panel - Serum or Plasma | LOINC | TRUE |  | 0.799 | 0 |
| 3049266 | Spermatozoa Progressive Grade 1/Spermatozoa in Semen | LOINC | TRUE | % | 0.799 | 0 |
| 1259621 | Platelet aggregation ADP induced ATP secretion in Blood --2 umol/L | LOINC | TRUE | % | 0.799 | 0 |
| 3052143 | Spermatozoa Progressive Grade 2/Spermatozoa in Semen | LOINC | TRUE | % | 0.798 | 0 |
| 36304467 | Waxy casts [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.797 | 39,310 |
| 1175938 | Lymphocyte subset and B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.797 | 0 |
| 3032218 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --3rd specimen fasting | LOINC | TRUE | mmol/L | 0.796 | 0 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.795 | 0 |
| 3029054 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --5th specimen fasting | LOINC | TRUE | mmol/L | 0.794 | 0 |
| 3028690 | Spermatozoa Motile/Spermatozoa in Semen --12 hours post ejaculation | LOINC | TRUE | % | 0.794 | 0 |
| 36306016 | Hyaline casts [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.794 | 78,630 |
| 40759134 | Platelet aggregation arachidonate induced ATP secretion in Blood --500 umol/L | LOINC | TRUE |  | 0.793 | 0 |
| 3007709 | Spermatozoa Motile/Spermatozoa in Semen --3 hours post ejaculation | LOINC | TRUE | % | 0.793 | 2,600 |
| 3964960 | Lymphocyte TCR alpha beta double negative subsets panel - Blood | LOINC | TRUE |  | 0.793 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 3022692 | Spermatozoa Motile/Spermatozoa in Semen --6 hours post ejaculation | LOINC | TRUE | % | 0.792 | 1,830 |
| 21493539 | Spermatozoa Progressive Grade 1+2/Spermatozoa in Semen | LOINC | TRUE | % | 0.792 | 0 |
| 3039874 | Casts type not specified [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.792 | 1,280 |
| 1091094 | Granular casts [#/area] in Urine | LOINC | TRUE | /[HPF] | 0.791 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3042209 | Waxy casts [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.791 | 560,830 |
| 3036766 | Lead [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.790 | 0 |
| 21491005 | Platelet aggregation ADP induced in Platelet rich plasma --5 umol/L | LOINC | TRUE | % | 0.790 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 871,840 |
| 3032697 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --4th specimen fasting | LOINC | TRUE | mmol/L | 0.789 | 0 |
| 3029555 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --1st specimen fasting | LOINC | TRUE | mmol/L | 0.789 | 0 |
| 40765159 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --10th specimen fasting | LOINC | TRUE | mmol/L | 0.788 | 0 |
| 3966664 | Spermatozoa Immotile/Spermatozoa in Semen --post vasectomy | LOINC | TRUE | % | 0.787 | 0 |
| 40761579 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --7th specimen fasting | LOINC | TRUE | mmol/L | 0.786 | 0 |
| 40761580 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --6th specimen fasting | LOINC | TRUE | mmol/L | 0.786 | 0 |
| 3004147 | Gestational age estimated from Crown rump length on US | LOINC | TRUE |  | 0.784 | 8,180 |
| 3022192 | Triglyceride [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.784 | 122,062,100 |
| 36304684 | WBC casts [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.783 | 39,310 |
| 1259874 | Spermatozoa Immotile/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.782 | 0 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 3035372 | Lipase [Enzymatic activity/time] in 24 hour Urine | LOINC | TRUE | U/(24.h) | 0.778 | 0 |
| 3035536 | Lipase [Enzymatic activity/volume] in Body fluid --1st specimen post Sincalide | LOINC | TRUE | U/L | 0.778 | 0 |
| 3020432 | Chylomicrons [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.775 | 2,290 |
| 1259644 | Spermatozoa Nonprogressive/Spermatozoa in Urine --post ejaculation | LOINC | TRUE | % | 0.774 | 0 |
| 3009471 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.773 | 125,160 |
| 21491346 | Pathologic casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.773 | 0 |
| 3002225 | Fatty acids [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.771 | 25,590 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3041694 | Casts type not specified [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.764 | 0 |
| 3002656 | Lipoproteins [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.764 | 33,730 |
| 3040799 | Casts [Presence] in Urine by Automated | LOINC | TRUE |  | 0.764 | 31,820 |
| 3027114 | Cholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.760 | 125,403,880 |
| 40761537 | Casts [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.759 | 633,130 |
| 3026876 | Triglyceride+ester in LDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.758 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3966204 | Leukemia and lymphoma immunophenotyping in Specimen Document by Flow cytometry (FC) | LOINC | TRUE |  | 0.752 | 0 |
| 1988263 | Crown Rump length Measured | LOINC | TRUE |  | 0.751 | 0 |
| 3030665 | Fetal Crown Rump length estimated from gestational age by method of Australian Society of Ultrasound Medicine 2000 (US) | LOINC | TRUE |  | 0.750 | 0 |
| 42870522 | Lymphocyte proliferation antigen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.748 | 0 |
| 40762156 | Lymphocyte proliferation panel - Blood | LOINC | TRUE |  | 0.747 | 0 |
| 3013094 | Hepatic function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.743 | 275,740 |
| 3019016 | Fetal Femur length/Head circumference derived by US | LOINC | TRUE |  | 0.743 | 0 |
| 3044045 | Cell count and Differential panel - Body fluid | LOINC | TRUE |  | 0.743 | 130,020 |
| 44806458 | Leukaemia/lymphoma cell marker test | SNOMED | TRUE |  | 0.741 | 0 |
| 3036978 | Fetal Foot [Length] US | LOINC | TRUE |  | 0.741 | 0 |
| 21494138 | Phytanate and pristanate panel - Serum or Plasma | LOINC | TRUE |  | 0.738 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3045592 | Acute leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.734 | 1,250 |
| 3029787 | Gestational age estimated from Crown rump length on US by Rempen 1991 method | LOINC | TRUE |  | 0.733 | 0 |
| 37393316 | Differential white cell count | SNOMED | TRUE |  | 0.733 | 0 |
| 3047123 | Acylcarnitine panel - Serum or Plasma | LOINC | TRUE |  | 0.733 | 104,100 |
| 3010441 | Fetal Femur length/Abdominal circumference derived by US | LOINC | TRUE |  | 0.732 | 0 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.724 | 613,875,770 |
| 3002155 | Fetal Femur diaphysis [Length] US | LOINC | TRUE |  | 0.721 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.720 | 684,850 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.714 | 237,200 |
| 3044282 | Cell count and Differential panel - Pleural fluid | LOINC | TRUE |  | 0.713 | 0 |
| 4013251 | Differential white blood cell count procedure | SNOMED | TRUE |  | 0.712 | 120,780 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 0.712 | 3,040 |
| 1617567 | Carnitine free and total and acylcarnitine panel - Serum or Plasma | LOINC | TRUE |  | 0.703 | 0 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.701 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.699 | 2,250 |
| 3047142 | Chronic leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.698 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4544 | -liik.ab | % | % | 112 | 95 | 85% | name+unit+values | 0 | [16, 26, 33, 36, 39, 43, 48, 56, 64] |  | N[85];L[27] |  |  |  |  |  | Spermatozoa.progressive/Spermatozoa in Semen |
| 4545 | -liik.abc | % | % | 112 | 95 | 85% | name+unit+values | 0 | [30, 40, 47, 49, 53, 57, 61, 67, 71] |  | N[88];L[24] |  |  |  |  |  | Spermatozoa.motile/Spermatozoa in Semen |
| 4546 | -liik.im | % | % | 4159 | 1283 | 100% | name+unit+values | 0.05 | [2, 7, 18, 29, 38, 46, 54, 62, 74] |  | N[2232] |  |  |  |  |  | Spermatozoa.immotile/Spermatozoa in Semen |
| 4547 | -liik.np | % | % | 4158 | 1282 | 100% | name+unit+values | 0 | [1, 2, 4, 5, 6, 8, 9, 12, 15] |  | N[2231] |  |  |  |  |  | Spermatozoa.non-progressive/Spermatozoa in Semen |
| 4548 | -liik.pr | % | % | 4165 | 1283 | 98% | name+unit+values | 0 | [16, 27, 36, 44, 53, 62, 74, 88, 96] | AM[32,] MM[32,] | N[1793];A[360];L[605] |  |  |  |  |  | Spermatozoa.progressive/Spermatozoa in Semen |
| 4549 | -liikk.a | % | % | 410 | 159 | 89% | name+unit+values | 0 | [0, 0, 0, 1, 2, 5, 8, 12, 19] |  |  |  |  |  |  |  | Spermatozoa.rapid progressive/Spermatozoa in Semen |
| 4550 | -liikk.b | % | % | 414 | 160 | 90% | name+unit+values | 0 | [22, 32, 37, 43, 50, 57, 63, 73, 82] |  |  |  |  |  |  |  | Spermatozoa.slow progressive/Spermatozoa in Semen |
| 4551 | -liikk.c | % | % | 414 | 160 | 90% | name+unit+values | 0 | [2, 3, 5, 6, 8, 10, 12, 14, 17] |  |  |  |  |  |  |  | Spermatozoa.non-progressive/Spermatozoa in Semen |
| 4552 | -liikk.d | % | % | 416 | 160 | 90% | name+unit+values | 0 | [1, 4, 11, 24, 32, 39, 45, 52, 64] |  |  |  |  |  |  |  | Spermatozoa.immotile/Spermatozoa in Semen |
| 4553 | -llajitt |  |  | 369 | 322 | 100% | name | 100 |  |  | N[144] |  |  |  |  |  | Leukocyte differential panel - Blood |
| 4554 | as-l/liusk | % | % | 221 | 100 | 55% | name+unit+values | 0 | [4, 7, 12, 17, 34, 51, 64, 75, 86] |  |  |  |  |  | Ascitic fluid |  | Polymorphonuclear cells/100 leukocytes in Peritoneal fluid |
| 4555 | as-l/liusk |  |  | 182 | 83 | 45% | name | 100 |  |  |  |  |  |  | Ascitic fluid |  | Polymorphonuclear cells/100 leukocytes in Peritoneal fluid |
| 4556 | as-l/yksit | % | % | 221 | 100 | 55% | name+unit+values | 0 | [14, 25, 36, 49, 66, 83, 89, 93, 96] |  |  |  |  |  | Ascitic fluid |  | Mononuclear cells/100 leukocytes in Peritoneal fluid |
| 4557 | as-l/yksit |  |  | 182 | 83 | 45% | name | 100 |  |  |  |  |  |  | Ascitic fluid |  | Mononuclear cells/100 leukocytes in Peritoneal fluid |
| 4558 | b-liuskat | e9/l | e9/l | 28127 | 8520 | 99% | name+unit+values | 0 | [1.93, 2.47, 2.91, 3.34, 3.79, 4.31, 4.97, 5.87, 7.59] | AF[1.6,6.2] AM[1.6,6.2] MF[1.6,6.2] MM[1.6,6.2] | A[6390] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 4559 | b-liuskat |  |  | 282 | 233 | 1% | name+values | 74.82 | [2.05, 2.48, 2.81, 3.25, 3.58, 4.05, 5.55, 6.05, 8.22] | AF[1.6,6.2] AM[1.6,6.2] | A[16] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 4560 | b-lydiff-t |  |  | 2267 | 1104 | 100% | name | 100 |  |  | N[738] |  |  |  | Blood |  | T-cell subsets panel - Blood |
| 4561 | b-lydikll |  |  | 737 | 589 | 100% | name | 100 |  |  | N[265] |  |  |  | Blood |  | Leukemia/Lymphoma immunophenotyping panel - Blood |
| 4562 | b-multiplateadp |  |  | 152 | 137 | 100% | name+values | 1.97 | [16, 23, 27, 30, 34, 41, 50, 58, 74] |  | N[33];A[119] |  |  |  | Blood |  | Platelet aggregation.adenosine diphosphate induced in Blood |
| 4563 | b-pb | umol/l | umol/l | 225 | 150 | 33% | name+unit+values | 1.33 | [0.06, 0.09, 0.11, 0.12, 0.15, 0.17, 0.25, 0.41, 0.91] | AF[,0.06] AM[0,0.09] | N[46];A[18];H[56] |  | B -Lyijy |  | Blood |  | Lead [Moles/volume] in Blood |
| 4564 | b-pb |  |  | 415 | 314 | 61% | name | 100 |  | AM[,0.09] | N[63];A[8] | BELOW 53% | B -Lyijy |  | Blood |  | Lead [Moles/volume] in Blood |
| 4565 | bm-lydikll |  |  | 521 | 450 | 100% | name | 100 |  |  | N[166] |  |  |  | Bone marrow |  | Leukemia/Lymphoma immunophenotyping panel - Bone marrow |
| 4566 | crl-mitta |  |  | 105 | 105 | 54% | name | 100 |  |  |  |  |  |  |  |  | Crown rump length [Length] in Fetus by US |
| 4567 | fp-lipaas | u/l | u/l | 2257 | 508 | 96% | name+unit+values | 0 | [20, 26, 31, 34, 37, 41, 46, 54, 71] | AF[,50] AM[,50] MM[,50] | N[697];A[420];H[48] |  |  | Lipaasi | Fasting plasma |  | Lipase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 4568 | fp-lipaasi | u/l | u/l | 110 | 51 | 100% | name+unit | 0 |  |  | N[19];A[38];H[17] |  |  |  | Fasting plasma |  | Lipase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 4569 | fp-lipider |  |  | 1068 | 760 | 100% | name | 100 |  |  | N[1068] |  |  |  | Fasting plasma |  | Lipid panel - Serum or Plasma --fasting |
| 4570 | fp-lipidi |  |  | 1818 | 941 | 100% | name | 100 |  |  |  |  |  |  | Fasting plasma |  | Lipid panel - Serum or Plasma --fasting |
| 4571 | fp-lipidit |  |  | 364650 | 127247 | 100% | name | 100 |  |  | N[65522] |  | fP-Lipidit |  | Fasting plasma |  | Lipid panel - Serum or Plasma --fasting |
| 4572 | fp-lipidit(pi) |  |  | 1068 | 628 | 100% | name | 100 |  |  | N[1068] |  |  |  | Fasting plasma |  | Lipid panel - Serum or Plasma --fasting |
| 4573 | fs-lipaas | u/l | u/l | 2067 | 381 | 99% | name+unit+values | 0 | [17, 22, 26, 30, 35, 41, 48, 61, 95] | AF[13,60] AM[13,60] | N[386];A[402];H[56] |  | fS-Lipaasi |  | Fasting serum |  | Lipase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 4574 | fs-lipalat |  |  | 2055 | 1547 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Lipid and Alanine aminotransferase panel - Serum or Plasma --fasting |
| 4575 | fs-lipider |  |  | 297 | 172 | 100% | name | 96.63 |  | AF[0,5] |  |  |  |  | Fasting serum |  | Lipid panel - Serum or Plasma --fasting |
| 4576 | fs-lipidit | g/l | g/l | 161 | 124 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[0,5] | N[150];A[11] |  | fS-Lipidit |  | Fasting serum |  | Lipids.total [Mass/volume] in Serum or Plasma --fasting |
| 4577 | fs-lipidit | mmol/l | mmol/l | 512 | 127 | 0% | name+unit+values | 0 | [0.94, 1.23, 1.5, 1.79, 2.44, 3.4, 4, 5, 5.6] | AF[0,5] | N[8];A[20];L[12];H[162] |  | fS-Lipidit |  | Fasting serum |  | Lipids.total [Moles/volume] in Serum or Plasma --fasting |
| 4578 | fs-lipidit | paketti | paketti | 259 | 220 | 0% | name+unit+values | 0 | [0, 1, 1, 1, 1, 1, 1, 1, 1] |  | N[131] |  | fS-Lipidit |  | Fasting serum |  | Lipid panel - Serum or Plasma --fasting |
| 4579 | fs-lipidit |  |  | 147640 | 72060 | 99% | name | 99.95 |  |  | N[28807];A[70] | POS <1% | fS-Lipidit |  | Fasting serum |  | Lipid panel - Serum or Plasma --fasting |
| 4580 | l-liusk | % | % | 2756 | 855 | 95% | name+unit+values | 0 | [13, 27, 36, 44, 50, 56, 62, 69, 77] | AF[40,75] AM[40,75] | A[1272] |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 4581 | l-liusk |  |  | 149 | 88 | 5% | name+values | 12.75 | [11, 15, 18, 23, 28, 33, 37, 41, 77] | AF[40,75] AM[40,75] | A[121] |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 4582 | l-liuska | % | % | 4519 | 1275 | 98% | name+unit+values | 0 | [10, 22.5, 35, 44, 51, 58, 64, 71, 79] | AF[40,75] AM[40,75] | N[63];A[2126] |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 4583 | l-liuska |  |  | 112 | 78 | 2% | name | 24.11 |  | AF[40,75] AM[40,75] | N[34];A[42] |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 4584 | l-liuskat | % | % | 31510 | 8828 | 99% | name+unit+values | 0 | [40, 47, 52, 55, 59, 62, 66, 71, 78] | AF[37,75] AM[37,75] MF[37,75] MM[37,75] | A[5983] |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 4585 | l-liuskat |  |  | 208 | 167 | 1% | name | 100 |  | AF[37,75] AM[37,75] |  |  |  |  | Leukocyte |  | Segmented neutrophils/100 leukocytes in Blood |
| 4586 | li-l/liusk | % | % | 148 | 94 | 11% | name+unit+values | 0 | [0, 4, 10, 30, 46, 55, 68, 76, 89] |  |  |  |  |  | Cerebrospinal fluid |  | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid |
| 4587 | li-l/liusk |  |  | 1177 | 936 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid |
| 4588 | li-l/yksit | % | % | 148 | 94 | 11% | name+unit+values | 0 | [11, 24, 32, 45, 54, 70, 90, 96, 100] |  |  |  |  |  | Cerebrospinal fluid |  | Mononuclear cells/100 leukocytes in Cerebral spinal fluid |
| 4589 | li-l/yksit |  |  | 1176 | 935 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Mononuclear cells/100 leukocytes in Cerebral spinal fluid |
| 4590 | li-liuskat |  |  | 101 | 93 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Polymorphonuclear cells in Cerebral spinal fluid |
| 4591 | lieriöt | e6/l | e6/l | 32470 | 15827 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.1, 0.28, 0.42, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[12895];A[1004];H[1826] |  |  |  |  |  | Casts [#/volume] in Urine |
| 4592 | lieriöt |  |  | 1087 | 982 | 3% | name | 100 |  |  | N[516] | BELOW 45% |  |  |  |  | Casts [#/volume] in Urine |
| 4593 | lipidit | mmol/l | mmol/l | 119 | 112 | 1% | name+unit+values | 0 | [2.4, 2.8, 3, 3.3, 3.6, 4, 4.4, 4.8, 5.2] |  | H[14] |  |  | Lipidit |  |  | Lipids.total [Moles/volume] in Serum or Plasma |
| 4594 | lipidit |  |  | 12272 | 8353 | 99% | name | 100 |  |  | N[1068] |  |  | Lipidit |  |  | Lipid panel - Serum or Plasma |
| 4595 | lipidit,paasto |  |  | 1810 | 1169 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | Lipid panel - Serum or Plasma --fasting |
| 4596 | lipidit,plasma |  |  | 17803 | 8642 | 100% | name | 100 |  |  | N[1278] |  |  |  |  |  | Lipid panel - Serum or Plasma |
| 4597 | p-lipidit |  |  | 77378 | 33956 | 100% | name | 100 |  |  | N[6370] |  | P -Lipidit |  | Plasma |  | Lipid panel - Serum or Plasma |
| 4598 | pf-l/liusk | % | % | 332 | 252 | 75% | name+unit+values | 0 | [2, 4, 6, 11, 17, 26, 40, 58, 77] |  | A[53] |  |  |  | Pleural fluid |  | Polymorphonuclear cells/100 leukocytes in Pleural fluid |
| 4599 | pf-l/liusk |  |  | 108 | 88 | 25% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Polymorphonuclear cells/100 leukocytes in Pleural fluid |
| 4600 | pf-l/yksit | % | % | 332 | 252 | 75% | name+unit+values | 0 | [23, 42, 60, 74, 83, 89, 94, 96, 98] |  | A[53] |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 4601 | pf-l/yksit |  |  | 108 | 88 | 25% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 4602 | pt-lis |  |  | 258 | 228 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 4603 | s-ldpit | u/l | u/l | 146 | 140 | 81% | name+unit+values | 0.68 | [154, 168, 188, 197, 205, 213, 233, 252, 301] |  | N[13];A[40];H[7] |  |  |  | Serum |  | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma |
| 4604 | s-lipalat |  |  | 4025 | 2974 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Lipid and Alanine aminotransferase panel - Serum or Plasma |
| 4605 | s-lipidit |  |  | 8341 | 6704 | 100% | name | 100 |  |  | N[2232] |  | S -Lipidit |  | Serum |  | Lipid panel - Serum or Plasma |
| 4606 | s-lipiditeipaast |  |  | 331 | 276 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Lipid panel - Serum or Plasma |
| 4607 | sy-l/liusk | % | % | 683 | 518 | 65% | name+unit+values | 0 | [10, 23, 45, 62, 74, 81, 87, 91, 95] |  | A[59] |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 4608 | sy-l/liusk |  |  | 360 | 313 | 35% | name | 96.94 |  |  | N[23] |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 4609 | sy-l/yksit | % | % | 683 | 518 | 65% | name+unit+values | 0 | [5, 9, 13, 19, 26, 38, 55, 77, 90] |  | A[59] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 4610 | sy-l/yksit |  |  | 360 | 313 | 35% | name | 96.94 |  |  | N[23] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 4611 | u-lier | e6/l | e6/l | 370269 | 108127 | 98% | name+unit+values | 0.06 | [0, 0, 0, 0, 0, 0, 0.13, 1, 2] | AF[0,10] AM[0,10] MF[,10] MM[,10] | N[151019];A[8860];H[6158] |  |  |  | Urine |  | Casts [#/volume] in Urine |
| 4612 | u-lier |  |  | 5661 | 4569 | 2% | name | 100 |  | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[1783];A[163];H[107] | NEG <1%, ABOVE 5%, BELOW <1% |  |  | Urine |  | Casts [#/volume] in Urine |
| 4613 | u-lieri?t | e6/l | e6/l | 408 | 296 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,1] | N[380];A[28] |  |  |  | Urine |  | Casts [#/volume] in Urine |
| 4614 | u-lieriö | e6/l | e6/l | 5122 | 1640 | 68% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0.1, 1] | AF[,1] AM[,1] MF[,1] | N[17];A[733] |  |  |  | Urine |  | Casts [#/volume] in Urine |
| 4615 | u-lieriö |  | e6/l | 2459 | 1022 | 32% | name+unit+values | 14.4 | [0, 0, 0, 0, 0.11, 0.11, 0.23, 0.34, 0.81] | AF[,1] AM[,1] | N[25];A[395] | POS <1% |  |  | Urine |  | Casts [#/volume] in Urine |
| 4616 | u-lieriöt | e6/l | e6/l | 83480 | 34112 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.14, 0.42, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[15783];A[5341];H[1040] |  |  |  | Urine |  | Casts [#/volume] in Urine |
| 4617 | u-lieriöt | u/field | u/field | 278 | 201 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  |  |  |  |  | Urine |  | Casts [#/area] in Urine |
| 4618 | u-lieriöt |  |  | 1415 | 1171 | 2% | name | 100 |  | AF[0,1] AM[0,1] | N[388];A[45] | ABOVE 2%, BELOW 7% |  |  | Urine |  | Casts [#/volume] in Urine |
| 4619 | u-lierla | e6/l | e6/l | 2609 | 1465 | 97% | name+unit+values | 0.04 | [0, 0, 0, 0, 0, 0, 0, 1, 1] | AF[,10] AM[,10] | A[15] |  |  |  | Urine |  | Casts [#/volume] in Urine |
| 4620 | u-liuska |  |  | 1678 | 1203 | 100% | name | 100 |  |  |  | NEG <1% |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 4621 | u-liuska- |  |  | 402 | 261 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |

