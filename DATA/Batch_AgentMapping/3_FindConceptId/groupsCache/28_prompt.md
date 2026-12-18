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
Here is group 28.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3025662 | Manual Differential panel - Blood | LOINC | TRUE |  | 1.000 | 3,594,510 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 164,852,120 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 169,163,810 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 14,130 |
| 3018204 | Influenza virus A Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 30,730 |
| 3013622 | Influenza virus B Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 11,600 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 1.000 | 0 |
| 40758594 | Influenza virus A H1 2009 pandemic RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 99,910 |
| 3030120 | Influenza virus A H1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 96,550 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 72,776,170 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 1.000 | 220,360 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 184,384,600 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 162,710,420 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 1.000 | 143,776,910 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 142,440,150 |
| 43055457 | inFLIXimab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.978 | 8,210 |
| 645278 | Influenza virus A H1 2009 pandemic RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.977 | 0 |
| 646255 | Influenza virus A H1 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.973 | 0 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 13,580 |
| 3011688 | Influenza virus B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.970 | 34,030 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.970 | 1,518,890 |
| 40761091 | Influenza virus A H2 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 0 |
| 3030001 | Influenza virus A+B Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.966 | 0 |
| 3028459 | Influenza virus A Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.965 | 19,620 |
| 1988089 | Influenza virus A N1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 3032731 | Influenza virus A H3 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 97,640 |
| 3044938 | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 704,380 |
| 37020197 | Influenza virus A H1 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 40763592 | Influenza virus A H1+H3+B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 1091372 | Adenovirus DNA [Presence] in Specimen | LOINC | TRUE |  | 0.958 | 0 |
| 3036107 | Influenza virus A H5 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 36305253 | inFLIXimab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.956 | 0 |
| 36660200 | Influenza virus A H1 2009 pandemic RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.955 | 4,637,190 |
| 40763479 | Parainfluenza virus 4 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.955 | 0 |
| 3966116 | Influenza virus A H1 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 3013149 | Basophils+Eosinophils+Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.952 | 55,060 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.952 | 16,728,500 |
| 3003740 | Influenza virus B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.951 | 165,960 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.948 | 9,813,340 |
| 1092044 | Influenza virus A RNA [Presence] in Specimen | LOINC | TRUE |  | 0.947 | 0 |
| 21492989 | Influenza virus B Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.946 | 84,980 |
| 3040533 | Influenza virus B Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.944 | 0 |
| 46236738 | Influenza virus A H1 2009 pandemic RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.942 | 71,450 |
| 3047101 | Adenovirus Ab [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 4,190 |
| 3003330 | Adenovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.939 | 0 |
| 21492988 | Influenza virus A Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.938 | 42,890 |
| 3041479 | Influenza virus A Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE | 10*3.[arb'U]/L | 0.936 | 0 |
| 3002523 | Influenza virus A Ag [Presence] in Specimen | LOINC | TRUE |  | 0.935 | 48,790 |
| 1259853 | Infliximab and Infliximab Ab Panel - Serum or Plasma | LOINC | TRUE |  | 0.934 | 0 |
| 1617384 | Influenza virus types A and B and subtypes RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 3012646 | Influenza virus A+B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.933 | 3,750 |
| 3044700 | Influenza virus B Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.933 | 0 |
| 3024400 | Influenza virus A Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.932 | 749,210 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.931 | 0 |
| 3013704 | Influenza virus B Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.931 | 591,390 |
| 36304486 | inFLIXimab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.931 | 0 |
| 40758595 | Influenza virus A H1 2009 pandemic RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 14,210 |
| 1091603 | Influenza virus A H1 2009 pandemic RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.929 | 0 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.927 | 1,878,280 |
| 3045315 | Influenza virus A Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.925 | 0 |
| 21493334 | Influenza virus A H1 2009 pandemic RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.925 | 82,640 |
| 3033622 | Lymphocytes/Leukocytes in Specimen by Automated count | LOINC | TRUE | % | 0.920 | 353,140 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.920 | 267,035,210 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.919 | 3,885,950 |
| 3011980 | Influenza virus C Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.918 | 0 |
| 21492987 | Influenza virus A and B Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.917 | 1,550 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.917 | 5,701,050 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.913 | 276,690,310 |
| 3966519 | Influenza virus A H1 2009 pandemic RNA [Presence] in Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.912 | 0 |
| 3043038 | Influenza virus B Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.912 | 0 |
| 42528606 | Influenza virus A and B and H1 2009 pandemic RNA [Identifier] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.912 | 0 |
| 37020181 | Influenza virus types A and B panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 40765199 | Influenza virus A+B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 54,600 |
| 3000500 | Influenza virus A Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.910 | 0 |
| 3002853 | Influenza virus B Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 52,180 |
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 0.910 | 262,177,290 |
| 3039228 | Parainfluenza virus 4 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.907 | 0 |
| 1092430 | Influenza virus A H1 RNA [Presence] in Specimen | LOINC | TRUE |  | 0.907 | 0 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.906 | 1,900 |
| 3010064 | Influenza virus A+B Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.906 | 18,110 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.906 | 278,180,760 |
| 3024891 | Influenza virus A+B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.905 | 1,801,930 |
| 40757371 | Influenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.905 | 0 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.904 | 17,330 |
| 3005117 | Influenza virus A Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.903 | 26,830 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.902 | 80,500 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.901 | 282,512,310 |
| 3018055 | Influenza virus B Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE | 1 | 0.900 | 0 |
| 3010557 | Basophils+Eosinophils+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.900 | 150,000 |
| 3043362 | Influenza virus B Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.899 | 41,290 |
| 1092022 | Parainfluenza virus 4 RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.899 | 0 |
| 3034531 | Granulocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.899 | 26,001,190 |
| 43054990 | Influenza virus A and B Ag [Identifier] in Specimen by Rapid immunoassay | LOINC | TRUE |  | 0.898 | 11,360 |
| 3046524 | Influenza virus A Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.897 | 59,320 |
| 21494892 | Influenza virus types A and B and subtypes RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 3009640 | Influenza virus A Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE | 1 | 0.894 | 0 |
| 3008529 | Influenza virus B Ab [Titer] in Serum by Complement fixation --2nd specimen | LOINC | TRUE | 1 | 0.893 | 0 |
| 3025611 | Influenza virus A+B Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.893 | 0 |
| 3012817 | Influenza virus A+B+C Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.893 | 0 |
| 3048627 | Influenza virus B [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.892 | 5,880 |
| 3024940 | Influenza virus B Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.892 | 12,680 |
| 3004411 | Monocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.892 | 79,190 |
| 3030740 | Influenza virus B Ab [Titer] in Serum by Hemagglutination inhibition | LOINC | TRUE | 1 | 0.891 | 0 |
| 3042756 | Influenza virus B Ag [Presence] in Bronchial specimen by Immunofluorescence | LOINC | TRUE |  | 0.890 | 0 |
| 3048504 | Influenza virus A and B RNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.890 | 33,810 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.889 | 3,940 |
| 36304096 | Influenza virus types A and B panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.889 | 0 |
| 3047276 | Influenza virus A Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.889 | 0 |
| 3009923 | Basophils/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.887 | 8,390 |
| 3048858 | Influenza virus A [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.887 | 5,980 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 3038297 | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 328,080 |
| 3014886 | Neutrophils [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.887 | 0 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.885 | 213,920,280 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.885 | 7,427,620 |
| 3046253 | Influenza virus B Ag [Presence] in Nose by Immunoassay | LOINC | TRUE |  | 0.883 | 10,920 |
| 3011136 | Eosinophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.882 | 7,070 |
| 40770420 | Parainfluenza virus 4b RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 3021578 | Parainfluenza virus 2 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.881 | 113,860 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.881 | 1,650 |
| 3011647 | Adenovirus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.878 | 0 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.878 | 108,200 |
| 1092136 | Influenza virus B RNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.878 | 0 |
| 40757372 | Influenza virus B Ag [Presence] in Isolate | LOINC | TRUE |  | 0.878 | 0 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.877 | 280,827,340 |
| 645902 | Parainfluenza virus 4 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.877 | 0 |
| 3005880 | Parainfluenza virus 3 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.876 | 113,860 |
| 40758225 | Adenovirus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.875 | 17,060 |
| 3038288 | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.875 | 706,020 |
| 3010464 | Parainfluenza virus 1 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.875 | 113,860 |
| 40770419 | Parainfluenza virus 4a RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.874 | 0 |
| 3011185 | Granulocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.874 | 19,828,660 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.874 | 0 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.873 | 9,500 |
| 3016970 | Eosinophils/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.872 | 221,780 |
| 1175556 | inFLIXimab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.871 | 2,490 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.871 | 1,803,510 |
| 3005940 | Basophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.870 | 2,500 |
| 3023444 | Influenza virus A+B+C Ag [Presence] in Specimen | LOINC | TRUE |  | 0.870 | 0 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.869 | 2,160 |
| 3019402 | Monocytes Abnormal/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 3013950 | Basophils+Eosinophils+Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.869 | 55,330 |
| 3013942 | Lymphocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.868 | 11,050 |
| 3020161 | Adenovirus Ag [Presence] in Conjunctival specimen | LOINC | TRUE |  | 0.867 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.867 | 0 |
| 3030357 | Immature monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.866 | 0 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.865 | 30,113,660 |
| 3013429 | Basophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.865 | 140,363,950 |
| 3010332 | Basophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.864 | 0 |
| 3001465 | Band form neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.863 | 325,080 |
| 3011429 | Monocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.863 | 10,660 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.863 | 1,380 |
| 3031368 | Variant lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.862 | 287,160 |
| 3016845 | Adenovirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.859 | 325,780 |
| 3003611 | Monocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.859 | 67,380 |
| 3046663 | Adenovirus Ag [Presence] in Genital specimen | LOINC | TRUE |  | 0.858 | 0 |
| 3020393 | Adenovirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.856 | 13,390 |
| 3003540 | Lymphocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.856 | 88,370 |
| 43055369 | Neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.854 | 5,500 |
| 3014528 | Neutrophils [#/volume] in Pleural fluid by Automated count | LOINC | TRUE | 10*9/L | 0.851 | 0 |
| 3041623 | Adenovirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.850 | 722,170 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.844 | 10,781,090 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.835 | 3,020 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.835 | 325,230 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.832 | 158,057,640 |
| 3028895 | Lymphoblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.830 | 1,750 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.829 | 10,020 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.826 | 0 |
| 3039326 | INR in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | 1 | 0.823 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.822 | 192,170 |
| 36304617 | Golimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.818 | 0 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.818 | 702,620 |
| 37160342 | Infliximab mass concentration in serum | SNOMED | TRUE |  | 0.817 | 0 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.816 | 613,875,770 |
| 3005836 | Basophils+Eosinophils+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.810 | 150,000 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.809 | 684,850 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.804 | 795,060 |
| 36306063 | Golimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.802 | 0 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.798 | 7,420 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.798 | 7,649,810 |
| 40758530 | Warfarin tracking panel - Platelet poor plasma | LOINC | TRUE |  | 0.796 | 0 |
| 1616701 | Thrombin generation test panel - Platelet poor plasma | LOINC | TRUE |  | 0.784 | 0 |
| 3031305 | aPTT panel - Platelet poor plasma | LOINC | TRUE |  | 0.783 | 497,440 |
| 3031705 | Inflammatory bowel disease Ab panel - Serum | LOINC | TRUE |  | 0.780 | 1,120 |
| 1989156 | Adalimumab and Adalimumab Ab panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.779 | 0 |
| 3045509 | PT and aPTT panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.770 | 160,480 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 1001553 | PT mixing study panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.767 | 0 |
| 44787056 | Differential panel - Cord blood | LOINC | TRUE |  | 0.757 | 0 |
| 3965476 | Ustekinumab and Ustekinumab Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.757 | 0 |
| 40762152 | Inflammatory bowel disease Ab 7 panel - Serum | LOINC | TRUE |  | 0.755 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 3037799 | Differential panel - Body fluid | LOINC | TRUE |  | 0.753 | 33,030 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.753 | 237,200 |
| 1617375 | aPTT mixing study panel - Platelet poor plasma | LOINC | TRUE |  | 0.744 | 0 |
| 1091638 | Risankizumab Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.743 | 0 |
| 3045501 | PT panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.740 | 1,195,980 |
| 37395370 | Serum infliximab antibody concentration | SNOMED | TRUE |  | 0.737 | 0 |
| 3048268 | PT and aPTT and Fibrinogen panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.736 | 0 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.730 | 0 |
| 3965382 | Torch Ab.IgG panel - Serum | LOINC | TRUE |  | 0.728 | 0 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.726 | 10,660 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 3030494 | Manual differential performed [Presence] in Blood | LOINC | TRUE |  | 0.719 | 765,700 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.714 | 1,890 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 0.713 | 3,040 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 3021223 | Hemogram without Platelets and with Manual Differential panel - Blood | LOINC | TRUE |  | 0.711 | 142,340 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.699 | 0 |
| 3042392 | Prothrombin time (PT) PIVKA insensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.698 | 0 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.683 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1246 | -infabnh |  |  | 961 | 769 | 100% | name | 100 |  |  | N[62];A[49] |  |  |  |  |  | Influenza virus A and B RNA panel - Specimen by NAA with probe detection |
| 1247 | -infah09 |  |  | 594 | 450 | 100% | name | 100 |  |  | N[8] | NEG 97% |  |  |  |  | Influenza virus A H1 2009 pandemic RNA [Presence] in Specimen by NAA with probe detection |
| 1248 | -infah1 |  |  | 586 | 443 | 100% | name | 100 |  |  | N[10] |  |  |  |  |  | Influenza virus A H1 RNA [Presence] in Specimen by NAA with probe detection |
| 1249 | -infavt |  |  | 3458 | 2723 | 100% | name | 100 |  |  | A[347] | POS 10%, NEG 89% |  |  |  |  | Influenza virus A Ag [Presence] in Specimen by Rapid immunoassay |
| 1250 | -infbvt |  |  | 3458 | 2723 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Influenza virus B Ag [Presence] in Specimen by Rapid immunoassay |
| 1251 | -infrpak |  |  | 1338 | 1096 | 100% | name | 100 |  |  | N[944] |  |  |  |  |  | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection |
| 1252 | -inrc-vt |  |  | 8047 | 5734 | 100% | name | 100 |  |  |  |  |  |  |  |  | Influenza virus A and B and SARS-CoV-2 and Respiratory syncytial virus Ag panel - Specimen by Rapid immunoassay |
| 1253 | -inrs-vt |  |  | 661 | 611 | 100% | name | 100 |  |  |  |  |  |  |  |  | Influenza virus A and B and Respiratory syncytial virus Ag panel - Specimen by Rapid immunoassay |
| 1254 | adenovirus |  |  | 672 | 492 | 100% | name | 100 |  |  |  |  |  |  |  |  | Adenovirus [Presence] in Specimen |
| 1255 | b-diff-mik |  |  | 5213 | 1828 | 100% | name | 100 |  |  | N[28] |  |  |  | Blood |  | Manual differential panel - Blood |
| 1256 | b-diffi-kd |  |  | 16103 | 3750 | 100% | name | 100 |  |  | N[113] |  |  |  | Blood |  | Automated differential panel - Blood |
| 1257 | b-diffi-m |  |  | 8771 | 2642 | 100% | name | 100 |  |  | N[184] |  |  |  | Blood | Supine (lying down) | Manual differential panel - Blood |
| 1258 | b-diffim |  |  | 1623 | 597 | 100% | name | 100 |  |  | N[292] |  |  |  | Blood |  | Manual differential panel - Blood |
| 1259 | b-diffmik |  |  | 10901 | 3222 | 100% | name | 100 |  |  | N[176] |  |  |  | Blood |  | Manual differential panel - Blood |
| 1260 | b-difftark |  |  | 1574 | 822 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Manual differential panel - Blood |
| 1261 | b-inr-pik |  |  | 5531 | 2405 | 100% | name+values | 1.9 | [1, 1, 1.1, 1.4, 1.9, 2.2, 2.4, 2.7, 3.1] |  | N[753];A[11];L[230] | BELOW <1% |  |  | Blood |  | INR in Blood by Coagulation assay |
| 1262 | b-inr-pika |  |  | 853 | 44 | 100% | name | 0.7 |  |  |  |  |  |  | Blood |  | INR in Blood by Coagulation assay |
| 1263 | b-konedif,lymph | % | % | 1312 | 591 | 100% | name+unit+values | 0 | [18, 23, 26, 29, 31, 34, 36, 39, 43] |  |  |  |  |  | Blood |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 1264 | b-konedif,mxd | % | % | 1306 | 588 | 100% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 11, 12, 14] |  |  |  |  |  | Blood |  | Monocytes+Eosinophils+Basophils/100 leukocytes in Blood by Automated count |
| 1265 | b-konedif,neut | % | % | 1304 | 587 | 100% | name+unit+values | 0 | [47, 51, 55, 57, 60, 63, 66, 69, 74] |  |  |  |  |  | Blood |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 1266 | b-konedif,neuttot | e9/l | e9/l | 1301 | 586 | 100% | name+unit+values | 0 | [2.4, 2.8, 3, 3.3, 3.7, 4.1, 4.6, 5.2, 6.3] |  |  |  |  |  | Blood |  | Neutrophils [#/volume] in Blood by Automated count |
| 1267 | cb-inr-hoi | inr | inr | 799 | 96 | 73% | name+unit+values | 0 | [1.9, 2.1, 2.2, 2.3, 2.5, 2.6, 2.8, 3, 3.4] |  |  |  |  |  | Capillary blood |  | INR in Capillary blood by Coagulation assay |
| 1268 | cb-inr-oma |  |  | 954 | 132 | 100% | name+values | 0.1 | [1.9, 2.1, 2.3, 2.5, 2.7, 2.8, 3, 3.2, 3.6] | AM[2,3] | N[197];A[225] |  |  |  | Capillary blood |  | INR in Capillary blood by Coagulation assay |
| 1269 | cb-inrc-c |  |  | 4289 | 125 | 100% | name+values | 0.54 | [1.8, 2, 2.1, 2.3, 2.4, 2.5, 2.7, 2.9, 3.2] | AF[2,3] AM[2,3] | N[2979];A[1310] |  |  |  | Capillary blood |  | INR in Capillary blood by Coagulation assay |
| 1270 | infavirus |  |  | 1507 | 946 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Influenza virus A [Presence] in Specimen |
| 1271 | infbvirus |  |  | 1507 | 946 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Influenza virus B [Presence] in Specimen |
| 1272 | inr,tk |  |  | 2984 | 167 | 100% | name+values | 1.34 | [1.8, 2, 2.2, 2.3, 2.4, 2.6, 2.8, 3, 3.4] | AF[2,3] AM[2,3] | N[1875];L[500];H[569] |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 1273 | inr-pika |  |  | 4365 | 126 | 100% | name+values | 0.21 | [1.8, 2, 2.1, 2.3, 2.4, 2.6, 2.8, 3, 3.4] |  | N[249] |  |  |  |  |  | INR in Blood by Coagulation assay |
| 1274 | inr/hoito |  |  | 1132 | 25 | 100% | name | 0.44 |  |  | A[207] |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 1275 | konediffi,baso | % | % | 2384 | 778 | 100% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 1, 1, 1] |  |  |  |  |  |  |  | Basophils/100 leukocytes in Blood by Automated count |
| 1276 | konediffi,eos | % | % | 2392 | 779 | 100% | name+unit+values | 0 | [1, 1, 2, 2, 3, 3, 4, 5, 6] |  |  |  |  |  |  |  | Eosinophils/100 leukocytes in Blood by Automated count |
| 1277 | konediffi,lym | % | % | 2407 | 780 | 100% | name+unit+values | 0 | [16, 20, 24, 27, 29, 32, 34, 37, 42] |  |  |  |  |  |  |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 1278 | konediffi,mono | % | % | 2404 | 780 | 100% | name+unit+values | 0 | [6, 7, 8, 9, 9, 10, 10, 11, 12] |  |  |  |  |  |  |  | Monocytes/100 leukocytes in Blood by Automated count |
| 1279 | konediffi,neut | % | % | 2399 | 779 | 100% | name+unit+values | 0 | [43, 48, 52, 54, 57, 60, 63, 67, 73] |  |  |  |  |  |  |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 1280 | konediffi,neuttot | e9/l | e9/l | 2378 | 778 | 100% | name+unit+values | 0 | [2.1, 2.5, 2.9, 3.3, 3.6, 4, 4.6, 5.5, 7.1] |  |  |  |  |  |  |  | Neutrophils [#/volume] in Blood by Automated count |
| 1281 | p-inr+ttr |  |  | 913 | 413 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | INR and Time in therapeutic range panel - Platelet poor plasma |
| 1282 | p-inr-hy |  |  | 20586 | 570 | 100% | name+values | 1.7 | [1.9, 2.1, 2.2, 2.4, 2.5, 2.7, 2.9, 3.1, 3.4] |  |  | ABOVE <1% |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 1283 | p-inr-pi |  |  | 2844 | 114 | 100% | name+values | 0.21 | [1.8, 2, 2.2, 2.3, 2.5, 2.6, 2.8, 3, 3.4] |  |  |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 1284 | p-inr-pik |  |  | 1730 | 78 | 100% | name+values | 0.58 | [1.9, 2, 2.2, 2.3, 2.4, 2.6, 2.7, 3, 3.3] |  |  |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 1285 | p-inr-pika | % | % | 3828 | 181 | 100% | name+unit+values | 0 | [1.9, 2.1, 2.3, 2.4, 2.6, 2.7, 2.9, 3.2, 3.5] |  |  |  |  |  | Plasma |  | INR in Platelet poor plasma by Coagulation assay |
| 1286 | parainfluenzavirus4 |  |  | 781 | 528 | 100% | name | 100 |  |  |  |  |  |  |  |  | Parainfluenza virus 4 [Presence] in Specimen |
| 1287 | s-infacf |  |  | 743 | 648 | 70% | name | 96.1 |  |  | N[32] | BELOW 91% |  |  | Serum |  | Influenza virus A Ab [Titer] in Serum by Complement fixation |
| 1288 | s-infbcf | titre | titre | 595 | 518 | 57% | name+unit+values | 0 | [8, 8, 8, 8, 8, 16, 16, 16, 32] |  | N[12] |  |  |  | Serum |  | Influenza virus B Ab [Titer] in Serum by Complement fixation |
| 1289 | s-infli | mg/l | mg/l | 4753 | 1454 | 74% | name+unit+values | 0.08 | [2.4, 4.3, 5.88, 7.39, 9, 10.92, 12.84, 15.48, 20.6] |  | N[1365] |  | S -Infliksimabi |  | Serum |  | Infliximab [Mass/volume] in Serum or Plasma |
| 1290 | s-infli |  |  | 1532 | 694 | 24% | name+values | 34.79 | [2, 3.6, 5.04, 6.2, 7.68, 8.88, 10.92, 13.92, 18] |  | N[113] | ABOVE 17%, BELOW 11% | S -Infliksimabi |  | Serum |  | Infliximab [Mass/volume] in Serum or Plasma |
| 1291 | s-infliks | mg/l | mg/l | 951 | 352 | 75% | name+unit+values | 0 | [1.8, 2.9, 4.4, 5.5, 6.6, 8, 10, 13, 19] |  |  |  |  |  | Serum |  | Infliximab [Mass/volume] in Serum or Plasma |
| 1292 | s-inflipa |  |  | 4749 | 1430 | 100% | name | 100 |  |  | N[1029] |  |  |  | Serum |  | Infliximab and Infliximab Ab panel - Serum |

