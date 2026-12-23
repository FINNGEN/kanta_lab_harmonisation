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
Here is group 30.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 267,035,210 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3023671 | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 12,870 |
| 3008733 | Herpes simplex virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 8,210 |
| 3033564 | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 12,340 |
| 3010726 | Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 38,510 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 44816559 | Phosphatidylethanol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 15,780 |
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 67,010 |
| 46236100 | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.992 | 1,887,370 |
| 46236101 | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.991 | 1,887,060 |
| 3002781 | Herpes simplex virus 1+2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.981 | 4,340 |
| 21493357 | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.978 | 8,850 |
| 21493356 | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.972 | 8,850 |
| 36031212 | Human papilloma virus 31 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 3035633 | Horse hair+Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 8,200 |
| 40769146 | Heparin unfractionated [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 168,540 |
| 1469726 | Herpes virus 7 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 40764134 | Human papilloma virus 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 331,840 |
| 40764133 | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 332,100 |
| 3005872 | Hemoglobin [Presence] in Blood | LOINC | TRUE |  | 0.949 | 143,870 |
| 3046896 | Herpes virus 6 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.949 | 1,200 |
| 40765218 | Herpes virus 6A DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3033735 | Hepatitis A and B and C 7a panel - Serum | LOINC | TRUE |  | 0.943 | 0 |
| 36032213 | Human papilloma virus 51 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 3045452 | LMW Heparin [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.943 | 75,490 |
| 40765219 | Herpes virus 6B DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 36031312 | Human papilloma virus 45 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 36032296 | Human papilloma virus 52 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 37020511 | Human papilloma virus 18 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 37019482 | Human papilloma virus genotype [Identifier] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 40759577 | Horse dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.938 | 0 |
| 37020661 | Human papilloma virus 16 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 36204250 | Human papilloma virus 16 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 3049514 | Human papilloma virus genotype [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 26,170 |
| 36204252 | Human papilloma virus 18 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 3029511 | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.932 | 170,440 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.931 | 0 |
| 3040612 | Horse dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.931 | 0 |
| 42528601 | Human papilloma virus 16 E6+E7 mRNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.930 | 131,370 |
| 3022101 | Horse epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.930 | 8,380 |
| 36032027 | Human papilloma virus 56+59+66 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.926 | 1,803,510 |
| 42868547 | Human papilloma virus 16 and 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.926 | 5,960 |
| 40762355 | Human papilloma virus 18 DNA [Presence] in Cervix by Probe with signal amplification | LOINC | TRUE |  | 0.925 | 48,200 |
| 3045887 | Human papilloma virus DNA [Presence] in Cervix by Probe | LOINC | TRUE |  | 0.924 | 24,390 |
| 36031448 | Human papilloma virus 33+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.923 | 4,637,190 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.920 | 169,163,810 |
| 1175335 | Human papilloma virus genotype [Identifier] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 3035562 | Horse serum proteins IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 0 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 19,578,100 |
| 3018301 | Testosterone Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.913 | 32,580 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.912 | 1,650 |
| 3001501 | Glucose [Moles/volume] in Capillary blood by Glucometer | LOINC | TRUE | mmol/L | 0.910 | 15,729,290 |
| 42529563 | Testosterone [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.910 | 0 |
| 3966568 | Human papilloma virus 18 DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 40758648 | Testosterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 46236096 | Human papilloma virus 18 DNA [Presence] in Anorectal by NAA with probe detection | LOINC | TRUE |  | 0.909 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.906 | 164,060 |
| 1469515 | Human papilloma virus genotype [Identifier] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.905 | 0 |
| 3004077 | Glucose [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.904 | 14,238,870 |
| 3008893 | Testosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.901 | 6,572,560 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.901 | 3,902,940 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 1988587 | Horse hair+Horse dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.899 | 0 |
| 649456 | Horse IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.898 | 0 |
| 3020897 | Mushroom IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 20,770 |
| 3011777 | Horse meat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 0 |
| 3014947 | Horse Fly IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 1259531 | Human papilloma virus 31+33+52+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 3033173 | Hemoglobin [Presence] in Specimen | LOINC | TRUE |  | 0.894 | 153,620 |
| 36031556 | Human papilloma virus 35+39+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 3052285 | Heparin cofactor II Ag [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.891 | 0 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.890 | 2,422,920 |
| 36031337 | Human papilloma virus high-risk genotypes panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.889 | 0 |
| 3020833 | Penicillium frequentans IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 0 |
| 3964626 | Phosphatidylethanol panel - Blood | LOINC | TRUE |  | 0.887 | 0 |
| 3024856 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.887 | 149,080 |
| 3007104 | Heparinoid [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.887 | 8,520 |
| 3036505 | Phosphoethanolamine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.886 | 0 |
| 40758296 | Hepatitis G virus E2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.884 | 0 |
| 3028874 | Hemoglobin [Presence] in Body fluid | LOINC | TRUE |  | 0.884 | 0 |
| 3026868 | Penicillium brevicompactum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.883 | 0 |
| 3003728 | Hepatitis G virus RNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.882 | 36,630 |
| 3011951 | Aspergillus fumigatus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 510,120 |
| 3017514 | Mycogone sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 0 |
| 3025684 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.881 | 759,030 |
| 3007957 | LMW Heparin [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 39,720 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.876 | 9,610 |
| 3003145 | Aspergillus sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.875 | 2,990 |
| 3013101 | Penicillium notatum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.875 | 463,240 |
| 42528835 | Human papilloma virus 16+18+31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.873 | 49,900 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.873 | 98,080 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.873 | 14,910 |
| 46235199 | Phosphatidylethanol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.873 | 1,050 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.868 | 80,500 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.866 | 11,072,790 |
| 3023169 | Fusarium oxysporum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.865 | 2,040 |
| 3002073 | Dry-rot Fungus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.865 | 0 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.865 | 64,780 |
| 42529439 | Human papilloma virus 16 and 18+45 E6+E7 mRNA [Identifier] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.862 | 5,600 |
| 1617600 | Aspergillus repens IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.862 | 0 |
| 3032929 | Immature eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 645666 | LMW Heparin [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.861 | 0 |
| 3001877 | Ulocladium chartarum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.860 | 0 |
| 3000495 | Fusarium solani IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.860 | 0 |
| 3018975 | Free Hemoglobin [Presence] in Plasma | LOINC | TRUE |  | 0.858 | 0 |
| 645536 | Testosterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.858 | 0 |
| 1091437 | Human papilloma virus 35+39+51+56+59+66+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.855 | 0 |
| 3035161 | Testosterone [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.855 | 0 |
| 40762331 | Testosterone [Moles/volume] in Body fluid | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 3050932 | Hepatitis A virus Ab panel - Serum | LOINC | TRUE |  | 0.855 | 6,280 |
| 46237023 | Hepatitis B virus core and surface Ab and surface Ag panel - Serum | LOINC | TRUE |  | 0.854 | 0 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.853 | 220,360 |
| 3006792 | LMW Heparin [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.853 | 397,150 |
| 3017986 | Aspergillus versicolor IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.852 | 0 |
| 36032033 | HIV 1 and 2 RNA [Identifier] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.851 | 0 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.851 | 0 |
| 36031294 | Aspergillus glaucus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.851 | 0 |
| 40759848 | Cladosporium cladosporioides IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 36659717 | Hepatitis A virus IgM panel - Serum | LOINC | TRUE |  | 0.850 | 0 |
| 42870370 | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.850 | 412,320 |
| 3041888 | Hemoglobin H [Presence] in Blood | LOINC | TRUE |  | 0.849 | 0 |
| 3013004 | Penicillium sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.848 | 0 |
| 40761929 | Testosterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.846 | 0 |
| 3002653 | Hepatitis C virus genotype [Identifier] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.840 | 656,620 |
| 1092223 | Testosterone [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ng/L | 0.839 | 0 |
| 647347 | Glucose [Measurement] in Capillary blood | LOINC | FALSE |  | 0.835 | 0 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.833 | 1,504,690 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.832 | 22,960 |
| 3011562 | Phosphoethanolamine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.830 | 6,980 |
| 3053003 | Hepatitis C virus genotype [Identifier] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.829 | 3,600 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.827 | 0 |
| 46235425 | Hepatitis B virus little e Ag and Ab panel - Serum | LOINC | TRUE |  | 0.825 | 0 |
| 42528657 | Hepatitis C virus genotype 1 [Type] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.824 | 0 |
| 36660125 | Hepatitis B virus surface Ag and Hepatitis B virus e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 37019903 | Hepatitis A and B and C virus immunity AndOr previous exposure panel - Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 3024782 | Heparin cofactor II Ag [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | mg/L | 0.822 | 0 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.822 | 6,953,000 |
| 3021077 | Phosphoethanolamine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.821 | 1,540 |
| 4041961 | Hepatitis G virus RNA assay | SNOMED | TRUE |  | 0.820 | 0 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.820 | 45,060 |
| 3000685 | HIV 1 RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.819 | 72,400 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.818 | 0 |
| 3966281 | HIV 1 group M RNA genotype [Identifier] by Genotype method | LOINC | TRUE |  | 0.818 | 0 |
| 21492657 | HIV 1 RNA+proviral DNA [Presence] in Plasma by NAA with probe detection | LOINC | TRUE |  | 0.815 | 0 |
| 3035970 | Hemoglobin Denver [Presence] in Blood | LOINC | TRUE |  | 0.815 | 0 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 36660011 | Hepatitis B virus surface Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 36660589 | Hepatitis B virus core Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 36660732 | Hepatitis B virus DNA panel - Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 3038141 | Acute hepatitis 2000 panel - Serum | LOINC | TRUE |  | 0.811 | 0 |
| 36203199 | HIV 1+2 RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.810 | 0 |
| 3025907 | HIV 1 RNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.809 | 8,930 |
| 3040522 | Hemoglobin M [Presence] in Blood | LOINC | TRUE |  | 0.808 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 1,518,890 |
| 37020905 | Hepatitis B virus core Ab and surface and little e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.807 | 0 |
| 3020978 | Hepatitis B virus genotype [Identifier] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.807 | 6,930 |
| 3017979 | Hepatitis C virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.801 | 254,950 |
| 3017572 | Hemoglobin A2 [Presence] in Blood | LOINC | TRUE |  | 0.799 | 60,970 |
| 3027241 | Phosphoethanolamine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.795 | 0 |
| 3032703 | Hepatitis G virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.794 | 0 |
| 3027677 | Phosphoethanolamine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.789 | 0 |
| 3034856 | Hepatitis E virus Ab panel - Serum | LOINC | TRUE |  | 0.787 | 0 |
| 3041870 | Hepatitis C virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.787 | 332,110 |
| 1091570 | Hepatitis C virus RNA [Presence] in Serum or Plasma by Molecular genetics method | LOINC | TRUE |  | 0.783 | 0 |
| 40757457 | Phosphoethanolamine [Moles/volume] in DBS | LOINC | TRUE | umol/L | 0.781 | 0 |
| 3021125 | Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.774 | 723,080 |
| 3001574 | Phosphoethanolamine [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.774 | 0 |
| 3017143 | Hepatitis C virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.773 | 11,539,260 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 72,776,170 |
| 3044584 | Phosphoethanolamine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.770 | 0 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 1616374 | PLPEth [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.767 | 4,000 |
| 3000443 | Phosphoethanolamine [Mass/volume] in Amniotic fluid | LOINC | TRUE | mg/L | 0.767 | 0 |
| 3018883 | Hepatitis C virus 100-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.767 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 3014104 | Phosphoethanolamine [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.750 | 0 |
| 4260903 | Plasma phosphoethanolamine measurement | SNOMED | TRUE |  | 0.744 | 0 |
| 4021133 | Phosphoethanolamine measurement | SNOMED | TRUE |  | 0.742 | 0 |
| 3017142 | Phosphoethanolamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.735 | 0 |
| 21495039 | Heparin dose response panel - Blood | LOINC | TRUE |  | 0.722 | 0 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 645943 | Phosphatidylethanolamine Ab [Measurement] in Serum | LOINC | FALSE |  | 0.719 | 0 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 3011944 | Phosphoethanolamine [Presence] in Urine | LOINC | TRUE |  | 0.708 | 0 |
| 3029504 | Phosphatidylethanolamine Ab [Presence] in Serum | LOINC | TRUE |  | 0.703 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.697 | 0 |
| 40769419 | Heparin neutralization [Presence] in Blood by Thromboelastography | LOINC | TRUE |  | 0.696 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.695 | 192,170 |
| 4196180 | Heparin assay | SNOMED | TRUE |  | 0.690 | 1,552,960 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 37172745 | Heparin, unfractionated arbitrary concentration in plasma | SNOMED | TRUE |  | 0.675 | 0 |
| 4094895 | Heparin control test | SNOMED | TRUE |  | 0.673 | 0 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.669 | 17,650 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.654 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.643 | 2,719,960 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.638 | 19,566,170 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.611 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.606 | 0 |
| 42869893 | Pathology report.section heading | LOINC | TRUE |  | 0.601 | 0 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.585 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.580 | 57,870 |
| 37398966 | Histology laboratory test | SNOMED | TRUE |  | 0.575 | 65,290 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.574 | 0 |
| 3014845 | Stager.pathology Cancer | LOINC | TRUE |  | 0.571 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1399 | -hhpvgt |  |  | 2797 | 1716 | 100% | name | 100 |  |  | N[424] |  |  |  |  |  | Human papillomavirus high risk genotype [Identifier] in Cervix by NAA with probe detection |
| 1400 | -hhpvty |  |  | 2794 | 1716 | 100% | name | 100 |  |  | N[423] |  |  |  |  |  | Human papillomavirus genotype [Identifier] in Cervix by NAA with probe detection |
| 1401 | -hpv16 |  |  | 1010 | 990 | 100% | name | 100 |  |  |  | POS 2%, NEG 98% |  |  |  |  | Human papillomavirus 16 DNA [Presence] in Cervix by NAA with probe detection |
| 1402 | -hpv18 |  |  | 1010 | 990 | 100% | name | 100 |  |  |  | POS <1%, NEG 99% |  |  |  |  | Human papillomavirus 18 DNA [Presence] in Cervix by NAA with probe detection |
| 1403 | -hpvnh |  |  | 345 | 202 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papillomavirus DNA [Presence] in Cervix by NAA with probe detection |
| 1404 | -hpvohr |  |  | 1008 | 988 | 100% | name | 100 |  |  |  | POS 12%, NEG 88% |  |  |  |  | Human papillomavirus high risk other than 16 and 18 DNA [Presence] in Cervix by NAA with probe detection |
| 1405 | -hpvrf |  |  | 313 | 307 | 100% | name | 100 |  |  |  | POS 13%, NEG 79% |  |  |  |  | Human papillomavirus high risk DNA [Presence] in Cervix by NAA with probe detection |
| 1406 | b-heparin |  |  | 110 | 30 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Heparin in Blood |
| 1407 | b-hspeth |  |  | 392 | 387 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Phosphatidylethanol in Blood |
| 1408 | b-peth | umol/l | mg/l | 22834 | 12098 | 53% | name+unit+values | 1.37 | [0.06, 0.1, 0.14, 0.21, 0.29, 0.41, 0.59, 0.88, 1.4] | AF[0,0.3] AM[0,0.3] | N[5013];A[4964];H[5655] |  |  |  | Blood |  | Phosphatidylethanol [Mass/volume] in Blood |
| 1409 | b-peth |  |  | 20184 | 14029 | 47% | name | 100 |  | AF[0,0.3] AM[0,0.3] MF[,0.3] MM[,0.3] | N[9912];A[90];H[111] | ABOVE 1%, BELOW 93% |  |  | Blood |  | Phosphatidylethanol [Moles/volume] in Blood |
| 1410 | eo |  |  | 117 | 63 | 100% | name+values | 0 | [1.1, 1.4, 1.9, 2.3, 2.8, 3.4, 3.9, 5.3, 7.3] |  |  |  |  |  |  |  | Eosinophils/100 leukocytes in Blood |
| 1411 | hb-o |  |  | 3796 | 1377 | 100% | name | 100 |  |  | A[1475] | NEG 61% |  |  | Hemoglobin | Qualitative test (also semi-quantitative) | Hemoglobin [Presence] |
| 1412 | hevonee | u/ml | u/ml | 192 | 177 | 61% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.04, 0.12, 0.21, 0.33, 1.39] | AF[,0.35] | N[6];A[37] |  |  |  |  |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1413 | hevonee |  |  | 121 | 113 | 39% | name | 85.95 |  |  | A[9] | BELOW 84% |  |  |  |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1414 | hevonen |  |  | 645 | 613 | 84% | name+values | 86.98 | [0, 0.35, 0.48, 0.72, 1, 1.9, 3.1, 5.6, 7.7] | AF[,0.35] AM[,0.35] | N[11];A[66] | BELOW 87% |  |  |  |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1415 | hoi-crp-pi |  |  | 3689 | 1511 | 100% | name+values | 39.12 | [7, 9, 13, 17, 24, 33, 46, 63, 99] |  |  | ABOVE <1%, BELOW 38% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 1416 | hoicrp | mg/l | mg/l | 235 | 215 | 6% | name+unit+values | 0 | [7, 10, 13, 18, 24, 32, 40, 49, 84] |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 1417 | hoicrp |  |  | 3458 | 2394 | 94% | name+values | 45.26 | [7, 9, 12, 17, 23, 32, 43, 61, 95] |  |  | ABOVE <1%, BELOW 41% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 1418 | hoiekg |  |  | 747 | 626 | 100% | name | 100 |  |  |  | POS 3% |  |  |  |  | 12 lead EKG panel |
| 1419 | hoiinr |  |  | 436 | 55 | 100% | name | 0 |  |  |  |  |  |  |  |  | INR in Blood by Coagulation assay |
| 1420 | igehevonen | u/ml | u/ml | 129 | 122 | 20% | name+unit+values | 0 | [0.14, 0.18, 0.3, 0.42, 0.57, 0.95, 1.8, 2.7, 6.7] |  | H[72] |  |  |  |  |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1421 | igehevonen |  |  | 514 | 511 | 80% | name | 100 |  |  |  |  |  |  |  |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1422 | ihopisto | mmol/l | mmol/l | 4295 | 2058 | 49% | name+unit+values | 0 | [5.7, 6.2, 6.7, 7, 7.4, 7.8, 8.3, 9.1, 10.4] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood |
| 1423 | ihopisto |  |  | 4472 | 3002 | 51% | name+values | 94.92 | [5.4, 6, 6.4, 6.8, 7.1, 7.8, 8.5, 9.5, 11.5] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Capillary blood |
| 1424 | li-hhvnh1 |  |  | 492 | 457 | 100% | name | 100 |  |  | N[116] |  |  |  | Cerebrospinal fluid |  | Herpes simplex virus 1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 1425 | li-hhvnh2 |  |  | 845 | 798 | 100% | name | 100 |  |  | N[161] |  |  |  | Cerebrospinal fluid |  | Herpes simplex virus 2 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 1426 | li-hhvnho |  |  | 181 | 163 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Herpes simplex virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 1427 | p-hepar10 |  |  | 200 | 93 | 100% | name | 100 |  |  | N[24] |  |  |  | Plasma |  | Heparin [Units/volume] in Platelet poor plasma |
| 1428 | p-hepar5 |  |  | 151 | 98 | 100% | name | 100 |  |  | N[63] |  |  |  | Plasma |  | Heparin [Units/volume] in Platelet poor plasma |
| 1429 | p-heparm |  |  | 342 | 169 | 100% | name | 100 |  |  | N[82] |  |  |  | Plasma |  | Heparin.low molecular weight [Units/volume] in Platelet poor plasma |
| 1430 | p-hepg |  |  | 107 | 43 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Hepatitis G virus RNA [Presence] in Serum or Plasma |
| 1431 | p-hivnhre |  |  | 215 | 132 | 100% | name | 100 |  |  | N[62] |  |  |  | Plasma |  | HIV 1 genotype [Identifier] in Plasma by NAA with probe detection |
| 1432 | p-hok |  |  | 409 | 171 | 100% | name | 100 |  |  | N[152] |  |  |  | Plasma |  |  |
| 1433 | s-hepabc |  |  | 361 | 327 | 100% | name | 100 |  |  | N[83] |  |  |  | Serum |  | Hepatitis A and B and C panel - Serum |
| 1434 | s-hepbc |  |  | 329 | 298 | 100% | name | 100 |  |  | N[40] |  |  |  | Serum |  | Hepatitis B and C panel - Serum |
| 1435 | s-hephiv |  |  | 965 | 635 | 100% | name | 100 |  |  | N[181];A[26] |  |  |  | Serum |  | Hepatitis B and C and HIV panel - Serum |
| 1436 | s-hevonee | u/ml | u/ml | 1779 | 1701 | 60% | name+unit+values | 0 | [0, 0.01, 0.01, 0.02, 0.04, 0.1, 0.3, 1.03, 4.09] | AF[0,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[224];A[332];H[180] |  |  |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1437 | s-hevonee |  |  | 1169 | 1083 | 40% | name+values | 86.4 | [0.01, 0.01, 0.02, 0.04, 0.12, 0.38, 0.76, 2.02, 6.42] | AF[0,0.35] AM[0,0.35] MF[0,0.35] MM[,0.35] | N[77];A[32];H[50] | ABOVE 1%, BELOW 51% |  |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1438 | s-hevonhie | u/ml | u/ml | 128 | 127 | 57% | name+unit+values | 0 | [0, 0, 0.01, 0.02, 0.03, 0.07, 0.16, 0.33, 1.07] |  | A[25] |  |  |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1439 | s-homeer | u/ml | u/ml | 283 | 281 | 70% | name+unit+values | 0 | [0.03, 0.04, 0.04, 0.04, 0.05, 0.06, 0.06, 0.07, 0.13] | AF[,0.35] AM[,0.35] | N[95];A[6] |  |  |  | Serum |  | Fungi IgE Ab [Units/volume] in Serum |
| 1440 | s-homeer |  |  | 122 | 105 | 30% | name | 54.1 |  | AF[0,0.35] AM[,0.35] | N[50] | BELOW 32% |  |  | Serum |  | Fungi IgE Ab [Units/volume] in Serum |
| 1441 | s-homeryh | u/ml | u/ml | 103 | 100 | 78% | name+unit+values | 0 | [0.03, 0.04, 0.05, 0.05, 0.05, 0.06, 0.07, 0.08, 0.12] | AF[,0.35] AM[,0.35] |  |  |  |  | Serum |  | Penicillium chrysogenum+Cladosporium herbarum+Aspergillus fumigatus+Alternaria alternata IgE Ab [Units/volume] in Serum |
| 1442 | s-hstesto | nmol/l | nmol/l | 613 | 418 | 96% | name+unit+values | 0 | [0.4, 1.5, 6.1, 8.2, 10.6, 12.2, 14.6, 16.8, 22.7] |  | A[96];L[115];H[13] |  |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 1443 | ts-host |  |  | 251 | 246 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Pathology study in Tissue |

