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
Here is group 64.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 246,772,240 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,355,120 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 17,390 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 16,160 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 11,270 |
| 42870305 | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 0 |
| 42870306 | Alkaline phosphatase.intestinal 3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 0 |
| 3035062 | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 2,690 |
| 3036185 | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 44,200 |
| 1091762 | Alpha 1 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 1092292 | Alpha 2 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 3048689 | Calprotectin [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 1.000 | 327,940 |
| 3016087 | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 1,334,960 |
| 3021367 | Citalopram [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 1.000 | 83,690 |
| 43533860 | Galactose-alpha-1,3-galactose (Alpha-Gal) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 24,840 |
| 3009466 | Valproate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 22,610 |
| 3022915 | Valproate Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.970 | 0 |
| 42529010 | Calprotectin [Mass/volume] in Stool | LOINC | TRUE | mg/L | 0.949 | 11,860 |
| 3045684 | Alkaline phosphatase.other fractions [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.938 | 2,740 |
| 3016201 | Valproate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.938 | 2,305,500 |
| 3011163 | Cholesterol.total/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.938 | 75,064,970 |
| 3030552 | Citalopram [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.935 | 0 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.933 | 233,686,740 |
| 42868674 | Cholesterol in HDL/Cholesterol.total [Molar ratio] in Serum or Plasma | LOINC | TRUE | /10*3 | 0.930 | 0 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.925 | 13,290 |
| 3021600 | Valproate Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.923 | 38,110 |
| 3015322 | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.922 | 2,246,980 |
| 3008200 | HTLV I+II Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.919 | 8,310 |
| 3005229 | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.919 | 2,244,770 |
| 3018910 | Alkaline phosphatase.bone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.912 | 55,160 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.909 | 0 |
| 3049783 | Cholesterol in HDL/Cholesterol in HDL+VLDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 0 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.907 | 64,100 |
| 40763350 | Citalopram [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 3045001 | Cholesterol in LDL/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.900 | 71,410 |
| 3043909 | HTLV I+II IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.899 | 0 |
| 3012178 | Ethanol [Mass/volume] in Exhaled gas | LOINC | TRUE | mg/L | 0.899 | 25,840 |
| 40757478 | Albumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.898 | 613,550 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.897 | 0 |
| 1091801 | Beta-Amyloid 1-42 and 1-40 panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.896 | 0 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.896 | 535,060 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.893 | 0 |
| 42870307 | Alkaline phosphatase.placental 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.890 | 0 |
| 3024244 | HTLV I Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.889 | 0 |
| 3002000 | Albumin [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.889 | 20,960 |
| 645900 | Alkaline phosphatase.bone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 646542 | Albumin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 3025643 | Ethanol [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.887 | 464,420 |
| 3007079 | HTLV I+II p26 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.887 | 0 |
| 3046756 | HTLV I+II p21 env Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.886 | 0 |
| 3003279 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma by Heat stability | LOINC | TRUE | U/L | 0.885 | 0 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.884 | 0 |
| 3022620 | Valproate [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.883 | 0 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.883 | 0 |
| 1260115 | Albumin [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | g/L | 0.882 | 0 |
| 3039730 | Alkaline phosphatase.intestinal 3/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.882 | 0 |
| 3009827 | Alpha-2-Macroglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.882 | 117,980 |
| 3023456 | Valproate Free/Valproate.total in Serum or Plasma | LOINC | TRUE | % | 0.880 | 6,870 |
| 3039488 | Alkaline phosphatase.intestinal 2/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.880 | 0 |
| 3013104 | Cholesterol.total/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.880 | 9,710 |
| 3008253 | HTLV I+II p24 Ab [Presence] in Serum or Plasma by Immunoblot | LOINC | TRUE |  | 0.878 | 1,680 |
| 3005982 | HTLV I+II p28 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.877 | 0 |
| 36305571 | Albumin goal [Mass/volume] Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.876 | 0 |
| 3026649 | HTLV I+II gp46 Ab [Presence] in Serum or Plasma by Immunoblot | LOINC | TRUE |  | 0.876 | 0 |
| 3027538 | HTLV I+II p36 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.875 | 0 |
| 3005166 | Alpha 1 globulin [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.875 | 55,930 |
| 3036255 | Didesmethylcitalopram [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.875 | 0 |
| 3026285 | Alpha 1 antitrypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.873 | 522,450 |
| 3049125 | Alpha-1-Microglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.873 | 0 |
| 3000235 | Alkaline phosphatase.placental [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.872 | 11,240 |
| 3038812 | Alkaline phosphatase.liver 1 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.872 | 0 |
| 3010541 | Alpha 2 globulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.871 | 55,520 |
| 3023884 | Cholesterol in HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.871 | 5,105,590 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.871 | 0 |
| 3016296 | HTLV I+II p19 Ab [Presence] in Serum or Plasma by Immunoblot | LOINC | TRUE |  | 0.871 | 3,020 |
| 40762946 | Citalopram [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.871 | 0 |
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.869 | 1,860,420 |
| 3043798 | Albumin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 15,160 |
| 3042572 | Alkaline phosphatase.liver 2 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 0 |
| 3026942 | Alkaline phosphatase.liver 2/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.865 | 2,620 |
| 3021434 | Alkaline phosphatase.liver 1/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.864 | 2,710 |
| 3028993 | Alkaline phosphatase.macro/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.862 | 0 |
| 3044052 | Escitalopram [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.861 | 0 |
| 3025313 | Albumin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.861 | 529,700 |
| 3008877 | Alpha-1-acid glycoprotein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.859 | 0 |
| 40763956 | Albumin [Mass/volume] in Serum or Plasma from Fetus | LOINC | TRUE | g/L | 0.859 | 5,520 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.858 | 71,900 |
| 37169939 | Calprotectin mass content in faeces | SNOMED | TRUE |  | 0.858 | 0 |
| 3027939 | Cholesterol in HDL/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 142,360 |
| 43533702 | Valproate [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.853 | 0 |
| 3012516 | Albumin [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.851 | 18,841,060 |
| 3013676 | Sertraline [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.850 | 0 |
| 3012326 | Beta galactosidase IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 3026848 | Alpha subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.848 | 10,230 |
| 1091804 | Beta globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.847 | 0 |
| 3020043 | Norcitalopram [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.846 | 0 |
| 40758736 | Triglyceride/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.844 | 13,170 |
| 3007164 | IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.844 | 4,188,400 |
| 40762947 | Citalopram [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.842 | 0 |
| 3002109 | Cholesterol in LDL/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.839 | 11,690,630 |
| 40760885 | Valproate.free and Valproate panel - Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 3020155 | Valproate Free [Mass/volume] in Saliva (oral fluid) | LOINC | TRUE | mg/L | 0.835 | 92,940 |
| 3036634 | Albumin [Presence] in 24 hour Urine by Electrophoresis | LOINC | TRUE |  | 0.833 | 29,280 |
| 3010043 | Alpha 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.833 | 146,640 |
| 3965135 | Galactose-alpha-1,3-galactose (Alpha-Gal) IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.833 | 0 |
| 44786752 | Didesmethylcitalopram [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.832 | 0 |
| 3019460 | Gelatin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.830 | 2,260 |
| 40759599 | Ethanol [Mass/volume] in Blood by Gas chromatography | LOINC | TRUE | mg/L | 0.828 | 11,300 |
| 1616462 | Apolipoprotein E and beta amyloid Alzheimer's risk panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.827 | 0 |
| 3026229 | Ethanol [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.825 | 3,190 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.825 | 0 |
| 37172550 | Valproate mass concentration in serum | SNOMED | TRUE |  | 0.824 | 0 |
| 3029759 | Cold agglutinin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.823 | 15,800 |
| 3033893 | Apple IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.823 | 68,200 |
| 3008227 | Lactalbumin alpha IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.822 | 29,340 |
| 3014599 | Egg white IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.821 | 414,710 |
| 3965143 | Calprotectin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.819 | 0 |
| 3004541 | Aldosterone [Moles/volume] in Urine | LOINC | TRUE | pmol/L | 0.819 | 0 |
| 3028471 | Vanilla IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.819 | 6,330 |
| 3018352 | Whole Egg IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.818 | 112,440 |
| 3018279 | Valproate.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.817 | 63,240 |
| 3025393 | Cold agglutinin [Presence] in Serum or Plasma by Agglutination | LOINC | TRUE |  | 0.817 | 1,340 |
| 37173294 | nGal-alpha-1,3-Gal (alpha-Gal) thyroglobulin, bovine specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.817 | 0 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.817 | 295,160 |
| 3019923 | Valproate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.816 | 0 |
| 44816761 | IgA.kappa/IgA.lambda [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.815 | 2,270 |
| 3001788 | Aldosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.815 | 3,460 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.814 | 0 |
| 3021492 | IgG/Albumin [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.813 | 7,700 |
| 4057873 | Ethanol measurement, breath | SNOMED | TRUE |  | 0.813 | 958,530 |
| 3010641 | Ethanol [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.813 | 7,633,380 |
| 3011531 | Valproate [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.811 | 3,750 |
| 3030889 | Ethanol [Mass/volume] in Saliva (oral fluid) | LOINC | TRUE | mg/L | 0.810 | 1,270 |
| 3019985 | Aldosterone [Moles/volume] in 24 hour Urine | LOINC | TRUE | pmol/L | 0.809 | 0 |
| 3004280 | Aldosterone [Moles/volume] in Serum or Plasma --supine | LOINC | TRUE | pmol/L | 0.809 | 0 |
| 3003171 | Aldosterone [Moles/volume] in Serum or Plasma --upright | LOINC | TRUE | pmol/L | 0.807 | 0 |
| 3036275 | Valproate.bound/Valproate.total in Serum or Plasma | LOINC | TRUE | % | 0.804 | 0 |
| 37172779 | Ethanol mass concentration in blood | SNOMED | TRUE |  | 0.802 | 0 |
| 3017626 | IgA.secretory [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.800 | 0 |
| 40758600 | Aldosterone [Moles/volume] in Serum or Plasma --1 hour post dose corticotropin | LOINC | TRUE | pmol/L | 0.799 | 0 |
| 3008960 | Albumin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.798 | 25,290 |
| 3024291 | Alpha 1 globulin [Presence] in Urine | LOINC | TRUE |  | 0.796 | 24,700 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.794 | 0 |
| 3016106 | Ethanol [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.792 | 26,390 |
| 42869135 | Cold agglutinin [Presence] in Serum by 28 degree C incubation | LOINC | TRUE |  | 0.790 | 0 |
| 3028997 | Aldosterone [Moles/volume] in Serum or Plasma --1 hour post 250 ug corticotropin IM | LOINC | TRUE | pmol/L | 0.789 | 0 |
| 3033031 | Aldosterone [Moles/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | pmol/L | 0.788 | 0 |
| 3032983 | Aldosterone [Moles/volume] in Serum or Plasma --30 minutes post 250 ug corticotropin IM | LOINC | TRUE | pmol/L | 0.788 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.787 | 0 |
| 42869133 | Cold agglutinin [Presence] in Serum by 18 degree C incubation | LOINC | TRUE |  | 0.786 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.785 | 0 |
| 3029851 | Aldosterone [Moles/volume] in Serum or Plasma --pre 250 ug corticotropin IM | LOINC | TRUE | pmol/L | 0.785 | 0 |
| 3029396 | Erythrocyte agglutination [Presence] in Blood | LOINC | TRUE |  | 0.785 | 477,140 |
| 42869134 | Cold agglutinin [Presence] in Serum by 22 degree C incubation | LOINC | TRUE |  | 0.784 | 0 |
| 37173623 | Albumin mass concentration in urine | SNOMED | TRUE |  | 0.784 | 0 |
| 3052990 | Drugs of abuse panel - Meconium | LOINC | TRUE |  | 0.783 | 0 |
| 3034356 | Lactoferrin [Mass/volume] in Stool | LOINC | TRUE | kg/L | 0.780 | 29,140 |
| 44816756 | IgA.kappa [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.780 | 2,270 |
| 21494480 | Alcohol intake panel | LOINC | TRUE |  | 0.779 | 0 |
| 46234772 | IgA [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.778 | 0 |
| 3013742 | Prealbumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.778 | 2,829,810 |
| 645410 | Ethanol [Measurement] in Blood | LOINC | FALSE |  | 0.777 | 0 |
| 3013915 | Aldosterone [Mass/volume] in Blood | LOINC | TRUE | ng/L | 0.775 | 2,300 |
| 1175815 | Drugs of abuse panel - Tissue | LOINC | TRUE |  | 0.774 | 0 |
| 3015759 | IgM [Presence] in Serum | LOINC | TRUE |  | 0.773 | 0 |
| 44816757 | IgA.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.771 | 2,270 |
| 3000690 | Aldosterone [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.770 | 0 |
| 1617650 | Phosphorylated tau 181/Amyloid beta 42 peptide [Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.769 | 0 |
| 3011337 | Aldosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.763 | 319,330 |
| 3008143 | IgG [Presence] in Serum | LOINC | TRUE |  | 0.763 | 1,210 |
| 745477 | -amyloid (Abeta42) and phospho tau (181P) (pTau181), electrochemiluminescent immunoassay (ECLIA), cerebral spinal fluid, ratio reported as positive or negative for amyloid pathology | CPT4 | TRUE |  | 0.762 | 0 |
| 3045741 | Immune complex IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.762 | 0 |
| 1001530 | Calprotectin [Mass/volume] in Synovial fluid | LOINC | TRUE | mg/L | 0.759 | 0 |
| 3020509 | Albumin/Globulin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.758 | 91,473,850 |
| 646220 | Cold agglutinin [Measurement] in Serum | LOINC | FALSE |  | 0.757 | 0 |
| 36659857 | Dementia autoimmune Ab panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.756 | 0 |
| 3051607 | IgM Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.755 | 0 |
| 745491 | -amyloid (Abeta42) and total tau (tTau), electrochemiluminescent immunoassay (ECLIA), cerebral spinal fluid, ratio reported as positive or negative for amyloid pathology | CPT4 | TRUE |  | 0.753 | 0 |
| 3005294 | Aldosterone [Mass/volume] in Serum or Plasma --supine | LOINC | TRUE | ng/L | 0.753 | 2,930 |
| 3042044 | Coproporphyrin [Mass/mass] in Stool | LOINC | TRUE |  | 0.751 | 0 |
| 3000831 | Aldosterone [Mass/volume] in Serum or Plasma --upright | LOINC | TRUE | ng/L | 0.750 | 5,470 |
| 40759632 | Porphyrins [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 0.750 | 0 |
| 40484574 | Quantitative measurement of calprotectin in stool specimen | SNOMED | TRUE |  | 0.749 | 15,820 |
| 3051707 | Protein [Mass/volume] in Stool | LOINC | TRUE | g/L | 0.747 | 0 |
| 3042151 | Tau protein/Amyloid beta 42 peptide [Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.733 | 1,850 |
| 1260014 | Dementia evaluation panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.732 | 0 |
| 3031986 | Acetaldehyde and Paraldehyde panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.728 | 0 |
| 1617702 | Prion disease biomarker panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.727 | 0 |
| 3004268 | Protein electrophoresis panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.725 | 1,280 |
| 21494646 | Bile alcohols panel - Urine | LOINC | TRUE |  | 0.711 | 0 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 0.710 | 14,571,980 |
| 44806202 | Alcohol and glycol screening test | SNOMED | TRUE |  | 0.699 | 0 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.698 | 0 |
| 4197836 | Serum ethanol measurement | SNOMED | TRUE |  | 0.690 | 0 |
| 3040639 | Cocaine [Presence] in Specimen | LOINC | TRUE |  | 0.685 | 35,110 |
| 3037023 | Hydrocarbon and Oxygenated Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.682 | 0 |
| 36032166 | Retinol and Alpha tocopherol panel - Serum or Plasma | LOINC | TRUE |  | 0.674 | 0 |
| 3025571 | Allyl alcohol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.673 | 0 |
| 3026400 | Ethanol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.667 | 50,870 |
| 3028300 | Cannabinoids [Presence] in Urine | LOINC | TRUE |  | 0.666 | 647,870 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 0.665 | 9,729,720 |
| 3964626 | Phosphatidylethanol panel - Blood | LOINC | TRUE |  | 0.665 | 0 |
| 645949 | Ethanol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.664 | 0 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.663 | 0 |
| 3035722 | Cocaine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.663 | 617,240 |
| 3011416 | Codeine [Presence] in Urine | LOINC | TRUE |  | 0.663 | 189,180 |
| 4252196 | Plasma ethanol level | SNOMED | TRUE |  | 0.661 | 0 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.660 | 5,203,540 |
| 1002013 | Ceramide panel - Plasma | LOINC | TRUE |  | 0.657 | 0 |
| 3040671 | Codeine [Presence] in Specimen | LOINC | TRUE |  | 0.656 | 18,760 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 0.655 | 1,972,810 |
| 36031458 | Eutylone [Presence] in Urine | LOINC | TRUE |  | 0.654 | 0 |
| 4062656 | Alcohol consumption screening | SNOMED | TRUE |  | 0.630 | 4,185,180 |
| 4269350 | Alcohol measurement | SNOMED | TRUE |  | 0.598 | 2,970,260 |
| 2618148 | Alcohol and/or drug screening | HCPCS | TRUE |  | 0.595 | 1,650,830 |
| 40763830 | Ethanol [Presence] in Specimen by Screen method | LOINC | TRUE |  | 0.594 | 3,670 |
| 21493011 | Fluid intake panel | LOINC | TRUE |  | 0.589 | 0 |
| 3005668 | Ethanol [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.588 | 1,020 |
| 3000051 | Isopropanol [Presence] in Serum or Plasma by Screen method | LOINC | TRUE |  | 0.583 | 3,360 |
| 3031290 | Ethanol+Methanol+Isopropyl alcohol+Acetone [Presence] in Serum, Plasma or Blood | LOINC | TRUE |  | 0.574 | 0 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.515 | 59,780 |
| 3022890 | Cocaine [Presence] in Blood | LOINC | TRUE |  | 0.515 | 21,010 |
| 3052961 | Cannabinoids [Presence] in Specimen by Confirmatory method | LOINC | TRUE |  | 0.511 | 25,500 |
| 37174817 | Finding of presence of substance | SNOMED | TRUE |  | 0.507 | 0 |
| 40763827 | Carboxy tetrahydrocannabinol [Presence] in Specimen | LOINC | TRUE |  | 0.506 | 16,330 |
| 3010687 | Cocaine [Presence] in Unknown substance | LOINC | TRUE |  | 0.505 | 0 |
| 40763841 | Flunitrazepam [Presence] in Specimen | LOINC | TRUE |  | 0.504 | 1,070 |
| 3004527 | Acetone [Presence] in Specimen | LOINC | TRUE |  | 0.501 | 1,870 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2942 | -agglut |  |  | 1534 | 1124 | 100% | name | 100 |  |  | N[693] |  |  |  |  |  | Agglutinin [Presence] in Serum |
| 2943 | -alk-pak |  |  | 101 | 76 | 100% | name | 100 |  |  | N[52] |  |  |  |  |  | Alcohols panel |
| 2944 | -alk-sul |  |  | 147 | 115 | 100% | name | 100 |  |  | N[110] |  |  |  |  |  | Alcohols screen panel |
| 2945 | afosluusto | u/l | u/l | 630 | 555 | 74% | name+unit+values | 0 | [25, 33, 39, 47, 56, 63, 73, 83, 115] | AF[0,66] | N[28] |  |  |  |  |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 2946 | afosluusto |  |  | 217 | 203 | 26% | name+values | 4.15 | [24, 33, 38, 43, 51, 58, 62, 77, 102] | AF[0,66] AM[0,77] | N[18];H[9] |  |  |  |  |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 2947 | afosmaksa1 | u/l | u/l | 673 | 589 | 75% | name+unit+values | 0 | [31, 42, 53, 61, 69, 78, 93, 112, 156] | AF[0,68] | N[27] |  |  |  |  |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 2948 | afosmaksa1 |  |  | 221 | 207 | 25% | name+values | 5.43 | [32, 44, 54, 62, 70, 77, 87, 98, 123] | AF[0,68] AM[0,67] | N[14];H[13] |  |  |  |  |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 2949 | afosmaksa2 | u/l | u/l | 604 | 532 | 74% | name+unit+values | 0.17 | [4, 5, 7, 8, 10, 13, 21, 32, 65] | AF[0,12] | N[28] |  |  |  |  |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 2950 | afosmaksa2 |  |  | 216 | 202 | 26% | name+values | 4.17 | [4, 5, 6, 7, 9, 11, 14, 24, 43] | AF[0,12] AM[0,12] | N[16];H[10] |  |  |  |  |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 2951 | afossuoli | u/l | u/l | 478 | 420 | 53% | name+unit+values | 18.2 | [2, 3, 5, 6, 8, 11, 14, 20, 30] | AF[0,12] | N[20] |  |  |  |  |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 2952 | afossuoli |  |  | 428 | 392 | 47% | name+values | 69.16 | [2, 3, 4, 6, 8, 10, 14, 17, 25] | AF[0,12] AM[0,12] | N[16];H[11] | NEG 63%, BELOW 1% |  |  |  |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 2953 | album | g/l | g/l | 346 | 112 | 71% | name+unit+values | 0 | [35.2, 38.2, 39.1, 40.4, 41.4, 42.8, 43.9, 45.8, 47.3] |  | A[159] |  |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma |
| 2954 | album | mg/l | mg/l | 113 | 31 | 23% | name+unit | 0 |  |  |  |  |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma |
| 2955 | alfa-1 | g/l | g/l | 1630 | 744 | 100% | name+unit+values | 0 | [1.5, 2, 2.3, 2.5, 2.7, 2.8, 3, 3.3, 3.8] |  | A[59] |  |  |  |  |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma |
| 2956 | alfa-2 | g/l | g/l | 1634 | 745 | 100% | name+unit+values | 0 | [5.2, 5.8, 6.2, 6.5, 6.8, 7.1, 7.5, 8, 8.8] |  | A[177] |  |  |  |  |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma |
| 2957 | alkopuhall |  |  | 327 | 18 | 100% | name | 0.31 |  |  |  |  |  |  |  |  | Ethanol [Mass/volume] in Breath |
| 2958 | alvhuumott |  |  | 120 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chain of custody [Presence] |
| 2959 | f-calpro2 | ug/g | ug/g | 395 | 228 | 80% | name+unit+values | 0 | [29, 40, 55, 85, 128, 220, 333, 587, 1258] |  | A[219] |  |  |  | Feces |  | Calprotectin [Mass/mass] in Stool |
| 2960 | iga/prealb |  |  | 2064 | 1776 | 100% | name+values | 0.78 | [5, 6, 8, 9, 11, 13, 16, 22, 39] | AF[,50] AM[,50] MF[,50] MM[,50] | N[1174];A[59];H[89] |  |  |  |  |  | IgA/Prealbumin [Mass Ratio] in Serum or Plasma |
| 2961 | kol.kvot |  |  | 179 | 124 | 100% | name+values | 0 | [2.3, 2.6, 2.87, 3.06, 3.29, 3.6, 4.11, 4.42, 5.37] | AF[0.4,6.6] AM[0.4,6.6] | N[163];A[16] |  |  |  |  |  | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma |
| 2962 | li-alz |  |  | 137 | 127 | 100% | name | 100 |  |  | N[15] |  |  |  | Cerebrospinal fluid |  | Amyloid beta 42 and Tau protein and Phospho-tau panel - Cerebral spinal fluid |
| 2963 | li-alzheim |  |  | 552 | 538 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Amyloid beta 42 and Tau protein and Phospho-tau panel - Cerebral spinal fluid |
| 2964 | p-alko |  |  | 611 | 456 | 100% | name | 100 |  |  | A[66] |  |  | Alkoholit | Plasma |  | Alcohols panel - Plasma |
| 2965 | pt-valvot |  |  | 494 | 115 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Chain of custody [Presence] |
| 2966 | s-aaldos | pmol/l | pmol/l | 125 | 115 | 100% | name+unit+values | 0.8 | [507, 660, 768, 840, 900, 1080, 1140, 1450, 2210] |  |  |  |  |  | Serum |  | Aldosterone [Moles/volume] in Inferior vena cava |
| 2967 | s-afluust | u/l | u/l | 3154 | 2531 | 85% | name+unit+values | 0 | [24, 31, 37, 43, 50, 57, 66, 81, 110] | AF[,69] AM[,69] | N[905];A[407];H[445] |  |  |  | Serum |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 2968 | s-afluust |  |  | 553 | 520 | 15% | name+values | 67.81 | [23, 29, 36, 42, 49, 58, 65, 77, 92] | AF[,69] AM[,69] | N[139];A[17];H[31] |  |  |  | Serum |  | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma |
| 2969 | s-afmakro | u/l | u/l | 2960 | 2368 | 83% | name+unit+values | 0 | [4, 5, 6, 8, 10, 14, 22, 34, 65] | AF[,13] AM[,13] | N[634];A[504];H[754] |  |  |  | Serum |  | Alkaline phosphatase.macro [Enzymatic activity/volume] in Serum or Plasma |
| 2970 | s-afmakro |  |  | 588 | 551 | 17% | name+values | 64.12 | [4, 5, 6, 8, 10, 15, 22, 31, 48] | AF[,13] AM[,13] | N[138];A[32];H[58] |  |  |  | Serum |  | Alkaline phosphatase.macro [Enzymatic activity/volume] in Serum or Plasma |
| 2971 | s-afmaks1 | u/l | u/l | 199 | 173 | 94% | name+unit+values | 0 | [24, 33, 41, 49, 56, 64, 72, 84, 114] |  | A[69] |  |  |  | Serum |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 2972 | s-afmaks2 | u/l | u/l | 205 | 180 | 97% | name+unit+values | 0 | [3, 5, 5, 6, 7, 8, 11, 16, 36] |  | A[58] |  |  |  | Serum |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 2973 | s-afmaksa | u/l | u/l | 3077 | 2464 | 83% | name+unit+values | 0 | [25, 38, 47, 57, 68, 81, 96, 128, 204] | AF[,71] AM[,71] | N[608];A[621];H[841] |  |  |  | Serum |  | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma |
| 2974 | s-afmaksa |  |  | 553 | 522 | 15% | name+values | 69.44 | [33, 46, 58, 72, 80, 84, 95, 123, 240] | AF[,71] AM[,71] | N[130];A[41];H[63] |  |  |  | Serum |  | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma |
| 2975 | s-afmuut | u/l | u/l | 1680 | 1421 | 81% | name+unit+values | 0 | [0, 0, 0, 0, 2, 4, 8, 15, 30] |  | N[968] |  |  |  | Serum |  | Alkaline phosphatase.other [Enzymatic activity/volume] in Serum or Plasma |
| 2976 | s-afmuut |  |  | 384 | 368 | 19% | name | 96.88 |  |  | N[132] |  |  |  | Serum |  | Alkaline phosphatase.other [Enzymatic activity/volume] in Serum or Plasma |
| 2977 | s-afsuol1 | u/l | u/l | 1064 | 914 | 87% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 2, 5, 11] | AF[,13] AM[,13] | N[12];A[78];H[19] |  |  |  | Serum |  | Alkaline phosphatase.intestinal 1 [Enzymatic activity/volume] in Serum or Plasma |
| 2978 | s-afsuol1 |  |  | 158 | 148 | 13% | name+values | 1.27 | [0, 0, 0, 0, 0, 1, 3, 6, 17] | AF[,13] | A[6];H[17] |  |  |  | Serum |  | Alkaline phosphatase.intestinal 1 [Enzymatic activity/volume] in Serum or Plasma |
| 2979 | s-afsuol2 | u/l | u/l | 1070 | 918 | 87% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 2, 4, 9] | AF[,13] AM[,13] | N[12];A[44];H[12] |  |  |  | Serum |  | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum or Plasma |
| 2980 | s-afsuol2 |  |  | 156 | 145 | 13% | name+values | 0.64 | [0, 0, 0, 0, 0, 1, 3, 4, 8] | AF[,13] |  |  |  |  | Serum |  | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum or Plasma |
| 2981 | s-afsuol3 | u/l | u/l | 1075 | 923 | 87% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 2] | AF[,13] AM[,13] | N[12];A[9] |  |  |  | Serum |  | Alkaline phosphatase.intestinal 3 [Enzymatic activity/volume] in Serum or Plasma |
| 2982 | s-afsuol3 |  |  | 157 | 146 | 13% | name+values | 0.64 | [0, 0, 0, 0, 0, 0, 0, 1, 1] | AF[,13] |  |  |  |  | Serum |  | Alkaline phosphatase.intestinal 3 [Enzymatic activity/volume] in Serum or Plasma |
| 2983 | s-afsuoli | u/l | u/l | 189 | 160 | 44% | name+unit+values | 0 | [1, 2, 4, 6, 7, 9, 13, 24, 36] | AF[,13] AM[,13] | A[52];H[8] |  |  |  | Serum |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 2984 | s-afsuoli |  |  | 182 | 167 | 43% | name | 100 |  |  |  | NEG 49%, BELOW 40% |  |  | Serum |  | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma |
| 2985 | s-albu | g/l | g/l | 617 | 171 | 98% | name+unit+values | 0 | [35, 36.9, 38.5, 39.9, 40.8, 41.9, 43.2, 44.8, 46.8] | AF[39,46] AM[39,46] | N[26];A[312] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 2986 | s-album | g/l | g/l | 30234 | 13147 | 100% | name+unit+values | 0 | [31.1, 34.4, 36.3, 37.7, 38.9, 40, 41.1, 42.3, 44] | AF[31,46.5] AM[31,46.5] MF[31,46.5] | N[13715];A[2052];L[1701];H[307] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 2987 | s-alfa-1 | g/l | g/l | 32809 | 14291 | 100% | name+unit+values | 0 | [2.1, 2.4, 2.6, 2.7, 2.9, 3, 3.2, 3.5, 4.1] | AF[2.1,5] AM[2.1,5] MF[2.1,5] | N[14715];A[1297];L[404];H[629] |  |  |  | Serum |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma |
| 2988 | s-alfa-2 | g/l | g/l | 32747 | 14235 | 100% | name+unit+values | 0 | [5.5, 6, 6.3, 6.7, 7, 7.4, 7.8, 8.4, 9.3] | AF[4.7,10.5] AM[4.7,10.5] MF[4.7,10.5] | N[14567];A[1348];L[381];H[730] |  |  |  | Serum |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma |
| 2989 | s-alfa1 | g/l | g/l | 1779 | 978 | 95% | name+unit+values | 0 | [1.5, 1.6, 1.7, 1.8, 2, 2.2, 2.4, 2.7, 3.1] | AF[1,3] AM[1,3] | N[291];A[168] |  |  |  | Serum |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma |
| 2990 | s-alfa2 | g/l | g/l | 1839 | 1023 | 95% | name+unit+values | 0 | [5.7, 6.3, 6.7, 7, 7.3, 7.6, 8.1, 8.6, 9.4] | AF[2,8] AM[2,8] | N[216];A[644] |  |  |  | Serum |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma |
| 2991 | s-alfgale | u/ml | u/ml | 583 | 557 | 68% | name+unit+values | 11.49 | [0, 0, 0, 0, 0, 0, 0.01, 0.01, 0.07] |  | N[249];A[14];H[16] |  |  |  | Serum |  | Galactose-alpha-1,3-galactose (alpha-Gal) IgE Ab [Units/volume] in Serum |
| 2992 | s-alfgale |  |  | 269 | 253 | 32% | name+values | 59.48 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  | BELOW 43% |  |  | Serum |  | Galactose-alpha-1,3-galactose (alpha-Gal) IgE Ab [Units/volume] in Serum |
| 2993 | s-alko |  |  | 530 | 406 | 100% | name | 100 |  |  | N[89] |  | S -Alkoholit |  | Serum |  | Alcohols panel - Serum |
| 2994 | s-htlvjt |  |  | 397 | 350 | 100% | name | 100 |  |  | N[186] |  |  |  | Serum |  | Human T-cell lymphotropic virus 1+2 Ab [Presence] in Serum by Immunoblot |
| 2995 | s-ngmuut |  |  | 23270 | 20988 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2996 | s-oaldos | pmol/l | pmol/l | 200 | 112 | 100% | name+unit+values | 1.5 | [617, 2070, 7570, 14900, 32300, 62000, 83000, 125000, 200000] |  |  |  |  |  | Serum |  | Aldosterone [Moles/volume] in Adrenal vein.right |
| 2997 | s-sital | nmol/l | nmol/l | 117 | 94 | 68% | name+unit+values | 0 | [34, 54, 68, 78, 103, 131, 169, 225, 370] |  | N[17];A[11] |  | S -Sitalopraami |  | Serum |  | Citalopram [Moles/volume] in Serum or Plasma |
| 2998 | s-valdos | pmol/l | pmol/l | 157 | 112 | 100% | name+unit+values | 0.64 | [3420, 10100, 18900, 27800, 42200, 61900, 85900, 108000, 194000] |  |  |  |  |  | Serum |  | Aldosterone [Moles/volume] in Adrenal vein.left |
| 2999 | s-valpr | umol/l | umol/l | 38022 | 6715 | 96% | name+unit+values | 0.07 | [217, 280, 328, 368, 405, 443, 484, 530, 598] | AF[340,700] AM[350,700] MF[300,600] MM[300,600] | N[5830];A[8111];L[4056];H[894] |  | S -Valproaatti |  | Serum |  | Valproate [Moles/volume] in Serum or Plasma |
| 3000 | s-valpr |  |  | 1685 | 1223 | 4% | name | 100 |  | AF[300,700] AM[300,700] MM[300,600] | N[10];A[562];L[320] | BELOW 50% | S -Valproaatti |  | Serum |  | Valproate [Moles/volume] in Serum or Plasma |
| 3001 | s-valpr-v | umol/l | umol/l | 887 | 510 | 78% | name+unit+values | 0 | [26, 30, 35, 40, 45, 50, 57, 68, 86] | AF[30,60] AM[30,60] | N[294];A[135];L[149];H[121] |  | S -Valproaatti, vapaa |  | Serum | Free or unconjugated | Valproate.free [Moles/volume] in Serum or Plasma |
| 3002 | s-valpr-v |  |  | 243 | 188 | 22% | name | 83.54 |  | AF[30,60] | A[70];L[141] | BELOW 77% | S -Valproaatti, vapaa |  | Serum | Free or unconjugated | Valproate.free [Moles/volume] in Serum or Plasma |
| 3003 | s-valpro | umol/l | umol/l | 171 | 44 | 100% | name+unit | 0 |  |  | A[31] |  |  |  | Serum |  | Valproate [Moles/volume] in Serum or Plasma |
| 3004 | s-valproaatti | umol/l | umol/l | 758 | 316 | 97% | name+unit+values | 0 | [215, 292, 347, 390, 418, 456, 494, 543, 622] | AF[350,700] AM[350,700] | N[138];A[202];L[52];H[8] |  |  |  | Serum |  | Valproate [Moles/volume] in Serum or Plasma |
| 3005 | u-alb-0 |  |  | 992 | 423 | 100% | name | 100 |  |  | A[100] | POS 10%, NEG 90% |  |  | Urine |  | Albumin [Presence] in Urine |
| 3006 | u-alvhu4a |  |  | 760 | 672 | 100% | name | 100 |  |  |  | NEG 74% |  |  | Urine |  | Drugs of abuse 4 panel - Urine |
| 3007 | u-alvhu5b |  |  | 912 | 833 | 100% | name | 100 |  |  |  | NEG 58% |  |  | Urine |  | Drugs of abuse 5 panel - Urine |
| 3008 | u-alvhu6a |  |  | 1275 | 1199 | 100% | name | 100 |  |  | N[7] | POS <1%, NEG 45% |  |  | Urine |  | Drugs of abuse 6 panel - Urine |
| 3009 | u-valvott |  |  | 1377 | 1004 | 100% | name | 100 |  |  | N[680] |  |  |  | Urine |  | Chain of custody [Presence] in Urine |
| 3010 | valv.notto |  |  | 535 | 271 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chain of custody [Presence] |

