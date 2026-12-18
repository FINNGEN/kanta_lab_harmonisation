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
Here is group 1152.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 1.000 | 0 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 6,720,790 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 1.000 | 394,980,000 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 2,402,890 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 1.000 | 15,315,560 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 4147583 | Specific gravity of urine | SNOMED | TRUE |  | 1.000 | 0 |
| 3012565 | Volume of 24 hour Urine | LOINC | TRUE | mL | 1.000 | 1,170,300 |
| 44786875 | Dabigatran [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | ug/L | 1.000 | 0 |
| 3005578 | Mitotane [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 0 |
| 3003327 | Ova and parasites identified in Stool by Light microscopy | LOINC | TRUE |  | 1.000 | 197,340 |
| 44816763 | Rivaroxaban [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.980 | 0 |
| 44786869 | Apixaban [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.979 | 0 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 40764133 | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 332,100 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.955 | 0 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 3,940 |
| 645864 | Human papilloma virus 18+45 E6+E7 mRNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.948 | 0 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.945 | 0 |
| 645339 | Human papilloma virus 16 E6+E7 mRNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.942 | 0 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 1,380 |
| 42870512 | Rivaroxaban [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.939 | 2,160 |
| 37020661 | Human papilloma virus 16 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.931 | 1,125,480 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.930 | 40,030 |
| 40764134 | Human papilloma virus 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 331,840 |
| 42868547 | Human papilloma virus 16 and 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.926 | 5,960 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 13,580 |
| 3011030 | Human papilloma virus rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 6,100 |
| 3012744 | Ova and parasites identified in Specimen by Light microscopy | LOINC | TRUE |  | 0.917 | 367,430 |
| 37020511 | Human papilloma virus 18 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.915 | 9,094,230 |
| 46236100 | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.915 | 1,887,370 |
| 3017768 | Volume [Flow] of 24 hour Urine | LOINC | TRUE | L/(24.h) | 0.914 | 200,510 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 1469656 | Human papilloma virus 18+45 mRNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 40764157 | Human papilloma virus 56 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.907 | 102,780 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.907 | 880,220 |
| 36204250 | Human papilloma virus 16 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.905 | 534,400 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 4,788,950 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 836,870 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.902 | 4,651,140 |
| 40758546 | Short blood pressure panel | LOINC | TRUE |  | 0.902 | 0 |
| 40764141 | Human papilloma virus 45 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 40764135 | Human papilloma virus 26 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 4227850 | Timed urine volume | SNOMED | TRUE |  | 0.897 | 0 |
| 3027341 | Human papilloma virus rRNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.897 | 2,320 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 46235476 | Human papilloma virus 18+45 E6+E7 mRNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.895 | 93,330 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.894 | 7,220 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.894 | 6,797,280 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 40762125 | Lactate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.893 | 489,350 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 1,900 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.892 | 3,170,000 |
| 46236101 | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.892 | 1,887,060 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.891 | 78,560 |
| 42870513 | Dabigatran [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.890 | 0 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.890 | 28,332,170 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.889 | 350,670 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.888 | 394,272,380 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 706169 | SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 224,890 |
| 40764140 | Human papilloma virus 44 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 36305393 | Pure tone threshold audiometry panel | LOINC | TRUE |  | 0.883 | 0 |
| 1469907 | Ova and parasites identified in Aspirate by Light microscopy | LOINC | TRUE |  | 0.881 | 0 |
| 3046787 | Ova and parasites identified in Stool by Trichrome stain | LOINC | TRUE |  | 0.881 | 197,440 |
| 3966513 | Influenza virus A and Influenza virus B and SARS coronavirus 2 RNA panel - Nose by NAA with non-probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3013229 | Ova and parasites identified in Stool by Light microscopy--3rd specimen | LOINC | TRUE |  | 0.879 | 17,660 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 0.877 | 197,850 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.876 | 17,660 |
| 1761861 | Pure tone bone conduction threshold audiometry panel | LOINC | TRUE |  | 0.875 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 40759053 | Lactate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 37020114 | Ova and parasites identified in Sputum by Light microscopy | LOINC | TRUE |  | 0.874 | 0 |
| 36032352 | SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.873 | 0 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.873 | 667,050 |
| 3014321 | Ova and parasites identified in Tissue by Light microscopy | LOINC | TRUE |  | 0.873 | 0 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.872 | 544,310 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.872 | 0 |
| 3002706 | Ova and parasites identified in Duodenal fluid or Gastric fluid by Light microscopy | LOINC | TRUE |  | 0.871 | 0 |
| 3005499 | Ova and parasites identified in Stool by Light microscopy--2nd specimen | LOINC | TRUE |  | 0.870 | 17,920 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.869 | 232,970 |
| 44786872 | Fondaparinux [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | mg/L | 0.869 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.868 | 144,830 |
| 3035870 | Volume of 24 hour Specimen | LOINC | TRUE | mL | 0.868 | 18,700 |
| 36660577 | Edoxaban [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.867 | 0 |
| 3004361 | Ova and parasites identified in Stool by Kinyoun iron hematoxylin stain | LOINC | TRUE |  | 0.867 | 0 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.867 | 7,160 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.867 | 64,470 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.867 | 0 |
| 3017835 | Volume of 4 hour Urine | LOINC | TRUE | mL | 0.866 | 0 |
| 3018086 | Chloride [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.865 | 28,740 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.864 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.862 | 487,640 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 44786873 | Apixaban [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ug/L | 0.860 | 0 |
| 3026434 | Volume of 12 hour Urine | LOINC | TRUE | mL | 0.859 | 0 |
| 43055459 | Dabigatran [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.859 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 43055442 | Apixaban [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.858 | 1,020 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 44786870 | Rivaroxaban [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ug/L | 0.853 | 0 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 43055458 | Rivaroxaban [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.851 | 1,050 |
| 37172564 | Rivaroxaban mass concentration in plasma by anti-factor Xa assay | SNOMED | TRUE |  | 0.850 | 0 |
| 44786918 | Dabigatran [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ug/L | 0.850 | 0 |
| 1091760 | Bivalirudin [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.849 | 0 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.846 | 4,420 |
| 4069408 | Basic pure tone audiometry, air and bone | SNOMED | TRUE |  | 0.845 | 0 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.845 | 34,820 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 1,267,800 |
| 3042353 | Volume of 72 hour Urine | LOINC | TRUE | mL | 0.842 | 0 |
| 3008493 | Amino acids [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.838 | 4,900 |
| 3022345 | Volume of 8 hour Urine | LOINC | TRUE | mL | 0.837 | 0 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.834 | 6,710 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.833 | 125,016,930 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.831 | 0 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.830 | 0 |
| 1989376 | Emicizumab [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.829 | 0 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.827 | 139,050 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.826 | 211,150 |
| 3028846 | Blood pressure device panel | LOINC | TRUE |  | 0.826 | 0 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.826 | 44,370 |
| 3006889 | Leucine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.826 | 30,650 |
| 3044016 | Orthostatic blood pressure panel | LOINC | TRUE |  | 0.825 | 0 |
| 43054874 | Cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.824 | 17,590 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.824 | 207,270 |
| 3020381 | Volume of 2 hour Urine | LOINC | TRUE | mL | 0.824 | 0 |
| 3034076 | Specific gravity of 24 hour Urine | LOINC | TRUE |  | 0.823 | 8,130 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.822 | 0 |
| 3048886 | First and Second trimester integrated maternal screen panel | LOINC | TRUE |  | 0.822 | 0 |
| 40758492 | Argatroban [Mass/volume] in Platelet poor plasma | LOINC | TRUE | mg/L | 0.821 | 0 |
| 3014553 | Volume of 10 hour Urine | LOINC | TRUE | mL | 0.821 | 0 |
| 3035140 | Volume of 24 hour Stool | LOINC | TRUE | mL | 0.821 | 0 |
| 3050402 | First trimester maternal screen with nuchal translucency panel | LOINC | TRUE |  | 0.820 | 0 |
| 35609595 | Urine specific gravity | SNOMED | TRUE |  | 0.820 | 0 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.819 | 3,768,370 |
| 1469591 | Tubular cells [#/volume] in Urine sediment | LOINC | TRUE | /uL | 0.817 | 0 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.817 | 0 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.816 | 2,559,630 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.815 | 1,655,540 |
| 3007430 | Valine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.815 | 30,650 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.813 | 0 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.809 | 0 |
| 43533989 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free DNA | LOINC | TRUE |  | 0.806 | 11,590 |
| 3040042 | pH of 4 hour Urine | LOINC | TRUE | [pH] | 0.804 | 0 |
| 4175470 | Specific gravity | SNOMED | TRUE |  | 0.801 | 108,390 |
| 1616739 | Blood pressure panel 24 hour mean | LOINC | TRUE |  | 0.799 | 0 |
| 3022036 | Colony count [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.798 | 131,340 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.796 | 4,841,100 |
| 3036603 | Volume of Urine | LOINC | TRUE | mL | 0.796 | 621,310 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.795 | 0 |
| 40489833 | Ankle brachial pressure index | SNOMED | TRUE |  | 0.790 | 39,950 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.790 | 0 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 1,300 |
| 3032802 | Second trimester triple maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.788 | 9,020 |
| 36203185 | Blood pressure panel with all children optional | LOINC | TRUE |  | 0.787 | 0 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.786 | 0 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.786 | 0 |
| 3015501 | pH of 24 hour Urine | LOINC | TRUE | [pH] | 0.786 | 81,270 |
| 3036809 | Alpha aminobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.786 | 30,650 |
| 3053322 | Second trimester quad maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.786 | 4,920 |
| 44810004 | International normalized ratio time in therapeutic range expressed as percentage | SNOMED | TRUE |  | 0.783 | 0 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.783 | 221,540 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.782 | 0 |
| 3032376 | Amino acids panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.782 | 47,690 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 3024359 | Beta aminoisobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.781 | 30,640 |
| 3018008 | Dimethoate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.780 | 0 |
| 3050218 | Voriconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.780 | 19,710 |
| 40761501 | Specimen pH acceptable of Urine | LOINC | TRUE |  | 0.780 | 150,700 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 0.777 | 125,271,600 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.776 | 2,080,280 |
| 4006352 | Mitotane measurement | SNOMED | TRUE |  | 0.776 | 0 |
| 3040007 | pH of 2 hour Urine | LOINC | TRUE | [pH] | 0.775 | 0 |
| 3012490 | Ketoconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.775 | 0 |
| 36031928 | Blood pressure panel mean systolic and mean diastolic | LOINC | TRUE |  | 0.775 | 0 |
| 4014026 | Specimen volume measurement for timed urine collection | SNOMED | TRUE |  | 0.774 | 1,795,890 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.774 | 0 |
| 3002453 | Volume of 6 hour Urine | LOINC | TRUE | mL | 0.774 | 0 |
| 21493536 | Voriconazole N-oxide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.773 | 0 |
| 4091134 | Pure tone audiometry | SNOMED | TRUE |  | 0.773 | 459,010 |
| 37020081 | Noninvasive prenatal fetal aneuploidy and microdeletion panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.773 | 0 |
| 3010934 | Leucine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.773 | 0 |
| 3004254 | Isoleucine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.772 | 30,650 |
| 3019885 | Itraconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.771 | 5,080 |
| 3010816 | Methoxychlor [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.771 | 0 |
| 3046619 | Specific gravity of Specimen | LOINC | TRUE |  | 0.771 | 396,160 |
| 3038158 | Molindone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.771 | 0 |
| 3022813 | Phenylalanine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.770 | 584,740 |
| 40760502 | Volume [Flow] of 12 hour Urine | LOINC | TRUE | L/(24.h) | 0.770 | 0 |
| 3017085 | Methionine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.770 | 30,640 |
| 3021887 | Glutethimide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.770 | 0 |
| 4298391 | Arterial blood pressure | SNOMED | TRUE |  | 0.769 | 415,320 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.769 | 0 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.769 | 2,700 |
| 3015227 | Volume of 5 hour Urine | LOINC | TRUE | mL | 0.769 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.766 | 48,240 |
| 40484161 | Measurement of blood gases in venous cord blood | SNOMED | TRUE |  | 0.763 | 37,530 |
| 3037850 | Specific gravity of Body fluid | LOINC | TRUE |  | 0.763 | 217,740 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.762 | 5,934,010 |
| 46236733 | Noninvasive prenatal fetal 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.761 | 0 |
| 3049557 | Second trimester penta maternal screen [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.759 | 7,280 |
| 46236732 | Noninvasive prenatal fetal 13 and 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.757 | 3,640 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.757 | 2,300,850 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.757 | 3,737,220 |
| 4091728 | Bone conduction pure tone audiometry, manual | SNOMED | TRUE |  | 0.753 | 0 |
| 44805248 | Left ankle brachial pressure index | SNOMED | TRUE |  | 0.753 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.752 | 0 |
| 37393255 | Triple screening test | SNOMED | TRUE |  | 0.751 | 0 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.750 | 3,770 |
| 36306151 | Blood pressure with exercise and post exercise panel | LOINC | TRUE |  | 0.749 | 0 |
| 46237026 | Ankle-brachial index | LOINC | TRUE |  | 0.749 | 1,665,530 |
| 40488869 | Measurement of blood pressure at anterior tibial pulse using Doppler | SNOMED | TRUE |  | 0.748 | 0 |
| 36303525 | Systolic blood pressure--post exercise | LOINC | TRUE |  | 0.748 | 0 |
| 1617363 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.747 | 0 |
| 4091727 | Air conduction pure tone audiometry, manual with ear phones | SNOMED | TRUE |  | 0.745 | 0 |
| 44805247 | Right ankle brachial pressure index | SNOMED | TRUE |  | 0.743 | 0 |
| 4055298 | Urine pH test | SNOMED | TRUE |  | 0.742 | 6,066,250 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.734 | 1,095,870 |
| 46235160 | Noninvasive prenatal fetal aneuploidy and microdeletion panel based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific circulating cell free (ccf) DNA | LOINC | TRUE |  | 0.728 | 0 |
| 1617152 | Noninvasive prenatal fetal aneuploidy and 22q11.2 deletion panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.726 | 0 |
| 4295152 | Right brachial Doppler pressure | SNOMED | TRUE |  | 0.725 | 0 |
| 4226401 | Taking arterial blood pressure | SNOMED | TRUE |  | 0.722 | 573,020 |
| 4268434 | Left brachial Doppler pressure | SNOMED | TRUE |  | 0.713 | 0 |
| 4263092 | Pure tone audiometry, extended, impedance testing | SNOMED | TRUE |  | 0.708 | 0 |
| 46257465 | Fetal chromosomal aneuploidy (eg, trisomy 21, monosomy X) genomic sequence analysis panel, circulating cell-free fetal DNA in maternal blood, must include analysis of chromosomes 13, 18, and 21 | CPT4 | TRUE |  | 0.707 | 1,998,680 |
| 3016205 | Systolic blood pressure Posterior tibial artery/Brachial artery | LOINC | TRUE |  | 0.706 | 0 |
| 4326744 | Blood pressure | SNOMED | TRUE |  | 0.705 | 108,936,140 |
| 36305114 | Diastolic blood pressure--post exercise | LOINC | TRUE |  | 0.703 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.697 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 3000276 | Heart rate Peripheral artery by US.doppler | LOINC | TRUE |  | 0.694 | 0 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.694 | 19,566,170 |
| 1469476 | Anti-hypertensive drug panel - Urine | LOINC | TRUE |  | 0.694 | 0 |
| 44806759 | Cell free fetal deoxyribonucleic acid typing | SNOMED | TRUE |  | 0.694 | 0 |
| 1259674 | Pulmonary artery Pressure by US.doppler | LOINC | TRUE |  | 0.693 | 0 |
| 21492240 | Diastolic blood pressure by Noninvasive | LOINC | TRUE |  | 0.692 | 17,581,220 |
| 43055246 | Days in therapeutic INR range/Days INR result determined [Ratio] | LOINC | TRUE | % | 0.691 | 0 |
| 3000848 | Systolic blood pressure Posterior tibial artery - left/Brachial artery | LOINC | TRUE |  | 0.690 | 0 |
| 4293858 | Right dorsalis pedis Doppler pressure | SNOMED | TRUE |  | 0.690 | 0 |
| 46235082 | Evoked potential study | LOINC | TRUE |  | 0.689 | 0 |
| 3010175 | Systolic blood pressure Posterior tibial artery - right/Brachial artery | LOINC | TRUE |  | 0.688 | 0 |
| 4293728 | Plasma bicarbonate measurement | SNOMED | TRUE |  | 0.687 | 0 |
| 35609584 | Left posterior tibial ankle brachial pressure index | SNOMED | TRUE |  | 0.687 | 0 |
| 3026099 | Radial artery Diastolic blood pressure | LOINC | TRUE |  | 0.687 | 0 |
| 4202350 | Basic comprehensive audiometry testing | SNOMED | TRUE |  | 0.687 | 0 |
| 4043924 | Calculus = uric acid | SNOMED | TRUE |  | 0.684 | 0 |
| 4091729 | Automated pure tone audiometry | SNOMED | TRUE |  | 0.684 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 4198129 | Calculus uric acid content measurement | SNOMED | TRUE |  | 0.683 | 0 |
| 4194291 | Blood bicarbonate measurement | SNOMED | TRUE |  | 0.682 | 0 |
| 4037130 | Lipid panel | SNOMED | TRUE |  | 0.675 | 84,851,320 |
| 4227915 | Bicarbonate measurement | SNOMED | TRUE |  | 0.675 | 9,157,560 |
| 4150494 | Serum bicarbonate measurement | SNOMED | TRUE |  | 0.671 | 163,720 |
| 4276431 | Bicarbonate level - finding | SNOMED | TRUE |  | 0.670 | 0 |
| 4148728 | Fluid sample bicarbonate measurement | SNOMED | TRUE |  | 0.666 | 0 |
| 40479551 | Quantitative chemical analysis of calculus | SNOMED | TRUE |  | 0.666 | 474,200 |
| 1616467 | Auditory brainstem response panel | LOINC | TRUE |  | 0.664 | 0 |
| 3004534 | Volatiles and gases [Identifier] in Urine | LOINC | TRUE |  | 0.664 | 0 |
| 3022455 | Amino acids [Identifier] in Urine | LOINC | TRUE |  | 0.663 | 0 |
| 3012864 | Amino acids [Identifier] in 24 hour Urine | LOINC | TRUE |  | 0.657 | 0 |
| 1259779 | Additional treatment [Identifier] in Urine | LOINC | TRUE |  | 0.656 | 0 |
| 40482791 | Quantitative measurement of bicarbonate in arterial blood specimen | SNOMED | TRUE |  | 0.655 | 0 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.655 | 0 |
| 4136729 | Actual bicarbonate measurement | SNOMED | TRUE |  | 0.653 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 46235180 | Neurology study | LOINC | TRUE |  | 0.649 | 0 |
| 4099366 | Electrodiagnostic test | SNOMED | TRUE |  | 0.648 | 0 |
| 4193413 | Calculus cystine content | SNOMED | TRUE |  | 0.647 | 0 |
| 4271853 | Calculus analysis | SNOMED | TRUE |  | 0.644 | 43,720 |
| 2212095 | Lipid panel This panel must include the following: Cholesterol, serum, total (82465) Lipoprotein, direct measurement, high density cholesterol (HDL cholesterol) (83718) Triglycerides (84478) | CPT4 | TRUE |  | 0.643 | 474,393,370 |
| 4245507 | Muscle-testing electrodiagnosis with chronaximetry | SNOMED | TRUE |  | 0.642 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 4171351 | Electromyography of urethral sphincter | SNOMED | TRUE |  | 0.641 | 14,910 |
| 44789158 | Calculus ammonium urate content | SNOMED | TRUE |  | 0.641 | 0 |
| 4133673 | Urine bicarbonate measurement | SNOMED | TRUE |  | 0.640 | 0 |
| 36660480 | Bicarbonate post secretin stimulation panel - Body fluid | LOINC | TRUE |  | 0.635 | 0 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.634 | 0 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.632 | 2,719,960 |
| 4106906 | Warfarin measurement | SNOMED | TRUE |  | 0.631 | 0 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 44792519 | International normalised ratio within target range | SNOMED | TRUE |  | 0.627 | 0 |
| 4150326 | Fasting blood lipids | SNOMED | TRUE |  | 0.625 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |
| 42710021 | Prothrombin time within target range | SNOMED | TRUE |  | 0.620 | 0 |
| 4090059 | Fasting lipid profile | SNOMED | TRUE |  | 0.619 | 6,350 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.610 | 247,690 |
| 3009544 | EKG Study overall | LOINC | TRUE |  | 0.610 | 0 |
| 42869893 | Pathology report.section heading | LOINC | TRUE |  | 0.608 | 0 |
| 37172998 | Antithrombin III percent activity in plasma | SNOMED | TRUE |  | 0.606 | 0 |
| 4094439 | Warfarin control test | SNOMED | TRUE |  | 0.603 | 0 |
| 21490607 | Electrical potential Muscle on EMG | LOINC | TRUE |  | 0.602 | 0 |
| 3006054 | Nystagmogram study | LOINC | TRUE |  | 0.602 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.600 | 57,870 |
| 40762528 | Pathologist review of results | LOINC | TRUE |  | 0.599 | 430,610 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.599 | 0 |
| 43533840 | Percent heparin inhibition [Ratio] in Serum | LOINC | TRUE | % | 0.596 | 2,760 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.593 | 0 |
| 4236438 | Thrombin time ratio | SNOMED | TRUE |  | 0.589 | 0 |
| 646570 | Warfarin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.588 | 0 |
| 2213234 | Cytopathology, smears, any other source; extended study involving over 5 slides and/or multiple stains | CPT4 | TRUE |  | 0.587 | 143,860 |
| 36659882 | Cholesterol and triglyceride panel - Body fluid | LOINC | TRUE |  | 0.582 | 0 |
| 2212099 | Hepatic function panel This panel must include the following: Albumin (82040) Bilirubin, total (82247) Bilirubin, direct (82248) Phosphatase, alkaline (84075) Protein, total (84155) Transferase, alanine amino (ALT) (SGPT) (84460) Transferase, aspartate... | CPT4 | TRUE |  | 0.579 | 76,123,600 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.574 | 0 |
| 43055237 | Amylase and triacylglycerol lipase panel - Serum or Plasma | LOINC | TRUE |  | 0.574 | 0 |
| 1260092 | Basic metabolic with hemoglobin and hematocrit panel - Blood | LOINC | TRUE |  | 0.567 | 0 |
| 21493439 | Airway resistance --post bronchodilation | LOINC | TRUE |  | 0.567 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.548 | 0 |
| 4089618 | Nasal peak flow | SNOMED | TRUE |  | 0.544 | 0 |
| 21493440 | Airway resistance --pre bronchodilation | LOINC | TRUE |  | 0.540 | 0 |
| 3045045 | FEV1 --post dose methacholine | LOINC | TRUE |  | 0.525 | 0 |
| 37473074 | Post-bronchodilator response evaluation by plethysmography | SNOMED | FALSE |  | 0.521 | 0 |
| 4154635 | Peak flow rate after bronchodilation | SNOMED | TRUE |  | 0.519 | 0 |
| 4091724 | Nasal mucociliary clearance measure | SNOMED | TRUE |  | 0.515 | 0 |
| 44789788 | Bronchial reaction studies | SNOMED | TRUE |  | 0.515 | 0 |
| 4089620 | Nasal resistance | SNOMED | TRUE |  | 0.515 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6705 | -histologinensolublokkisytologisestanäytteestä |  |  | 334 | 281 | 100% | name | 100 |  |  | N[64] |  |  |  |  |  | Pathology study |
| 6706 | -lisätutkimuspyyntöaiemmintutkitullenäytteelle |  |  | 191 | 176 | 100% | name | 100 |  |  | N[63] |  |  |  |  |  |  |
| 6707 | -lisävastaus3laskutuskuitatullenäytteelle |  |  | 119 | 117 | 100% | name | 100 |  |  | N[26] |  |  |  |  |  |  |
| 6708 | ab-arteriaverikaasuanalyysi |  |  | 138 | 114 | 100% | name | 100 |  |  | N[23] |  |  |  | Arterial blood |  | Blood gas panel - Arterial blood |
| 6709 | abiras |  |  | 102 | 95 | 100% | name | 100 |  |  |  |  | Alaraajavaltimoiden verenkierron mittaus rasituksen yhteydessä |  |  |  | Ankle-brachial systolic pressure index --post exercise |
| 6710 | b-niptdel |  |  | 388 | 342 | 100% | name | 100 |  |  | N[10] |  | B -Sikiön trisomia- ja mikrodeleetiotutkimus äidin verinäytteestä |  | Blood |  | Cell free fetal DNA panel - Maternal blood |
| 6711 | b-sopivuuskoelaskutustavarten |  |  | 422 | 239 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 6712 | b-talteen.kttutkimusnäytteille |  |  | 134 | 95 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 6713 | f-parasiitit(madot,madonmunat,toukat) |  |  | 110 | 88 | 100% | name | 100 |  |  |  | NEG 74% |  |  | Feces |  | Ova and parasites identified in Stool by Light microscopy |
| 6714 | hoitajienelektrolyyttinämittaamahematokriitti | % | % | 120 | 107 | 100% | name+unit+values | 0 | [31, 34, 37, 38, 39, 41, 43, 44, 46] |  | L[45];H[8] |  |  |  |  |  | Hematocrit [Volume Fraction] of Blood |
| 6715 | hoitajienelektrolyyttinämittaamahemoglobiini | g/l | g/l | 127 | 112 | 100% | name+unit+values | 0 | [105, 116, 126, 129, 133, 142, 143, 150, 156] |  | L[49];H[12] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 6716 | hoitajienelektrolyyttinämittaamakrea | umol/l | umol/l | 129 | 114 | 100% | name+unit+values | 0 | [61, 69, 74, 82, 90, 100, 113, 135, 202] |  | H[58] |  |  |  |  |  | Creatinine [Moles/volume] in Blood |
| 6717 | hoitajienmittaamakloridielektrolyyttivieritestinä | mmol/l | mmol/l | 129 | 114 | 100% | name+unit+values | 0 | [94, 99, 101, 102, 102, 103, 104, 106, 108] |  | L[23] |  |  |  |  |  | Chloride [Moles/volume] in Blood |
| 6718 | hoitajienmittaamanatriumelektrolyyttivieritestinä | mmol/l | mmol/l | 129 | 114 | 100% | name+unit+values | 0 | [131, 135, 137, 138, 140, 140, 141, 142, 143] |  | L[35] |  |  |  |  |  | Sodium [Moles/volume] in Blood |
| 6719 | hpv-gt16aptimapanther,apututkimustulostensiirtoon |  |  | 244 | 152 | 100% | name | 100 |  |  |  | POS 19%, NEG 81% |  |  |  |  | Human papilloma virus 16 RNA [Presence] in Specimen by NAA with probe detection |
| 6720 | hpv-gt18-45aptimapanther,apututkimustulostensiirtoon |  |  | 244 | 152 | 100% | name | 100 |  |  |  | POS 13%, NEG 87% |  |  |  |  | Human papilloma virus 18+45 RNA [Presence] in Specimen by NAA with probe detection |
| 6721 | ikär.paketti(lipa,s-gt,s-alat,fs-gluk,pvk) |  |  | 145 | 122 | 100% | name | 100 |  |  |  |  |  |  |  |  | Lipid and Alanine aminotransferase and Gamma glutamyl transferase and fasting Glucose and CBC panel |
| 6722 | ilmajohtotarv.luujohto,kuulontutkija |  |  | 316 | 308 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pure tone audiometry Air and Bone conduction panel |
| 6723 | kaliummääritysplasmastavieritestinä |  |  | 113 | 87 | 100% | name+values | 0.88 | [3.3, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.5] | AF[3.5,4.8] | N[21] |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 6724 | laktaatti,verikaasuanalysaattorilla,verestä | mmol/l | mmol/l | 149 | 80 | 100% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1, 1.1, 1.3, 1.4, 1.8, 2.4] |  | A[27] |  |  |  |  |  | Lactate [Moles/volume] in Blood |
| 6725 | mb-phhco3,dialyysi,koneveri |  |  | 121 | 61 | 100% | name | 100 |  |  |  |  |  |  |  |  | pH and Bicarbonate panel - Blood |
| 6726 | mittaustulos(mg/l) |  |  | 467 | 349 | 100% | name+values | 14.56 | [62.75, 79.01, 114, 156.7, 233.8, 344.7, 558, 985.6, 2003] |  |  | BELOW 15% |  |  |  |  |  |
| 6727 | natriummääritysplasmastaviertestinä |  |  | 113 | 87 | 100% | name+values | 0.88 | [133, 136, 138, 139, 140, 141, 142, 143, 144] | AF[137,144] | N[18];A[6] |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 6728 | p-afxaapi | ug/l | ug/l | 1052 | 644 | 83% | name+unit+values | 0.19 | [28, 41, 54, 69, 88, 114, 138, 177, 252] |  | N[780] |  | P -Apiksabaani, estovaikutus hyytymistekijä Xa:han |  | Plasma |  | Apixaban [Mass/volume] in Platelet poor plasma by Chromogenic assay |
| 6729 | p-afxaapi |  |  | 208 | 189 | 17% | name | 100 |  |  | N[128] | BELOW 95% | P -Apiksabaani, estovaikutus hyytymistekijä Xa:han |  | Plasma |  | Apixaban [Mass/volume] in Platelet poor plasma by Chromogenic assay |
| 6730 | p-afxariv | ug/l | ug/l | 289 | 248 | 60% | name+unit+values | 5.54 | [23, 31, 37, 46, 58, 73, 109, 174, 265] |  | N[139] |  | P -Rivaroksabaani, estovaikutus hyytymistekijä Xa:han |  | Plasma |  | Rivaroxaban [Mass/volume] in Platelet poor plasma by Chromogenic assay |
| 6731 | p-afxariv |  |  | 191 | 173 | 40% | name | 100 |  |  | N[96] | BELOW 96% | P -Rivaroksabaani, estovaikutus hyytymistekijä Xa:han |  | Plasma |  | Rivaroxaban [Mass/volume] in Platelet poor plasma by Chromogenic assay |
| 6732 | p-dabi-ta | ug/l | ug/l | 131 | 83 | 62% | name+unit+values | 0.76 | [35, 51, 58, 66, 79, 95, 110, 144, 231] |  | N[53] |  | P-Dabigatraani, funktionaalinen konsentraatio (estovaikutus trombiiniaikaan) |  | Plasma |  | Dabigatran [Mass/volume] in Platelet poor plasma by Coagulation assay |
| 6733 | p-mitotan | mg/l | mg/l | 269 | 16 | 94% | name+unit | 0 |  |  | N[16];A[95];L[54] |  | P -Mitotaani (Lysodren) |  | Plasma |  | Mitotane [Mass/volume] in Serum or Plasma |
| 6734 | p-talteen.kttutkimusnäytteille |  |  | 306 | 157 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |  |
| 6735 | parasiitit,ulosteesta(alkueläintenkystat,madot,madonmunat,toukat) |  |  | 155 | 128 | 100% | name | 100 |  |  | A[10] | NEG 77% |  |  |  |  | Ova and parasites identified in Stool by Light microscopy |
| 6736 | pienikudoskoepala,enintään1-3samankokonaisuudennäytettä |  |  | 337 | 206 | 100% | name | 100 |  |  | A[22] |  |  |  |  |  | Pathology study |
| 6737 | pika:m10inabnhp,rsvnhp,cv19nhp,yhdistelmävierit. |  |  | 398 | 380 | 100% | name | 100 |  |  |  |  |  |  |  |  | Influenza virus A and B and Respiratory syncytial virus and SARS-CoV-2 RNA panel - Specimen by NAA with probe detection |
| 6738 | pt-abiras |  |  | 244 | 233 | 100% | name | 100 |  |  |  |  |  | Alaraajavaltimoiden verenkierron mittaus rasituksen yhteydessä | Patient |  | Ankle-brachial systolic pressure index --post exercise |
| 6739 | pt-ekg-kipu,12+1-3lisäkytkentää |  |  | 120 | 90 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 12 lead EKG panel |
| 6740 | pt-enmgbo1 |  |  | 378 | 81 | 100% | name | 100 |  |  |  |  | Pt -Botuliinihoito elektromyografia (EMG) ohjauksessa, tavallinen |  | Patient |  | Electromyography study |
| 6741 | pt-rinomanometria,supistavallalääkkeellä |  |  | 109 | 105 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Rhinomanometry study --post decongestant |
| 6742 | pt-rr |  |  | 228 | 182 | 100% | name | 100 |  |  |  |  |  | Valtimopaine, auskultoiden; Verenpaine | Patient |  | Blood pressure panel |
| 6743 | s-apututkimusneuvolalletr1seulvarten |  |  | 214 | 195 | 100% | name | 100 |  |  | N[49] |  |  |  | Serum |  | First trimester maternal screening panel - Serum |
| 6744 | s-haaraketjuistenaminohappojen(leusiini+isole | mmol/l | mmol/l | 266 | 244 | 100% | name+unit+values | 0 | [0.331, 0.352, 0.371, 0.391, 0.409, 0.429, 0.451, 0.491, 0.553] |  |  |  |  |  | Serum |  | Branched chain amino acids [Moles/volume] in Serum or Plasma |
| 6745 | s-talteen.kttutkimusnäytteille |  |  | 298 | 157 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 6746 | sikiöperäisendna:ntutkimusäidinverinäytteestä |  |  | 219 | 163 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cell free fetal DNA panel - Maternal blood |
| 6747 | tehtyposantutk.rek.siirtoavarten | ug/l | ug/l | 426 | 281 | 100% | name+unit+values | 0 | [0.4, 0.6, 0.7, 0.8, 1, 1.1, 1.3, 1.6, 2.2] |  |  |  |  |  |  |  |  |
| 6748 | tilavuus,keräysvirtsa | ml | ml | 446 | 278 | 92% | name+unit+values | 0 | [360, 450, 550, 650, 700, 800, 900, 1060, 1400] |  | N[70] |  |  |  |  |  | Volume of Timed urine |
| 6749 | tilavuus,vuorokausivirtsa | ml | ml | 433 | 316 | 96% | name+unit+values | 0 | [900, 1150, 1400, 1600, 1850, 2150, 2450, 2750, 3217] |  | N[13] |  |  |  |  |  | Volume of 24 hour Urine |
| 6750 | ts-histologinentutkimus,1-3kudosnäytettä |  |  | 160 | 153 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Pathology study |
| 6751 | u-kivianalyysi |  |  | 116 | 89 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Calculus analysis [Identifier] in Urine |
| 6752 | u-virtsanominaispainohuumemäärityksissä |  |  | 359 | 291 | 100% | name+values | 5.01 | [1.005, 1.006, 1.009, 1.011, 1.014, 1.017, 1.019, 1.021, 1.024] |  | N[44] |  |  |  | Urine |  | Specific gravity of Urine |
| 6753 | varfariinihoitotavoitetasolla | % | % | 113 | 81 | 69% | name+unit+values | 0 | [45, 56, 65, 73, 76, 82, 90, 97, 100] |  |  |  |  |  |  |  | Warfarin time in therapeutic range [Percent] |
| 6754 | vieritestilaite(epoc)verikaasuanalyysilaskimonäytteestä |  |  | 162 | 131 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas panel - Venous blood |
| 6755 | virtsanhappamuus/emäksisyys |  |  | 112 | 68 | 100% | name+values | 0 | [5.5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7, 7] |  |  |  |  |  |  |  | pH of Urine |
| 6756 | virtsansolujenhl7-siirtoon | e6/l | e6/l | 5530 | 3080 | 94% | name+unit+values | 0 | [0.1, 0.3, 0.6, 0.9, 1.3, 2.1, 3.3, 5.9, 12.6] | AF[0,10] AM[0,10] MM[0,10] | N[1911];A[618];H[472] |  |  |  |  |  | Cells [#/volume] in Urine |
| 6757 | virtsansolujenhl7-siirtoon |  |  | 353 | 273 | 6% | name+values | 11.05 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[0,10] AM[0,10] | N[14] | ABOVE 3% |  |  |  |  | Cells [#/volume] in Urine |
| 6758 | virtsansuhteellinentiheys | kg/l | kg/l | 152 | 114 | 55% | name+unit+values | 0 | [1.008, 1.011, 1.013, 1.015, 1.018, 1.021, 1.022, 1.025, 1.027] | AF[1.01,] AM[1.01,1.03] | N[119] |  |  |  |  |  | Specific gravity of Urine |
| 6759 | virtsansuhteellinentiheys |  |  | 126 | 80 | 45% | name+values | 11.11 | [1.01, 1.015, 1.015, 1.015, 1.015, 1.02, 1.02, 1.021, 1.025] |  |  |  |  |  |  |  | Specific gravity of Urine |
| 6760 | vp-dop |  |  | 177 | 159 | 100% | name | 100 |  |  |  |  | Valtimopaine, dopplermittaus |  |  |  | Arterial blood pressure by Doppler |

