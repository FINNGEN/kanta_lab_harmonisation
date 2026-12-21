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
Here is group 130.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3011912 | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 42,660 |
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 262,177,290 |
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 487,440 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 1.000 | 13,290 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 267,035,210 |
| 4101715 | General health panel | SNOMED | TRUE |  | 1.000 | 61,285,320 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 3020148 | Glutamate decarboxylase 65 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 187,330 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 276,690,310 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3003557 | Cat dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 90,660 |
| 3028348 | Apolipoprotein A-I/Apolipoprotein B [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.968 | 15,930 |
| 40759660 | Glutamate decarboxylase 65 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 62,960 |
| 3011371 | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.961 | 565,760 |
| 3023884 | Cholesterol in HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.960 | 5,105,590 |
| 40761552 | Glutamate decarboxylase 65 Ab [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.953 | 0 |
| 3026156 | Glutamate decarboxylase 65 Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.950 | 8,160 |
| 3050361 | Neisseria gonorrhoeae DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 50,650 |
| 649563 | Glutamate decarboxylase 65 Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.947 | 0 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.941 | 71,900 |
| 42868674 | Cholesterol in HDL/Cholesterol.total [Molar ratio] in Serum or Plasma | LOINC | TRUE | /10*3 | 0.941 | 0 |
| 645430 | Glutamate decarboxylase 65 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.935 | 0 |
| 3023465 | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.933 | 2,355,980 |
| 36660332 | Glutamate decarboxylase 65 Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.932 | 0 |
| 40765808 | Cat dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.930 | 0 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.926 | 1,803,510 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.925 | 83,690 |
| 40759331 | Cat dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.925 | 0 |
| 3021302 | Basophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.924 | 1,744,760 |
| 36031325 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.923 | 4,637,190 |
| 3035514 | Cat dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.920 | 0 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.920 | 169,163,810 |
| 3000866 | Neisseria gonorrhoeae DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.919 | 42,370 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.919 | 324,020 |
| 3038104 | Monocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.917 | 2,797,130 |
| 40759157 | Apolipoprotein B/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.914 | 0 |
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.914 | 483,290 |
| 3039367 | Monocytes+Macrophages/Leukocytes in Blood | LOINC | TRUE | % | 0.914 | 0 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.913 | 162,710,420 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.913 | 9,813,340 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.912 | 1,650 |
| 3003510 | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.912 | 1,186,050 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.911 | 16,728,500 |
| 3011163 | Cholesterol.total/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.910 | 75,064,970 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.910 | 164,852,120 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.908 | 9,500 |
| 37021472 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 21492476 | Cat dander native (nFel d) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 1,600 |
| 3037941 | Glutamate decarboxylase 65 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 0 |
| 36660219 | Glutamate decarboxylase 65 IgG+IgM Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.900 | 3,010 |
| 40760299 | Neisseria gonorrhoeae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 46236265 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 1469653 | Neisseria gonorrhoeae DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 3036119 | Neisseria gonorrhoeae DNA [Presence] in Conjunctival specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 3033270 | Neisseria gonorrhoeae DNA [Presence] in Specimen from Donor by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 3042761 | Neisseria gonorrhoeae DNA [Presence] in Specimen by Probe with signal amplification | LOINC | TRUE |  | 0.893 | 44,690 |
| 3046574 | Neisseria gonorrhoeae DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.893 | 166,990 |
| 1091804 | Beta globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.892 | 0 |
| 37019810 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3019999 | Cat serum albumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 1,620 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 1988791 | Gamma globulin [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.887 | 0 |
| 3005719 | IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.886 | 2,866,830 |
| 3016087 | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.886 | 1,334,960 |
| 3010132 | Cholesterol in LDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.883 | 111,830 |
| 649184 | Glutamate decarboxylase 65 Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | FALSE |  | 0.883 | 0 |
| 40766734 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.882 | 354,370 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.882 | 36,630 |
| 3045368 | Cholesterol in LDL/Apolipoprotein B [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.880 | 0 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3048248 | Gamma 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.880 | 0 |
| 40759156 | Apolipoprotein A-I/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.879 | 0 |
| 37170500 | Cat dander specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.877 | 0 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.876 | 9,610 |
| 3021056 | Basophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.876 | 0 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.875 | 0 |
| 3027939 | Cholesterol in HDL/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.874 | 142,360 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.873 | 0 |
| 3013084 | Monocytes Abnormal/Leukocytes in Blood | LOINC | TRUE | % | 0.872 | 0 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.871 | 11,070 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.871 | 17,330 |
| 3965719 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.869 | 16,730,830 |
| 3031793 | Immature monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.868 | 0 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.868 | 80,500 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.866 | 1,900 |
| 3021886 | Globulin [Mass/volume] in Serum | LOINC | TRUE | g/L | 0.866 | 12,450,240 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.865 | 64,780 |
| 3032929 | Immature eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 43055688 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen | LOINC | TRUE |  | 0.861 | 109,370 |
| 44787043 | Monocytes/Leukocytes in Cord blood | LOINC | TRUE | % | 0.860 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3036736 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.857 | 32,420 |
| 3014390 | Basophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.857 | 9,610 |
| 3049783 | Cholesterol in HDL/Cholesterol in HDL+VLDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 3013104 | Cholesterol.total/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.856 | 9,710 |
| 42868635 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.855 | 0 |
| 3052202 | Cholesterol non HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.855 | 882,520 |
| 3010568 | Globulin [Mass/volume] in Plasma | LOINC | TRUE | g/L | 0.854 | 5,787,200 |
| 3045800 | Lipoprotein.beta/Lipoprotein.alpha [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 13,400 |
| 3030571 | Basophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.853 | 57,750 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3020192 | Gamma globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.851 | 163,820 |
| 3045789 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.848 | 6,070 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.845 | 1,936,440 |
| 1175184 | Apolipoprotein CIII-0/Apolipoprotein CIII-2 [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.842 | 0 |
| 3002109 | Cholesterol in LDL/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.842 | 11,690,630 |
| 3052634 | Cholesterol/Apolipoprotein B [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.840 | 0 |
| 1176197 | Apolipoprotein CIII-1/Apolipoprotein CIII-2 [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.839 | 0 |
| 3014791 | Apolipoprotein B [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.831 | 559,670 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.829 | 0 |
| 645187 | Iron [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.829 | 0 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.824 | 295,160 |
| 3039059 | Drugs of abuse 7 and Alcohol and Tricyclics panel - Urine by Screen method | LOINC | TRUE |  | 0.821 | 0 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.816 | 0 |
| 3046728 | Iron [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.814 | 2,930 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.811 | 0 |
| 1988185 | Stimulants drug panel - Urine by Screen method | LOINC | TRUE |  | 0.807 | 0 |
| 3028973 | Iron [Mass/volume] in Serum or Plasma --7th specimen | LOINC | TRUE | ug/L | 0.807 | 0 |
| 3033067 | Iron [Mass/volume] in Serum or Plasma --8th specimen | LOINC | TRUE | ug/L | 0.806 | 0 |
| 3039348 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.805 | 1,380 |
| 3030122 | Iron [Mass/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.804 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 36032057 | Opioids panel - Urine by Screen method | LOINC | TRUE |  | 0.796 | 0 |
| 4089620 | Nasal resistance | SNOMED | TRUE |  | 0.796 | 0 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.794 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.792 | 0 |
| 1469937 | Drugs tested for in Urine by Screen method | LOINC | TRUE |  | 0.791 | 0 |
| 40766074 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.784 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 40766175 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.777 | 0 |
| 46284203 | Serum SSA 52 (Sjogren's syndrome A 52 kiloDalton) antibody (Ro) concentration measurement | SNOMED | TRUE |  | 0.775 | 0 |
| 745570 | Oncology (solid tumor), next-generation targeted sequencing analysis, formalin-fixed paraffin-embedded (FFPE) tumor tissue, DNA analysis of 600 genes, interrogation for single-nucleotide variants, insertions/deletions, gene rearrangements, and copy num... | CPT4 | FALSE |  | 0.774 | 0 |
| 37208932 | Kt/V (clearance multiplied by time divided by volume) for haemodialysis | SNOMED | TRUE |  | 0.774 | 0 |
| 745519 | Oncology (solid tumor), cell-free circulating DNA, targeted genomic sequence analysis panel of 84 genes, interrogation for sequence variants, aneuploidy-corrected gene copy number amplifications and losses, gene rearrangements, and microsatellite insta... | CPT4 | TRUE |  | 0.774 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.773 | 0 |
| 3051588 | U1 small nuclear ribonucleoprotein A Ab [Presence] in Serum | LOINC | TRUE |  | 0.771 | 0 |
| 3040499 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.771 | 9,190 |
| 4089852 | Adequacy of dialysis | SNOMED | TRUE |  | 0.771 | 0 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.768 | 8,090 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 1552116 | Oncology (solid organ), targeted genomic sequence analysis, formalin-fixed paraffin-embedded (FFPE) tumor tissue, DNA analysis, 84 or more genes, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, microsatellite... | CPT4 | TRUE |  | 0.763 | 0 |
| 37172237 | SSA52 (Sjögren's syndrome A 52 kiloDalton) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.761 | 0 |
| 745476 | Oncology (solid organ neoplasia), targeted genomic sequence analysis panel of 361 genes, interrogation for gene fusions, translocations, or other rearrangements, using DNA from formalin-fixed paraffin-embedded (FFPE) tumor tissue, report of clinically... | CPT4 | TRUE |  | 0.761 | 0 |
| 3965879 | Gastrointestinal stromal tumor multigene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.761 | 0 |
| 3041131 | U1 small nuclear ribonucleoprotein 70kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.761 | 0 |
| 3004775 | Volume in Urine collected for unspecified duration | LOINC | TRUE | mL | 0.758 | 540,620 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.757 | 109,190 |
| 1733782 | Oncology (solid tumor), targeted genomic sequence analysis, 33 genes, detection of single-nucleotide variants (SNVs), insertions and deletions, copy-number amplifications, and translocations in human genomic circulating cell-free DNA, plasma, reported... | CPT4 | FALSE |  | 0.757 | 0 |
| 3965170 | Lung cancer targeted gene fusion transcript analysis in Tissue by Sequencing | LOINC | TRUE |  | 0.755 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 745555 | Oncology (solid tumor), DNA, qualitative, next-generation sequencing (NGS) of single-nucleotide variants (SNV) and insertion/deletions in 22 genes utilizing formalin-fixed paraffin-embedded tissue, reported as presence or absence of mutation(s), locati... | CPT4 | FALSE |  | 0.752 | 0 |
| 724549 | Targeted genomic sequence analysis panel, solid organ neoplasm, DNA (523 genes) and RNA (55 genes) by next-generation sequencing, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, microsatellite instability, and... | CPT4 | TRUE |  | 0.750 | 0 |
| 1733791 | Oncology (solid tumor), DNA (80 genes) and RNA (10 genes), by next-generation sequencing, plasma, including single-nucleotide variants, insertions/deletions, copy-number alterations, microsatellite instability, and fusions, reported as clinically actio... | CPT4 | FALSE |  | 0.750 | 0 |
| 1552109 | Targeted genomic sequence analysis panel, solid organ neoplasm, cell-free circulating DNA analysis of 83 or more genes, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, microsatellite instability and tumor muta... | CPT4 | TRUE |  | 0.747 | 5,290 |
| 1733805 | Targeted genomic sequence analysis panel, solid organ neoplasm, circulating cell-free DNA (cfDNA) analysis from plasma of 521 genes, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, and microsatellite instabili... | CPT4 | FALSE |  | 0.746 | 0 |
| 1389540 | Targeted genomic sequence analysis panel, solid organ neoplasm, cell-free circulating DNA analysis of 55-74 genes, interrogation for sequence variants, gene copy number amplifications, and gene rearrangements | CPT4 | TRUE |  | 0.743 | 11,470 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 37208931 | Kt/V (clearance multiplied by time divided by volume) by combined peritoneal dialysate and urine method | SNOMED | TRUE |  | 0.725 | 0 |
| 3016750 | Collection duration of Urine | LOINC | TRUE | h | 0.708 | 1,005,460 |
| 4271754 | Measure of dialysis | SNOMED | TRUE |  | 0.708 | 0 |
| 3015749 | Type of Urine collection method | LOINC | TRUE |  | 0.704 | 153,390 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.698 | 0 |
| 4182854 | Kidney panel | SNOMED | TRUE |  | 0.693 | 0 |
| 21492887 | Urine collection associated observations panel - 24 hour Urine | LOINC | TRUE |  | 0.689 | 0 |
| 36303453 | Omega-3 (EPA+DHA) index in Serum or Plasma | LOINC | TRUE | % | 0.688 | 12,350 |
| 36304949 | Omega-3 (EPA+DHA) index risk in Serum or Plasma | LOINC | TRUE |  | 0.686 | 10,250 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 40758546 | Short blood pressure panel | LOINC | TRUE |  | 0.684 | 0 |
| 3032665 | History and physical panel | LOINC | TRUE |  | 0.681 | 0 |
| 4092503 | Adequacy of peritoneal dialysis | SNOMED | TRUE |  | 0.677 | 0 |
| 1002455 | Nonalcoholic steatohepatitis score in Serum or Plasma | LOINC | TRUE | 1 | 0.673 | 3,920 |
| 3017817 | Protein [Mass] in Urine collected for unspecified duration | LOINC | TRUE | g | 0.673 | 7,700 |
| 4261836 | Thyroid panel | SNOMED | TRUE |  | 0.672 | 3,008,070 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.671 | 0 |
| 40765016 | Lipoprotein insulin resistance score in Serum or Plasma | LOINC | TRUE | 1 | 0.669 | 446,620 |
| 21491692 | Cardiovascular disease history panel | LOINC | TRUE |  | 0.669 | 0 |
| 4339534 | Obstetric panel | SNOMED | TRUE |  | 0.668 | 0 |
| 3037052 | Creatinine [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.667 | 299,840 |
| 3041241 | Referral lab test panel | LOINC | TRUE |  | 0.666 | 2,470 |
| 3015872 | Creatinine [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.662 | 4,320 |
| 3035511 | Protein [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.661 | 154,850 |
| 4065542 | Measurement of urine volume over 6 hours | SNOMED | TRUE |  | 0.657 | 0 |
| 3024240 | Urea [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.656 | 0 |
| 40759590 | Cardiac heart disease risk [Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.656 | 447,790 |
| 3052851 | Hemolysis interference index of Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.656 | 1,095,980 |
| 21491594 | Liver fibrosis score in Serum or Plasma Calculated by HepaScore | LOINC | TRUE | 1 | 0.655 | 0 |
| 1002231 | Liver steatosis score in Serum or Plasma | LOINC | TRUE | 1 | 0.654 | 3,890 |
| 21491254 | Liver fibrosis score panel - Serum or Plasma Calculated by HepaScore | LOINC | TRUE |  | 0.653 | 0 |
| 3029316 | Horowitz index in Venous blood | LOINC | TRUE | mm[Hg] | 0.651 | 3,840 |
| 4088664 | Nasal pressure | SNOMED | TRUE |  | 0.649 | 0 |
| 4260880 | Dialysis fluid creatinine measurement | SNOMED | TRUE |  | 0.645 | 0 |
| 44802820 | Haemodialysis ultrafiltration rate | SNOMED | TRUE |  | 0.638 | 0 |
| 3000295 | Airway resistance mean Calculated | LOINC | TRUE |  | 0.636 | 0 |
| 4088663 | Nasal air flow | SNOMED | TRUE |  | 0.636 | 0 |
| 37165677 | Measurement of airway resistance using impulse oscillometry | SNOMED | TRUE |  | 0.635 | 0 |
| 45757790 | Hemodialysis residual renal function | SNOMED | TRUE |  | 0.631 | 0 |
| 4271325 | Airway resistance | SNOMED | TRUE |  | 0.630 | 0 |
| 44802821 | Haemodialysis ultrafiltration volume | SNOMED | TRUE |  | 0.628 | 0 |
| 4058849 | Total airway resistance | SNOMED | TRUE |  | 0.619 | 0 |
| 37019516 | Specific airway resistance by Plethysmograph body box | LOINC | TRUE |  | 0.618 | 0 |
| 4133655 | Dialysis fluid urea measurement | SNOMED | TRUE |  | 0.617 | 0 |
| 4290689 | Laryngeal airflow resistance | SNOMED | TRUE |  | 0.616 | 0 |
| 4092175 | Transnasal pressure | SNOMED | TRUE |  | 0.612 | 0 |
| 40480572 | Fatigue impact scale | SNOMED | TRUE |  | 0.607 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.603 | 0 |
| 21494674 | Spasm stress test panel | LOINC | TRUE |  | 0.603 | 0 |
| 21494970 | Cardiovascular physiologic assessment panel | LOINC | TRUE |  | 0.603 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.600 | 0 |
| 1989577 | Hemolytic anemia panel | LOINC | TRUE |  | 0.589 | 0 |
| 4159696 | Fagerstrom test for nicotine dependence | SNOMED | TRUE |  | 0.586 | 0 |
| 21490868 | Fatty acid oxidation panel - Fibroblast | LOINC | TRUE |  | 0.580 | 0 |
| 4164962 | Fagerstrom tolerance questionnaire | SNOMED | TRUE |  | 0.541 | 0 |
| 37208712 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Tobacco total score | SNOMED | TRUE |  | 0.515 | 0 |
| 36659805 | PhenX - age of initiation of first cigarette use - adult protocol 030703 | LOINC | TRUE |  | 0.513 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5955 | -ctgcnho(nro:1738) |  |  | 159 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Unspecified specimen by NAA with probe detection |
| 5956 | -gcnho/kau |  |  | 1193 | 776 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Unspecified specimen by NAA with probe detection |
| 5957 | -ro52(ssa) |  |  | 251 | 233 | 100% | name | 100 |  |  | N[54] | NEG 93% |  |  |  |  | SSA-52 (Ro52) Ab [Presence] in Serum |
| 5958 | -ro52ssa |  |  | 289 | 256 | 100% | name | 100 |  |  | A[10] | NEG 91% |  |  |  |  | SSA-52 (Ro52) Ab [Presence] in Serum |
| 5959 | 1.savuke(min) |  |  | 114 | 112 | 100% | name+values | 31.58 | [0, 0, 0, 0, 0, 0, 0, 0, 10] |  |  |  |  |  |  |  | How soon after you wake up do you smoke your first cigarette [FTND] |
| 5960 | cu-aika(s) | s | s | 1457 | 669 | 93% | name+unit+values | 0 | [25080, 27060, 28320, 29460, 30420, 31440, 32490, 33780, 36000] |  |  |  |  |  | Collected urine |  | Collection duration of Urine |
| 5961 | cu-aika(s) |  |  | 102 | 98 | 7% | name+values | 32.35 | [27660, 28500, 29340, 30360, 31380, 33000, 34020, 35400, 37200] |  |  |  |  |  | Collected urine |  | Collection duration of Urine |
| 5962 | fp-rauta(osat.) | umol/l | umol/l | 398 | 300 | 100% | name+unit+values | 0 | [9, 12, 14, 15, 17, 18, 19, 22, 25] | AF[9,34] AM[9,34] | N[348];A[50] |  |  |  | Fasting plasma |  | Iron [Moles/volume] in Serum or Plasma --fasting |
| 5963 | fs-apob/a1 |  |  | 367 | 347 | 85% | name+values | 0 | [0.38, 0.45, 0.53, 0.6, 0.64, 0.71, 0.78, 0.9, 1.06] |  | N[9];A[102];H[53] |  |  |  | Fasting serum |  | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma --fasting |
| 5964 | gamma | g/l | g/l | 1629 | 743 | 100% | name+unit+values | 0 | [4.3, 6.1, 7.2, 8.2, 9.4, 10.9, 12.7, 15.3, 21.9] |  | A[222] |  |  |  |  |  | Gamma globulin [Mass/volume] in Serum or Plasma |
| 5965 | hb(nla) | g/l | g/l | 1062 | 149 | 100% | name+unit+values | 0 | [110, 115, 118, 121, 124, 127, 130, 135, 140] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 5966 | hdl/kol.(ilmanpaastoa) | % | % | 104 | 102 | 100% | name+unit+values | 0 | [23, 26, 28, 30, 33, 35, 37, 40, 46] |  | N[104] |  |  |  |  |  | Cholesterol in HDL/Cholesterol.total [Ratio] in Serum or Plasma |
| 5967 | igekissa | u/ml | u/ml | 229 | 217 | 89% | name+unit+values | 0 | [0.18, 0.32, 0.64, 1.04, 1.7, 2.6, 4.4, 8.9, 17] |  | H[145] |  |  |  |  |  | Cat dander IgE Ab [Units/volume] in Serum |
| 5968 | kissa | u/ml | u/ml | 151 | 147 | 18% | name+unit+values | 0.66 | [0.41, 0.77, 1.3, 1.6, 2.2, 3.9, 6.5, 9.5, 20] |  | A[139] |  |  |  |  |  | Cat dander IgE Ab [Units/volume] in Serum |
| 5969 | kissa |  |  | 638 | 608 | 77% | name+values | 77.27 | [0.16, 0.44, 0.8, 1.2, 2.1, 3, 4.8, 6.8, 15] | AF[,0.35] AM[,0.35] | N[11];A[135] | ABOVE 2%, BELOW 75% |  |  |  |  | Cat dander IgE Ab [Units/volume] in Serum |
| 5970 | kissae | u/ml | u/ml | 216 | 197 | 69% | name+unit+values | 0 | [0, 0, 0.03, 0.13, 0.26, 0.7, 1.3, 2.58, 8.1] | AF[,0.35] | A[105] |  |  |  |  |  | Cat dander IgE Ab [Units/volume] in Serum |
| 5971 | l-baso(a) | % | % | 142479 | 38369 | 100% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[8727];A[5710];H[4751] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 5972 | l-baso(a) |  |  | 496 | 393 | 0% | name | 100 |  | AF[0,1] AM[0,1] |  |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 5973 | l-eos(a) | % | % | 142543 | 38375 | 100% | name+unit+values | 0 | [0, 1, 2, 2, 2, 3, 4, 4, 6] | AF[1,6] AM[1,6] MF[0,6] MM[0,6] | N[7867];A[14038];L[9616];H[6780] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 5974 | l-eos(a) |  |  | 495 | 392 | 0% | name | 100 |  | AF[1,6] AM[1,6] |  |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood |
| 5975 | l-mono(a) | % | % | 680666 | 85641 | 99% | name+unit+values | 0 | [6, 7, 8, 8, 9, 10, 11, 12, 13] | AF[1,11] AM[1,11] MF[4,9] MM[4,9] | N[243017];A[68175];L[1401];H[94283] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 5976 | l-mono(a) |  |  | 3490 | 1314 | 1% | name | 100 |  | AF[1,11] AM[1,11] MM[4,9] | N[1062];A[19];H[11] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 5977 | lmono(a) | % | % | 256 | 118 | 100% | name+unit+values | 0 | [5, 7, 7, 8, 9, 9, 10, 12, 14] |  | N[195] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 5978 | no/an |  |  | 164 | 52 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5979 | p-apob/a1 |  |  | 122 | 119 | 100% | name+values | 0.82 | [0.35, 0.4, 0.43, 0.46, 0.5, 0.54, 0.59, 0.66, 0.71] |  | N[6];A[19] |  |  |  | Plasma |  | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma |
| 5980 | pot.syönyt(pvm,klo) |  |  | 183 | 59 | 100% | name | 79.23 |  |  |  |  |  |  |  |  |  |
| 5981 | pt-hemodialyysinteho(daugirdas) |  |  | 117 | 13 | 100% | name | 23.08 |  |  |  |  |  |  | Patient |  | Dialysis adequacy Kt/V |
| 5982 | pt-näysaap |  |  | 6879 | 1553 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 5983 | pt-rinoman |  |  | 283 | 281 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Nasal airway resistance by Rhinomanometry |
| 5984 | ro52(ssa) |  |  | 2384 | 2060 | 100% | name | 100 |  |  | A[64] | POS 8%, NEG 86% |  |  |  |  | SSA-52 (Ro52) Ab [Presence] in Serum |
| 5985 | s-apob/a1 |  | ratio | 2607 | 2051 | 100% | name+unit+values | 0.08 | [0.39, 0.44, 0.5, 0.55, 0.6, 0.65, 0.71, 0.79, 0.92] | AF[,0.6] | H[957] |  |  |  | Serum |  | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma |
| 5986 | s-gad65ab |  |  | 142 | 133 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Glutamate decarboxylase 65 Ab [Units/volume] in Serum |
| 5987 | s-gamma | g/l | g/l | 33588 | 14956 | 100% | name+unit+values | 0 | [4.6, 6.3, 7.5, 8.5, 9.5, 10.4, 11.7, 13.5, 17.2] | AF[7.5,15.1] AM[7.5,15.1] MF[7.5,15.1] | N[8817];A[6595];L[5147];H[2586] |  |  |  | Serum |  | Gamma globulin [Mass/volume] in Serum or Plasma |
| 5988 | s-healthindex(nhi) |  |  | 267 | 245 | 100% | name+values | 0 | [61, 68, 70, 74, 77, 79, 81, 84, 87] |  |  |  |  |  | Serum |  | Health index [Score] in Serum or Plasma |
| 5989 | s-jgadab |  |  | 162 | 159 | 95% | name | 100 |  |  |  | BELOW 96% |  |  | Serum |  | Glutamate decarboxylase Ab [Units/volume] in Serum |
| 5990 | s-kissae | u/ml | u/ml | 2265 | 2140 | 62% | name+unit+values | 0 | [0, 0.01, 0.03, 0.08, 0.27, 0.71, 1.7, 4.22, 13.2] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[213];A[701];H[382] |  |  |  | Serum |  | Cat dander IgE Ab [Units/volume] in Serum |
| 5991 | s-kissae |  |  | 1410 | 1311 | 38% | name+values | 80.92 | [0.01, 0.02, 0.08, 0.41, 0.92, 1.77, 3.28, 7.07, 18.4] | AF[0,0.35] AM[0,0.35] MF[,0.35] MM[,0.35] | N[229];A[94];H[109] | ABOVE 3%, BELOW 43% |  |  | Serum |  | Cat dander IgE Ab [Units/volume] in Serum |
| 5992 | s-käsmak |  |  | 316 | 117 | 100% | name | 100 |  |  | N[25] |  |  |  | Serum |  |  |
| 5993 | s-ngab/a1 |  |  | 157 | 154 | 100% | name+values | 1.91 | [0.37, 0.42, 0.48, 0.51, 0.56, 0.61, 0.66, 0.76, 0.92] |  | H[41] |  |  |  | Serum |  | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma |
| 5994 | tark1(eipaasto) |  |  | 842 | 665 | 100% | name | 100 |  |  |  |  |  |  |  |  | General health panel |
| 5995 | tark2(paasto) |  |  | 1510 | 1417 | 100% | name | 100 |  |  |  |  |  |  |  |  | General health panel |
| 5996 | tark2b(eipaasto) |  |  | 12862 | 11903 | 100% | name | 100 |  |  |  |  |  |  |  |  | General health panel |
| 5997 | tark4(paasto) |  |  | 192 | 160 | 100% | name | 100 |  |  |  |  |  |  |  |  | General health panel |
| 5998 | ts-ngssca1 |  |  | 457 | 447 | 100% | name | 100 |  |  | A[20] |  |  |  | Tissue |  | Cancer gene mutation panel - Tissue by Sequencing |
| 5999 | ts-ngsshs1 |  |  | 190 | 169 | 100% | name | 100 |  |  | N[152] |  |  |  | Tissue |  | Oncology hotspot gene mutation panel - Tissue by Sequencing |
| 6000 | tth-pakettia(ilmanpaastoa) |  |  | 1845 | 1753 | 100% | name | 100 |  |  |  |  |  |  |  |  | General health panel |
| 6001 | u-ds4a |  |  | 461 | 437 | 100% | name | 100 |  |  |  | NEG 2% |  |  | Urine |  | Drugs of abuse 4 panel - Urine by Screen method |
| 6002 | u-ds5 |  |  | 133 | 128 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Drugs of abuse 5 panel - Urine by Screen method |
| 6003 | u-ds5b |  |  | 1156 | 1103 | 100% | name | 100 |  |  |  | NEG 1% |  |  | Urine |  | Drugs of abuse 5 panel - Urine by Screen method |
| 6004 | u-ds6 |  |  | 387 | 356 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Drugs of abuse 6 panel - Urine by Screen method |
| 6005 | u-ds6a |  |  | 1325 | 1235 | 100% | name | 100 |  |  |  | NEG 3% |  |  | Urine |  | Drugs of abuse 6 panel - Urine by Screen method |
| 6006 | u-käsma |  |  | 954 | 496 | 100% | name | 100 |  |  | N[252] |  |  |  | Urine |  |  |
| 6007 | uristix(nla) |  |  | 1053 | 137 | 100% | name | 100 |  |  |  | NEG 86% |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 6008 | väsymyslaaja |  |  | 780 | 761 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fatigue workup panel |

