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
Here is group 18.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 24,831,800 |
| 3015235 | Bicarbonate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 953,280 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 1,240,060 |
| 1616794 | Bicarbonate [Moles/volume] in Central venous blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3040639 | Cocaine [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 35,110 |
| 3027162 | Color of Urine | LOINC | TRUE |  | 1.000 | 145,418,810 |
| 3024614 | Yersinia enterocolitica O:3 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.986 | 0 |
| 3028504 | Yersinia enterocolitica O:9 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.986 | 0 |
| 3007628 | Bicarbonate [Moles/volume] standard in Venous blood | LOINC | TRUE | mmol/L | 0.973 | 1,034,110 |
| 3006538 | Bicarbonate [Moles/volume] standard in Mixed venous blood | LOINC | TRUE | mmol/L | 0.970 | 0 |
| 3014218 | Bicarbonate [Moles/volume] standard in Arterial blood | LOINC | TRUE | mmol/L | 0.969 | 3,062,860 |
| 3004490 | Bicarbonate [Moles/volume] standard in Capillary blood | LOINC | TRUE | mmol/L | 0.966 | 0 |
| 3052636 | Yersinia enterocolitica O:9 Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.959 | 0 |
| 3038981 | Yersinia enterocolitica O:3 Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.959 | 0 |
| 647635 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.954 | 0 |
| 37021116 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3023849 | Yersinia enterocolitica Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.948 | 0 |
| 44787116 | Middle East respiratory syndrome coronavirus (MERS-CoV) N2 gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 706164 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3035630 | Yersinia enterocolitica O:3 Ab [Titer] in Specimen | LOINC | TRUE | 1 | 0.944 | 75,470 |
| 1617100 | Bicarbonate [Moles/volume] standard in Central venous blood | LOINC | TRUE | mmol/L | 0.942 | 0 |
| 3025817 | Bicarbonate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.941 | 275,350 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 37020753 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 3012866 | Yersinia enterocolitica O:9 Ab [Titer] in Specimen | LOINC | TRUE | 1 | 0.940 | 0 |
| 44787115 | Middle East respiratory syndrome coronavirus (MERS-CoV) N3 gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 3005709 | Yersinia enterocolitica O:5 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.937 | 0 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 3,940 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.934 | 0 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.931 | 0 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 1,380 |
| 36303657 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3041008 | Bicarbonate [Moles/volume] standard in Arterial cord blood | LOINC | TRUE | mmol/L | 0.930 | 0 |
| 36305830 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 37021547 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 2,160 |
| 3027124 | Yersinia enterocolitica O:8 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.923 | 0 |
| 42868453 | Bicarbonate [Moles/volume] standard in Plasma | LOINC | TRUE | mmol/L | 0.919 | 0 |
| 44787117 | Middle East respiratory syndrome coronavirus (MERS-CoV) upE gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 13,580 |
| 3044519 | Yersinia enterocolitica O:3 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.915 | 0 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.913 | 0 |
| 3034626 | Yersinia enterocolitica O:5,27 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 0 |
| 3041488 | Yersinia enterocolitica O:9 Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.910 | 0 |
| 3040944 | Yersinia pseudotuberculosis 3 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.909 | 0 |
| 706169 | SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.906 | 224,890 |
| 40758897 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.905 | 19,000 |
| 3022907 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.905 | 88,920 |
| 3006576 | Bicarbonate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.904 | 9,677,810 |
| 36032352 | SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 3017809 | Bicarbonate [Moles/volume] in Arterial cord blood | LOINC | TRUE | mmol/L | 0.900 | 584,490 |
| 706158 | SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.897 | 40,630 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.896 | 0 |
| 3052979 | Cocaine [Presence] in Specimen by Confirmatory method | LOINC | TRUE |  | 0.895 | 0 |
| 3028494 | Microscopic observation [Identifier] in Tissue by Dry mount | LOINC | TRUE |  | 0.895 | 0 |
| 3033385 | SARS coronavirus [Presence] in Specimen | LOINC | TRUE |  | 0.895 | 15,930 |
| 3018650 | Bicarbonate [Moles/volume] in Venous cord blood | LOINC | TRUE | mmol/L | 0.895 | 105,290 |
| 40758898 | Direct antiglobulin test.IgM specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.894 | 0 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.893 | 0 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 0.892 | 14,571,980 |
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.889 | 0 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.889 | 0 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.888 | 0 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.886 | 0 |
| 3040637 | Bicarbonate [Moles/volume] standard in Venous cord blood | LOINC | TRUE | mmol/L | 0.884 | 0 |
| 40758896 | Direct antiglobulin test.IgA specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.883 | 2,180 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.883 | 49,040 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.883 | 0 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.882 | 0 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.880 | 0 |
| 3029581 | Direct antiglobulin test.unspecified reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.880 | 928,130 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.878 | 0 |
| 3010475 | Direct antiglobulin test.complement specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.877 | 21,140 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.877 | 0 |
| 3037749 | Bicarbonate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.875 | 41,200 |
| 3029826 | Respiratory pathogens DNA and RNA 12a panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.872 | 40,080 |
| 40763620 | Respiratory pathogens DNA and RNA 12b panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.872 | 3,990 |
| 1091444 | Human coronavirus 229E RNA [Presence] in Specimen | LOINC | TRUE |  | 0.868 | 0 |
| 3013632 | Cocaine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 25,400 |
| 3047320 | Escherichia coli O157 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.863 | 0 |
| 40762049 | Direct antiglobulin test.complement C3b+C4d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.862 | 6,500 |
| 40758895 | Direct antiglobulin test.complement C3d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.860 | 2,280 |
| 3031229 | Human coronavirus identified in Specimen | LOINC | TRUE |  | 0.859 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.856 | 0 |
| 1091408 | Human coronavirus OC43 RNA [Presence] in Specimen | LOINC | TRUE |  | 0.856 | 0 |
| 706170 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.853 | 4,132,310 |
| 1175791 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells --after transfusion reaction | LOINC | TRUE |  | 0.852 | 0 |
| 40759592 | Direct antiglobulin test.complement C3c specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.851 | 0 |
| 3022890 | Cocaine [Presence] in Blood | LOINC | TRUE |  | 0.851 | 21,010 |
| 3042596 | Human coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.850 | 1,730 |
| 3012394 | Escherichia coli verotoxin [Presence] in Specimen | LOINC | TRUE |  | 0.848 | 0 |
| 3007577 | Escherichia coli [Presence] in Specimen by Culture FDA method | LOINC | TRUE |  | 0.846 | 0 |
| 3042736 | Bacteria [Presence] in Specimen | LOINC | TRUE |  | 0.846 | 0 |
| 3008905 | Diffusion capacity.carbon monoxide | LOINC | TRUE |  | 0.845 | 69,320 |
| 3016293 | Bicarbonate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.845 | 32,866,510 |
| 1091424 | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.843 | 0 |
| 723466 | SARS-CoV-2 (COVID-19) S gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.841 | 0 |
| 3034661 | Human coronavirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.839 | 0 |
| 586516 | SARS-CoV-2 (COVID-19) [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.837 | 0 |
| 3027166 | Cocaine [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.837 | 63,880 |
| 3034260 | Hydrogen ion [Moles/volume] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | nmol/L | 0.835 | 0 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.833 | 5,203,540 |
| 3035173 | Hydrogen ion [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 649402 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.830 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.829 | 534,400 |
| 3023300 | Diffusion capacity/Alveolar volume by Single breath.carbon monoxide+Helium | LOINC | TRUE |  | 0.828 | 0 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.827 | 17,080 |
| 3010687 | Cocaine [Presence] in Unknown substance | LOINC | TRUE |  | 0.827 | 0 |
| 42870577 | Diffusion capacity.carbon monoxide/Alveolar volume adjusted for hemoglobin | LOINC | TRUE |  | 0.826 | 0 |
| 3007876 | Appearance of Urine | LOINC | TRUE |  | 0.826 | 72,146,970 |
| 3029925 | Color of Urine by Auto | LOINC | TRUE |  | 0.825 | 3,711,250 |
| 3035722 | Cocaine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.825 | 617,240 |
| 1091333 | Human coronavirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.824 | 0 |
| 1091978 | Human coronavirus HKU1 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.824 | 0 |
| 3038412 | Benzoylecgonine [Presence] in Specimen | LOINC | TRUE |  | 0.821 | 35,310 |
| 36304988 | Human coronavirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.820 | 0 |
| 1092072 | Human coronavirus NL63 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.818 | 0 |
| 3046567 | Escherichia coli O157:H7 Ag [Presence] in Stool | LOINC | TRUE |  | 0.805 | 0 |
| 3000679 | Escherichia coli labile toxin [Presence] in Specimen | LOINC | TRUE |  | 0.804 | 0 |
| 3023360 | Microscopic observation [Identifier] in Stool by Trichrome stain | LOINC | TRUE |  | 0.804 | 81,430 |
| 46236333 | Microscopic observation [Identifier] in Anorectal Cyto stain.thin prep | LOINC | TRUE |  | 0.803 | 0 |
| 3001977 | Microscopic observation [Identifier] in Tissue by Hematoxylin-eosin-Mayers progressive stain | LOINC | TRUE |  | 0.802 | 0 |
| 37471414 | Single breath carbon monoxide diffusing capacity | SNOMED | FALSE |  | 0.800 | 0 |
| 3016717 | Microscopic observation [Identifier] in Tissue by Steiner stain | LOINC | TRUE |  | 0.798 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.797 | 0 |
| 3006882 | Escherichia coli K1 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.793 | 0 |
| 3006400 | Diffusion capacity.carbon monoxide adjusted for hemoglobin | LOINC | TRUE |  | 0.790 | 8,000 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.790 | 3,062,840 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.788 | 404,160 |
| 40764159 | Escherichia coli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.788 | 231,800 |
| 3007558 | Diffusion capacity.carbon monoxide adjusted for hemoglobin by Helium single breath | LOINC | TRUE |  | 0.787 | 25,880 |
| 42529409 | Escherichia coli O157 [Presence] in Stool by Culture | LOINC | TRUE |  | 0.783 | 0 |
| 1617299 | Diffusion capacity.carbon monoxide/Predicted | LOINC | TRUE |  | 0.779 | 0 |
| 36032319 | Chromium and cobalt panel [Mass/volume] - Synovial fluid | LOINC | TRUE |  | 0.775 | 0 |
| 3018148 | Heavy metals panel - Blood | LOINC | TRUE |  | 0.773 | 1,430 |
| 1617225 | Diffusion capacity.carbon monoxide --pre bronchodilation | LOINC | TRUE |  | 0.772 | 0 |
| 3038330 | Escherichia coli enteroinvasive [Presence] in Isolate | LOINC | TRUE |  | 0.772 | 6,570 |
| 3041290 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Venous blood | LOINC | TRUE | mm[Hg] | 0.765 | 404,140 |
| 1616566 | Diffusion capacity.carbon monoxide --post bronchodilation | LOINC | TRUE |  | 0.763 | 0 |
| 3045156 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.762 | 3,062,850 |
| 3015145 | Diffusion capacity.carbon monoxide Predicted | LOINC | TRUE |  | 0.761 | 0 |
| 4143063 | Urine appearance | SNOMED | TRUE |  | 0.743 | 1,027,580 |
| 3030109 | pH of Arterial cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.741 | 0 |
| 3015579 | Color of Body fluid | LOINC | TRUE |  | 0.738 | 1,978,170 |
| 3037490 | Color of Stool | LOINC | TRUE |  | 0.738 | 28,360 |
| 3033203 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Blood | LOINC | TRUE | mm[Hg] | 0.736 | 2,067,450 |
| 3030091 | pH of Blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.734 | 2,047,740 |
| 3040291 | Chromium panel - Urine | LOINC | TRUE |  | 0.723 | 0 |
| 3008684 | Color of Semen | LOINC | TRUE |  | 0.708 | 7,050 |
| 3008204 | Clarity of Urine | LOINC | TRUE |  | 0.703 | 13,394,490 |
| 3028632 | Character of Urine | LOINC | TRUE |  | 0.702 | 745,320 |
| 36659886 | Heavy metals panel - Nail | LOINC | TRUE |  | 0.696 | 0 |
| 3046596 | Color of Specimen | LOINC | TRUE |  | 0.694 | 1,045,520 |
| 46284142 | Whole blood chromium concentration measurement | SNOMED | TRUE |  | 0.688 | 0 |
| 3005962 | Chromium [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.686 | 0 |
| 3025577 | Chromium [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.684 | 8,720 |
| 46284143 | Whole blood cobalt concentration measurement | SNOMED | TRUE |  | 0.684 | 0 |
| 40480934 | Measurement of cobalt in blood specimen | SNOMED | TRUE |  | 0.681 | 0 |
| 3017324 | Toxicology panel - Blood | LOINC | TRUE |  | 0.678 | 4,180 |
| 3032651 | Heavy metals panel - Hair | LOINC | TRUE |  | 0.661 | 0 |
| 3004752 | Heavy metals panel - Urine | LOINC | TRUE |  | 0.649 | 0 |
| 37399732 | Whole blood titanium concentration | SNOMED | TRUE |  | 0.641 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 813 | -inrscov |  |  | 3062 | 2109 | 100% | name | 100 |  |  | N[46];A[6] | POS <1%, NEG 3% |  |  |  |  | Influenza virus A and B and Respiratory syncytial virus and SARS-CoV-2 panel - Specimen by NAA with probe detection |
| 814 | -merscov |  |  | 329 | 257 | 100% | name | 100 |  |  | N[11] | NEG 70% |  |  |  |  | Middle East respiratory syndrome coronavirus RNA [Presence] in Specimen by NAA with probe detection |
| 815 | -rescov |  |  | 227 | 163 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory virus and SARS-CoV-2 panel - Specimen by NAA with probe detection |
| 816 | ab-ahco3 | mmol/l | mmol/l | 102790 | 19657 | 91% | name+unit+values | 0 | [20, 22, 23.2, 24.2, 25, 26, 27.2, 29, 31.9] | AF[21,28] AM[21,28] MF[21,28] MM[21,28] | A[26374] |  |  |  | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 817 | ab-ahco3 |  |  | 9743 | 2320 | 9% | name | 99.83 |  | AF[22,26] AM[22,26] | A[5438] |  |  |  | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 818 | ab-ahco3vt |  |  | 160 | 109 | 64% | name+values | 1.25 | [18.8, 20.9, 21.9, 23.1, 23.8, 24.6, 25.4, 26.8, 29.2] |  | A[49] |  |  |  | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood adjusted to patient's actual temperature |
| 819 | ab-hco3-st | mmol/l | mmol/l | 287123 | 25032 | 100% | name+unit+values | 0 | [20.6, 22, 23, 24, 25, 25, 26, 27, 29] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | N[132881];A[9404];L[49790];H[86779] |  |  |  | Arterial blood | Stability | Bicarbonate.standard [Moles/volume] in Arterial blood |
| 820 | ab-hco3-st |  |  | 295 | 255 | 0% | name | 100 |  |  | N[100] |  |  |  | Arterial blood | Stability | Bicarbonate.standard [Moles/volume] in Arterial blood |
| 821 | ab-shco3 | mmol/l | mmol/l | 51290 | 11084 | 99% | name+unit+values | 0 | [21.5, 23, 24, 24.8, 25.4, 26.1, 26.9, 27.9, 29.6] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | A[20974];L[1513];H[4798] |  |  |  | Arterial blood |  | Bicarbonate.standard [Moles/volume] in Arterial blood |
| 822 | ab-shco3 |  |  | 260 | 197 | 1% | name+values | 69.23 | [19.4, 22.2, 23.5, 24.6, 25.3, 26, 27, 28.8, 31.6] | AF[22,26] AM[22,26] | A[9];L[13];H[31] |  |  |  | Arterial blood |  | Bicarbonate.standard [Moles/volume] in Arterial blood |
| 823 | ap-hco3st | mmol/l | mmol/l | 750 | 327 | 100% | name+unit+values | 0 | [20, 22, 23, 24, 25, 25, 26, 27, 28] |  | A[333] |  |  |  |  |  | Bicarbonate.standard [Moles/volume] in Arterial plasma |
| 824 | ap-shco3 | mmol/l | mmol/l | 192 | 141 | 83% | name+unit+values | 0 | [21, 23, 24, 24, 25, 26, 26, 27, 29] |  | A[81] |  |  |  |  |  | Bicarbonate.standard [Moles/volume] in Arterial plasma |
| 825 | b-crco |  |  | 3713 | 1767 | 100% | name | 100 |  |  | N[764] |  |  |  | Blood |  | Chromium and Cobalt panel - Blood |
| 826 | b-crcoti |  |  | 1360 | 604 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Chromium and Cobalt and Titanium panel - Blood |
| 827 | cb-ahco3 | mmol/l | mmol/l | 17652 | 6079 | 94% | name+unit+values | 0 | [19.1, 21.1, 22.7, 24, 25, 26.2, 27.5, 29.2, 32.2] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | A[7706];L[981];H[1249] |  |  |  | Capillary blood |  | Bicarbonate [Moles/volume] in Capillary blood |
| 828 | cb-ahco3 |  |  | 1082 | 776 | 6% | name+values | 79.39 | [19.3, 22, 23.8, 25.1, 26, 27, 28.2, 29.8, 32.8] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | N[57];A[168];L[29];H[56] |  |  |  | Capillary blood |  | Bicarbonate [Moles/volume] in Capillary blood |
| 829 | cb-hco3-st | mmol/l | mmol/l | 72302 | 16520 | 99% | name+unit+values | 0 | [21, 22.4, 23.3, 24, 25, 25.7, 26.5, 27.7, 29.7] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | N[3424];A[33734];L[687];H[1685] |  |  |  | Capillary blood | Stability | Bicarbonate.standard [Moles/volume] in Capillary blood |
| 830 | cb-hco3-st |  |  | 402 | 352 | 1% | name | 100 |  | AF[22,26] | N[22];A[7] |  |  |  | Capillary blood | Stability | Bicarbonate.standard [Moles/volume] in Capillary blood |
| 831 | cb-shco3 | mmol/l | mmol/l | 2960 | 823 | 99% | name+unit+values | 0 | [20, 22, 23, 24, 25, 26, 27, 28.2, 31] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | A[1713];L[12];H[62] |  |  |  | Capillary blood |  | Bicarbonate.standard [Moles/volume] in Capillary blood |
| 832 | coc |  |  | 197 | 61 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Cocaine [Presence] in Specimen |
| 833 | cp-hco3st | mmol/l | mmol/l | 453 | 219 | 97% | name+unit+values | 0 | [20, 21, 22, 23, 23, 23, 24, 25, 26] |  | A[173] |  |  |  |  |  | Bicarbonate.standard [Moles/volume] in Capillary plasma |
| 834 | cp-shco3 | mmol/l | mmol/l | 1530 | 917 | 95% | name+unit+values | 0 | [21, 23, 23, 24, 25, 25, 26, 27, 30] | AF[22,26] AM[22,26] | A[612] |  |  |  |  |  | Bicarbonate.standard [Moles/volume] in Capillary plasma |
| 835 | e-coli. |  |  | 931 | 326 | 100% | name | 100 |  |  | N[931] |  |  |  | Erythrocyte |  | Escherichia coli [Presence] in Specimen |
| 836 | hcov |  |  | 102 | 72 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus [Presence] in Specimen |
| 837 | l:e-coombo |  |  | 663 | 630 | 100% | name | 100 |  |  | N[46] | POS 11%, NEG 85% |  |  |  |  | Direct antiglobulin test [Presence] on Red Blood Cells |
| 838 | mb-hco3-st | mmol/l | mmol/l | 973 | 265 | 100% | name+unit+values | 0 | [19, 21, 22, 23, 23, 24, 25, 25, 27] |  | N[473] |  |  |  |  | Stability | Bicarbonate.standard [Moles/volume] in Mixed venous blood |
| 839 | mers-cov |  |  | 619 | 441 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Middle East respiratory syndrome coronavirus RNA [Presence] in Specimen by NAA with probe detection |
| 840 | nottocovid |  |  | 1701 | 945 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) [Presence] in Specimen |
| 841 | oma-covid-o |  |  | 1412 | 975 | 100% | name | 100 |  |  |  | POS 19%, NEG 78% |  |  |  | Qualitative test (also semi-quantitative) | SARS-CoV-2 (COVID-19) [Presence] in Specimen |
| 842 | pt-dcosb-x |  |  | 2245 | 1628 | 100% | name | 100 |  |  | N[10] |  |  |  | Patient |  | Diffusion capacity.carbon monoxide [Volume/time/Pressure] by Single breath |
| 843 | pt-dcosb1 |  |  | 161 | 137 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Diffusion capacity.carbon monoxide [Volume/time/Pressure] by Single breath |
| 844 | s-ye-col3 |  |  | 265 | 260 | 98% | name | 100 |  |  |  | NEG 63%, BELOW 32% |  |  | Serum |  | Yersinia enterocolitica serotype O:3 Ab [Titer] in Serum |
| 845 | s-ye-col9 |  |  | 262 | 257 | 98% | name | 100 |  |  |  | NEG 66%, BELOW 32% |  |  | Serum |  | Yersinia enterocolitica serotype O:9 Ab [Titer] in Serum |
| 846 | sars-cov-2 |  |  | 119 | 104 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | SARS-CoV-2 (COVID-19) [Presence] in Specimen |
| 847 | ts-cc |  |  | 635 | 543 | 100% | name | 100 |  |  | N[280] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue |
| 848 | ts-colotk |  |  | 160 | 155 | 100% | name | 100 |  |  | N[84] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Colon tissue |
| 849 | u-color |  |  | 160 | 159 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Color of Urine |
| 850 | ua-hco3-st | mmol/l | mmol/l | 360 | 353 | 100% | name+unit+values | 0 | [16, 17, 18, 19, 20, 20, 21, 22, 23] |  | N[62] |  |  |  | Umbilical artery blood | Stability | Bicarbonate.standard [Moles/volume] in Cord arterial blood |
| 851 | vb-ahco3 | mmol/l | mmol/l | 37306 | 10128 | 95% | name+unit+values | 0 | [20.9, 22.8, 24, 25, 25.8, 26.5, 27.3, 28.5, 30.1] | AF[22,29] AM[22,29] MF[22,29] MM[22,29] | N[12];A[13738] |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 852 | vb-ahco3 |  |  | 1866 | 1118 | 5% | name | 97.48 |  | AF[22,29] AM[22,29] MM[22,29] |  |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 853 | vb-ahco3vt | mmol/l | mmol/l | 354 | 236 | 46% | name+unit+values | 0 | [21.2, 22.5, 23.5, 24.3, 25, 25.7, 26.6, 27.8, 29.4] |  | N[36];A[94] |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood adjusted to patient's actual temperature |
| 854 | vb-ahco3vt |  |  | 409 | 302 | 54% | name+values | 0.73 | [21.5, 23.1, 23.8, 24.7, 25.3, 26, 26.7, 27.8, 29.1] |  | A[77] |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood adjusted to patient's actual temperature |
| 855 | vb-hco3-st | mmol/l | mmol/l | 113481 | 23569 | 100% | name+unit+values | 0 | [20, 21, 22, 23, 24, 25, 25, 26, 28] | AF[24,28] AM[24,28] MF[22,26] MM[22,26] | N[31054];A[20874];L[32479];LL[32];H[7405];HH[82] |  |  |  | Venous blood | Stability | Bicarbonate.standard [Moles/volume] in Venous blood |
| 856 | vb-hco3-st |  |  | 363 | 327 | 0% | name | 100 |  | AF[24,28] AM[24,28] | N[135];A[16] |  |  |  | Venous blood | Stability | Bicarbonate.standard [Moles/volume] in Venous blood |
| 857 | vb-hco3-vt |  |  | 185 | 146 | 100% | name+values | 0 | [21.6, 22.8, 23.9, 24.7, 25.3, 26.4, 26.9, 28.3, 29.9] |  |  |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood adjusted to patient's actual temperature |
| 858 | vb-shco3 | mmol/l | mmol/l | 21009 | 6901 | 99% | name+unit+values | 0 | [20.3, 22.1, 23.2, 24.1, 24.8, 25.5, 26.3, 27.4, 29.1] | AF[24,28] AM[24,28] MF[24,28] MM[24,28] | A[7243];L[2626];H[1158];HH[140] |  |  |  | Venous blood |  | Bicarbonate.standard [Moles/volume] in Venous blood |
| 859 | vb-shco3 |  |  | 193 | 142 | 1% | name+values | 38.86 | [19, 21.3, 22.7, 23.8, 24.8, 25.4, 26.8, 29.8, 31.5] | AF[24,28] AM[24,28] | A[58];L[22] |  |  |  | Venous blood |  | Bicarbonate.standard [Moles/volume] in Venous blood |
| 860 | vp-hco3st | mmol/l | mmol/l | 123 | 45 | 93% | name+unit | 0 |  |  | A[58] |  |  |  |  |  | Bicarbonate.standard [Moles/volume] in Venous plasma |
| 861 | vp-shco3 | mmol/l | mmol/l | 7449 | 1371 | 99% | name+unit+values | 0 | [19, 21, 22, 23, 23, 24, 25, 26, 28] | AM[24,28] | A[4429] |  |  |  |  |  | Bicarbonate.standard [Moles/volume] in Venous plasma |
| 862 | zb-ahco3 | mmol/l | mmol/l | 4383 | 605 | 80% | name+unit+values | 0 | [22, 23.2, 24, 25, 26, 27, 28, 29, 31] | AF[22,29] AM[22,29] | A[1177] |  |  |  | Central blood |  | Bicarbonate [Moles/volume] in Central venous blood |
| 863 | zb-ahco3 |  |  | 1065 | 142 | 20% | name | 100 |  |  |  |  |  |  | Central blood |  | Bicarbonate [Moles/volume] in Central venous blood |

