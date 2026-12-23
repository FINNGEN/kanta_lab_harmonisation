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
Here is group 68.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1988730 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1988643 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 42868766 | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,340 |
| 37020937 | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 21492659 | Gastrointestinal pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 72,560 |
| 3965193 | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3964758 | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3965321 | Trichophyton mentagrophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 42870504 | Mycoplasma hominis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 60,580 |
| 3040684 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 721,700 |
| 706170 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 4,132,310 |
| 3965812 | Trichophyton benhamiae (yellow) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3966760 | Trichophyton verrucosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3964786 | Trichophyton violaceum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1989339 | Meningitis+Encephalitis pathogens panel - Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.985 | 0 |
| 1175392 | Giardia sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.978 | 0 |
| 649026 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.976 | 0 |
| 21493351 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.975 | 14,420 |
| 21493348 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.975 | 8,850 |
| 3966285 | Trichophyton benhamiae (Afr.) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 21493476 | Giardia lamblia DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.971 | 69,620 |
| 37020268 | Mycoplasma hominis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.969 | 5,030 |
| 37019683 | Rhinovirus+Enterovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 0 |
| 21493346 | Meningitis+Encephalitis pathogens panel - Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.967 | 0 |
| 37019628 | Gastrointestinal bacterial pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.967 | 0 |
| 649402 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.962 | 0 |
| 37021229 | Gastrointestinal viral pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 1617314 | Vibrio vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 40763598 | Giardia lamblia DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 87,490 |
| 1617136 | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 1617673 | Vibrio cholerae DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 645848 | Vibrio sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.945 | 0 |
| 1091234 | Mycoplasma hominis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 1616605 | Rhinovirus+Enterovirus A+B+C RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 36304423 | Rhinovirus+Enterovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.943 | 14,450 |
| 3025023 | Rhinovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 139,720 |
| 1091288 | Mycoplasma hominis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 3034672 | Mycoplasma hominis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.937 | 34,810 |
| 37021149 | Gastrointestinal parasitic pathogens panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 16,821,960 |
| 21493564 | Giardia lamblia 18S rRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.936 | 28,780 |
| 3031357 | Vibrio parahaemolyticus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 40764132 | Vibrio cholerae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 78,290 |
| 37020792 | Rhinovirus+Enterovirus RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 10,940 |
| 37020146 | Rhinovirus+Enterovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 21493361 | Gastrointestinal pathogens DNA and RNA panel - Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 2,480 |
| 3031852 | SARS coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 109,410 |
| 1469541 | Mycoplasma hominis DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 3029521 | Vibrio sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 78,350 |
| 3965727 | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 0 |
| 3042515 | Neisseria meningitidis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.928 | 6,820 |
| 37020464 | Mycoplasma hominis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 3964938 | Trichophyton interdigitale DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 586526 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.926 | 134,970 |
| 1091545 | Mycoplasma hominis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 3965981 | Microsporum ferrugineum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 647875 | Respiratory pathogens DNA and RNA panel - Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.925 | 0 |
| 21493469 | Vibrio cholerae DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.924 | 69,620 |
| 3966223 | Trichophyton eriotrephon DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 21493341 | Rhinovirus+Enterovirus RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.924 | 228,640 |
| 1092337 | Mycoplasma hominis DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 37021212 | Respiratory pathogens DNA and RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 3030388 | Neisseria meningitidis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 4,010 |
| 46235394 | Respiratory pathogens RNA 8 panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 3966334 | Trichophyton quinckeanum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 706175 | SARS-CoV-2 (COVID-19) N gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 10,470 |
| 37021202 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 40763620 | Respiratory pathogens DNA and RNA 12b panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 3,990 |
| 706173 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 0 |
| 3965975 | Dermatophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.916 | 127,870 |
| 723472 | SARS-related coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 37019747 | Rhinovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 3029826 | Respiratory pathogens DNA and RNA 12a panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 40,080 |
| 3966496 | Trichophyton concentricum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 3965357 | Trichophyton bullosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 3965977 | Trichophyton equinum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 21493468 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.914 | 69,620 |
| 36659876 | Respiratory viral pathogens DNA and RNA panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 706162 | Respiratory viral pathogens DNA and RNA panel - Respiratory system specimen Qualitative by NAA with probe detection | LOINC | TRUE |  | 0.911 | 15,350 |
| 1092191 | Enteric pathogen panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 3027467 | Mycoplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 43,790 |
| 36660039 | Respiratory pathogens DNA and RNA panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 21492668 | Gastrointestinal pathogens identified in Stool by NAA with probe detection | LOINC | TRUE |  | 0.905 | 0 |
| 21491816 | Respiratory pathogens DNA and RNA panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.905 | 1,550 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 1002168 | Neisseria meningitidis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.903 | 0 |
| 1470026 | Neisseria meningitidis DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 3016881 | Enterovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.897 | 28,480 |
| 1092029 | Giardia lamblia DNA [Presence] in Stool | LOINC | TRUE |  | 0.897 | 0 |
| 1988899 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 37019786 | Giardia sp DNA [Presence] in Duodenal fluid by NAA with probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 40763579 | Parechovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 1259748 | Fungal pathogens panel - Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 37021437 | Respiratory pathogens DNA and RNA panel - Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 1617620 | Staphylococcus aureus DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 37020949 | Neisseria meningitidis DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 3041258 | Parechovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 1617148 | Escherichia coli DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 1988894 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 1091245 | Enteric bacteria panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 42868767 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.886 | 80,210 |
| 36203226 | Neisseria meningitidis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.885 | 18,730 |
| 3001391 | Mycobacterium sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 1988744 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.883 | 0 |
| 44817210 | Neisseria meningitidis serogroup C DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 1259863 | Entamoeba hartmanni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 1002451 | Enterovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 3027858 | Mycobacterium tuberculosis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.881 | 1,540 |
| 1616993 | Bacteroides fragilis DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 37020300 | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 36303484 | Enterovirus G RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 1259851 | Entamoeba coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 40766195 | Brucella sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 3031996 | Naegleria fowleri DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 1989596 | Streptococcus pyogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 36305771 | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.874 | 3,220 |
| 1617258 | Pseudomonas aeruginosa DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.874 | 0 |
| 42869862 | Sapovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.874 | 87,490 |
| 40759867 | Norovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.872 | 4,160 |
| 1616482 | Peptostreptococcus anaerobius DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.871 | 0 |
| 36303358 | Gastrointestinal pathogens identified in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.871 | 0 |
| 1616599 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.870 | 0 |
| 36305767 | Norovirus genogroups I and II RNA panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 1617029 | Streptococcus sp DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 3044874 | Borrelia burgdorferi DNA [Presence] in Synovial fluid by NAA with probe detection | LOINC | TRUE |  | 0.867 | 0 |
| 42868763 | Blastocystis hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.866 | 0 |
| 1092116 | Bacteria DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.866 | 0 |
| 3965492 | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.865 | 0 |
| 21493352 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.865 | 14,420 |
| 1091951 | Staphylococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.864 | 0 |
| 1616471 | Proteus sp DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.863 | 0 |
| 1092353 | Enteric parasite panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 21493350 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.860 | 14,420 |
| 645166 | Meningitis+Encephalitis pathogens [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | FALSE |  | 0.860 | 0 |
| 3966081 | Proteus vulgaris DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.860 | 0 |
| 36305477 | Microsporidia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.858 | 0 |
| 1616546 | Streptococcus agalactiae DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.856 | 0 |
| 21493475 | Entamoeba histolytica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.856 | 69,620 |
| 1617213 | Serratia marcescens DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.856 | 0 |
| 3965391 | Trichophyton erinacei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.852 | 0 |
| 21493353 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.849 | 14,420 |
| 648982 | Meningitis+Encephalitis pathogens [Identifier] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | FALSE |  | 0.849 | 0 |
| 1176198 | Influenza virus types A and B panel - Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.836 | 0 |
| 37020460 | Herpes simplex virus 1 and 2 DNA panel - Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.808 | 0 |
| 1175825 | Sexually transmitted pathogens panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.806 | 7,900 |
| 1176256 | Atypical pneumonia pathogens panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.805 | 0 |
| 1469686 | Infectious pathogens panel - Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.799 | 0 |
| 36659934 | Herpes simplex virus 1 and 2 DNA panel - Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.795 | 0 |
| 37019978 | Herpes simplex virus 1 and 2 and Varicella zoster virus DNA panel - Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.792 | 0 |
| 46235796 | Respiratory pathogens DNA and RNA 4 panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.786 | 0 |
| 1091671 | Poxvirus DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.781 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3075 | -maudnho |  |  | 583 | 507 | 100% | name | 100 |  |  | N[83] | NEG 98% |  |  |  |  | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection |
| 3076 | -mcannho |  |  | 583 | 507 | 100% | name | 100 |  |  | N[83] | NEG 98% |  |  |  |  | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection |
| 3077 | -micanho |  |  | 498 | 485 | 100% | name | 100 |  |  | N[7] |  |  |  |  |  | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection |
| 3078 | -myhonho |  |  | 496 | 386 | 100% | name | 100 |  |  | N[12];A[13] | POS 11%, NEG 76% |  |  |  |  | Mycoplasma hominis DNA [Presence] in Specimen by NAA with probe detection |
| 3079 | -ncovnhj |  |  | 168 | 164 | 100% | name | 100 |  |  | N[148] |  |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 3080 | -ncovnho |  |  | 12235 | 7551 | 100% | name | 100 |  |  | N[245];A[212] | POS 4%, NEG 44% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 3081 | -nivenho |  |  | 138 | 127 | 100% | name | 100 |  |  | N[16];A[31] |  |  |  |  |  | Bacteria DNA [Presence] in Synovial fluid by NAA with probe detection |
| 3082 | -piconh0 |  |  | 1477 | 802 | 100% | name | 100 |  |  | N[6] | POS 13%, NEG 86% |  |  |  |  | Picornavirus RNA [Presence] in Specimen by NAA with probe detection |
| 3083 | -rcomnho |  |  | 3844 | 2891 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory viral pathogens panel - Specimen by NAA with probe detection |
| 3084 | -riennho |  |  | 818 | 610 | 100% | name | 100 |  |  | N[10];A[29] | NEG 92% |  |  |  |  | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 3085 | -rievnho |  |  | 2192 | 1714 | 100% | name | 100 |  |  | N[350];A[172] | POS 8%, NEG 90% |  |  |  |  | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 3086 | -rmiknho |  |  | 1328 | 939 | 100% | name | 100 |  |  | N[12] | POS <1%, NEG 5% |  |  |  |  | Respiratory pathogens panel - Specimen by NAA with probe detection |
| 3087 | -rvirnho |  |  | 8825 | 5718 | 100% | name | 100 |  |  | N[149];A[22] | NEG <1% |  |  |  |  | Respiratory viral pathogens panel - Specimen by NAA with probe detection |
| 3088 | -tbennho |  |  | 583 | 507 | 100% | name | 100 |  |  | N[83] | NEG 98% |  |  |  |  | Trichophyton benhamiae DNA [Presence] in Specimen by NAA with probe detection |
| 3089 | -tmennho |  |  | 558 | 487 | 100% | name | 100 |  |  | N[76] | NEG 98% |  |  |  |  | Trichophyton mentagrophytes DNA [Presence] in Specimen by NAA with probe detection |
| 3090 | -ttonnho |  |  | 561 | 487 | 100% | name | 100 |  |  | N[61] | NEG 98% |  |  |  |  | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection |
| 3091 | -tvernho |  |  | 583 | 507 | 100% | name | 100 |  |  | N[83] | NEG 98% |  |  |  |  | Trichophyton verrucosum DNA [Presence] in Specimen by NAA with probe detection |
| 3092 | -tvionho |  |  | 583 | 507 | 100% | name | 100 |  |  | N[83] | NEG 98% |  |  |  |  | Trichophyton violaceum DNA [Presence] in Specimen by NAA with probe detection |
| 3093 | -zoonnho |  |  | 1616 | 1514 | 100% | name | 100 |  |  | N[631];A[20] | POS 13%, NEG 85% |  |  |  |  | Zoonotic pathogens panel - Specimen by NAA with probe detection |
| 3094 | f-dienho |  |  | 246 | 222 | 100% | name | 100 |  |  |  | NEG 85% |  |  | Feces |  | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection |
| 3095 | f-diennho |  |  | 1880 | 1526 | 100% | name | 100 |  |  | N[29];A[96] | POS 10%, NEG 82% |  |  | Feces |  | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection |
| 3096 | f-difrnho |  |  | 431 | 371 | 100% | name | 100 |  |  | N[14];A[23];AA[13] | POS 12%, NEG 85% |  |  | Feces |  | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection |
| 3097 | f-giarnho |  |  | 4304 | 3484 | 100% | name | 100 |  |  | N[112];A[15] | POS <1%, NEG 95% |  |  | Feces |  | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection |
| 3098 | f-mikrnho |  |  | 596 | 483 | 100% | name | 100 |  |  |  | NEG 2% |  |  | Feces |  | Gastrointestinal pathogens panel - Stool by NAA with probe detection |
| 3099 | f-vibrnho |  |  | 1293 | 1056 | 100% | name | 100 |  |  | N[110] | NEG 97% |  |  | Feces |  | Vibrio sp DNA [Presence] in Stool by NAA with probe detection |
| 3100 | f-virnho |  |  | 4753 | 3483 | 100% | name | 100 |  |  | N[49];A[189] | POS 2%, NEG 15% |  |  | Feces |  | Gastrointestinal viruses panel - Stool by NAA with probe detection |
| 3101 | li-eck1nho |  |  | 229 | 215 | 100% | name | 100 |  |  |  | NEG 95% |  |  | Cerebrospinal fluid |  | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 3102 | li-ecolnho |  |  | 614 | 519 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Escherichia coli DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 3103 | li-mennho |  |  | 155 | 138 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Meningitis and encephalitis pathogens panel - Cerebral spinal fluid by NAA with probe detection |
| 3104 | li-mibnho |  |  | 647 | 469 | 100% | name | 100 |  |  | A[10] |  |  |  | Cerebrospinal fluid |  | Bacteria DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 3105 | li-mikrnho |  |  | 269 | 253 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Meningitis and encephalitis pathogens panel - Cerebral spinal fluid by NAA with probe detection |
| 3106 | li-mikrobinho |  |  | 176 | 147 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Meningitis and encephalitis pathogens panel - Cerebral spinal fluid by NAA with probe detection |
| 3107 | li-nmennho |  |  | 685 | 585 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 3108 | myhonho |  |  | 192 | 175 | 100% | name | 100 |  |  | A[8] | NEG 91% |  |  |  |  | Mycoplasma hominis DNA [Presence] in Specimen by NAA with probe detection |
| 3109 | resvirnho |  |  | 3262 | 1634 | 100% | name | 100 |  |  | A[590] |  |  |  |  |  | Respiratory viral pathogens panel - Specimen by NAA with probe detection |
| 3110 | rin/entnho |  |  | 537 | 438 | 100% | name | 100 |  |  | A[9] | NEG 90% |  |  |  |  | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 3111 | rinoentero |  |  | 619 | 441 | 100% | name | 100 |  |  |  | POS 6%, NEG 94% |  |  |  |  | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 3112 | vibrnho |  |  | 7901 | 5585 | 100% | name | 100 |  |  | N[248] | POS <1%, NEG 99% |  |  |  |  | Vibrio sp DNA [Presence] in Specimen by NAA with probe detection |

