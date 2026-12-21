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
Here is group 214.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3002653 | Hepatitis C virus genotype [Identifier] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 1.000 | 656,620 |
| 3048542 | Hepatitis C virus genotype [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,170 |
| 3001964 | Herpes simplex virus Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 2,150 |
| 3007543 | Herpes simplex virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 6,550 |
| 3023671 | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 12,870 |
| 3008733 | Herpes simplex virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 8,210 |
| 3033564 | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 12,340 |
| 3035069 | Herpes simplex virus 1 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 174,160 |
| 3019978 | Herpes simplex virus 2 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 174,040 |
| 3003400 | Herpes simplex virus IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 40765161 | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 59,790 |
| 3041642 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 714,800 |
| 40765160 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 720,310 |
| 3040359 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 720,260 |
| 3038546 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 714,730 |
| 40764133 | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 332,100 |
| 3029511 | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 170,440 |
| 40764134 | Human papilloma virus 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 331,840 |
| 3049514 | Human papilloma virus genotype [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 26,170 |
| 3040684 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 721,700 |
| 646724 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.983 | 0 |
| 3012208 | Herpes simplex virus 1 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.983 | 57,920 |
| 3037155 | Herpes simplex virus 1 IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.983 | 0 |
| 3025146 | Herpes simplex virus 2 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.982 | 68,810 |
| 37020352 | Herpes simplex virus 2 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.982 | 4,590 |
| 3002781 | Herpes simplex virus 1+2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.981 | 4,340 |
| 3017951 | Herpes simplex virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.980 | 3,610 |
| 645449 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 36660536 | Herpes simplex virus 2 DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.979 | 0 |
| 3010761 | Herpes simplex virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.979 | 12,620 |
| 21493357 | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.978 | 8,850 |
| 646769 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.977 | 0 |
| 3021791 | Herpes simplex virus 2 IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.977 | 0 |
| 3034994 | Herpes simplex virus 2 IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.977 | 0 |
| 649026 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.976 | 0 |
| 3045300 | Herpes simplex virus IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.975 | 0 |
| 37019482 | Human papilloma virus genotype [Identifier] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 37020511 | Human papilloma virus 18 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 0 |
| 36660681 | Herpes simplex virus 1 DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.974 | 0 |
| 3028369 | Herpes simplex virus 1+2 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 52,990 |
| 37020661 | Human papilloma virus 16 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.973 | 0 |
| 21493356 | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.972 | 8,850 |
| 645895 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.972 | 0 |
| 3044212 | Herpes simplex virus 1+2 IgM Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.971 | 0 |
| 3025927 | Herpes simplex virus IgG Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 0 |
| 37019683 | Rhinovirus+Enterovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 0 |
| 42868547 | Human papilloma virus 16 and 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 5,960 |
| 37020813 | Herpes simplex virus DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 3031072 | Herpes simplex virus 1 IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.964 | 0 |
| 3017149 | Herpes simplex virus 1 [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.964 | 4,380 |
| 36305676 | Human coronavirus HKU1 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 308,090 |
| 37019579 | Human papilloma virus DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 36304464 | Human coronavirus OC43 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 343,340 |
| 3019639 | Herpes simplex virus 1 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.962 | 0 |
| 3003237 | Herpes simplex virus 1+2 IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.962 | 0 |
| 1091709 | Human coronavirus NL63 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 1092421 | Human coronavirus OC43 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.961 | 0 |
| 3002760 | Herpes simplex virus Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.961 | 0 |
| 37020750 | Herpes simplex virus 1 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 4,590 |
| 3020487 | Herpes simplex virus 1 IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.959 | 0 |
| 36304601 | Human coronavirus 229E RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 21,030 |
| 1091372 | Adenovirus DNA [Presence] in Specimen | LOINC | TRUE |  | 0.958 | 0 |
| 3020711 | Herpes simplex virus 2 IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 0 |
| 36304548 | Human coronavirus NL63 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 316,240 |
| 3965970 | Human coronavirus 229E RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 3045164 | Herpes simplex virus 1 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.956 | 107,160 |
| 40761880 | Herpes simplex virus 1 IgG Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.956 | 0 |
| 3001038 | Herpes simplex virus 1 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 725,630 |
| 40763479 | Parainfluenza virus 4 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.955 | 0 |
| 3043525 | Herpes simplex virus Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.954 | 0 |
| 3007695 | Herpes simplex virus 2 IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.954 | 0 |
| 3964787 | Human coronavirus HKU1 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 1469726 | Herpes virus 7 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 3006305 | Herpes simplex virus 1 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 7,180 |
| 40764157 | Human papilloma virus 56 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3966673 | Human coronavirus OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3036557 | Herpes simplex virus 2 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.952 | 896,180 |
| 3051415 | Herpes simplex virus 1 glycoprotein G IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.952 | 0 |
| 42868412 | Herpes simplex virus 1 IgM Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.951 | 0 |
| 3003740 | Influenza virus B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.951 | 165,960 |
| 40764136 | Human papilloma virus 31 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 0 |
| 3026047 | Herpes simplex virus 2 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 5,040 |
| 36305655 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 19,790 |
| 46236100 | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.950 | 1,887,370 |
| 46236101 | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.950 | 1,887,060 |
| 3009323 | Herpes simplex virus 2 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.950 | 0 |
| 3005517 | Herpes simplex virus 1+2 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 3,340 |
| 3046896 | Herpes virus 6 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.949 | 1,200 |
| 40764154 | Human papilloma virus 6 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 3008190 | Herpes simplex virus 1 IgG Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.949 | 0 |
| 3041145 | Herpes simplex virus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.948 | 33,500 |
| 40765218 | Herpes virus 6A DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3965395 | Human coronavirus NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 40764139 | Human papilloma virus 39 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 40764155 | Human papilloma virus 11 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 36305436 | Herpes simplex virus 1 IgM Ab [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.947 | 0 |
| 1091933 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 1092044 | Influenza virus A RNA [Presence] in Specimen | LOINC | TRUE |  | 0.947 | 0 |
| 3031952 | Herpes simplex virus 2 glycoprotein G IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.946 | 38,960 |
| 3041365 | Herpes simplex virus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 18,510 |
| 3047139 | Herpes simplex virus 2 [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.946 | 1,520 |
| 36305656 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 1091866 | Human coronavirus NL63 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 3010154 | Herpes simplex virus Ag [Presence] in Genital specimen | LOINC | TRUE |  | 0.945 | 0 |
| 36304330 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 2,720 |
| 3002236 | Herpes simplex virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.944 | 64,800 |
| 3025899 | Herpes simplex virus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.944 | 0 |
| 3027552 | Herpes simplex virus 2 IgG Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.944 | 0 |
| 40764135 | Human papilloma virus 26 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 36204252 | Human papilloma virus 18 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 40764156 | Human papilloma virus 42 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 36305349 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 2,720 |
| 1616605 | Rhinovirus+Enterovirus A+B+C RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 3045907 | Herpes simplex virus 1+2 IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.943 | 0 |
| 3053003 | Hepatitis C virus genotype [Identifier] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.943 | 3,600 |
| 36304423 | Rhinovirus+Enterovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.943 | 14,450 |
| 3015417 | Herpes simplex virus 1 Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.941 | 0 |
| 36204249 | Human bocavirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 3022351 | Herpes simplex virus 2 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 10,790 |
| 36204250 | Human papilloma virus 16 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 36304961 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 2,720 |
| 36660329 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 42528657 | Hepatitis C virus genotype 1 [Type] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 1091342 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 40765219 | Herpes virus 6B DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 36660364 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.940 | 3,100 |
| 3028799 | Herpes simplex virus 1 glycoprotein G IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.939 | 39,260 |
| 3047101 | Adenovirus Ab [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 4,190 |
| 3003330 | Adenovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 36660491 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 3025975 | Herpes simplex virus 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 21,500 |
| 3045705 | Herpes simplex virus 2 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 105,290 |
| 3025023 | Rhinovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 139,720 |
| 43534011 | Herpes simplex virus DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 1091444 | Human coronavirus 229E RNA [Presence] in Specimen | LOINC | TRUE |  | 0.937 | 0 |
| 1469496 | Human bocavirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 1259587 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1092055 | Human bocavirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 3002523 | Influenza virus A Ag [Presence] in Specimen | LOINC | TRUE |  | 0.935 | 48,790 |
| 3025369 | Herpes simplex virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.934 | 1,020 |
| 21493148 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 110,260 |
| 37020792 | Rhinovirus+Enterovirus RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 10,940 |
| 36303776 | Human bocavirus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 37020146 | Rhinovirus+Enterovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3027279 | Herpes simplex virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.934 | 2,390 |
| 645339 | Human papilloma virus 16 E6+E7 mRNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.934 | 0 |
| 36305615 | Human coronavirus NL63 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36659667 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3007298 | Herpes simplex virus Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.933 | 0 |
| 36303607 | Human coronavirus 229E RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 3028147 | Herpes simplex virus 2 IgM Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.932 | 0 |
| 3042596 | Human coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 1,730 |
| 3045882 | Herpes simplex virus 1 [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.931 | 0 |
| 3011289 | Herpes simplex virus 1 Ag [Presence] in Genital specimen | LOINC | TRUE |  | 0.930 | 0 |
| 40764145 | Human papilloma virus 58 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 37020776 | Human coronavirus 229E+NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3020134 | Herpes simplex virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.930 | 1,490 |
| 1259627 | Norovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.930 | 0 |
| 648354 | Herpes simplex virus 1 IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.929 | 0 |
| 3007089 | Herpes simplex virus 1 IgM Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.929 | 0 |
| 1176257 | Herpes simplex virus 1 DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 36305386 | Human coronavirus HKU1 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 36304729 | Human coronavirus OC43 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 3046112 | Herpes simplex virus IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.928 | 0 |
| 21493147 | Human coronavirus 229E RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 388,100 |
| 3031576 | Herpes simplex virus 2 Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.928 | 0 |
| 3038964 | Herpes simplex virus 1+2 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.928 | 182,470 |
| 21493331 | Human coronavirus NL63 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 110,260 |
| 1176450 | Herpes simplex virus 2 DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 3003389 | Herpes simplex virus 2 IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 6,050 |
| 646841 | Herpes simplex virus 2 IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.926 | 0 |
| 3037929 | Herpes simplex virus 1+2 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.926 | 1,190 |
| 3966472 | Herpes simplex virus 2 DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 3966568 | Human papilloma virus 18 DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 3015891 | Herpes simplex virus Ag [Presence] in Serum | LOINC | TRUE |  | 0.924 | 0 |
| 3047073 | Herpes simplex virus 2 Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.924 | 0 |
| 21493341 | Rhinovirus+Enterovirus RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.924 | 228,640 |
| 645384 | Herpes simplex virus Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.923 | 0 |
| 3032139 | Herpes simplex virus 1 Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.923 | 0 |
| 1175335 | Human papilloma virus genotype [Identifier] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 3045326 | Herpes simplex virus 2 [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.920 | 0 |
| 21493330 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.920 | 110,260 |
| 3021648 | Herpes simplex virus 2 Ag [Presence] in Genital specimen | LOINC | TRUE |  | 0.919 | 0 |
| 3046517 | Herpes simplex virus 1+2 Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.918 | 0 |
| 3035748 | Herpes simplex virus 2 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.917 | 25,370 |
| 3009088 | Herpes simplex virus 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 663,150 |
| 37019747 | Rhinovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 36660114 | Human papilloma virus E6+E7 mRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 1,520 |
| 3028679 | Herpes simplex virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.915 | 3,430 |
| 3041612 | Herpes simplex virus 1 IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.915 | 82,540 |
| 3031927 | Hepatitis C virus genotype [Identifier] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 3006549 | Herpes simplex virus 1 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.912 | 36,120 |
| 3043038 | Influenza virus B Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.912 | 0 |
| 1091185 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 37021321 | Human bocavirus 1+2+3 DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 40764143 | Human papilloma virus 52 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.909 | 0 |
| 40764144 | Human papilloma virus 53 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 3039228 | Parainfluenza virus 4 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.907 | 0 |
| 1092430 | Influenza virus A H1 RNA [Presence] in Specimen | LOINC | TRUE |  | 0.907 | 0 |
| 3010254 | Herpes simplex virus identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.907 | 389,650 |
| 3024891 | Influenza virus A+B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.905 | 1,801,930 |
| 3011688 | Influenza virus B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.905 | 34,030 |
| 40757371 | Influenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.905 | 0 |
| 1469515 | Human papilloma virus genotype [Identifier] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 42528658 | Hepatitis C virus genotype 3 [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 1092022 | Parainfluenza virus 4 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.899 | 0 |
| 3045634 | Herpes simplex virus identified in Specimen by Shell vial culture | LOINC | TRUE |  | 0.897 | 3,000 |
| 3013704 | Influenza virus B Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.897 | 591,390 |
| 3039971 | Herpes simplex virus 1 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.892 | 33,340 |
| 3048627 | Influenza virus B [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.892 | 5,880 |
| 3044659 | Herpes simplex virus 2 [Presence] in Skin by Organism specific culture | LOINC | TRUE |  | 0.892 | 0 |
| 3011030 | Human papilloma virus rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.891 | 6,100 |
| 3042755 | Herpes simplex virus 1 [Presence] in Skin by Organism specific culture | LOINC | TRUE |  | 0.890 | 0 |
| 3047276 | Influenza virus A Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.889 | 0 |
| 1175885 | Herpes simplex virus 1 and 2 Ab.IgG and IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.888 | 0 |
| 3037942 | Herpes simplex virus Ab panel - Serum | LOINC | TRUE |  | 0.888 | 0 |
| 3048858 | Influenza virus A [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.887 | 5,980 |
| 3020978 | Hepatitis B virus genotype [Identifier] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.887 | 6,930 |
| 3038297 | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 328,080 |
| 3024328 | Herpes virus identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.887 | 13,930 |
| 645864 | Human papilloma virus 18+45 E6+E7 mRNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.885 | 0 |
| 21493851 | Herpes simplex virus 1 and 2 IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.885 | 0 |
| 3037818 | Astrovirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.884 | 2,560 |
| 40770420 | Parainfluenza virus 4b RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 646909 | Herpes simplex virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.882 | 0 |
| 3021578 | Parainfluenza virus 2 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.881 | 113,860 |
| 3028459 | Influenza virus A Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.879 | 19,620 |
| 3046874 | Herpes simplex virus 2 IgG Ab [Ratio] in Serum --1st specimen/2nd specimen | LOINC | TRUE |  | 0.879 | 2,350 |
| 3011647 | Adenovirus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.878 | 0 |
| 1092136 | Influenza virus B RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.878 | 0 |
| 40757372 | Influenza virus B Ag [Presence] in Isolate | LOINC | TRUE |  | 0.878 | 0 |
| 3042756 | Influenza virus B Ag [Presence] in Bronchial specimen by Immunofluorescence | LOINC | TRUE |  | 0.877 | 0 |
| 3046433 | Herpes simplex virus 1 [Presence] in Cervix by Organism specific culture | LOINC | TRUE |  | 0.877 | 0 |
| 645902 | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.877 | 0 |
| 3005880 | Parainfluenza virus 3 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.876 | 113,860 |
| 3038371 | Herpes simplex virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.876 | 11,390 |
| 3024400 | Influenza virus A Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.876 | 749,210 |
| 3043836 | Herpes virus identified in Specimen by Shell vial culture | LOINC | TRUE |  | 0.876 | 0 |
| 40758225 | Adenovirus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.875 | 17,060 |
| 1092075 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 3038288 | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.875 | 706,020 |
| 3010464 | Parainfluenza virus 1 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.875 | 113,860 |
| 40770419 | Parainfluenza virus 4a RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.874 | 0 |
| 3040826 | Herpes simplex virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.873 | 5,710 |
| 42868428 | Astrovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.873 | 87,490 |
| 3021125 | Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.873 | 723,080 |
| 3045653 | Herpes simplex virus 1 [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.872 | 0 |
| 3045041 | Herpes simplex virus 2 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.872 | 62,720 |
| 3006197 | Herpes simplex virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.872 | 0 |
| 3045748 | Herpes simplex virus 1 IgG Ab [Ratio] in Serum --1st specimen/2nd specimen | LOINC | TRUE |  | 0.871 | 0 |
| 3023444 | Influenza virus A+B+C Ag [Presence] in Specimen | LOINC | TRUE |  | 0.870 | 0 |
| 43055440 | Hepatitis D virus genotype [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.870 | 0 |
| 3046587 | Herpes simplex virus 2 IgG Ab [Ratio] in Serum by Immunoassay --1st specimen/2nd specimen | LOINC | TRUE |  | 0.869 | 0 |
| 3020161 | Adenovirus Ag [Presence] in Conjunctival specimen | LOINC | TRUE |  | 0.867 | 0 |
| 3028807 | Herpes simplex virus 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 10,360 |
| 647326 | Herpes simplex virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.865 | 0 |
| 3030048 | Herpes simplex virus 1 IgG Ab [Ratio] in Serum by Immunoassay --1st specimen/2nd specimen | LOINC | TRUE |  | 0.865 | 2,290 |
| 646800 | Herpes simplex virus 1 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.865 | 0 |
| 3025531 | Herpes simplex virus 2 IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.864 | 2,540 |
| 3032329 | Herpes simplex virus 1+2 IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.861 | 0 |
| 3052592 | Norovirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.861 | 7,250 |
| 3016845 | Adenovirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.859 | 325,780 |
| 3046663 | Adenovirus Ag [Presence] in Genital specimen | LOINC | TRUE |  | 0.858 | 0 |
| 3020393 | Adenovirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.856 | 13,390 |
| 3005046 | Herpes simplex virus Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.855 | 0 |
| 1091339 | Norovirus genogroup I+II RNA [Presence] in Specimen | LOINC | TRUE |  | 0.855 | 0 |
| 3041890 | Norovirus RNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.854 | 0 |
| 648886 | Herpes simplex virus 2 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.854 | 0 |
| 40759867 | Norovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.854 | 4,160 |
| 3031820 | Herpes simplex virus 1 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.853 | 0 |
| 40764146 | Human papilloma virus 59 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.852 | 0 |
| 3009455 | Herpes simplex virus 1 IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.851 | 3,940 |
| 3041623 | Adenovirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.850 | 722,170 |
| 37021073 | Hepatitis C virus genotype in Serum or Plasma by Sequencing | LOINC | TRUE |  | 0.848 | 455,660 |
| 3046846 | Cytomegalovirus [Presence] in Specimen by Shell vial culture | LOINC | TRUE |  | 0.847 | 4,110 |
| 3015451 | Hepatitis C virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.845 | 20,130 |
| 40763485 | Hepatitis E virus genotype [Identifier] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.844 | 0 |
| 3014608 | Astrovirus [Presence] in Stool by Electron microscopy | LOINC | TRUE |  | 0.842 | 0 |
| 3036781 | Astrovirus Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.842 | 0 |
| 3031877 | Herpes simplex virus 2 Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.840 | 0 |
| 36304293 | Hepatitis A virus genotype in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.840 | 0 |
| 3023608 | Herpes simplex virus 2 IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.839 | 3,910 |
| 3015864 | Herpes simplex virus 2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.837 | 724,250 |
| 3047313 | Herpes simplex virus identified in Cerebral spinal fluid by Shell vial culture | LOINC | TRUE |  | 0.825 | 0 |
| 42529122 | Norovirus Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.820 | 0 |
| 37020445 | Astrovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.816 | 10,360 |
| 1616677 | Norovirus genogroup I RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.811 | 0 |
| 4046132 | Astrovirus detection | SNOMED | TRUE |  | 0.811 | 0 |
| 3023352 | Astrovirus RNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.807 | 0 |
| 1616915 | Norovirus genogroup II RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.805 | 0 |
| 3015162 | Norovirus [Presence] in Stool by Electron microscopy | LOINC | TRUE |  | 0.799 | 0 |
| 3008909 | Norovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.792 | 87,530 |
| 1092017 | Rotavirus A RNA [Presence] in Specimen | LOINC | TRUE |  | 0.791 | 0 |
| 1092110 | Astrovirus subtypes 1-8 RNA [Presence] in Stool | LOINC | TRUE |  | 0.784 | 0 |
| 3011908 | Astrovirus [Identifier] in Stool by Electron microscopy | LOINC | TRUE |  | 0.781 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9488 | -bocavirus,nho |  |  | 101 | 75 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection |
| 9489 | -hcvnhty |  |  | 136 | 115 | 100% | name | 53.68 |  |  |  |  | -Hepatiitti C -virus, genotyypitys |  |  |  | Hepatitis C virus genotype [Identifier] in Specimen by NAA with probe detection |
| 9490 | -herpessimplex-virus1,nukleiinihappo |  |  | 191 | 172 | 100% | name | 100 |  |  | N[74];A[8] | NEG 86% |  |  |  |  | Herpes simplex virus 1 DNA [Presence] in Specimen by NAA with probe detection |
| 9491 | -herpessimplex2,nukleiinihappo |  |  | 191 | 172 | 100% | name | 100 |  |  | N[79] | NEG 95% |  |  |  |  | Herpes simplex virus 2 DNA [Presence] in Specimen by NAA with probe detection |
| 9492 | -herpessimplexvirus,nukleiinihappo(kval) |  |  | 211 | 193 | 100% | name | 100 |  |  | A[17] | POS 5%, NEG 7% |  |  |  |  | Herpes simplex virus DNA [Presence] in Specimen by NAA with probe detection |
| 9493 | -hpvnhty |  |  | 130 | 116 | 100% | name | 100 |  |  | N[20];A[43] | POS 39%, NEG 45% | -Papilloomavirus, genotyypin määritys |  |  |  | Human papilloma virus genotype [Identifier] in Specimen by NAA with probe detection |
| 9494 | -hpvseul |  |  | 10840 | 10758 | 100% | name | 100 |  |  | A[275] | POS 3%, NEG 29% | -Papilloomavirus, seulonta |  |  |  | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection |
| 9495 | -hsv1nho |  |  | 817 | 697 | 100% | name | 100 |  |  | N[13];A[16] | POS 18%, NEG 79% |  |  |  |  | Herpes simplex virus 1 DNA [Presence] in Specimen by NAA with probe detection |
| 9496 | -hsv2nho |  |  | 816 | 697 | 100% | name | 100 |  |  | N[12];A[11] | POS 9%, NEG 87% |  |  |  |  | Herpes simplex virus 2 DNA [Presence] in Specimen by NAA with probe detection |
| 9497 | -hsvag |  |  | 1971 | 1299 | 100% | name | 100 |  |  | N[27];A[48] | POS 12%, NEG 80% | -Herpes simplex -virus, antigeeni |  |  |  | Herpes simplex virus Ag [Presence] in Specimen |
| 9498 | -hsvnho |  |  | 7973 | 6600 | 100% | name | 100 |  |  | N[1289];A[921] | POS 20%, NEG 49% | -Herpes simplex -virus, nukleiinihappo (kval) |  |  |  | Herpes simplex virus DNA [Presence] in Specimen by NAA with probe detection |
| 9499 | -hsvpvi |  |  | 1154 | 1039 | 100% | name | 100 |  |  | N[19];A[155] | POS 11%, NEG 22% | -Herpes simplex -virus, pikaviljely |  |  |  | Herpes simplex virus [Presence] in Specimen by Shell vial culture |
| 9500 | -hsvvi |  |  | 1453 | 1333 | 100% | name | 100 |  |  | N[132];A[126] | NEG 2% | -Herpes simplex -virus, viljely |  |  |  | Herpes simplex virus [Presence] in Specimen by Organism specific culture |
| 9501 | -humanpapillomavirusgenotyyppi16 |  |  | 468 | 302 | 100% | name | 100 |  |  | N[16];A[17] | NEG 93% |  |  |  |  | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection |
| 9502 | -humanpapillomavirusgenotyyppi18 |  |  | 467 | 302 | 100% | name | 100 |  |  | N[17] | NEG 98% |  |  |  |  | Human papilloma virus 18 DNA [Presence] in Specimen by NAA with probe detection |
| 9503 | -humanpapillomavirusgenotyyppimuupatogeeninenhpv |  |  | 252 | 183 | 100% | name | 100 |  |  | N[16];A[44] | NEG 82% |  |  |  |  | Human papilloma virus high risk DNA [Presence] in Specimen by NAA with probe detection |
| 9504 | -koronavirus229e,nho |  |  | 1244 | 909 | 100% | name | 100 |  |  | N[14] | NEG 100% |  |  |  |  | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection |
| 9505 | -koronavirushku1,nho |  |  | 1248 | 913 | 100% | name | 100 |  |  | N[18] | NEG 99% |  |  |  |  | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection |
| 9506 | -koronavirusnl63,nho |  |  | 1244 | 909 | 100% | name | 100 |  |  | N[13];A[6] | NEG 99% |  |  |  |  | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection |
| 9507 | -koronavirusoc34,nho |  |  | 101 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection |
| 9508 | -koronavirusoc43,nho |  |  | 1143 | 837 | 100% | name | 100 |  |  | N[14];A[18] | NEG 98% |  |  |  |  | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection |
| 9509 | -papilloomavirus(hpv),suurenriskin,dna-osoitus |  |  | 1702 | 1032 | 100% | name | 100 |  |  | N[225];A[689] | POS 40%, NEG 59% |  |  |  |  | Human papilloma virus high risk DNA [Presence] in Specimen by NAA with probe detection |
| 9510 | -papilloomavirus,muukorkeanriskintyyppi |  |  | 466 | 449 | 100% | name | 100 |  |  | A[28] | POS 11%, NEG 89% |  |  |  |  | Human papilloma virus high risk DNA [Presence] in Specimen by NAA with probe detection |
| 9511 | -papilloomavirus,muusuurenriskintyyppi,nuklei |  |  | 259 | 247 | 100% | name | 100 |  |  | A[14] | NEG 88% |  |  |  |  | Human papilloma virus high risk DNA [Presence] in Specimen by NAA with probe detection |
| 9512 | -papilloomavirus,tyyppi16 |  |  | 466 | 449 | 100% | name | 100 |  |  | A[8] | POS 3%, NEG 97% |  |  |  |  | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection |
| 9513 | -papilloomavirus,tyyppi18 |  |  | 466 | 449 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papilloma virus 18 DNA [Presence] in Specimen by NAA with probe detection |
| 9514 | -rino/enterovirus,nho |  |  | 1248 | 913 | 100% | name | 100 |  |  | N[16];A[100] | NEG 92% |  |  |  |  | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 9515 | adenovirus |  |  | 672 | 492 | 100% | name | 100 |  |  |  |  |  |  |  |  | Adenovirus [Presence] in Specimen |
| 9516 | astrivirus |  |  | 398 | 346 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | Astrovirus [Presence] in Specimen |
| 9517 | herpessimplex-virus,nhosoitus |  |  | 102 | 93 | 100% | name | 100 |  |  | A[20] | NEG 10% |  |  |  |  | Herpes simplex virus DNA [Presence] in Specimen by NAA with probe detection |
| 9518 | hpvseul |  |  | 402 | 393 | 100% | name | 100 |  |  | A[23] | POS 6%, NEG 92% |  | -Papilloomavirus, seulonta |  |  | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection |
| 9519 | hsvnho |  |  | 119 | 118 | 100% | name | 100 |  |  | A[22] | NEG 54% |  | -Herpes simplex -virus, nukleiinihappo (kval); Herpes simplex -virus, nukleiinihappo (kval) |  |  | Herpes simplex virus DNA [Presence] in Specimen by NAA with probe detection |
| 9520 | hsvpvi |  |  | 246 | 239 | 100% | name | 100 |  |  |  |  |  | -Herpes simplex -virus, pikaviljely |  |  | Herpes simplex virus [Presence] in Specimen by Shell vial culture |
| 9521 | infavirus |  |  | 1507 | 946 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Influenza virus A [Presence] in Specimen |
| 9522 | infbvirus |  |  | 1507 | 946 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Influenza virus B [Presence] in Specimen |
| 9523 | li-herpessimplex1,nukl.haponos. |  |  | 176 | 147 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 9524 | li-herpessimplex2,nukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 9525 | li-hsv1abg |  |  | 518 | 483 | 98% | name | 100 |  |  | N[12] | NEG 51%, BELOW 41% | Li-Herpes simplex -virus tyyppi 1, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Herpes simplex virus 1 IgG Ab in Cerebral spinal fluid |
| 9526 | li-hsv1nho |  |  | 1066 | 892 | 100% | name | 100 |  |  | A[6] | POS <1%, NEG 98% | Li-Herpes simplex -virus 1, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 9527 | li-hsv2abg |  |  | 524 | 491 | 100% | name | 100 |  |  | N[12] | NEG 55%, BELOW 43% | Li-Herpes simplex -virus tyyppi 2, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Herpes simplex virus 2 IgG Ab in Cerebral spinal fluid |
| 9528 | li-hsv2nho |  |  | 1034 | 905 | 100% | name | 100 |  |  |  | POS <1%, NEG 98% | Li-Herpes simplex -virus 2, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 9529 | li-hsvab |  |  | 709 | 617 | 100% | name | 100 |  |  | N[20] |  | Li-Herpes simplex -virus, vasta-aineet |  | Cerebrospinal fluid |  | Herpes simplex virus Ab in Cerebral spinal fluid |
| 9530 | li-hsvabg | eiu | eiu | 185 | 161 | 24% | name+unit+values | 0 | [1, 1, 1, 1, 2, 2, 2, 3, 5] |  |  |  | Li-Herpes simplex -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Herpes simplex virus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 9531 | li-hsvabg |  |  | 573 | 514 | 76% | name | 100 |  |  | N[9] | NEG 7%, BELOW 88% | Li-Herpes simplex -virus, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Herpes simplex virus IgG Ab [Units/volume] in Cerebral spinal fluid |
| 9532 | li-hsvabm |  |  | 1355 | 1217 | 100% | name | 100 |  |  | N[24] | NEG 97% | Li-Herpes simplex -virus, IgM-vasta-aineet |  | Cerebrospinal fluid |  | Herpes simplex virus IgM Ab [Presence] in Cerebral spinal fluid |
| 9533 | li-hsvnho |  |  | 3115 | 2775 | 100% | name | 100 |  |  | N[576];A[22] | POS 2%, NEG 94% | Li-Herpes simplex -virus, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Herpes simplex virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 9534 | norovirus |  |  | 390 | 333 | 100% | name | 100 |  |  | A[21] | POS 6%, NEG 90% |  |  |  |  | Norovirus [Presence] in Specimen |
| 9535 | p-hcvnhty |  |  | 201 | 173 | 94% | name+values | 25.87 | [1, 1, 2, 3, 3, 3, 3, 3, 3] |  | A[23] | NEG 10% |  | Hepatiitti C virus, genotyypin määritys; -Hepatiitti C -virus, genotyypitys | Plasma |  | Hepatitis C virus genotype [Identifier] in Serum or Plasma by NAA with probe detection |
| 9536 | papilloomavirus(hpv),suurenriskin,mrna-osoitus |  |  | 523 | 334 | 100% | name | 100 |  |  | A[241] |  |  |  |  |  | Human papilloma virus high risk mRNA [Presence] in Specimen by NAA with probe detection |
| 9537 | papilloomavirus,seulonta |  |  | 572 | 539 | 100% | name | 100 |  |  | A[55] | POS 10%, NEG 88% |  |  |  |  | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection |
| 9538 | papiloomavirusseulonta |  |  | 3763 | 3704 | 100% | name | 100 |  |  | A[340] | POS 9%, NEG 90% |  |  |  |  | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection |
| 9539 | parainfluenzavirus4 |  |  | 781 | 528 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 4 [Presence] in Specimen |
| 9540 | s-hcvnhty |  |  | 723 | 605 | 100% | name+values | 87.83 | [1, 1, 2, 3, 3, 3, 3, 3, 4] |  | N[29];A[133] | NEG 2% | S -Hepatiitti C virus, genotyypin määritys |  | Serum |  | Hepatitis C virus genotype [Identifier] in Serum or Plasma by NAA with probe detection |
| 9541 | s-hsv1abg | eiu | eiu | 599 | 529 | 20% | name+unit+values | 0 | [38, 65, 89, 108, 120, 130, 135, 142, 154] |  | N[114] |  | S -Herpes simplex -virus tyyppi 1, IgG-vasta-aineet |  | Serum |  | Herpes simplex virus 1 IgG Ab [Units/volume] in Serum or Plasma |
| 9542 | s-hsv1abg | index | index | 202 | 184 | 7% | name+unit+values | 0 | [0.09, 0.12, 0.17, 0.39, 1.01, 4.12, 20, 33.7, 45.4] | AF[,0.9] AM[,0.9] | N[69];H[101] |  | S -Herpes simplex -virus tyyppi 1, IgG-vasta-aineet |  | Serum |  | Herpes simplex virus 1 IgG Ab [Ratio] in Serum or Plasma |
| 9543 | s-hsv1abg |  |  | 2069 | 1779 | 69% | name+values | 86.56 | [0.1, 0.12, 0.18, 0.29, 0.86, 6.79, 24.1, 35.4, 54] |  | N[305];A[15];H[120] | POS 12%, NEG 29%, ABOVE 8%, BELOW 36% | S -Herpes simplex -virus tyyppi 1, IgG-vasta-aineet |  | Serum |  | Herpes simplex virus 1 IgG Ab [Ratio] in Serum or Plasma |
| 9544 | s-hsv2abg | eiu | eiu | 296 | 267 | 10% | name+unit+values | 0 | [34, 52, 67, 86, 102, 117, 126, 139, 152] |  | N[52] |  | S -Herpes simplex -virus tyyppi 2, IgG-vasta-aineet |  | Serum |  | Herpes simplex virus 2 IgG Ab [Units/volume] in Serum or Plasma |
| 9545 | s-hsv2abg |  |  | 2574 | 2206 | 86% | name+values | 97.2 | [0.84, 1.15, 1.67, 2.35, 3.03, 5.07, 6.91, 11.3, 84] |  | N[437];A[8];H[51] | POS 4%, NEG 36%, ABOVE 2%, BELOW 54% | S -Herpes simplex -virus tyyppi 2, IgG-vasta-aineet |  | Serum |  | Herpes simplex virus 2 IgG Ab [Ratio] in Serum or Plasma |
| 9546 | s-hsvab |  |  | 3704 | 3135 | 100% | name | 100 |  |  | N[535] | NEG <1% | S -Herpes simplex -virus, vasta-aineet |  | Serum |  | Herpes simplex virus Ab in Serum or Plasma |
| 9547 | s-hsvabg | eiu | eiu | 514 | 456 | 39% | name+unit+values | 0 | [23, 43, 58, 70, 80, 85, 90, 94, 98] |  | N[15] |  | S -Herpes simplex -virus, IgG-vasta-aineet |  | Serum |  | Herpes simplex virus IgG Ab [Units/volume] in Serum or Plasma |
| 9548 | s-hsvabg |  |  | 808 | 742 | 61% | name | 96.04 |  |  | N[33] | POS 20%, NEG 16%, ABOVE 17%, BELOW 30% | S -Herpes simplex -virus, IgG-vasta-aineet |  | Serum |  | Herpes simplex virus IgG Ab in Serum or Plasma |
| 9549 | s-hsvabm |  |  | 4002 | 3477 | 98% | name+values | 97.78 | [0.585, 0.671, 0.765, 0.84, 1.02, 1.17, 1.32, 1.58, 2.15] |  | N[514];A[48];H[50] | POS 6%, NEG 74%, ABOVE <1%, BELOW 8% | S -Herpes simplex -virus, IgM-vasta-aineet |  | Serum |  | Herpes simplex virus IgM Ab [Presence] in Serum or Plasma |

