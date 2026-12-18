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
Here is group 44.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 252,239,060 |
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 262,177,290 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 278,180,760 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 282,512,310 |
| 3018418 | pH of Serum or Plasma | LOINC | TRUE | [pH] | 1.000 | 2,714,570 |
| 3003898 | Round cells [#/volume] in Semen | LOINC | TRUE | 10*9/L | 1.000 | 5,980 |
| 3011363 | Streptococcus pneumoniae Ag [Presence] in Urine | LOINC | TRUE |  | 1.000 | 153,240 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 993,040 |
| 21492677 | Synovial fluid analysis panel - Synovial fluid | LOINC | TRUE |  | 1.000 | 0 |
| 3042602 | Urea [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3039815 | Urea [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3031309 | Prolactin monomeric/Prolactin.total in Serum or Plasma | LOINC | TRUE | % | 0.984 | 3,590 |
| 3009220 | Epithelial cells.squamous [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.974 | 4,177,890 |
| 3020297 | Epithelial cells.renal [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.973 | 71,820 |
| 1092204 | Epithelial cells.squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.969 | 0 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 0.962 | 361,155,380 |
| 3040905 | Dermatophagoides sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.956 | 6,820 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.948 | 613,875,770 |
| 3014584 | Bordetella pertussis Ag [Presence] in Specimen | LOINC | TRUE |  | 0.948 | 0 |
| 3012002 | Dermatophagoides microceras IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 0 |
| 3029162 | Epithelial cells.squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.932 | 6,848,910 |
| 3019249 | Bordetella pertussis Ab [Presence] in Specimen | LOINC | TRUE |  | 0.930 | 2,360 |
| 3021302 | Basophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.924 | 1,744,760 |
| 3034104 | Urea nitrogen [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.923 | 133,530 |
| 3046731 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.922 | 154,750 |
| 1091469 | Bordetella pertussis DNA [Presence] in Specimen | LOINC | TRUE |  | 0.922 | 0 |
| 36304353 | Dermatophagoides pteronyssinus recombinant (rDer p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 0 |
| 3030306 | Epithelial cells.non-squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.921 | 33,740 |
| 3013429 | Basophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.921 | 140,363,950 |
| 1092420 | Epithelial cells.non-squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.921 | 0 |
| 36031188 | Dermatophagoides pteronyssinus recombinant (rDer p) 23 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.920 | 0 |
| 3022164 | Urea nitrogen [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.918 | 35,780 |
| 3029879 | Epithelial cells.squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.915 | 208,750 |
| 21494265 | Dermatophagoides pteronyssinus native (nDer p) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.913 | 0 |
| 3001008 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.913 | 11,910,750 |
| 46236341 | Streptococcus pneumoniae Ag [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.913 | 4,040 |
| 46236724 | Urea [Molar ratio] in Serum or Plasma --post dialysis/pre dialysis | LOINC | TRUE | 1 | 0.912 | 0 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.911 | 16,728,500 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.910 | 164,852,120 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.909 | 0 |
| 3027651 | Basophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.909 | 5,629,740 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.908 | 9,500 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.908 | 1,963,280 |
| 3004484 | Streptococcus pneumoniae Ag [Presence] in Sputum | LOINC | TRUE |  | 0.908 | 0 |
| 21491980 | Prolactin monomeric/Prolactin in Serum or Plasma | LOINC | TRUE | % | 0.908 | 0 |
| 3007625 | Streptococcus pneumoniae Ag [Presence] in Specimen | LOINC | TRUE |  | 0.907 | 7,690 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.906 | 2,658,390 |
| 3013650 | Neutrophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 143,776,910 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 0.904 | 174,950 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.904 | 667,050 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.903 | 1,890 |
| 3030548 | Basophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.903 | 1,330,220 |
| 1092035 | Epithelial cells.squamous [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.903 | 0 |
| 1091888 | Epithelial cells.renal [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.903 | 0 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.902 | 1,878,280 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.901 | 142,440,150 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.901 | 15,180,960 |
| 3039904 | Epithelial cells.renal [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.896 | 19,440 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.893 | 0 |
| 3008051 | Streptococcus pyogenes Ag [Presence] in Specimen | LOINC | TRUE |  | 0.890 | 33,370 |
| 3014536 | Streptococcus agalactiae Ag [Presence] in Throat | LOINC | TRUE |  | 0.890 | 4,300 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 529,850 |
| 3008325 | Epithelial cells.squamous [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.888 | 3,252,920 |
| 3036030 | Mite dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.887 | 0 |
| 3008509 | Bordetella parapertussis Ag [Presence] in Specimen | LOINC | TRUE |  | 0.887 | 0 |
| 3007023 | Streptococcus pneumoniae Ag [Presence] in Serum | LOINC | TRUE |  | 0.886 | 17,890 |
| 3017501 | Neutrophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.886 | 3,885,950 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.886 | 4,280 |
| 3041957 | Epithelial cells.non-squamous [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.885 | 259,220 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 18,074,310 |
| 1091810 | Bordetella parapertussis DNA [Presence] in Specimen | LOINC | TRUE |  | 0.884 | 0 |
| 3011175 | Bordetella pertussis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.884 | 0 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.881 | 2,670 |
| 44787049 | Basophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.878 | 0 |
| 3046321 | Neutrophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.878 | 1,329,480 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 143,900 |
| 1617651 | Dermatophagoides pteronyssinus recombinant (rDer p) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.878 | 0 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.876 | 2,932,900 |
| 3021056 | Basophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.876 | 0 |
| 1092089 | Epithelial cells.squamous [Presence] in Urine | LOINC | TRUE |  | 0.873 | 0 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.871 | 17,330 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.871 | 474,580 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 554,860 |
| 3043203 | Urea [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.869 | 0 |
| 1616911 | Urea [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.868 | 237,200 |
| 1092007 | Epithelial cells.non-squamous [Presence] in Urine | LOINC | TRUE |  | 0.867 | 0 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.866 | 1,900 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.866 | 1,185,480 |
| 21491865 | Prolactin.dimeric/Prolactin in Serum or Plasma | LOINC | TRUE | % | 0.865 | 0 |
| 3018094 | Bordetella bronchiseptica Ag [Presence] in Specimen | LOINC | TRUE |  | 0.863 | 0 |
| 3044105 | Urea [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | mmol/L | 0.863 | 0 |
| 37171525 | Round cell number concentration in semen | SNOMED | TRUE |  | 0.862 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.862 | 18,125,380 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.861 | 375,926,800 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.861 | 13,205,110 |
| 3024641 | Urea nitrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.861 | 1,499,880 |
| 3032890 | Immature basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 3026514 | Neutrophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.860 | 36,630 |
| 1091537 | Epithelial cells.squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.859 | 0 |
| 3053158 | Urea [Moles/volume] in Dialysis fluid --overnight | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 46235781 | Urea [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 3018121 | Streptococcus pyogenes Ag [Presence] in Serum | LOINC | TRUE |  | 0.858 | 0 |
| 3014390 | Basophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.857 | 9,610 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.857 | 0 |
| 3045628 | Bordetella pertussis Ag [Presence] in Nasopharynx | LOINC | TRUE |  | 0.857 | 0 |
| 3041412 | Epithelial cells.non-squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.856 | 186,910 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.856 | 0 |
| 3004053 | ERBB2 gene duplication [Presence] in Tissue by FISH | LOINC | TRUE |  | 0.855 | 7,920 |
| 3028021 | Bordetella pertussis Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.855 | 1,120 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.854 | 18,073,290 |
| 3030571 | Basophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.853 | 57,750 |
| 1091041 | Epithelial cells.non-squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.853 | 0 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.852 | 20,710 |
| 3009873 | Streptococcus pneumoniae Ag [Presence] in Specimen by Latex agglutination | LOINC | TRUE |  | 0.852 | 4,590 |
| 3023593 | Bordetella pertussis Ab [Presence] in Serum | LOINC | TRUE |  | 0.852 | 0 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.850 | 0 |
| 1176420 | Epithelial cells.renal [Presence] in Urine sediment | LOINC | TRUE |  | 0.850 | 54,990 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.849 | 0 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.849 | 0 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.848 | 108,200 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.848 | 0 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 5,898,250 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 255,264,390 |
| 3041717 | Basophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.846 | 211,920 |
| 3030902 | Basophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.846 | 0 |
| 40768825 | Basophils [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.845 | 9,380 |
| 3042062 | Epithelial cells.non-squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.843 | 4,094,730 |
| 3008561 | Activated protein C resistance [Time Ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.842 | 29,200 |
| 3014286 | Streptococcus pneumoniae Ag [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.842 | 5,680 |
| 3015023 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.841 | 3,211,370 |
| 3046825 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.840 | 0 |
| 3038899 | Granulocytes [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 4310943 | Synovial fluid analysis | SNOMED | TRUE |  | 0.838 | 1,750 |
| 4216481 | Activated protein C ratio (factor V Leiden deficient plasma) | SNOMED | TRUE |  | 0.837 | 0 |
| 37171541 | Monomeric prolactin/total prolactin ratio in serum | SNOMED | TRUE |  | 0.836 | 0 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.835 | 211,150 |
| 3043138 | Epithelial cells.renal [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.833 | 66,010 |
| 3000606 | Spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.833 | 52,490 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.831 | 0 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.830 | 0 |
| 3036684 | Cells other than spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.830 | 0 |
| 3012734 | Streptococcus pneumoniae Ag [Presence] in Sputum by Immunofluorescence | LOINC | TRUE |  | 0.829 | 0 |
| 3002949 | Streptococcus pyogenes Ag [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.829 | 0 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.829 | 0 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.828 | 3,361,380 |
| 43533710 | Streptococcus pneumoniae Ag [Presence] in Isolate by Latex agglutination | LOINC | TRUE |  | 0.827 | 0 |
| 1246792 | Detection of Streptococcus pneumoniae antigen in urine | SNOMED | TRUE |  | 0.826 | 0 |
| 3015679 | Neutrophils [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.824 | 0 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.824 | 207,270 |
| 3004879 | Leukocytes [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.824 | 12,120 |
| 3038101 | Streptococcus agalactiae Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.823 | 1,560 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.822 | 0 |
| 3008919 | Primary Spermatocytes [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.822 | 0 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.821 | 5,911,060 |
| 36304129 | Round cells [Presence] in Semen by Light microscopy | LOINC | TRUE |  | 0.821 | 0 |
| 43054980 | Round cells [#/volume] in Prostatic fluid by Manual count | LOINC | TRUE | 10*6/L | 0.819 | 0 |
| 4133682 | Monomeric/total prolactin ratio measurement | SNOMED | TRUE |  | 0.818 | 0 |
| 4030799 | Blood gases, capillary measurement | SNOMED | TRUE |  | 0.817 | 7,160 |
| 1091356 | Transitional cells [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.817 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.815 | 1,655,540 |
| 3041994 | Transitional cells [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.814 | 2,080 |
| 21491863 | Macroprolactin/Prolactin in Serum or Plasma | LOINC | TRUE | % | 0.810 | 0 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.809 | 0 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.806 | 11,134,140 |
| 44816752 | ERBB2 gene copy number/nucleus in Tissue by FISH | LOINC | TRUE | 1 | 0.805 | 2,080 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 0.805 | 554,540 |
| 3021788 | Differential panel - Synovial fluid | LOINC | TRUE |  | 0.805 | 7,630 |
| 4260899 | Monomeric prolactin measurement | SNOMED | TRUE |  | 0.797 | 0 |
| 3040976 | Activated protein C resistance [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.795 | 3,070 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.795 | 0 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.788 | 0 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.787 | 39,847,170 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.787 | 5,390,340 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.787 | 0 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.786 | 0 |
| 37173171 | APCR (activated protein C resistance) presence in plasma | SNOMED | TRUE |  | 0.786 | 0 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.783 | 139,050 |
| 1988547 | Superficial transitional cells [#/volume] in Urine sediment by Computer assisted method | LOINC | TRUE | 10*6/L | 0.782 | 0 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 4306426 | Plasma activated protein C resistance | SNOMED | TRUE |  | 0.781 | 0 |
| 3044941 | Cell count panel - Synovial fluid | LOINC | TRUE |  | 0.778 | 2,680 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.776 | 2,080,280 |
| 3004268 | Protein electrophoresis panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.775 | 1,280 |
| 3045777 | Cell count and Differential panel - Synovial fluid | LOINC | TRUE |  | 0.774 | 0 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.774 | 0 |
| 3048887 | Activated protein C resistance [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.773 | 0 |
| 3035851 | Transitional cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.770 | 2,001,330 |
| 4222561 | Activated protein C resistance assay | SNOMED | TRUE |  | 0.770 | 350,370 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.769 | 0 |
| 40758523 | Protein and Glucose panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.767 | 15,900 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.766 | 48,240 |
| 40484161 | Measurement of blood gases in venous cord blood | SNOMED | TRUE |  | 0.763 | 37,530 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.762 | 5,934,010 |
| 3044298 | Cell count and Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.761 | 30,610 |
| 3032627 | TORCH panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.759 | 0 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.758 | 2,795,540 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.757 | 2,300,850 |
| 3028788 | Bacterial Ag panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.757 | 0 |
| 3032386 | ERBB2 gene copy number/Chromosome 17 copy number in Tissue by FISH | LOINC | TRUE |  | 0.756 | 5,900 |
| 3044290 | Cell count panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.756 | 15,300 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.754 | 3,403,090 |
| 3016018 | Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.754 | 15,140 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.752 | 0 |
| 44816777 | ERBB2 gene (HER2) duplication associated observations panel - Tissue by FISH | LOINC | TRUE |  | 0.752 | 0 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.750 | 3,770 |
| 1617486 | ERBB2 gene duplication in Tumor by FISH | LOINC | TRUE |  | 0.749 | 0 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.748 | 1,095,870 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.747 | 59,584,140 |
| 4057464 | Synovial fluid examination | SNOMED | TRUE |  | 0.746 | 0 |
| 3032093 | Cytomegalovirus IgG and IgM panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.746 | 0 |
| 36660602 | Encephalopathy autoimmune Ab panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.745 | 0 |
| 43055014 | HER2 [Presence] in Tissue by Immunoassay | LOINC | TRUE |  | 0.743 | 0 |
| 1260014 | Dementia evaluation panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.742 | 0 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.741 | 684,850 |
| 3019066 | HER2 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.736 | 9,180 |
| 40492414 | Measurement of blood gases in mixed venous blood specimen | SNOMED | TRUE |  | 0.732 | 225,280 |
| 40491344 | Measurement of pH of serum or plasma of fetal blood specimen | SNOMED | TRUE |  | 0.732 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.732 | 0 |
| 3038908 | pH of Blood product unit | LOINC | TRUE | [pH] | 0.730 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.730 | 682,320 |
| 40765802 | TOP2A gene 17q21-22 deletion and duplication mutation analysis [Presence] in Tissue by FISH | LOINC | TRUE |  | 0.729 | 0 |
| 3029242 | Protein C/Coagulation factor X [Mass Ratio] in Platelet poor plasma | LOINC | TRUE |  | 0.729 | 0 |
| 40485069 | Measurement of pH of plasma of arterial blood specimen at 37 degrees Celsius | SNOMED | TRUE |  | 0.728 | 0 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.727 | 0 |
| 3041849 | Gas panel - Venous cord blood | LOINC | TRUE |  | 0.727 | 4,140 |
| 3048571 | Activated protein C resistance panel - Platelet poor plasma | LOINC | TRUE |  | 0.724 | 0 |
| 3018672 | pH of Body fluid | LOINC | TRUE | [pH] | 0.720 | 3,876,790 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.720 | 1,537,530 |
| 3007211 | Activated protein C resistance [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.720 | 9,720 |
| 3024762 | Glucose [Mass/volume] in Serum or Plasma --8 hours fasting | LOINC | TRUE | mg/L | 0.720 | 437,840 |
| 3025211 | Glucose [Mass/volume] in Serum or Plasma --10 hours fasting | LOINC | TRUE | mg/L | 0.715 | 82,150 |
| 1002133 | Osmolality of Serum or Plasma--5 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.714 | 0 |
| 3002009 | Glucose [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.713 | 161,860 |
| 3019225 | pH of Specimen | LOINC | TRUE | [pH] | 0.713 | 881,140 |
| 3030171 | Hydrogen ion [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.712 | 0 |
| 3009482 | Gastrin [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.711 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.710 | 0 |
| 1002379 | Osmolality of Serum or Plasma--7 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.709 | 0 |
| 1002040 | Osmolality of Serum or Plasma--6 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.709 | 0 |
| 3033146 | HER4 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.707 | 0 |
| 3034027 | BRCA2 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.705 | 0 |
| 36304424 | Microbiology CNAMTS panel - Synovial fluid | LOINC | TRUE |  | 0.700 | 0 |
| 4269727 | Synovial fluid cell count - finding | SNOMED | TRUE |  | 0.679 | 0 |
| 4018047 | Protein electrophoresis, synovial fluid | SNOMED | TRUE |  | 0.676 | 0 |
| 3049772 | Pathologist interpretation of Synovial fluid tests | LOINC | TRUE |  | 0.673 | 0 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.645 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1989 | -pyör.s. | e6/ml | e6/ml | 1651 | 1201 | 99% | name+unit+values | 0 | [0.1, 0.2, 0.3, 0.5, 0.7, 1, 1.3, 1.9, 3.3] |  | N[764] |  |  |  |  |  | Round cells [#/volume] in Semen |
| 1990 | ab-vkperus |  |  | 2759 | 1392 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas panel - Arterial blood |
| 1991 | b-neu | % | % | 2479 | 1037 | 40% | name+unit+values | 0 | [40, 46, 50, 54, 57, 60, 63, 67, 72] | AF[41,81] AM[41,81] MF[41,81] | A[360] |  |  |  | Blood |  | Neutrophils/100 leukocytes in Blood |
| 1992 | b-neu | e9/l | e9/l | 3653 | 1173 | 60% | name+unit+values | 0 | [1.97, 2.44, 2.8, 3.17, 3.58, 4.02, 4.61, 5.53, 6.91] | AF[1.5,6.7] AM[1.5,6.7] MF[1.5,6.7] | A[531] |  |  |  | Blood |  | Neutrophils [#/volume] in Blood |
| 1993 | b-perusverenkuva |  |  | 95461 | 17266 | 100% | name | 100 |  |  | N[1163] |  |  |  | Blood |  | CBC panel - Blood |
| 1994 | b-pvk | % | % | 1067 | 687 | 0% | name+unit+values | 0 | [13, 13, 13, 13, 14, 14, 14, 15, 42] | AF[,15] AM[,14] | N[90];H[51] |  | B -Perusverenkuva |  | Blood |  | Erythrocyte distribution width [Ratio] in Blood |
| 1995 | b-pvk |  |  | 1119310 | 97290 | 100% | name | 100 |  |  | N[27831];A[22] | POS <1% | B -Perusverenkuva |  | Blood |  | CBC panel - Blood |
| 1996 | b-tvk | % | % | 787 | 538 | 0% | name+unit+values | 0 | [0, 0, 1, 1, 1, 1, 1, 3, 40] | AF[0,1] AM[0,1] | N[579];A[23];H[13] |  | B -Täydellinen verenkuva |  | Blood |  | Basophils/100 leukocytes in Blood |
| 1997 | b-tvk | e9/l | e9/l | 637 | 491 | 0% | name+unit+values | 0 | [0.02, 0.03, 0.03, 0.04, 0.04, 0.05, 0.06, 0.07, 0.12] | AF[0.01,0.09] AM[0.01,0.09] | N[535];A[28] |  | B -Täydellinen verenkuva |  | Blood |  | Basophils [#/volume] in Blood |
| 1998 | b-tvk |  |  | 495921 | 104983 | 100% | name | 100 |  |  | N[26764];A[23] |  | B -Täydellinen verenkuva |  | Blood |  | CBC W Differential panel - Blood |
| 1999 | b-täydellinenverenkuva |  |  | 39891 | 12432 | 100% | name | 100 |  |  | N[149] |  |  |  | Blood |  | CBC W Differential panel - Blood |
| 2000 | b.pertus |  |  | 619 | 441 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Bordetella pertussis [Presence] in Specimen |
| 2001 | cb-vkperus |  |  | 1032 | 412 | 100% | name | 100 |  |  |  |  |  |  | Capillary blood |  | Blood gas panel - Capillary blood |
| 2002 | d.pteronys |  |  | 603 | 574 | 82% | name+values | 80.43 | [0.35, 0.48, 0.54, 0.82, 1.2, 1.79, 2.77, 4.21, 11.1] | AF[,0.35] AM[,0.35] | N[10];A[104] | BELOW 80% |  |  |  |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 2003 | li-perust |  |  | 2389 | 1710 | 100% | name | 100 |  |  | N[7] |  |  |  | Cerebrospinal fluid |  | Cerebral spinal fluid analysis panel - Cerebral spinal fluid |
| 2004 | p-apcres. | form | form | 3154 | 2854 | 99% | name+unit+values | 0 | [2.5, 2.7, 2.8, 2.9, 2.9, 3, 3, 3.1, 3.2] | AF[2.2,] AM[2.2,] MF[2.2,] MM[2.2,] | N[322];A[163];L[31];H[35] |  |  |  | Plasma |  | Activated protein C resistance [Ratio] in Plasma |
| 2005 | p-posturea | mmol/l | mmol/l | 1584 | 157 | 92% | name+unit+values | 0.06 | [2.6, 3.2, 3.7, 4.3, 4.8, 5.4, 6.1, 6.8, 8.1] |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 2006 | p-preurea | mmol/l | mmol/l | 2928 | 178 | 90% | name+unit+values | 0 | [11.6, 13.4, 14.9, 16.4, 17.7, 19, 20.4, 22.2, 24.9] |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 2007 | paastoseeruminph |  |  | 2310 | 998 | 100% | name+values | 0.22 | [7.35, 7.37, 7.39, 7.4, 7.41, 7.42, 7.43, 7.44, 7.45] |  | N[8] |  |  |  |  |  | pH of Serum or Plasma --fasting |
| 2008 | perus-s |  |  | 1124 | 514 | 100% | name | 100 |  |  |  |  |  |  |  | Stimulation, stimulated |  |
| 2009 | ps-nieluag |  |  | 2330 | 2108 | 100% | name | 100 |  |  |  | NEG 4% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 2010 | pt-erist |  |  | 1541 | 953 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2011 | s-prlrec | % | % | 2667 | 1878 | 96% | name+unit+values | 0.04 | [63, 69, 71, 74, 76, 77, 79, 82, 86] | AF[60,] | N[613] |  |  |  | Serum |  | Prolactin.monomeric/Prolactin.total in Serum or Plasma |
| 2012 | s-seer.tip |  |  | 702 | 40 | 100% | name | 100 |  |  | N[139] |  |  |  | Serum |  |  |
| 2013 | s-seerumi |  |  | 867 | 597 | 100% | name | 100 |  |  | N[166] |  |  |  | Serum |  |  |
| 2014 | s-seerumn |  |  | 947 | 564 | 100% | name | 100 |  |  | N[200] |  |  |  | Serum |  |  |
| 2015 | seeruminph | 1 | 1 | 1027 | 687 | 82% | name+unit+values | 0 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.43, 7.45] |  |  |  |  |  |  |  | pH of Serum or Plasma |
| 2016 | sp-pesu |  |  | 1185 | 622 | 100% | name | 100 |  |  |  |  |  |  | Sperm / semen |  |  |
| 2017 | sy-perust |  |  | 1367 | 1076 | 100% | name | 100 |  |  | N[25] |  |  |  | Synovial fluid |  | Synovial fluid analysis panel - Synovial fluid |
| 2018 | ts-hercish |  |  | 1828 | 1638 | 100% | name | 100 |  |  | N[12] |  |  |  | Tissue |  | ERBB2 gene [Presence] in Tissue by CISH |
| 2019 | täydellinenverenkuva |  |  | 21183 | 4480 | 100% | name | 100 |  |  | N[1040] |  |  |  |  |  | CBC W Differential panel - Blood |
| 2020 | u-levyep | e6/l | e6/l | 235415 | 74712 | 95% | name+unit+values | 0 | [0, 0, 0, 0, 0.6, 1, 2, 4, 10] | AF[,10] AM[,10] MF[,10] MM[,10] | N[139283];A[6803];H[16371] |  |  |  | Urine |  | Epithelial cells.squamous [#/volume] in Urine |
| 2021 | u-levyep |  |  | 11335 | 8478 | 5% | name | 100 |  | AF[,10] AM[,10] MF[,10] | N[2793];A[155];H[797] | ABOVE 8%, BELOW <1% |  |  | Urine |  | Epithelial cells.squamous [#/volume] in Urine |
| 2022 | u-levyepi | u/field | u/field | 1272 | 519 | 90% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 1, 2] |  |  |  |  |  | Urine |  | Epithelial cells.squamous [#/area] in Urine sediment by Light microscopy |
| 2023 | u-pien.ep | e6/l | e6/l | 1002 | 851 | 95% | name+unit+values | 0 | [0, 0.1, 0.2, 0.4, 0.5, 0.8, 1.1, 1.7, 3.1] |  | H[7] |  |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 2024 | u-pienep | e6/l | e6/l | 218798 | 69568 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 4] | AF[,10] AM[,10] MF[,10] MM[,10] | N[149885];A[5046];H[4060] |  |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 2025 | u-pienep |  |  | 10036 | 7523 | 4% | name | 100 |  | AF[,10] AM[,1] | N[2804];A[6];H[38] | ABOVE <1%, BELOW <1% |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 2026 | u-pneuag |  |  | 2059 | 1665 | 100% | name | 100 |  |  | A[118] | POS 6%, NEG 94% |  |  | Urine |  | Streptococcus pneumoniae Ag [Presence] in Urine |
| 2027 | u-tub.ep |  |  | 2024 | 585 | 94% | name | 100 |  |  | N[2024] |  |  |  | Urine |  | Epithelial cells.renal [#/volume] in Urine |
| 2028 | u-överg.ep |  |  | 2027 | 587 | 94% | name | 100 |  |  | N[2027] |  |  |  | Urine |  | Epithelial cells.transitional [#/volume] in Urine |
| 2029 | vb-vkperus |  |  | 5512 | 1334 | 100% | name | 100 |  |  | A[3497] |  |  |  | Venous blood |  | Blood gas panel - Venous blood |
| 2030 | zb-vkperus |  |  | 3759 | 607 | 100% | name | 100 |  |  |  |  |  |  | Central blood |  | Blood gas panel - Central venous blood |

