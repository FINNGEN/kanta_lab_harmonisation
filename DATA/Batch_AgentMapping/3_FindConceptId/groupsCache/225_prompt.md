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
Here is group 225.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3001079 | Blood group antibody screen [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 2,520,530 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3019145 | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 53,260 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 4089159 | Grip strength | SNOMED | TRUE |  | 1.000 | 2,306,050 |
| 40762499 | Oxygen saturation in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 1.000 | 430,503,000 |
| 3018418 | pH of Serum or Plasma | LOINC | TRUE | [pH] | 1.000 | 2,714,570 |
| 3013603 | Prostate specific Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 64,853,740 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.974 | 0 |
| 3001784 | Prostate Specific Ag Free/Prostate specific Ag.total in Serum or Plasma | LOINC | TRUE | % | 0.970 | 2,174,130 |
| 3023030 | Cortisol Free [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.970 | 5,250 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 3011465 | Choriogonadotropin.beta subunit free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.965 | 17,610 |
| 3019497 | Choriogonadotropin.beta subunit free [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.956 | 2,860 |
| 40758990 | Choriogonadotropin.beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.952 | 150,100 |
| 4087260 | Peak expiratory flow rate | SNOMED | TRUE |  | 0.951 | 1,465,220 |
| 3016103 | Fatty acids [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.951 | 3,620 |
| 46235129 | Cortisol Free [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.946 | 0 |
| 3037431 | Blood group antibody screen.cell II [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.942 | 10,280 |
| 647911 | Choriogonadotropin.beta subunit free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.939 | 0 |
| 3020614 | Blood group antibody screen.cell I [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.938 | 0 |
| 42529229 | Prostate specific Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.934 | 470,000 |
| 40758988 | Choriogonadotropin.beta subunit free [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.934 | 0 |
| 3016351 | Blood group antibody screen [Presence] in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.934 | 1,444,220 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.933 | 73,930 |
| 3020911 | Cortisol [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.932 | 0 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 3016576 | Blood group antibody screen [Presence] in Serum or Plasma from Donor | LOINC | TRUE |  | 0.928 | 3,570 |
| 3009471 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.927 | 125,160 |
| 903650 | Cigarettes pack-years smoked during life | OMOP Extension | TRUE |  | 0.926 | 0 |
| 3037249 | Prostate specific Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 0 |
| 3027328 | Cortisol Free [Moles/time] in 24 hour Urine by HPLC | LOINC | TRUE | nmol/(24.h) | 0.922 | 0 |
| 3038136 | Choriogonadotropin.beta subunit [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.922 | 602,210 |
| 44817152 | Blood group antibody screen [Presence] in Serum or Plasma by GEL | LOINC | TRUE |  | 0.922 | 2,990 |
| 3016836 | Blood group antibody screen [Presence] in Serum or Plasma by Prewarmed | LOINC | TRUE |  | 0.920 | 0 |
| 3011996 | Choriogonadotropin.beta subunit [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.918 | 604,090 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 3020630 | Protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.916 | 233,663,530 |
| 3008953 | Blood group antibody screen [Presence] in Serum or Plasma by Warm absorption | LOINC | TRUE |  | 0.913 | 0 |
| 3046011 | Blood group antibody screen [Presence] in Serum or Plasma by Saline method | LOINC | TRUE |  | 0.913 | 0 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.913 | 2,660 |
| 3014715 | Blood group antibody screen [Presence] in Serum or Plasma by Elution | LOINC | TRUE |  | 0.912 | 1,610 |
| 3014564 | Cortisol Free [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.911 | 74,100 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 0.907 | 52,179,580 |
| 3030823 | Cortisol [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.906 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.904 | 919,580 |
| 3029054 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --5th specimen fasting | LOINC | TRUE | mmol/L | 0.903 | 0 |
| 3042793 | Prostate specific Ag.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.903 | 35,240 |
| 1002102 | Choriogonadotropin.intact+Beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.903 | 0 |
| 3032218 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --3rd specimen fasting | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3026283 | Cortisol Free [Moles/volume] in 24 hour Urine by HPLC | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 3037739 | Cortisol Free [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.902 | 4,930 |
| 3029555 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --1st specimen fasting | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3964735 | Blood group antibody screen [Presence] in Blood from Newborn | LOINC | TRUE |  | 0.901 | 0 |
| 645803 | Choriogonadotropin.beta subunit [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3002225 | Fatty acids [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.900 | 25,590 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 483,130 |
| 40761580 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --6th specimen fasting | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 40771890 | Blood group antibody screen [Presence] in Cord blood | LOINC | TRUE |  | 0.899 | 1,410 |
| 3039443 | Prostate specific Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.898 | 219,780 |
| 4106714 | Peak expiratory flow measurement | SNOMED | TRUE |  | 0.898 | 3,370,090 |
| 40765159 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --10th specimen fasting | LOINC | TRUE | mmol/L | 0.898 | 0 |
| 43055410 | Prostate Specific Ag Free/Prostate specific Ag.total [Pure mass fraction] in Serum or Plasma | LOINC | TRUE |  | 0.896 | 0 |
| 3032697 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --4th specimen fasting | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 40761579 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --7th specimen fasting | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 40765157 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --8th specimen fasting | LOINC | TRUE | mmol/L | 0.894 | 0 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.894 | 0 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.894 | 1,397,470 |
| 3012503 | Cortisol Free [Moles/time] in 24 hour Urine by Radioimmunoassay (RIA) | LOINC | TRUE | nmol/(24.h) | 0.893 | 0 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 3032915 | Prostate specific Ag [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3023122 | Fatty acids.very long chain [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.889 | 0 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.889 | 10,082,680 |
| 3046858 | Cortisol Free [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.889 | 7,390 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3038011 | Prostate specific Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.884 | 0 |
| 3052038 | Prostate specific Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.884 | 385,950 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3002924 | Fatty acids.nonesterified [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.880 | 14,880 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.874 | 21,201,480 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.870 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 4030741 | Hand grip | SNOMED | TRUE |  | 0.870 | 0 |
| 3045669 | Fatty acid comprehensive (C8-C26) panel - Serum or Plasma | LOINC | TRUE |  | 0.868 | 0 |
| 3045930 | Fatty acid mitochondrial (C8-C18) panel - Serum or Plasma | LOINC | TRUE |  | 0.868 | 0 |
| 3032897 | Saturated fatty acids [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.867 | 3,620 |
| 3036472 | Blood group antibodies identified in Serum or Plasma | LOINC | TRUE |  | 0.867 | 50,730 |
| 3043238 | Trisomy 21 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.863 | 253,240 |
| 3042943 | Fatty acid essential (C12-C22) panel - Serum or Plasma | LOINC | TRUE |  | 0.862 | 0 |
| 40762329 | Prostate Specific Ag Free/Prostate specific Ag.total in Body fluid | LOINC | TRUE | % | 0.861 | 3,770 |
| 3023105 | Blood group antibodies identified in Blood product unit | LOINC | TRUE |  | 0.859 | 0 |
| 36304001 | Fatty acid omega-3 and omega-6 panel - Serum or Plasma | LOINC | TRUE |  | 0.857 | 0 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.857 | 3,715,640 |
| 618886 | Peak expiratory flow rate after exercise | SNOMED | TRUE |  | 0.856 | 0 |
| 4066034 | Peak expiratory pressure | SNOMED | TRUE |  | 0.852 | 0 |
| 649172 | Prostate Specific Ag Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.852 | 0 |
| 3050160 | 3-Hydroxy fatty acid panel - Serum or Plasma | LOINC | TRUE |  | 0.848 | 0 |
| 4208965 | Expected peak expiratory flow rate | SNOMED | TRUE |  | 0.848 | 644,840 |
| 40768797 | Stomach Pathology biopsy report | LOINC | TRUE |  | 0.847 | 0 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.847 | 39,235,080 |
| 3016014 | Fatty acids.esterified [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.846 | 0 |
| 3001138 | Prostate Specific Ag Free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.842 | 109,040 |
| 40762508 | Oxygen saturation in Arterial blood by Pulse oximetry --resting | LOINC | TRUE |  | 0.837 | 0 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.835 | 827,210 |
| 40762328 | Prostate Specific Ag Free/Prostate specific Ag.total in Pleural fluid | LOINC | TRUE | % | 0.834 | 0 |
| 44805437 | Grip strength of left hand | SNOMED | TRUE |  | 0.833 | 0 |
| 40762501 | Oxygen saturation in Arterial blood by Pulse oximetry --on room air | LOINC | TRUE |  | 0.832 | 0 |
| 3035472 | Albumin/Protein.total in Serum or Plasma | LOINC | TRUE | % | 0.830 | 2,091,870 |
| 4090330 | Single peak expiratory flow rate | SNOMED | TRUE |  | 0.830 | 0 |
| 3047352 | Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.825 | 257,130 |
| 3046729 | Fatty acid very long chain (C22-C26) panel - Serum or Plasma | LOINC | TRUE |  | 0.825 | 0 |
| 3012997 | Blood group antibodies identified in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.825 | 0 |
| 3011653 | Blood group antibodies identified in Serum or Plasma from Donor | LOINC | TRUE |  | 0.822 | 0 |
| 37156003 | pO2 (oxygen percent saturation) in arterial blood by pulse oximetry | SNOMED | TRUE |  | 0.821 | 0 |
| 4090327 | Maximum expiratory flow rate | SNOMED | TRUE |  | 0.821 | 0 |
| 44805438 | Grip strength of right hand | SNOMED | TRUE |  | 0.821 | 0 |
| 3036349 | Prostate Specific Ag Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.821 | 7,430 |
| 4016792 | I blood group antibody identification | SNOMED | TRUE |  | 0.820 | 0 |
| 40761863 | Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.820 | 4,160 |
| 40481341 | Measurement of protein and glucose in urine specimen using reagent test strip | SNOMED | TRUE |  | 0.816 | 0 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 40758994 | Palmitate (C16:0)/Laurate (C12:0) [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 1469680 | Protein [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.815 | 0 |
| 4193576 | Peak expiratory flow rate after bronchodilation | SNOMED | TRUE |  | 0.814 | 163,440 |
| 44509509 | Measurement of peak expiratory flow rate | OPCS4 | TRUE |  | 0.814 | 0 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.813 | 211,150 |
| 40762506 | Oxygen saturation in Arterial blood by Pulse oximetry --pre physiotherapy | LOINC | TRUE |  | 0.813 | 0 |
| 3024723 | Cholesterol/Triglyceride [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.808 | 401,380 |
| 3000389 | Fatty acids.very long chain C26:0 (Hexacosanoate)/C22:0 (Docosanoate) [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.808 | 0 |
| 3050232 | Fatty acids.very long chain C26:1 (Hexacosenoate)/C22:0 (Docosanoate) [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.808 | 0 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.807 | 19,218,720 |
| 21491427 | Fatty acids.very long chain C26:1 (Hexacosenoate)/C22:0 (Docosanoate) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.807 | 0 |
| 3044287 | Blood group antibodies identified in Blood by Chromogenic method | LOINC | TRUE |  | 0.806 | 0 |
| 3005250 | Fatty acids.very long chain C24:0 (Tetracosanoate)/C22:0 (Docosanoate) [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.806 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.805 | 0 |
| 3026306 | Fatty acids.very long chain C26:0 (Hexacosanoate)/C22:0 (Docosanoate) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.803 | 0 |
| 4193585 | Peak expiratory flow rate before bronchodilation | SNOMED | TRUE |  | 0.800 | 646,890 |
| 37208676 | Protein mass concentration in serum | SNOMED | TRUE |  | 0.800 | 0 |
| 3049207 | Fetal Trisomy 21 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.799 | 248,480 |
| 36031280 | Stenotrophomonas maltophilia DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.799 | 5,810 |
| 1617179 | Oxygen saturation in 12 hour mean Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.798 | 0 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.797 | 754,820 |
| 21494138 | Phytanate and pristanate panel - Serum or Plasma | LOINC | TRUE |  | 0.796 | 0 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.795 | 2,836,020,740 |
| 3027984 | Protein [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.793 | 26,960 |
| 3049860 | Trisomy 21+Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.793 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 1002107 | Stenotrophomonas maltophilia DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.790 | 5,530 |
| 1091125 | Protein.monoclonal [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.790 | 0 |
| 3036940 | DNA ploidy [Interpretation] in Specimen by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.790 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 871,840 |
| 40762507 | Oxygen saturation in Arterial blood by Pulse oximetry --pre treatment | LOINC | TRUE |  | 0.789 | 0 |
| 36305237 | Oxygen saturation in Arterial blood by Pulse oximetry --W exercise | LOINC | TRUE | % | 0.787 | 0 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.787 | 73,560,830 |
| 46235244 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.786 | 0 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.785 | 0 |
| 3015789 | Blood group antigens present [Identifier] in Blood | LOINC | TRUE |  | 0.783 | 3,460 |
| 3005029 | Protein [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.782 | 485,620 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.782 | 3,683,640 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 4013279 | D blood group antibody identification | SNOMED | TRUE |  | 0.780 | 0 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.779 | 130,388,900 |
| 4055657 | Measurement of protein in serum or plasma | SNOMED | TRUE |  | 0.778 | 4,100,180 |
| 1001898 | Pseudomonas aeruginosa DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.778 | 2,360 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.777 | 246,772,240 |
| 40770418 | Trisomy 18 + Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.777 | 6,510 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.776 | 3,715,660 |
| 3052868 | Fetal Trisomy 18 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.775 | 205,910 |
| 3020389 | Ova and parasites identified in Stool by Concentration | LOINC | TRUE |  | 0.775 | 1,962,380 |
| 42529562 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.775 | 33,990 |
| 4016101 | H blood group antibody identification | SNOMED | TRUE |  | 0.774 | 0 |
| 4016659 | S blood group antibody identification | SNOMED | TRUE |  | 0.773 | 0 |
| 3005518 | Ova and parasites identified in Stool by Immune stain | LOINC | TRUE |  | 0.772 | 0 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.771 | 58,160 |
| 3001298 | Ova and parasites identified in Stool by McMaster concentration | LOINC | TRUE |  | 0.771 | 0 |
| 36304429 | Pseudomonas aeruginosa sodA gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.770 | 0 |
| 46235238 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.770 | 0 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.770 | 15,200 |
| 3002388 | Ova and parasites identified in Stool by Parasite sedimentation | LOINC | TRUE |  | 0.770 | 1,320 |
| 3003327 | Ova and parasites identified in Stool by Light microscopy | LOINC | TRUE |  | 0.769 | 197,340 |
| 645112 | Stenotrophomonas maltophilia.multidrug resistant [Presence] in Specimen by Organism specific culture | LOINC | FALSE |  | 0.769 | 0 |
| 3019733 | Toxoplasma gondii [Presence] in Stool | LOINC | TRUE |  | 0.769 | 0 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.768 | 1,410 |
| 36203227 | Pseudomonas aeruginosa DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.768 | 9,390 |
| 46235246 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.766 | 1,960 |
| 4064928 | Chronic obstructive pulmonary disease screening | SNOMED | TRUE |  | 0.764 | 42,230 |
| 3005448 | Ova and parasites identified in Stool by Iron hematoxylin stain | LOINC | TRUE |  | 0.764 | 0 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.759 | 596,910 |
| 3004361 | Ova and parasites identified in Stool by Kinyoun iron hematoxylin stain | LOINC | TRUE |  | 0.759 | 0 |
| 3019383 | Ova and parasites identified in Stool by Baermann concentration | LOINC | TRUE |  | 0.757 | 0 |
| 1091149 | Ova and parasites identified in Specimen | LOINC | TRUE |  | 0.756 | 0 |
| 1761723 | Pseudomonas aeruginosa [Presence] in Lower respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.755 | 0 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.754 | 3,403,090 |
| 3039896 | Glucose [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.754 | 754,820 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.754 | 0 |
| 3019766 | DNA ploidy [Identifier] in Specimen by Flow cytometry (FC) Nominal | LOINC | TRUE |  | 0.753 | 0 |
| 40768444 | Rectum Pathology biopsy report | LOINC | TRUE |  | 0.752 | 0 |
| 44808352 | QCancer lung cancer risk | SNOMED | TRUE |  | 0.747 | 0 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.745 | 247,690 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.740 | 2,326,960 |
| 1469908 | Stenotrophomonas maltophilia DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.739 | 0 |
| 648335 | Histopathological diagnosis Stomach Endoscopy | LOINC | FALSE |  | 0.735 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.735 | 57,870 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.734 | 19,566,170 |
| 40491344 | Measurement of pH of serum or plasma of fetal blood specimen | SNOMED | TRUE |  | 0.732 | 0 |
| 42869893 | Pathology report.section heading | LOINC | TRUE |  | 0.731 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.730 | 2,810 |
| 3038908 | pH of Blood product unit | LOINC | TRUE | [pH] | 0.730 | 0 |
| 3005983 | Pathology report Cancer Narrative | LOINC | TRUE |  | 0.730 | 16,470 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.730 | 682,320 |
| 42529367 | Grip strength Hand - left Dynamometer | LOINC | TRUE |  | 0.729 | 0 |
| 40485069 | Measurement of pH of plasma of arterial blood specimen at 37 degrees Celsius | SNOMED | TRUE |  | 0.728 | 0 |
| 40766210 | Pseudomonas aeruginosa.multidrug resistant isolate [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.727 | 0 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.727 | 0 |
| 3025891 | Pathology report final diagnosis Narrative | LOINC | TRUE |  | 0.727 | 16,562,420 |
| 40764164 | Stenotrophomonas maltophilia DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.726 | 0 |
| 646837 | Histopathological diagnosis Colon Endoscopy | LOINC | FALSE |  | 0.724 | 0 |
| 42529268 | Grip Strength Test [NIH Toolbox] | LOINC | TRUE |  | 0.724 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.723 | 0 |
| 3007597 | Pathology report gross observation Narrative | LOINC | TRUE |  | 0.723 | 2,926,940 |
| 42529368 | Grip strength Hand - right Dynamometer | LOINC | TRUE |  | 0.721 | 0 |
| 3018672 | pH of Body fluid | LOINC | TRUE | [pH] | 0.720 | 3,876,790 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.720 | 1,537,530 |
| 3024762 | Glucose [Mass/volume] in Serum or Plasma --8 hours fasting | LOINC | TRUE | mg/L | 0.720 | 437,840 |
| 42527793 | Cancer pathology panel - Colorectal cancer specimen | LOINC | TRUE |  | 0.719 | 0 |
| 40768440 | Muscle Pathology biopsy report | LOINC | TRUE |  | 0.718 | 0 |
| 40768796 | Uterus Pathology biopsy report | LOINC | TRUE |  | 0.717 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.716 | 0 |
| 3025211 | Glucose [Mass/volume] in Serum or Plasma --10 hours fasting | LOINC | TRUE | mg/L | 0.715 | 82,150 |
| 1002133 | Osmolality of Serum or Plasma--5 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.714 | 0 |
| 3002009 | Glucose [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.713 | 161,860 |
| 3019225 | pH of Specimen | LOINC | TRUE | [pH] | 0.713 | 881,140 |
| 3022485 | Pneumocystis jirovecii Ag [Presence] in Blood | LOINC | TRUE |  | 0.712 | 0 |
| 44802483 | Grip ability test scale | SNOMED | TRUE |  | 0.712 | 0 |
| 3030171 | Hydrogen ion [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.712 | 0 |
| 3039618 | Terminal deoxyribonucleotidyl transferase cells/cells in Tissue by Flow cytometry (FC) | LOINC | TRUE | % | 0.712 | 0 |
| 3009482 | Gastrin [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.711 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.710 | 0 |
| 3001473 | Type of EKG device | LOINC | TRUE |  | 0.710 | 0 |
| 1002379 | Osmolality of Serum or Plasma--7 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.709 | 0 |
| 1002040 | Osmolality of Serum or Plasma--6 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.709 | 0 |
| 1469537 | Pseudomonas aeruginosa DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.709 | 0 |
| 3013094 | Hepatic function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.707 | 275,740 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.706 | 0 |
| 1091896 | Stenotrophomonas maltophilia DNA [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.704 | 0 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.703 | 0 |
| 1989428 | Pseudomonas aeruginosa DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.702 | 0 |
| 1002161 | Monotypic plasma cell DNA ploidy [Type] in Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.702 | 0 |
| 36659735 | Pseudomonas aeruginosa DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.702 | 0 |
| 36203580 | Serratia marcescens DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.700 | 8,990 |
| 3020019 | EKG impression | LOINC | TRUE |  | 0.700 | 0 |
| 37171918 | Stenotrophomonas maltophilia culture qualitative result | SNOMED | TRUE |  | 0.697 | 0 |
| 3004540 | DNA index in Specimen by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.694 | 0 |
| 3031442 | DNA index in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 10*3.[arb'U]/L | 0.693 | 0 |
| 21491758 | Electroretinography (ERG) panel | LOINC | TRUE |  | 0.693 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.687 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 1001761 | Monotypic plasma cell DNA index in Bone marrow by Flow cytometry (FC) | LOINC | TRUE | 1 | 0.675 | 0 |
| 37019889 | MET gene copy number/nucleus in Blood or Tissue by FISH | LOINC | TRUE | 1 | 0.673 | 0 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.671 | 0 |
| 44808252 | QCancer lung cancer risk calculator | SNOMED | TRUE |  | 0.669 | 0 |
| 21495000 | Muscle strength | LOINC | TRUE |  | 0.667 | 0 |
| 1001709 | MDM2 gene copy number/nucleus in Tissue by FISH | LOINC | TRUE | 1 | 0.666 | 0 |
| 3026863 | Hepatic function 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.654 | 131,830 |
| 3022035 | Basic metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.654 | 4,632,130 |
| 42529369 | Grip Strength Test - scale score age adjusted Hand.dominant [NIH Toolbox] | LOINC | TRUE |  | 0.650 | 0 |
| 37155033 | PLCOm2012 (Prostate, Lung, Colorectal, and Ovarian modified 2012) 6-year lung cancer risk calculator for smokers | SNOMED | TRUE |  | 0.648 | 0 |
| 3965814 | Lung cancer panel | LOINC | TRUE |  | 0.648 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |
| 44808349 | QCancer risk | SNOMED | TRUE |  | 0.624 | 0 |
| 4151768 | Pack years | SNOMED | TRUE |  | 0.610 | 91,033,880 |
| 1091995 | Prostate cancer risk [Likelihood] | LOINC | TRUE | 1 | 0.608 | 0 |
| 4201940 | Coronary heart disease risk | SNOMED | TRUE |  | 0.601 | 63,200 |
| 44809747 | QCancer blood cancer risk | SNOMED | TRUE |  | 0.600 | 0 |
| 37155032 | MyLungRisk questionnaire | SNOMED | TRUE |  | 0.596 | 0 |
| 36770283 | Metastasis to lung | Cancer Modifier | TRUE |  | 0.595 | 6,920,810 |
| 36684442 | Chronic Obstructive Pulmonary Disease Assessment Test scale | SNOMED | TRUE |  | 0.595 | 0 |
| 3032885 | Biopsy [Interpretation] in Muscle Narrative | LOINC | TRUE |  | 0.591 | 0 |
| 40482942 | Clinical chronic obstructive pulmonary disease questionnaire | SNOMED | TRUE |  | 0.589 | 0 |
| 44808356 | QCancer renal cancer risk | SNOMED | TRUE |  | 0.587 | 0 |
| 36768582 | Invasion into the skeletal muscle | Cancer Modifier | TRUE |  | 0.583 | 0 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.579 | 0 |
| 36305032 | Tobacco use panel | LOINC | TRUE |  | 0.571 | 0 |
| 3965370 | Skeletal muscle channelopathy multigene panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.545 | 0 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.540 | 0 |
| 40765234 | PhenX - tobacco - 30D quantity and frequency - adult protocol 030802 | LOINC | TRUE |  | 0.537 | 0 |
| 36659805 | PhenX - age of initiation of first cigarette use - adult protocol 030703 | LOINC | TRUE |  | 0.533 | 0 |
| 40765233 | PhenX - tobacco - 30D quantity and frequency - adolescent protocol 030801 | LOINC | TRUE |  | 0.527 | 0 |
| 40765307 | PhenX - knowledge of smoking-related cancer risk protocol 070701 | LOINC | TRUE |  | 0.515 | 0 |
| 37208712 | Adapted ASSIST-Lite (Alcohol, Smoking and Substance Involvement Screening Test Lite) - Tobacco total score | SNOMED | TRUE |  | 0.506 | 0 |
| 4203316 | Nicotine measurement | SNOMED | TRUE |  | 0.505 | 295,320 |
| 40765239 | PhenX - tobacco - nicotine dependence protocol 031001 | LOINC | TRUE |  | 0.504 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9919 | aikuistyypindiabetes,vuosikontrolli |  |  | 200 | 172 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9920 | askivuosia | u/24h | u/24h | 177 | 177 | 88% | name+unit+values | 0 | [0, 0, 0, 0, 0, 3, 10, 20, 30] |  |  |  |  |  |  |  | Cigarette pack-years |
| 9921 | b-pseudomonasaeruginosa |  |  | 370 | 310 | 100% | name | 100 |  |  | A[11] | NEG 96% |  |  | Blood |  | Pseudomonas aeruginosa [Presence] in Blood |
| 9922 | b-punasoluvasta-aineidentunnistus(neuvola) |  |  | 216 | 128 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Blood group antibodies identified in Blood |
| 9923 | b-stenotrophomonasmaltophilia |  |  | 370 | 311 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Stenotrophomonas maltophilia [Presence] in Blood |
| 9924 | b-vrab-o |  |  | 638 | 316 | 100% | name | 100 |  |  |  | NEG 89% |  | Veriryhmävasta-aineet, seulonta (kval); Punasoluvasta-aineet, seulonta (kval) | Blood | Qualitative test (also semi-quantitative) | Blood group antibody screen [Presence] in Blood |
| 9925 | biopseerum |  |  | 111 | 110 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9926 | c-reakt.prot,oma |  |  | 119 | 42 | 100% | name | 57.98 |  |  | N[9] | BELOW 58% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 9927 | crpvastaanotolla | mg/l | mg/l | 302 | 206 | 17% | name+unit+values | 0 | [5, 5, 5, 7, 9, 13, 19, 27, 45] |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 9928 | crpvastaanotolla |  |  | 1455 | 545 | 83% | name+values | 46.94 | [6, 7, 9, 10, 14, 18, 25, 36, 56] |  |  | BELOW 40% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 9929 | diabeetikonvuosikontrolli |  |  | 102 | 95 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9930 | du-kors-v | nmol | nmol/24h | 2523 | 1745 | 85% | name+unit+values | 0.2 | [26, 38, 50, 63, 76, 95, 121, 164, 256] | AF[30,144] AM[30,144] MF[30,144] | N[397];A[671];L[78];H[165] |  | dU-Kortisoli, vapaa |  | 24-hour urine | Free or unconjugated | Cortisol.free [Moles/time] in 24 hour Urine |
| 9931 | du-kors-v |  |  | 294 | 258 | 10% | name+values | 51.02 | [25, 36, 50, 64, 79, 100, 120, 159, 221] | AF[30,144] AM[30,144] | N[16];A[52];L[7];H[15] | BELOW 6% | dU-Kortisoli, vapaa |  | 24-hour urine | Free or unconjugated | Cortisol.free [Moles/time] in 24 hour Urine |
| 9932 | ekg,hoitoyksikönottama |  |  | 214 | 150 | 100% | name | 100 |  |  |  |  |  |  |  |  | 12 lead EKG panel |
| 9933 | ekgasiakkaanottama |  |  | 267 | 196 | 100% | name | 100 |  |  | N[10] |  |  |  |  |  | EKG panel |
| 9934 | f-parasiitit(madot,madonmunat,toukat) |  |  | 110 | 88 | 100% | name | 100 |  |  |  | NEG 74% |  |  | Feces |  | Ova and parasites [Presence] in Stool |
| 9935 | fs-ffa | mmol/l | mmol/l | 175 | 68 | 90% | name+unit+values | 1.14 | [0.17, 0.24, 0.3, 0.37, 0.41, 0.5, 0.56, 0.68, 0.9] |  | N[10];A[39];H[6] |  | fS-Rasvahapot, vapaat |  | Fasting serum |  | Fatty acids.free [Moles/volume] in Serum or Plasma --fasting |
| 9936 | fs-lipidit,paketti(kol,hdl,trigly,ldl) |  |  | 436 | 169 | 100% | name | 100 |  |  | N[381] |  |  |  | Fasting serum |  | Lipid panel - Serum or Plasma --fasting |
| 9937 | gastroskopiakoepalat |  |  | 139 | 116 | 100% | name | 100 |  |  |  |  |  |  |  |  | Surgical pathology report in Stomach |
| 9938 | happisaturaatiovastaanotolla |  |  | 231 | 163 | 100% | name | 94.81 |  |  |  |  |  |  |  |  | Oxygen saturation in Arterial blood by Pulse oximetry |
| 9939 | ikär.paketti(lipa,s-gt,s-alat,fs-gluk,pvk) |  |  | 145 | 122 | 100% | name | 100 |  |  |  |  |  |  |  |  | Lipid and Liver function and Glucose and CBC panel - Blood and Serum or Plasma |
| 9940 | ikäriski,trisomia |  |  | 334 | 308 | 100% | name | 100 |  |  | N[11] |  |  |  |  |  | Trisomy risk [Likelihood] |
| 9941 | keuhkoahtaumatautiriski(tupakoivilla) |  |  | 19123 | 17704 | 100% | name | 100 |  |  | A[5798] |  |  |  |  |  | Chronic obstructive pulmonary disease risk |
| 9942 | keuhkoahtaumatautiriski(tupakoivilla),vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | A[3974] |  |  |  |  |  | Chronic obstructive pulmonary disease risk |
| 9943 | keuhkosyöpäriski(tupakoivilla) |  |  | 19123 | 17704 | 100% | name | 100 |  |  | A[5797] |  |  |  |  |  | Lung cancer risk |
| 9944 | keuhkosyöpäriski(tupakoivilla),vertailu |  |  | 4000 | 3943 | 100% | name | 100 |  |  | A[3974] |  |  |  |  |  | Lung cancer risk |
| 9945 | kolonoskopiakoepalat |  |  | 134 | 92 | 100% | name | 100 |  |  |  |  |  |  |  |  | Surgical pathology report in Colon |
| 9946 | lisävastaus,patologia |  |  | 216 | 142 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9947 | osastonottamaekg |  |  | 260 | 230 | 100% | name | 100 |  |  |  |  |  |  |  |  | 12 lead EKG panel |
| 9948 | p-efa |  |  | 137 | 34 | 100% | name | 100 |  |  | N[37] |  | P -Rasvahapot, välttämättömät |  | Plasma |  | Fatty acids.essential [Moles/volume] in Serum or Plasma |
| 9949 | p-psa,leikattupotilas | ug/l | ug/l | 825 | 224 | 40% | name+unit+values | 0 | [0.007, 0.008, 0.01, 0.012, 0.015, 0.018, 0.023, 0.031, 0.046] |  |  |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 9950 | p-psa,leikattupotilas |  |  | 1227 | 290 | 60% | name | 100 |  |  |  | BELOW 100% |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 9951 | p-psa,sädehoidettupotilas |  |  | 1498 | 268 | 100% | name+values | 19.83 | [0.016, 0.033, 0.055, 0.087, 0.12, 0.16, 0.22, 0.301, 0.47] |  | N[10] | BELOW 20% |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 9952 | p-psavapaanosuustotaalista | % | % | 1613 | 1019 | 100% | name+unit+values | 0 | [10, 14, 16, 19, 21, 24, 27, 30, 36] |  |  |  |  |  | Plasma |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 9953 | p-punasoluvasta-aineet |  |  | 23736 | 13028 | 100% | name | 100 |  |  | N[5579] | POS 4%, NEG 96% |  |  | Plasma |  | Blood group antibody screen [Presence] in Serum or Plasma |
| 9954 | p-vrab-o | estimate | estimate | 10637 | 8201 | 3% | name+unit | 100 |  |  |  |  | P -Punasoluvasta-aineet, seulonta (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Blood group antibody screen [Presence] in Serum or Plasma |
| 9955 | p-vrab-o |  |  | 302881 | 120027 | 97% | name | 100 |  |  | N[3510];A[4048] | POS 3%, NEG 65% | P -Punasoluvasta-aineet, seulonta (kval) |  | Plasma | Qualitative test (also semi-quantitative) | Blood group antibody screen [Presence] in Serum or Plasma |
| 9956 | paastoplasmanph |  |  | 174 | 114 | 100% | name+values | 0 | [7.3, 7.33, 7.35, 7.37, 7.38, 7.39, 7.4, 7.42, 7.45] |  |  |  |  |  |  |  | pH of Serum or Plasma --fasting |
| 9957 | paastoseeruminph |  |  | 2310 | 998 | 100% | name+values | 0.22 | [7.35, 7.37, 7.39, 7.4, 7.41, 7.42, 7.43, 7.44, 7.45] |  | N[8] |  |  |  |  |  | pH of Serum or Plasma --fasting |
| 9958 | parasiitit,ulosteesta(alkueläintenkystat,madot,madonmunat,toukat) |  |  | 155 | 128 | 100% | name | 100 |  |  | A[10] | NEG 77% |  |  |  |  | Ova and parasites [Presence] in Stool |
| 9959 | pef-seurantavastaanotolla |  |  | 182 | 133 | 100% | name | 60.99 |  |  |  |  |  |  |  |  | Peak expiratory flow |
| 9960 | ph,seerumista |  |  | 200 | 155 | 100% | name+values | 1 | [7.37, 7.39, 7.4, 7.41, 7.41, 7.42, 7.42, 7.44, 7.45] |  | N[200] |  |  |  |  |  | pH of Serum or Plasma |
| 9961 | ph,seerumista,osatutk |  |  | 1767 | 598 | 100% | name+values | 1.19 | [7.37, 7.39, 7.4, 7.41, 7.42, 7.43, 7.44, 7.45, 7.47] | AF[7.35,7.45] AM[7.35,7.45] | A[368] |  |  |  |  |  | pH of Serum or Plasma |
| 9962 | psa-vapaa/totaali-suhde,plasmasta | % | % | 1486 | 617 | 23% | name+unit+values | 0 | [8, 11, 14, 16, 18, 21, 25, 30, 40] | AM[15,] | A[512] |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 9963 | psa-vapaa/totaali-suhde,plasmasta |  |  | 5117 | 1717 | 77% | name | 100 |  |  |  |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 9964 | psatotaali+vapaa |  |  | 4929 | 3712 | 98% | name | 100 |  |  |  |  |  |  |  |  | Prostate specific Ag and Prostate specific Ag.free panel - Serum or Plasma |
| 9965 | psavapaanjatotaalinsuhde |  |  | 194 | 136 | 72% | name | 100 |  |  | N[94] |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 9966 | pt-biops-l |  |  | 1533 | 1266 | 100% | name | 100 |  |  |  | NEG 92% | Pt-Lihasbiopsia |  | Patient |  | Pathology study in Skeletal muscle |
| 9967 | puristusvoima |  |  | 153 | 115 | 100% | name | 100 |  |  |  |  |  |  |  |  | Grip strength |
| 9968 | rasvahappoprofiili | paketti | paketti | 245 | 212 | 76% | name+unit+values | 0 | [1, 1, 1, 1, 1, 1, 1, 1, 1] |  |  |  |  |  |  |  | Fatty acids panel - Serum or Plasma |
| 9969 | rasvapaketti(6027fp-lipidit) |  |  | 1291 | 934 | 100% | name | 100 |  |  |  |  |  |  |  |  | Lipid panel - Serum or Plasma --fasting |
| 9970 | rasvapaketti(fp-lipidit) |  |  | 1715 | 1226 | 100% | name | 100 |  |  | N[1715] |  |  |  |  |  | Lipid panel - Serum or Plasma --fasting |
| 9971 | rasvapaketti(lipidit) |  |  | 1205 | 979 | 99% | name | 100 |  |  | N[1205] |  |  |  |  |  | Lipid panel - Serum or Plasma |
| 9972 | s-ffa | mmol/l | mmol/l | 518 | 96 | 100% | name+unit+values | 0 | [0.03, 0.04, 0.08, 0.13, 0.19, 0.28, 0.44, 0.58, 0.75] |  |  |  |  | Rasvahapot, vapaat | Serum |  | Fatty acids.free [Moles/volume] in Serum or Plasma |
| 9973 | s-hcgb-alayksikkö,vapaa | ug/l | ug/l | 349 | 324 | 100% | name+unit+values | 0 | [18.94, 26.38, 33.98, 41.09, 47.23, 56.19, 65.72, 83.01, 111.1] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 9974 | s-pro.seer |  |  | 111 | 55 | 100% | name | 100 |  |  | N[15] |  |  |  | Serum |  | Protein.total [Mass/volume] in Serum or Plasma |
| 9975 | s-psavapaanjatotaalinsuhde | % | % | 125 | 87 | 27% | name+unit+values | 0 | [11, 13, 15, 17, 19, 21, 24, 27, 32] | AM[15,] | N[87];A[24] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 9976 | s-psavapaanjatotaalinsuhde |  |  | 345 | 272 | 73% | name | 100 |  |  | N[158] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 9977 | s-rasvahappotasapaino |  |  | 267 | 245 | 100% | name+values | 0 | [52, 61, 65, 69, 73, 77, 80, 84, 89] |  |  |  |  |  | Serum |  | Fatty acids [Ratio] in Serum or Plasma |
| 9978 | ts-dnafc |  |  | 468 | 255 | 93% | name | 100 |  |  |  |  | Ts-DNA, virtaussytometria |  | Tissue |  | DNA ploidy in Tissue by Flow cytometry |
| 9979 | tth:ssavirtsanprotjagluk |  |  | 294 | 238 | 100% | name | 100 |  |  |  | NEG 5% |  |  |  |  | Glucose and Protein panel - Urine by Test strip |
| 9980 | u-punasolutstix |  |  | 1518 | 1013 | 100% | name+values | 93.81 | [1, 2, 2, 2, 2, 3, 3, 3, 3] |  | N[1058] | POS 39%, NEG 28% |  |  | Urine |  | Erythrocytes [Presence] in Urine by Test strip |
| 9981 | ultramaxtutkimusvastaanotolla |  |  | 1028 | 428 | 100% | name | 100 |  |  |  | NEG 8% |  |  |  |  |  |
| 9982 | verenpainetauti,laajakontrolli |  |  | 305 | 280 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |

