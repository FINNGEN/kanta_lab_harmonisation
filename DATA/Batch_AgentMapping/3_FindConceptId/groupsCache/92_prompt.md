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
Here is group 92.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3022756 | Ceruloplasmin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 426,670 |
| 3014702 | Chromogranin A [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 26,030 |
| 3014345 | clomiPRAMINE [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3000081 | cloZAPine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3008832 | Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3025911 | Cotinine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 1.000 | 148,680 |
| 3030366 | Cystatin C [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 680,530 |
| 3017821 | Norclomipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3040370 | OLANZapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 40758705 | QUEtiapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3020765 | clomiPRAMINE+Norclomipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.944 | 0 |
| 3004511 | QUEtiapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.939 | 2,220 |
| 3021494 | OLANZapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.935 | 7,660 |
| 3013751 | cloZAPine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.933 | 44,920 |
| 3006407 | Chromogranin A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.932 | 65,850 |
| 3002960 | cloZAPine+Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.932 | 0 |
| 3034523 | Norclomipramine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.927 | 2,090 |
| 3017249 | clomiPRAMINE [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.926 | 2,700 |
| 3028297 | Cotinine [Mass/volume] in Specimen | LOINC | TRUE | mg/L | 0.922 | 1,020 |
| 3012984 | Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.921 | 35,440 |
| 37175300 | Cotinine mass concentration in urine | SNOMED | TRUE |  | 0.912 | 0 |
| 40763352 | clomiPRAMINE [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.912 | 0 |
| 40763353 | cloZAPine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.912 | 0 |
| 3045730 | Cotinine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.912 | 84,800 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.910 | 0 |
| 40763387 | QUEtiapine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 40763377 | Norclomipramine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.908 | 0 |
| 3006028 | Cotinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.907 | 164,920 |
| 3015504 | Ceruloplasmin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.906 | 0 |
| 3030802 | Norclozapine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3022165 | Nortrimipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.903 | 0 |
| 40763000 | Norclomipramine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.901 | 0 |
| 3020789 | clomiPRAMINE [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.900 | 0 |
| 3026025 | Cotinine cutoff [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.897 | 1,170 |
| 40763380 | OLANZapine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.897 | 0 |
| 40763023 | QUEtiapine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.895 | 0 |
| 3020043 | Norcitalopram [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.894 | 0 |
| 37155455 | Copeptin molar concentration in serum | SNOMED | TRUE |  | 0.892 | 0 |
| 649561 | Cotinine [Measurement] in Urine | LOINC | FALSE |  | 0.888 | 0 |
| 3029389 | cloZAPine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.888 | 0 |
| 43055646 | Cotinine [Mass/volume] in Urine by Screen method | LOINC | TRUE | ug/L | 0.887 | 0 |
| 3051083 | Cystatin C [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.886 | 1,190 |
| 3045820 | Cotinine/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*9 | 0.885 | 0 |
| 44816827 | QUEtiapine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.885 | 0 |
| 3014626 | cloZAPine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.883 | 1,050 |
| 46236482 | Norcotinine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.882 | 3,680 |
| 3009237 | Chromogranin A [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.882 | 7,790 |
| 37169095 | Copeptin molar concentration in plasma | SNOMED | TRUE |  | 0.881 | 0 |
| 3000310 | cloZAPine+Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.881 | 9,400 |
| 645619 | QUEtiapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 3026926 | Nortriptyline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.880 | 0 |
| 645421 | cloZAPine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.878 | 0 |
| 37151702 | Chromogranin A molar concentration in serum | SNOMED | TRUE |  | 0.875 | 0 |
| 3006872 | clomiPRAMINE+Norclomipramine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.874 | 10,180 |
| 645478 | OLANZapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.874 | 0 |
| 44816849 | clomiPRAMINE [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.874 | 0 |
| 3029321 | OLANZapine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.873 | 0 |
| 40762949 | clomiPRAMINE [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.870 | 0 |
| 645212 | Chromogranin A [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.870 | 0 |
| 646836 | clomiPRAMINE [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.867 | 0 |
| 44786740 | Norolanzapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.866 | 0 |
| 3020208 | cloZAPine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 1,790 |
| 3036995 | clomiPRAMINE [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | mg/L | 0.865 | 0 |
| 37172763 | Chromogranin A molar concentration in plasma | SNOMED | TRUE |  | 0.862 | 0 |
| 40763001 | Norclomipramine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.861 | 0 |
| 3033990 | Norclomipramine [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | ug/L | 0.861 | 0 |
| 37208599 | Cystatin C mass concentration in plasma | SNOMED | TRUE |  | 0.857 | 0 |
| 646159 | Norclozapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.856 | 0 |
| 40758658 | Clopenthixol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 3040639 | Cocaine [Presence] in Specimen | LOINC | TRUE |  | 0.855 | 35,110 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 0.854 | 14,571,980 |
| 3012965 | Cystine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.853 | 1,120 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.851 | 17,170,840 |
| 37208600 | Cystatin C mass concentration in serum | SNOMED | TRUE |  | 0.850 | 0 |
| 3965241 | Ceruloplasmin [Mass/volume] in 24 hour Urine | LOINC | TRUE | g/L | 0.850 | 0 |
| 37473900 | Chromogranin A mass concentration in serum | SNOMED | FALSE |  | 0.849 | 0 |
| 3022890 | Cocaine [Presence] in Blood | LOINC | TRUE |  | 0.849 | 21,010 |
| 3010687 | Cocaine [Presence] in Unknown substance | LOINC | TRUE |  | 0.848 | 0 |
| 40763024 | QUEtiapine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.843 | 0 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.843 | 409,586,930 |
| 3004789 | Transferrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.842 | 7,008,090 |
| 3051957 | Ceruloplasmin [Mass/volume] in DBS | LOINC | TRUE | ng/L | 0.840 | 0 |
| 40762332 | Chromogranin A [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.840 | 0 |
| 40763164 | OLANZapine [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.840 | 0 |
| 1092446 | QUEtiapine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.839 | 0 |
| 3027126 | Copper [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.838 | 302,810 |
| 40757511 | Cystatin C [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.837 | 0 |
| 40763006 | OLANZapine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.836 | 0 |
| 3041066 | Chromogranin A [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.835 | 0 |
| 3040880 | Ceruloplasmin actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.835 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.831 | 16,730,830 |
| 3026603 | Cystine+Cysteine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.830 | 0 |
| 37163397 | Chromogranin B molar concentration in serum | SNOMED | TRUE |  | 0.826 | 0 |
| 37173165 | 6-Thioguanine nucleotide mass concentration in plasma | SNOMED | TRUE |  | 0.820 | 0 |
| 3027159 | OXcarbazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.818 | 0 |
| 3052944 | ARIPiprazole [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 37171532 | Quetiapine mass concentration in serum | SNOMED | TRUE |  | 0.812 | 0 |
| 3005335 | Cystine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.812 | 30,050 |
| 3043838 | 6-Thioguanine [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.810 | 1,970 |
| 3020900 | Cysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.809 | 0 |
| 37172964 | 6-TGN (thioguanine nucleotide) molar concentration in red blood cells | SNOMED | TRUE |  | 0.800 | 0 |
| 3045483 | Thioguanine [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.797 | 0 |
| 3013632 | Cocaine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.797 | 25,400 |
| 44809312 | 6-thioguanine nucleotide level | SNOMED | TRUE |  | 0.791 | 0 |
| 3044221 | Cocaine [Presence] in Hair | LOINC | TRUE |  | 0.790 | 0 |
| 3027923 | C peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.784 | 25,620 |
| 3039801 | Cocaine [Presence] in Meconium | LOINC | TRUE |  | 0.782 | 7,480 |
| 3030951 | 6-Thioguanine [Entitic substance] in Red Blood Cells | LOINC | TRUE |  | 0.781 | 39,640 |
| 3051180 | Cocaine [Presence] in Gastric fluid | LOINC | TRUE |  | 0.770 | 0 |
| 37170240 | Thioguanine mass concentration in plasma | SNOMED | TRUE |  | 0.768 | 0 |
| 44804921 | Thioguanine measurement | SNOMED | TRUE |  | 0.766 | 0 |
| 1988947 | Procalcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.765 | 0 |
| 3014076 | Cocaine [Presence] in Unknown substance by Confirmatory method | LOINC | TRUE |  | 0.763 | 0 |
| 3020512 | Cocaine [Presence] in Unknown substance by Screen method | LOINC | TRUE |  | 0.752 | 0 |
| 44812020 | Red blood cell 6-thioguanine nucleotides measurement | SNOMED | TRUE |  | 0.751 | 0 |
| 3020080 | Proinsulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.746 | 14,800 |
| 3034858 | Corticotropin releasing hormone [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.745 | 0 |
| 37173434 | 6-Methylmercaptopurine/6-thioguanine molar concentration ratio in red blood cells | SNOMED | TRUE |  | 0.741 | 0 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.737 | 1,050,440 |
| 3036481 | Cortisol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.735 | 59,840 |
| 3009340 | Metanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.733 | 11,300 |
| 3024303 | Vasopressin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.732 | 14,800 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4185 | b-tioguaniini | pmol/02ml | pmol/02ml | 189 | 116 | 81% | name+unit+values | 0 | [92, 118, 133, 151, 194, 213, 245, 295, 358] |  |  |  |  |  | Blood |  | 6-Thioguanine [Moles/volume] in Blood |
| 4186 | fp-cga | nmol/l | nmol/l | 10783 | 3352 | 95% | name+unit+values | 0.04 | [0.7, 1, 1.7, 2.2, 2.7, 3.4, 4.4, 7.5, 18.1] | AF[,3] AM[,3] MM[,3] | N[2820];A[4233];H[1292] |  | fP-Kromograniini A |  | Fasting plasma |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 4187 | fp-cga |  |  | 621 | 405 | 5% | name+values | 76.97 | [1.9, 2.3, 2.5, 2.9, 3.1, 3.7, 4.5, 5.8, 8] | AF[,3] AM[,3] | N[82];A[133];H[19] | BELOW 39% | fP-Kromograniini A |  | Fasting plasma |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 4188 | fp-kromograniinia | nmol/l | nmol/l | 142 | 65 | 100% | name+unit+values | 0.7 | [0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.4, 2.8, 5.1] |  | A[36] |  |  |  | Fasting plasma |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 4189 | fs-cga | nmol/l | nmol/l | 6435 | 1973 | 95% | name+unit+values | 0.22 | [0.7, 0.9, 1.2, 1.4, 1.9, 2.5, 3.4, 5.3, 12.9] | AF[,2.1] AM[,2.1] | N[169];A[2483];H[159] |  | fS-Kromograniini A |  | Fasting serum |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 4190 | fs-cga |  |  | 333 | 235 | 5% | name+values | 32.13 | [1, 1, 1, 1.2, 2, 2.1, 3.2, 4.7, 10.5] | AF[,2.1] AM[,2.1] | A[89] | BELOW 4% | fS-Kromograniini A |  | Fasting serum |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 4191 | fs-kromograniinia | nmol/l | nmol/l | 325 | 161 | 96% | name+unit+values | 0 | [0.9, 1.1, 1.3, 1.5, 1.8, 2.1, 3.1, 5, 9.1] |  | A[127] |  |  |  | Fasting serum |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 4192 | klotsapiini | nmol/l | nmol/l | 899 | 190 | 92% | name+unit+values | 0 | [659, 877, 1078, 1293, 1446, 1615, 1817, 2072, 2466] | AF[1100,1800] | N[19];A[552] |  |  |  |  |  | Clozapine [Moles/volume] in Serum or Plasma |
| 4193 | kokaiini |  |  | 205 | 118 | 100% | name | 100 |  |  | N[8] | NEG 94% |  |  |  |  | Cocaine [Presence] |
| 4194 | kromograniinia | nmol/l | nmol/l | 302 | 132 | 96% | name+unit+values | 0 | [0.7, 0.9, 1.1, 1.4, 1.6, 2.1, 2.9, 5.3, 12.1] |  | A[120] |  |  |  |  |  | Chromogranin A [Moles/volume] in Serum or Plasma |
| 4195 | p-kopept | pmol/l | pmol/l | 951 | 747 | 82% | name+unit+values | 0 | [1.99, 2.6, 3.2, 3.87, 4.9, 7.04, 10.5, 16, 33.2] | AF[0.8,28.2] AM[0.8,28.2] | N[148];A[32];H[29] |  | P -Kopeptiini |  | Plasma |  | Copeptin [Moles/volume] in Serum or Plasma |
| 4196 | p-kopept |  |  | 211 | 192 | 18% | name+values | 36.97 | [1.86, 2.2, 2.6, 2.9, 3.4, 4.5, 6.19, 8.3, 14] |  | N[14];A[6] | BELOW 24% | P -Kopeptiini |  | Plasma |  | Copeptin [Moles/volume] in Serum or Plasma |
| 4197 | p-kysc | mg/l | mg/l | 61163 | 13671 | 100% | name+unit+values | 0.03 | [0.85, 0.97, 1.09, 1.23, 1.41, 1.63, 1.92, 2.33, 3.11] | AF[0,1.2] AM[0,1.2] MF[0,1] MM[0,1] | N[6631];A[21864];H[20279] |  | P -Kystatiini C |  | Plasma |  | Cystatin C [Mass/volume] in Serum or Plasma |
| 4198 | p-kysc |  |  | 233 | 201 | 0% | name | 100 |  | AF[0,1.2] AM[0,1.4] MF[,1.2] MM[,1.2] | N[8];A[10];L[6] | BELOW 3% | P -Kystatiini C |  | Plasma |  | Cystatin C [Mass/volume] in Serum or Plasma |
| 4199 | p-kystatiinic | mg/l | mg/l | 1074 | 682 | 98% | name+unit+values | 0 | [0.9, 1.01, 1.13, 1.25, 1.44, 1.63, 1.9, 2.39, 3.13] | AF[0,1.2] AM[0,1.2] | N[23];A[720];H[26] |  |  |  | Plasma |  | Cystatin C [Mass/volume] in Serum or Plasma |
| 4200 | s-kerulo | g/l | g/l | 1618 | 1533 | 37% | name+unit+values | 0.31 | [0.2, 0.23, 0.24, 0.26, 0.27, 0.29, 0.3, 0.32, 0.35] | AF[0.16,0.45] AM[0.22,0.48] | N[239];A[418] |  | S -Keruloplasmiini |  | Serum |  | Ceruloplasmin [Mass/volume] in Serum or Plasma |
| 4201 | s-kerulo | mg/l | mg/l | 2336 | 2202 | 54% | name+unit+values | 0.17 | [205, 235, 253, 272, 292, 310, 329, 354, 392] | AF[200,600] AM[200,600] MF[200,600] MM[200,600] | N[862];A[100];L[38];H[9] |  | S -Keruloplasmiini |  | Serum |  | Ceruloplasmin [Mass/volume] in Serum or Plasma |
| 4202 | s-kerulo |  |  | 383 | 350 | 9% | name+values | 15.4 | [0.21, 0.23, 0.24, 0.26, 0.28, 0.31, 0.37, 216, 267] | AF[0.27,0.61] AM[0.22,0.48] | A[132] |  | S -Keruloplasmiini |  | Serum |  | Ceruloplasmin [Mass/volume] in Serum or Plasma |
| 4203 | s-ketiap | nmol/l | nmol/l | 721 | 439 | 74% | name+unit+values | 0 | [92, 168, 246, 330, 416, 519, 660, 889, 1343] | AF[260,1300] AM[260,1300] | N[95];A[167];L[73];H[27] |  | S -Ketiapiini |  | Serum |  | Quetiapine [Moles/volume] in Serum or Plasma |
| 4204 | s-ketiap |  |  | 259 | 133 | 26% | name+values | 22.39 | [87, 139, 223, 303, 425, 491, 592, 820, 1315] | AF[260,1300] AM[260,1300] | A[64] | BELOW 9% | S -Ketiapiini |  | Serum |  | Quetiapine [Moles/volume] in Serum or Plasma |
| 4205 | s-klopi | nmol/l | nmol/l | 168 | 66 | 68% | name+unit+values | 0 | [115, 172, 248, 308, 343, 374, 430, 553, 766] |  | N[44] |  | S -Klomipramiini |  | Serum |  | Clomipramine [Moles/volume] in Serum or Plasma |
| 4206 | s-klotsa | nmol/l | nmol/l | 44279 | 2760 | 66% | name+unit+values | 0.07 | [582, 865, 1092, 1310, 1517, 1734, 1981, 2300, 2780] | AF[1100,1800] AM[1100,1800] | N[9759];A[5066];L[1480];H[1742] |  | S -Klotsapiini |  | Serum |  | Clozapine [Moles/volume] in Serum or Plasma |
| 4207 | s-klotsa | umol/l | umol/l | 10936 | 1193 | 16% | name+unit+values | 0 | [0.5, 0.7, 0.9, 1.1, 1.3, 1.5, 1.8, 2, 2.5] | AF[1.1,1.8] AM[1.1,1.8] | N[587];A[5554];L[186];H[81];HH[6] |  | S -Klotsapiini |  | Serum |  | Clozapine [Moles/volume] in Serum or Plasma |
| 4208 | s-klotsa |  |  | 11944 | 1582 | 18% | name | 100 |  | AF[1.1,1.8] AM[1.1,1.8] | N[140];A[292];L[28] | BELOW 5% | S -Klotsapiini |  | Serum |  | Clozapine [Moles/volume] in Serum or Plasma |
| 4209 | s-klotsapiini | nmol/l | nmol/l | 2618 | 476 | 85% | name+unit+values | 0 | [643, 919, 1160, 1366, 1555, 1771, 2020, 2340, 2890] | AF[1100,1800] AM[1100,1800] | N[198];A[1093];L[109];H[166] |  |  |  | Serum |  | Clozapine [Moles/volume] in Serum or Plasma |
| 4210 | s-klotsapiini | umol/l | umol/l | 267 | 120 | 9% | name+unit+values | 0 | [0.8, 1.1, 1.3, 1.4, 1.6, 1.7, 2, 2.3, 3] |  | A[149] |  |  |  | Serum |  | Clozapine [Moles/volume] in Serum or Plasma |
| 4211 | s-klotsapiini |  |  | 189 | 122 | 6% | name | 100 |  | AF[1100,1800] AM[1100,1800] | A[25] | BELOW 15% |  |  | Serum |  | Clozapine [Moles/volume] in Serum or Plasma |
| 4212 | s-kopept | pmol/l | pmol/l | 431 | 328 | 78% | name+unit+values | 0.46 | [1.9, 2.4, 3.1, 3.7, 4.8, 6.3, 9.2, 14.8, 34.8] |  | N[16] |  | S -Kopeptiini |  | Serum |  | Copeptin [Moles/volume] in Serum or Plasma |
| 4213 | s-kopept |  |  | 125 | 99 | 22% | name | 76.8 |  |  | N[18] | BELOW 25% | S -Kopeptiini |  | Serum |  | Copeptin [Moles/volume] in Serum or Plasma |
| 4214 | s-kysc | mg/l | mg/l | 6022 | 2783 | 87% | name+unit+values | 0 | [0.81, 0.89, 0.97, 1.06, 1.17, 1.31, 1.51, 1.8, 2.32] | AF[0.62,1.11] AM[0.61,1.2] | N[734];A[2059];H[477] |  | S -Kystatiini C |  | Serum |  | Cystatin C [Mass/volume] in Serum or Plasma |
| 4215 | s-kysc |  |  | 869 | 489 | 13% | name+values | 16 | [0.94, 1.12, 1.25, 1.37, 1.55, 1.78, 1.97, 2.31, 3] | AF[0.7,1.53] AM[0.7,1.53] | A[583] |  | S -Kystatiini C |  | Serum |  | Cystatin C [Mass/volume] in Serum or Plasma |
| 4216 | s-norklom | nmol/l | nmol/l | 147 | 56 | 86% | name+unit | 0 |  |  | N[44] |  | S -Norklomipramiini |  | Serum |  | Norclomipramine [Moles/volume] in Serum or Plasma |
| 4217 | s-norklotsapiini | nmol/l | nmol/l | 351 | 59 | 100% | name+unit | 0 |  |  |  |  |  |  | Serum |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 4218 | s-olants | nmol/l | nmol/l | 4375 | 1714 | 87% | name+unit+values | 0.07 | [53, 75, 97, 119, 142, 166, 195, 235, 289] | AF[64,256] AM[64,256] | N[815];A[776];L[206];H[239] |  | S -Olantsapiini |  | Serum |  | Olanzapine [Moles/volume] in Serum or Plasma |
| 4219 | s-olants |  |  | 647 | 391 | 13% | name+values | 34.47 | [61, 87, 114, 135, 159, 188, 219, 262, 324] | AF[65,260] AM[65,260] | N[27];A[184];L[21];H[40] | BELOW 15% | S -Olantsapiini |  | Serum |  | Olanzapine [Moles/volume] in Serum or Plasma |
| 4220 | s-olantsapiini | nmol/l | nmol/l | 107 | 65 | 93% | name+unit+values | 0 | [62, 89, 106, 124, 143, 167, 181, 210, 242] | AF[65,260] AM[65,260] | N[19];A[14] |  |  |  | Serum |  | Olanzapine [Moles/volume] in Serum or Plasma |
| 4221 | u-cot |  |  | 474 | 366 | 79% | name | 100 |  |  | N[178] | BELOW 96% | U -Kotiniini |  | Urine |  | Cotinine [Mass/volume] in Urine |

