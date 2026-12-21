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
Here is group 125.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3011897 | Casein IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 41,530 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 667,050 |
| 3007164 | IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 4,188,400 |
| 3003479 | Legionella pneumophila Ag [Presence] in Urine | LOINC | TRUE |  | 1.000 | 44,050 |
| 3044943 | Nickel [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3010015 | Selenium [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3046861 | Legionella sp Ag [Presence] in Urine | LOINC | TRUE |  | 0.967 | 125,130 |
| 3036072 | Legionella pneumophila 1 Ag [Presence] in Urine | LOINC | TRUE |  | 0.962 | 22,580 |
| 36305790 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.954 | 2,400 |
| 3005272 | Casein IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 0 |
| 3027464 | Nickel [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.948 | 0 |
| 3014117 | Lycopene [Moles/volume] in Plasma | LOINC | TRUE | umol/L | 0.948 | 0 |
| 3002623 | Legionella pneumophila Ag [Presence] in Urine by Latex agglutination | LOINC | TRUE |  | 0.947 | 0 |
| 3017242 | Casein IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.944 | 0 |
| 3021320 | Legionella pneumophila Ag [Presence] in Urine by Immunoassay | LOINC | TRUE |  | 0.943 | 87,590 |
| 3036271 | Casein IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 3025942 | Nickel [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.940 | 0 |
| 3003733 | Legionella pneumophila Ag [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3017626 | IgA.secretory [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.936 | 0 |
| 3033152 | Legionella pneumophila 1 Ag [Presence] in Urine by Immunoassay | LOINC | TRUE |  | 0.933 | 16,770 |
| 3001533 | Legionella pneumophila Ag [Presence] in Urine by Immunofluorescence | LOINC | TRUE |  | 0.932 | 0 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.928 | 0 |
| 3036587 | Legionella pneumophila Ag [Presence] in Sputum | LOINC | TRUE |  | 0.922 | 0 |
| 46234772 | IgA [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.922 | 0 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.919 | 211,150 |
| 44816756 | IgA.kappa [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.918 | 2,270 |
| 3019652 | Selenium [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.918 | 47,590 |
| 36305389 | Ustekinumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.918 | 2,010 |
| 3020874 | Milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.916 | 229,430 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.915 | 139,050 |
| 40759242 | IgA [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.912 | 0 |
| 46236374 | Legionella pneumophila 1 Ag [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.912 | 16,320 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 0.909 | 1,972,810 |
| 21491252 | Selenium [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.909 | 0 |
| 3007110 | Nickel [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.908 | 0 |
| 645377 | Casein IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.906 | 0 |
| 3021479 | IgA [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.906 | 14,020 |
| 648579 | Nickel [Measurement] in Urine | LOINC | FALSE |  | 0.905 | 0 |
| 3001488 | Cow milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 280,480 |
| 3003738 | Nickel [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.904 | 0 |
| 3047166 | Epithelial cells [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.902 | 162,840 |
| 44816757 | IgA.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.901 | 2,270 |
| 40764002 | Casein IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 3965878 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay --trough | LOINC | TRUE | mg/L | 0.896 | 0 |
| 3043366 | Epithelial cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.893 | 463,900 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.891 | 59,780 |
| 3045741 | Immune complex IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.890 | 0 |
| 3038357 | Casein IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.889 | 12,210 |
| 40759328 | Casein IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.886 | 1,140 |
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.886 | 71,435,870 |
| 3047712 | IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.881 | 9,720 |
| 3005807 | Platelet function (closure time) collagen+EPINEPHrine induced [Time] in Blood | LOINC | TRUE | s | 0.880 | 59,850 |
| 1091897 | Risankizumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.875 | 0 |
| 37169155 | Nickel molar concentration in urine | SNOMED | TRUE |  | 0.875 | 0 |
| 3009220 | Epithelial cells.squamous [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.874 | 4,177,890 |
| 3025467 | IgA.secretory [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 0 |
| 3014513 | IgA [Mass/volume] in Saliva (oral fluid) | LOINC | TRUE | mg/L | 0.871 | 15,580 |
| 3019376 | IgA [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.871 | 0 |
| 3020297 | Epithelial cells.renal [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.870 | 71,820 |
| 3032482 | Selenium [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.868 | 0 |
| 3023920 | Nickel [Presence] in Urine | LOINC | TRUE |  | 0.868 | 0 |
| 3013666 | Nickel [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | ug/L | 0.867 | 0 |
| 3024145 | Nickel [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.867 | 0 |
| 645787 | Guselkumab [Mass/volume] in Serum or Plasma | LOINC | FALSE |  | 0.866 | 0 |
| 3029879 | Epithelial cells.squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.866 | 208,750 |
| 36305036 | Ustekinumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.863 | 0 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.858 | 62,320 |
| 3046825 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.856 | 0 |
| 36032342 | Epithelial cells [#/area] in Prostatic fluid by Light microscopy | LOINC | TRUE | 1 | 0.854 | 0 |
| 3030306 | Epithelial cells.non-squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.854 | 33,740 |
| 3046491 | IgA.secretory [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.853 | 0 |
| 1091888 | Epithelial cells.renal [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.852 | 0 |
| 3035336 | Opiates [Presence] in Unknown substance | LOINC | TRUE |  | 0.852 | 0 |
| 1092204 | Epithelial cells.squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.851 | 0 |
| 3029162 | Epithelial cells.squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.851 | 6,848,910 |
| 3003483 | IgA.secretory [Mass/volume] in Saliva (oral fluid) | LOINC | TRUE | mg/L | 0.850 | 0 |
| 3027391 | Platelet function (closure time) collagen+ADP induced [Time] in Blood | LOINC | TRUE | s | 0.846 | 34,980 |
| 3039627 | Selenium [Moles/volume] in Red Blood Cells | LOINC | TRUE | umol/L | 0.846 | 0 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.843 | 10,020 |
| 3026895 | Opiates [Presence] in Stool | LOINC | TRUE |  | 0.838 | 0 |
| 3001858 | Opiates [Presence] in Meconium | LOINC | TRUE |  | 0.838 | 5,960 |
| 37155453 | Selenium molar concentration in serum | SNOMED | TRUE |  | 0.837 | 0 |
| 3050765 | Latex IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.837 | 0 |
| 647537 | Epithelial cells [Measurement] in Urine sediment | LOINC | FALSE |  | 0.833 | 0 |
| 36304617 | Golimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.822 | 0 |
| 36031836 | Tocilizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.822 | 0 |
| 3011306 | Selenium [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.822 | 10,440 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.821 | 14,130 |
| 3011592 | Carotene [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.820 | 1,140 |
| 3040934 | Opiates [Presence] in Hair | LOINC | TRUE |  | 0.819 | 0 |
| 37151686 | Selenium molar concentration in plasma | SNOMED | TRUE |  | 0.816 | 0 |
| 3021022 | Opiates [Presence] in Gastric fluid | LOINC | TRUE |  | 0.810 | 0 |
| 3001560 | Silver [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.797 | 0 |
| 3035428 | Opiates [Presence] in Vitreous fluid | LOINC | TRUE |  | 0.796 | 0 |
| 3035138 | Selenium [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.794 | 0 |
| 4188768 | Latex specific IgE antibody measurement | SNOMED | TRUE |  | 0.792 | 0 |
| 3023562 | Opiates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.792 | 1,023,680 |
| 3016750 | Collection duration of Urine | LOINC | TRUE | h | 0.789 | 1,005,460 |
| 3009841 | Latex IgE Ab [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.781 | 0 |
| 3019406 | Latex IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.781 | 42,290 |
| 43055222 | Platelet function.collagen + Adenosine diphosphate induced and EPINEPHrine induced panel - Blood | LOINC | TRUE |  | 0.778 | 2,340 |
| 3966284 | Latex IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.774 | 4,050 |
| 3965128 | Latex recombinant (rHev b) 11 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.772 | 0 |
| 3966434 | Latex recombinant (rHev b) 8 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.768 | 0 |
| 3965700 | Latex recombinant (rHev b) 9 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.767 | 0 |
| 3965651 | Latex recombinant (rHev b) 1 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.767 | 0 |
| 3965167 | Latex glove extract buffered IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.765 | 0 |
| 3001599 | Carotene [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.758 | 17,750 |
| 3013005 | Retinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.757 | 13,370 |
| 3006398 | Tocopherols [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.752 | 11,050 |
| 3000208 | Alpha tocopherol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.752 | 1,000 |
| 46236078 | Lathosterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.751 | 0 |
| 40758348 | Antioxidants [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.748 | 0 |
| 40761565 | Campesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.745 | 0 |
| 3016088 | Carotene.alpha [Moles/volume] in Plasma | LOINC | TRUE | umol/L | 0.744 | 0 |
| 3004775 | Volume in Urine collected for unspecified duration | LOINC | TRUE | mL | 0.743 | 540,620 |
| 3046625 | Platelet aggregation collagen induced lag [Time] in Platelet rich plasma --High dose | LOINC | TRUE | s | 0.718 | 0 |
| 4190575 | Collagen/epinephrine platelet function test | SNOMED | TRUE |  | 0.713 | 10,610 |
| 3046290 | Platelet aggregation collagen induced lag [Time] in Control Platelet rich plasma --High dose | LOINC | TRUE | s | 0.708 | 0 |
| 40759135 | Platelet aggregation collagen induced ATP secretion in Blood --5 ug/mL | LOINC | TRUE |  | 0.682 | 0 |
| 3026893 | Collection duration of Specimen | LOINC | TRUE | h | 0.680 | 47,710 |
| 40759130 | Platelet aggregation collagen induced in Blood --5 ug/mL | LOINC | TRUE |  | 0.680 | 0 |
| 21491241 | Platelet aggregation collagen induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.679 | 0 |
| 40759136 | Platelet aggregation collagen induced ATP secretion in Blood --1 ug/mL | LOINC | TRUE |  | 0.677 | 0 |
| 3037052 | Creatinine [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.677 | 299,840 |
| 3017817 | Protein [Mass] in Urine collected for unspecified duration | LOINC | TRUE | g | 0.674 | 7,700 |
| 3027455 | Urate [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.672 | 0 |
| 3052350 | Collection duration of Dialysis fluid | LOINC | TRUE | h | 0.671 | 0 |
| 3050449 | Albumin [Mass/time] in Urine collected for unspecified duration | LOINC | TRUE |  | 0.671 | 108,160 |
| 3015872 | Creatinine [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.670 | 4,320 |
| 21492887 | Urine collection associated observations panel - 24 hour Urine | LOINC | TRUE |  | 0.667 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5697 | -generik |  |  | 131 | 101 | 69% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5698 | -kemerik |  |  | 327 | 251 | 87% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5699 | -mikerik |  |  | 317 | 260 | 92% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5700 | aika/ed.virt | h | h | 4668 | 3309 | 96% | name+unit+values | 0.04 | [2, 3, 3, 4, 4, 5, 5, 6.5, 8] |  | N[1621] |  |  |  |  |  | Collection duration [Time] of Urine |
| 5701 | aika/ed.virt |  |  | 178 | 169 | 4% | name | 100 |  |  |  |  |  |  |  |  | Collection duration [Time] of Urine |
| 5702 | b-c/epi | s | s | 148 | 128 | 94% | name+unit+values | 0 | [88, 95, 111, 116, 122, 132, 143, 156, 177] |  | N[13];A[29];H[8] |  |  |  | Blood |  | Platelet function.collagen+epinephrine induced [Time] in Blood |
| 5703 | b-genesik |  |  | 219 | 192 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 5704 | b-ko/epi1 | s | s | 555 | 430 | 81% | name+unit+values | 0 | [90, 101, 110, 120, 129, 141, 157, 173, 201] | AF[82,150] | N[158];A[142];L[10];H[66] |  |  |  | Blood |  | Platelet function.collagen+epinephrine induced [Time] in Blood |
| 5705 | b-ko/epi1 |  |  | 129 | 98 | 19% | name | 86.05 |  | AF[82,150] | N[10];A[66];H[35] | ABOVE 77% |  |  | Blood |  | Platelet function.collagen+epinephrine induced [Time] in Blood |
| 5706 | b-ko/epi2 | s | s | 556 | 431 | 82% | name+unit+values | 0 | [89, 102, 112, 122, 132, 143, 154, 172, 208] | AF[82,150] | N[152];A[129];L[16];H[71] |  |  |  | Blood |  | Platelet function.collagen+epinephrine induced [Time] in Blood |
| 5707 | b-ko/epi2 |  |  | 126 | 95 | 18% | name | 85.71 |  | AF[82,150] | N[10];A[65];H[31] | ABOVE 76% |  |  | Blood |  | Platelet function.collagen+epinephrine induced [Time] in Blood |
| 5708 | bm-genesik |  |  | 387 | 213 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  |  |
| 5709 | f-projekti |  |  | 476 | 149 | 100% | name | 100 |  |  | N[47] |  |  |  | Feces |  |  |
| 5710 | igakeli |  |  | 200 | 193 | 100% | name | 100 |  |  | N[36] | ABOVE 18% |  |  |  |  | IgA [Mass/volume] |
| 5711 | lateksi |  |  | 159 | 156 | 94% | name | 100 |  |  |  |  |  |  |  |  | Latex IgE Ab |
| 5712 | linkkiweblabiin |  |  | 35766 | 19363 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5713 | lykopeeni | umol/l | umol/l | 305 | 249 | 100% | name+unit+values | 0 | [0.14, 0.24, 0.33, 0.43, 0.51, 0.57, 0.67, 0.75, 0.95] |  | N[305] |  |  |  |  |  | Lycopene [Moles/volume] in Serum or Plasma |
| 5714 | opi |  |  | 135 | 53 | 100% | name | 100 |  |  |  |  |  |  |  |  | Opiates [Presence] |
| 5715 | p-hyyerik |  |  | 156 | 118 | 92% | name | 100 |  |  |  |  |  |  | Plasma |  |  |
| 5716 | p-se | umol/l | umol/l | 1210 | 608 | 95% | name+unit+values | 0.08 | [0.92, 1.06, 1.16, 1.24, 1.31, 1.38, 1.46, 1.55, 1.7] | AF[0.64,1.52] AM[0.64,1.52] | N[293];A[198];H[219] |  | P -Seleeni |  | Plasma |  | Selenium [Moles/volume] in Serum or Plasma |
| 5717 | projekti1 |  |  | 160 | 30 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5718 | pt-neni |  |  | 146 | 127 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 5719 | s-igakeli |  |  | 45286 | 37030 | 100% | name | 100 |  | AF[0.07,] AM[0.07,] MF[0.07,] MM[0.07,] | N[11440];A[49] | ABOVE 21%, BELOW <1% |  |  | Serum |  | IgA [Mass/volume] in Serum or Plasma |
| 5720 | s-kaseiie | u/ml | u/ml | 251 | 199 | 93% | name+unit+values | 0.8 | [0.01, 0.01, 0.02, 0.05, 0.14, 0.52, 1.2, 3.62, 23.4] |  | N[14];A[94];H[17] |  |  |  | Serum |  | Casein IgE Ab [Units/volume] in Serum |
| 5721 | s-usteki | mg/l | mg/l | 820 | 349 | 90% | name+unit+values | 0.12 | [1, 1.6, 2.1, 2.7, 3.3, 4.1, 4.7, 6, 8.5] |  | N[236] |  |  |  | Serum |  | Ustekinumab [Mass/volume] in Serum or Plasma |
| 5722 | u-epi | e6/l | e6/l | 8723 | 2678 | 98% | name+unit+values | 0 | [0.2, 0.8, 1, 1.7, 2.2, 3.4, 5, 8.8, 18.4] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] |  |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 5723 | u-epi |  |  | 199 | 183 | 2% | name | 100 |  | AF[0,10] |  |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 5724 | u-epit | e6/l | e6/l | 189498 | 74467 | 94% | name+unit+values | 0.13 | [0.2, 1, 1, 1.8, 2, 3.1, 5, 8, 16.3] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[3511];A[19793];H[2070] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 5725 | u-epit | u/field | u/field | 324 | 235 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 2, 4] |  | A[47] |  |  |  | Urine |  | Epithelial cells [#/area] in Urine by Light microscopy |
| 5726 | u-epit |  |  | 10746 | 7848 | 5% | name | 100 |  | AF[0,10] AM[0,10] MF[,10] MM[0,10] | N[1072];A[112];H[18] | NEG <1%, ABOVE 1% |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 5727 | u-legi-o |  |  | 123 | 115 | 100% | name | 100 |  |  |  |  |  | -Legionella (kval) | Urine | Qualitative test (also semi-quantitative) | Legionella pneumophila Ag [Presence] in Urine |
| 5728 | u-ni | umol/l | umol/l | 785 | 359 | 60% | name+unit+values | 0.89 | [0.01, 0.01, 0.02, 0.02, 0.02, 0.03, 0.03, 0.04, 0.06] | AF[,0.05] AM[,0.05] | N[132];H[51] |  | U -Nikkeli |  | Urine |  | Nickel [Moles/volume] in Urine |
| 5729 | u-ni |  |  | 365 | 265 | 28% | name | 92.6 |  |  | N[50] | BELOW 43% | U -Nikkeli |  | Urine |  | Nickel [Moles/volume] in Urine |
| 5730 | uvb,kapeakaistainen |  |  | 172 | 10 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |

