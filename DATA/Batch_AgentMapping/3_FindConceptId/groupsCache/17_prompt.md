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
Here is group 17.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3023596 | Amphetamines [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 8,191,070 |
| 3011402 | Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 246,110 |
| 3007682 | Benzodiazepines [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 22,087,550 |
| 3010503 | CD19 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 1.000 | 208,520 |
| 3016228 | CD19 cells/cells in Blood | LOINC | TRUE | % | 1.000 | 204,270 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 5,203,540 |
| 3013023 | Jo-1 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 100,380 |
| 40759850 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 8,580 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 6,580,830 |
| 3002148 | Methylenedioxymethamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 113,560 |
| 3015066 | Potassium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 4,900 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 1.000 | 5,800 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 5,770 |
| 4147583 | Specific gravity of urine | SNOMED | TRUE |  | 1.000 | 0 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 3013542 | traMADol [Presence] in Urine by Screen method | LOINC | TRUE |  | 1.000 | 223,770 |
| 3045238 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.973 | 1,540 |
| 3000144 | Amphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.972 | 3,980,010 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.972 | 3,649,880 |
| 3034662 | Methadone+Metabolite [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.958 | 7,670 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.956 | 2,410 |
| 40762905 | Methylenedioxyethylamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.953 | 9,980 |
| 3018576 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.948 | 14,630 |
| 3035048 | Amphetamines [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.945 | 0 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.944 | 52,460 |
| 3004603 | Methylenedioxyamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.941 | 13,250 |
| 46234777 | Amphetamine+Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.940 | 0 |
| 3006250 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.939 | 0 |
| 21492216 | traMADol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.938 | 21,860 |
| 3039691 | Amphetamines [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.934 | 24,500 |
| 3028841 | Benzodiazepine metabolites [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.933 | 317,090 |
| 1175868 | Methamphetamine+Methylenedioxymethamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.931 | 0 |
| 3009272 | traMADol [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.930 | 728,920 |
| 3045284 | traMADol [Presence] in Urine | LOINC | TRUE |  | 0.930 | 23,580 |
| 42529053 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.929 | 0 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.928 | 17,080 |
| 1001641 | Benzodiazepines panel [Presence] - Urine by Screen method | LOINC | TRUE |  | 0.928 | 0 |
| 21492418 | Benzodiazepines [Presence] in Body fluid by Screen method | LOINC | TRUE |  | 0.928 | 0 |
| 36304682 | CD19+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.922 | 0 |
| 3011672 | Amphetamines [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.921 | 33,090 |
| 43055031 | Methadone [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.920 | 31,380 |
| 36304345 | CD19+21- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.920 | 0 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 21491449 | Amphetamine [Presence] in Body fluid by Screen method | LOINC | TRUE |  | 0.919 | 0 |
| 3017916 | Jo-1 extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.918 | 27,120 |
| 40766262 | Jo-1 extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.918 | 0 |
| 1092118 | CD19 cells/Lymphocytes in Blood | LOINC | TRUE | % | 0.917 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.917 | 0 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 1,380 |
| 1001608 | traMADol [Presence] in Meconium by Screen method | LOINC | TRUE |  | 0.915 | 2,330 |
| 44786767 | traMADol [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.915 | 44,600 |
| 647285 | Jo-1 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 3014505 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.914 | 1,220 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.913 | 0 |
| 43533390 | Methadone [Mass/volume] in Urine by Screen method | LOINC | TRUE | ug/L | 0.913 | 45,780 |
| 40762240 | CD19+CD38+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.913 | 0 |
| 3051596 | Benzodiazepines [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.912 | 80,740 |
| 40763489 | CD19+CD103+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.912 | 0 |
| 40762236 | CD19+CD38+ cells/cells in Blood | LOINC | TRUE | % | 0.912 | 0 |
| 3022551 | Methylenedioxymethamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.911 | 157,010 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.911 | 0 |
| 3020993 | Methylenedioxymethamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.909 | 113,380 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 2,160 |
| 36303696 | CD19+CD27+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.908 | 0 |
| 3000599 | CD19+CD23+ cells/cells in Blood | LOINC | TRUE | % | 0.907 | 0 |
| 3025815 | CD19 cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.907 | 187,610 |
| 3040665 | CD19+CD103+ cells/cells in Blood | LOINC | TRUE | % | 0.907 | 0 |
| 3032259 | Cocaine+Benzoylecgonine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.906 | 317,120 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.906 | 3,940 |
| 3034793 | CD19 cells [#/volume] in Bone marrow | LOINC | TRUE | 10*6/L | 0.905 | 0 |
| 42868622 | Benzodiazepines [Mass/volume] in Urine by Screen method | LOINC | TRUE | ug/L | 0.904 | 53,360 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.904 | 252,300 |
| 3013368 | CD19 cells/cells in Body fluid | LOINC | TRUE | % | 0.904 | 6,220 |
| 40762766 | Methadone [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.903 | 19,450 |
| 3004929 | Amphetamines [Presence] in Stool by Screen method | LOINC | TRUE |  | 0.902 | 0 |
| 3010226 | CD19+Kappa+ cells/cells in Blood | LOINC | TRUE | % | 0.902 | 7,310 |
| 21492212 | Methcathinone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.902 | 2,060 |
| 3029929 | CD19+CD43+ cells/cells in Blood | LOINC | TRUE | % | 0.901 | 0 |
| 3035732 | Benzodiazepines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.901 | 645,360 |
| 36305810 | CD19+CD27+IgD+IgM+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 3011065 | CD19+Lambda+ cells/cells in Blood | LOINC | TRUE | % | 0.900 | 7,240 |
| 36303232 | CD19+CD38+IgM- cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.899 | 0 |
| 42868623 | Benzodiazepines [Presence] in Urine by Screen method >200 ng/mL | LOINC | TRUE |  | 0.899 | 170,000 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 3017655 | Dimetamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.898 | 0 |
| 3014028 | Methamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.898 | 155,360 |
| 3000764 | Benzodiazepines [Presence] in Urine | LOINC | TRUE |  | 0.898 | 3,467,410 |
| 3965594 | SARS-CoV-2 Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.898 | 0 |
| 3026225 | Cocaine [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.896 | 21,210 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.896 | 0 |
| 3002824 | MethylePHEDrine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.895 | 0 |
| 42868624 | Benzodiazepines [Presence] in Urine by Screen method >300 ng/mL | LOINC | TRUE |  | 0.895 | 223,320 |
| 36303765 | Methylenedioxymethamphetamine [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.893 | 31,640 |
| 42868627 | Methadone [Presence] in Urine by Screen method >300 ng/mL | LOINC | TRUE |  | 0.892 | 214,870 |
| 3013830 | Methadone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.891 | 770,660 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 0.889 | 14,571,980 |
| 43533391 | Methadone [Presence] in Urine by Screen method >150 ng/mL | LOINC | TRUE |  | 0.888 | 0 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 0.887 | 9,729,720 |
| 21492215 | traMADol [Presence] in Blood by Confirmatory method | LOINC | TRUE |  | 0.887 | 2,480 |
| 3011418 | Salmonella paratyphi B O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.886 | 0 |
| 3035722 | Cocaine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.885 | 617,240 |
| 43533712 | Methylenedioxypyrovalerone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.885 | 4,380 |
| 3010648 | Cocaethylene [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.882 | 0 |
| 1175660 | Methamphetamine+Methylenedioxymethamphetamine [Presence] in Body fluid by Screen method | LOINC | TRUE |  | 0.878 | 0 |
| 3000307 | PM-SCL extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.876 | 8,210 |
| 1260020 | traMADol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.874 | 0 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.873 | 410,617,930 |
| 40759093 | Phosphate [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.872 | 0 |
| 3036071 | Salmonella sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.872 | 0 |
| 3004652 | Salmonella typhi O D Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.871 | 0 |
| 3044607 | Salmonella paratyphi C O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.870 | 0 |
| 40763881 | PM-SCL-100 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.870 | 8,040 |
| 3020512 | Cocaine [Presence] in Unknown substance by Screen method | LOINC | TRUE |  | 0.869 | 0 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.868 | 16,821,960 |
| 1616432 | traMADol [Presence] in Cord tissue by Screen method | LOINC | TRUE |  | 0.867 | 2,130 |
| 3003810 | PM-SCL extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.865 | 2,040 |
| 3014798 | Benzoylecgonine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.865 | 5,713,170 |
| 645740 | traMADol [Measurement] in Urine | LOINC | FALSE |  | 0.864 | 0 |
| 36661377 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by Sequencing | LOINC | TRUE |  | 0.864 | 101,230 |
| 3042303 | Cocaine [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.864 | 62,700 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.863 | 421,865,550 |
| 3023334 | Salmonella sp Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.862 | 0 |
| 40757500 | Chloride [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.862 | 6,590 |
| 1617495 | Sodium [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 1617300 | Sodium [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | mmol/L | 0.858 | 0 |
| 3045480 | Salmonella paratyphi C H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.858 | 0 |
| 3019444 | Salmonella typhimurium Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.856 | 0 |
| 40762241 | Calcium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.856 | 0 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.856 | 0 |
| 586526 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.855 | 134,970 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.855 | 0 |
| 3004595 | Liver cytosol Ab [Presence] in Serum | LOINC | TRUE |  | 0.854 | 0 |
| 3032091 | Cocaine [Presence] in Hair by Screen method | LOINC | TRUE |  | 0.854 | 0 |
| 3033385 | SARS coronavirus [Presence] in Specimen | LOINC | TRUE |  | 0.854 | 15,930 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.853 | 127,870 |
| 3044621 | Salmonella typhi O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.853 | 0 |
| 1092287 | PM-SCL-100 Ab [Units/volume] in Serum | LOINC | TRUE | [iU]/L | 0.852 | 0 |
| 3030938 | Salmonella paratyphi A O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.851 | 0 |
| 36031213 | SARS-CoV-2 (COVID-19) S gene [Presence] in Respiratory system specimen by Sequencing | LOINC | TRUE |  | 0.850 | 0 |
| 3035717 | Potassium [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.849 | 0 |
| 3002190 | Sodium [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.849 | 0 |
| 40759058 | Magnesium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.849 | 0 |
| 3021820 | Salmonella paratyphi B H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.848 | 0 |
| 723476 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.848 | 321,360 |
| 1616723 | Sodium [Moles/volume] in Dialysis fluid --4 hour specimen | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.847 | 35,200 |
| 3045198 | Salmonella typhimurium H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.845 | 0 |
| 3033443 | Salmonella paratyphi B O Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.844 | 0 |
| 723465 | SARS-CoV-2 (COVID-19) S gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.840 | 0 |
| 3028857 | Salmonella paratyphi C O Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.838 | 0 |
| 36661375 | Influenza virus A and B and SARS-CoV-2 (COVID-19) identified in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.837 | 0 |
| 36661369 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.836 | 0 |
| 37170701 | Pm-1 (polymyositis-scleroderma) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.836 | 0 |
| 3051709 | JAK3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.835 | 0 |
| 3041679 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.835 | 0 |
| 3010645 | SCL-70 extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.835 | 372,910 |
| 40759840 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.834 | 0 |
| 3043892 | Salmonella typhi O D Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.834 | 0 |
| 40757626 | Glucose [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.834 | 0 |
| 3965405 | PM-SCL-100 extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.834 | 0 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.834 | 3,040,140 |
| 3048870 | JAK2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.832 | 82,490 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.832 | 8,090 |
| 1617634 | SARS-CoV-2 (COVID-19) Ab [Presence] in Saliva (oral fluid) by Rapid immunoassay | LOINC | TRUE |  | 0.830 | 0 |
| 40758430 | JAK2 gene exon 13 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.830 | 11,900 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.828 | 0 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.826 | 13,580 |
| 715272 | SARS-CoV-2 (COVID-19) N gene [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.825 | 38,660 |
| 40758429 | JAK2 gene exon 12 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.825 | 21,690 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.825 | 109,190 |
| 3037978 | Salmonella typhimurium Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.824 | 0 |
| 3034076 | Specific gravity of 24 hour Urine | LOINC | TRUE |  | 0.823 | 8,130 |
| 21494670 | JAK2 gene exon 14 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.823 | 0 |
| 35609595 | Urine specific gravity | SNOMED | TRUE |  | 0.820 | 0 |
| 43055558 | PM-SCL-75 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.819 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.819 | 0 |
| 3020458 | Soluble liver Ab [Presence] in Serum | LOINC | TRUE |  | 0.819 | 0 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.819 | 3,768,370 |
| 3029064 | Salmonella paratyphi C H Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.817 | 0 |
| 40760858 | Liver cytosol Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.816 | 0 |
| 1002415 | Sodium [Moles/volume] in Serum or Plasma --2 hours post dose vasopressin | LOINC | TRUE | mmol/L | 0.816 | 0 |
| 3039815 | Urea [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.816 | 0 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.816 | 0 |
| 646665 | PM-SCL extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.815 | 0 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 3052524 | SCL-70 extractable nuclear IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.814 | 69,650 |
| 3038346 | JAK2 gene.p.Val617Phe mutant/Normal in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.812 | 9,670 |
| 36304411 | PM-SCL-100 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.811 | 3,060 |
| 3025245 | SCL-70 extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.810 | 175,860 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.804 | 0 |
| 3046498 | JAK2 gene p.Val617Phe [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.802 | 57,540 |
| 40766152 | JAK2 gene exon 12 mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.801 | 4,100 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.801 | 125,016,930 |
| 4175470 | Specific gravity | SNOMED | TRUE |  | 0.801 | 108,390 |
| 3042156 | PTPN11 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.799 | 0 |
| 3002708 | Liver kidney microsomal 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.798 | 7,800 |
| 40759838 | Liver cytosol Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.797 | 0 |
| 3009731 | Liver kidney microsomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.797 | 190,160 |
| 42529059 | PM-SCL-100 IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.796 | 0 |
| 3021478 | WT1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.792 | 0 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.791 | 27,120 |
| 3005386 | K Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.791 | 2,180 |
| 3010350 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.789 | 29,030 |
| 3041131 | U1 small nuclear ribonucleoprotein 70kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.787 | 0 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.786 | 0 |
| 3044715 | Alkaline phosphatase.liver [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.781 | 0 |
| 3032249 | Soluble liver Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.777 | 0 |
| 645820 | Liver cytosol Ab [Measurement] in Serum | LOINC | FALSE |  | 0.777 | 0 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.775 | 130,388,900 |
| 3046619 | Specific gravity of Specimen | LOINC | TRUE |  | 0.771 | 396,160 |
| 3022761 | Ku Ab [Presence] in Serum | LOINC | TRUE |  | 0.769 | 30,750 |
| 3011628 | Adrenal Ab [Presence] in Serum | LOINC | TRUE |  | 0.769 | 1,930 |
| 3031757 | Liver cytosol Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.768 | 0 |
| 40768023 | Ku Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.768 | 2,160 |
| 3966341 | Kx Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.768 | 0 |
| 3037850 | Specific gravity of Body fluid | LOINC | TRUE |  | 0.763 | 217,740 |
| 3018359 | Ovary Ab [Presence] in Serum | LOINC | TRUE |  | 0.758 | 0 |
| 3965285 | Dr^a Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.757 | 0 |
| 3016608 | B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.753 | 0 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.738 | 4,910 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.736 | 83,500 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 761 | -inabcv19 |  |  | 803 | 592 | 100% | name | 100 |  |  |  |  |  |  |  |  | Influenza virus A and B and SARS-CoV-2 (COVID-19) panel - Respiratory specimen |
| 762 | -jo-1 |  |  | 819 | 714 | 100% | name | 100 |  |  | A[17] | NEG 97% |  |  |  |  | Jo-1 extractable nuclear Ab [Presence] in Serum |
| 763 | -paksucv19 |  |  | 675 | 582 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) [Presence] in Respiratory specimen |
| 764 | -pmscl10 |  |  | 194 | 176 | 100% | name | 100 |  |  |  |  |  |  |  |  | PM-Scl 100kD Ab [Presence] in Serum |
| 765 | -pmscl75 |  |  | 271 | 240 | 100% | name | 100 |  |  |  |  |  |  |  |  | PM-Scl 75kD Ab [Presence] in Serum |
| 766 | -poccv19 |  |  | 10089 | 7106 | 100% | name | 100 |  |  | N[6323];A[200] | POS 2%, NEG 97% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory specimen by Rapid immunoassay |
| 767 | -rajcv19 |  |  | 1207 | 846 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | SARS-CoV-2 (COVID-19) [Presence] in Respiratory specimen |
| 768 | 12510 | umol/l | umol/l | 161 | 120 | 37% | name+unit+values | 0 | [0.05, 0.08, 0.13, 0.18, 0.29, 0.39, 0.53, 0.9, 1.4] |  | A[78] |  |  |  |  |  |  |
| 769 | 12510 |  |  | 279 | 174 | 63% | name | 100 |  |  |  |  |  |  |  |  |  |
| 770 | amp300 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Amphetamines [Presence] in Urine by Screen method |
| 771 | b-b-cd19 | e6/l | e6/l | 931 | 587 | 20% | name+unit+values | 0 | [11, 31, 55, 88, 120, 154, 201, 263, 394] | AF[80,616] AM[80,616] MM[80,616] | A[398] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 772 | b-b-cd19 | e9/l | e9/l | 3236 | 1402 | 68% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.06, 0.12, 0.2, 0.3, 0.47] |  | N[722];A[743];L[539];H[23] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 773 | b-b-cd19 |  |  | 572 | 312 | 12% | name | 89.51 |  | AF[80,616] AM[80,616] | N[8];A[377] | BELOW 52% |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 774 | b-cd19 | e6/l | e6/l | 3907 | 1263 | 55% | name+unit+values | 0 | [0, 2, 17, 43, 73, 112, 164, 233, 363] | AF[90,660] AM[90,660] | A[2228] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 775 | b-cd19 | e9/l | e9/l | 3034 | 1466 | 43% | name+unit+values | 0.56 | [0, 0, 0.01, 0.03, 0.06, 0.09, 0.14, 0.2, 0.31] | AF[0.09,0.51] AM[0.09,0.51] MF[0.09,0.51] MM[0.09,0.51] | N[87];A[1733];L[52] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 776 | b-cd19 |  |  | 191 | 160 | 3% | name | 72.25 |  | AF[0.09,0.51] AM[0.09,0.51] | A[33] |  |  |  | Blood |  | CD19 cells [#/volume] in Blood |
| 777 | bzd300 |  |  | 506 | 22 | 100% | name | 100 |  |  |  | POS 10%, NEG 90% |  |  |  |  | Benzodiazepines [Presence] in Urine by Screen method |
| 778 | coc300 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cocaine [Presence] in Urine by Screen method |
| 779 | jak1 |  |  | 117 | 64 | 100% | name | 100 |  |  |  |  |  |  |  |  | JAK1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method |
| 780 | jo-1 |  |  | 1509 | 1322 | 98% | name | 100 |  |  | N[26];A[7] | POS 1%, NEG 85%, BELOW 4% |  | Fonokardiografia, suppea |  |  | Jo-1 extractable nuclear Ab [Presence] in Serum |
| 781 | jo-1-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoblot |
| 782 | jäku |  |  | 849 | 836 | 100% | name | 100 |  |  | N[680] |  |  |  |  |  |  |
| 783 | ly-b-cd19 | % | % | 1523 | 756 | 60% | name+unit+values | 0 | [0, 0, 1, 3, 6, 8, 10, 13, 19] | AF[5,22] AM[5,22] MM[5,22] | A[799];L[23] |  |  |  | Lymphocyte |  | CD19 cells/100 cells in Blood |
| 784 | ly-b-cd19 |  |  | 1000 | 508 | 40% | name | 99.3 |  | AF[5,22] AM[5,22] | N[190];A[399] | BELOW 34% |  |  | Lymphocyte |  | CD19 cells/100 cells in Blood |
| 785 | ly-cd19 | % | % | 3462 | 1701 | 97% | name+unit+values | 0.49 | [0, 0, 1, 3, 6, 8, 11, 14, 20] | AF[6,25] AM[6,25] MM[6,25] | A[1929] |  |  |  | Lymphocyte |  | CD19 cells/100 cells in Blood |
| 786 | ly-cd19 |  |  | 107 | 94 | 3% | name | 91.59 |  | AF[6,25] AM[6,25] |  |  |  |  | Lymphocyte |  | CD19 cells/100 cells in Blood |
| 787 | met300 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Methamphetamine [Presence] in Urine by Screen method |
| 788 | mtd300 |  |  | 507 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Methadone [Presence] in Urine by Screen method |
| 789 | np-pikcv19 |  |  | 4239 | 3248 | 100% | name | 100 |  |  | A[91] | POS 1%, NEG 90% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Nasopharynx by Rapid immunoassay |
| 790 | p-ked. | mmol/l | mmol/l | 346 | 12 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma --pre dialysis |
| 791 | p-kjd. | mmol/l | mmol/l | 160 | 9 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma --post dialysis |
| 792 | p-naed. | mmol/l | mmol/l | 308 | 11 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma --pre dialysis |
| 793 | p-najd. | mmol/l | mmol/l | 154 | 8 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma --post dialysis |
| 794 | p-nkäs10 |  |  | 804 | 490 | 100% | name | 100 |  |  | N[205] |  |  |  | Plasma |  |  |
| 795 | pm-sc1100 |  |  | 376 | 361 | 100% | name | 100 |  |  |  | NEG 67% |  |  |  |  | PM-Scl 100kD Ab [Presence] in Serum |
| 796 | pm-sc175 |  |  | 376 | 361 | 100% | name | 100 |  |  |  | NEG 66% |  |  |  |  | PM-Scl 75kD Ab [Presence] in Serum |
| 797 | pm-scl100 |  |  | 2199 | 1857 | 100% | name | 100 |  |  | N[53];A[13] | POS 2%, NEG 97% |  |  |  |  | PM-Scl 100kD Ab [Presence] in Serum |
| 798 | pm-scl75 |  |  | 2197 | 1857 | 100% | name | 100 |  |  | N[52];A[13] | POS 3%, NEG 96% |  |  |  |  | PM-Scl 75kD Ab [Presence] in Serum |
| 799 | rajcv19 |  |  | 409 | 329 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) [Presence] in Respiratory specimen |
| 800 | s-kid10 |  |  | 729 | 413 | 100% | name | 100 |  |  | N[8] |  |  |  | Serum |  | Kidney Ab [Presence] in Serum |
| 801 | s-liv2x10 |  |  | 1269 | 580 | 100% | name | 100 |  |  | N[20] |  |  |  | Serum |  | Liver Ab [Presence] in Serum |
| 802 | s-o4.5.12 |  |  | 1135 | 1070 | 95% | name | 99.38 |  | AF[,160] AM[,160] | N[191] | BELOW 83% |  |  | Serum |  | Salmonella sp group B O Ab [Titer] in Serum by Agglutination |
| 803 | s-pm-scl | u/ml | u/ml | 166 | 161 | 56% | name+unit+values | 0 | [1, 1, 1, 1, 1, 1, 2, 2, 3] | AF[,7] AM[,7] | A[6] |  |  |  | Serum |  | PM-Scl Ab [Units/volume] in Serum |
| 804 | s-pm-scl |  |  | 129 | 126 | 44% | name | 100 |  |  |  |  |  |  | Serum |  | PM-Scl Ab [Units/volume] in Serum |
| 805 | s-pm100-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | NEG 97% |  |  | Serum | Qualitative test (also semi-quantitative) | PM-Scl 100kD Ab [Presence] in Serum |
| 806 | s-w-o6.7 |  |  | 981 | 921 | 93% | name | 98.47 |  | AF[,160] AM[,160] | N[195] | BELOW 97% |  |  | Serum |  | Salmonella sp group C1 O Ab [Titer] in Serum by Agglutination |
| 807 | s-w-o9.12 | titre | titre | 172 | 153 | 16% | name+unit+values | 0 | [80, 80, 80, 160, 160, 160, 160, 160, 320] | AF[,160] | N[20];A[20];H[9] |  |  |  | Serum |  | Salmonella sp group D O Ab [Titer] in Serum by Agglutination |
| 808 | s-w-o9.12 |  |  | 886 | 843 | 84% | name | 97.18 |  | AF[,160] AM[,160] | N[178] | BELOW 96% |  |  | Serum |  | Salmonella sp group D O Ab [Titer] in Serum by Agglutination |
| 809 | tml100 |  |  | 507 | 22 | 100% | name | 100 |  |  |  | POS 2%, NEG 98% |  |  |  |  | Tramadol [Presence] in Urine by Screen method |
| 810 | u-om.p. |  |  | 864 | 435 | 100% | name+values | 9.72 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  | ABOVE 2%, BELOW <1% |  |  | Urine |  | Specific gravity of Urine |
| 811 | u-om.p.-o |  |  | 4377 | 3367 | 100% | name+values | 95.8 | [1.01, 1.01, 1.01, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  | N[60] |  |  |  | Urine | Qualitative test (also semi-quantitative) | Specific gravity of Urine by Test strip |
| 812 | xtc/mdm500 |  |  | 495 | 22 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Methylenedioxymethamphetamine [Presence] in Urine by Screen method |

