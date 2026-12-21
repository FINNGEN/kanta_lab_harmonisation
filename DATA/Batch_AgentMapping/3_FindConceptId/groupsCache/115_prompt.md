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
Here is group 115.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 483,290 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 3006567 | Chloride [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 94,380 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 1,267,800 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 534,400 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 6,720,790 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 394,272,380 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 880,220 |
| 36714577 | Fibrosis-4 index | SNOMED | TRUE |  | 1.000 | 0 |
| 40764999 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 12,293,620 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 43533584 | Insulin-like growth factor-I [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 156,640 |
| 3005219 | Iodine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 137,420 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 3,649,880 |
| 36660257 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 0.983 | 5,620,990 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3002752 | Chloride [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.966 | 29,180 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.964 | 52,460 |
| 1619025 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.962 | 19,297,660 |
| 3018308 | Bromide [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.961 | 0 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.958 | 246,772,240 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.955 | 1,125,480 |
| 3031270 | Borrelia burgdorferi C6 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 0 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 0.953 | 185,449,030 |
| 3024536 | Nuclear Ab pattern [Interpretation] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.952 | 986,800 |
| 3010566 | Parathyrin.intact [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.949 | 116,490 |
| 1619026 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.948 | 512,980 |
| 40759832 | Dog dander+Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 36303797 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M among non black population | LOINC | TRUE | mL/min | 0.946 | 25,689,800 |
| 40760460 | Chloride [Moles/time] in 12 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.946 | 0 |
| 3030704 | Iodide [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.941 | 0 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.940 | 2,410 |
| 3052240 | Parathyrin.intact [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | pmol/L | 0.934 | 0 |
| 3041519 | Chloride [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.932 | 1,670 |
| 40771922 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by based on 1.73 sq M | LOINC | TRUE | mL/min | 0.932 | 407,178,970 |
| 40765809 | Dog dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.932 | 0 |
| 3965919 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine, Cystatin C and Urea-based formula (CKiD)/1.73 sq M | LOINC | TRUE | mL/min | 0.931 | 0 |
| 3010879 | Iodine [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.930 | 0 |
| 3030104 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (Schwartz)/1.73 sq M | LOINC | TRUE | mL/min | 0.929 | 300,519,620 |
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.925 | 487,440 |
| 3033987 | Borrelia burgdorferi C6 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.924 | 19,200 |
| 40759369 | Dog dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.923 | 0 |
| 40762092 | Chloride [Moles/time] in 18 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.922 | 0 |
| 3036184 | Bromide [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.921 | 0 |
| 42868678 | Cholesterol non HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.917 | 483,670 |
| 3026383 | Bromide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 0 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 40764094 | Dog dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.915 | 0 |
| 3050143 | Nuclear Ab pattern [Interpretation] in Serum by Immunofluorescence Narrative | LOINC | TRUE |  | 0.912 | 29,540 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.912 | 17,080 |
| 40760458 | Chloride [Moles/volume] in 12 hour Urine | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3044908 | Iodine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.911 | 0 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.909 | 220,360 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.908 | 6,710 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.907 | 192,550 |
| 44807138 | Nuchal translucency multiple of median | SNOMED | TRUE |  | 0.906 | 0 |
| 3042972 | Rabbit dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.905 | 0 |
| 3002000 | Albumin [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.905 | 20,960 |
| 3026941 | Chloride [Moles/time] in 24 hour Stool | LOINC | TRUE | mmol/(24.h) | 0.905 | 0 |
| 3052851 | Hemolysis interference index of Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 1,095,980 |
| 36031886 | Parathyrin.1-84 [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.904 | 0 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 4,788,950 |
| 3029103 | Nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.903 | 1,077,500 |
| 3000067 | Parathyrin.intact [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.902 | 4,824,320 |
| 37164068 | Bromide molar concentration in serum | SNOMED | TRUE |  | 0.901 | 0 |
| 3033973 | Parathyrin.intact [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.900 | 2,330 |
| 40760459 | Chloride [Moles/volume] in 2 hour Urine | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 1260115 | Albumin [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | g/L | 0.897 | 0 |
| 3039169 | Iodine [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.897 | 0 |
| 3001448 | Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 12,220 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 42870366 | Fibrin D-dimer [Mass/volume] in Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.896 | 26,150 |
| 3052201 | Parathyrin.intact [Moles/volume] in Serum or Plasma --5 minutes post excision | LOINC | TRUE | pmol/L | 0.894 | 0 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.893 | 17,660 |
| 3025090 | Borrelia burgdorferi Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.893 | 2,360 |
| 3052320 | Parathyrin.intact [Moles/volume] in Serum or Plasma --10 minutes post excision | LOINC | TRUE | pmol/L | 0.892 | 0 |
| 3019364 | Iodine Free [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.891 | 0 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.891 | 78,560 |
| 3010726 | Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 38,510 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.889 | 350,670 |
| 3003557 | Cat dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.888 | 90,660 |
| 3048530 | Fibrin D-dimer DDU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.888 | 228,960 |
| 3016888 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.887 | 5,430 |
| 3042547 | Nuclear matrix Ab pattern [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.887 | 0 |
| 3050084 | Parathyrin [Mass/volume] in Serum or Plasma --pre dose calcium | LOINC | TRUE | ng/L | 0.887 | 0 |
| 3025313 | Albumin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.887 | 529,700 |
| 3018469 | Dog Fennel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 38,270 |
| 1616938 | Parathyrin.intact [Moles/volume] in Body fluid | LOINC | TRUE | pmol/L | 0.886 | 0 |
| 3051611 | Lipemic interference index of Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 22,570 |
| 649237 | Dog IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.886 | 0 |
| 3008136 | Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 97,180 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 37021210 | Fibrin D-dimer [Mass/volume] in Blood by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.885 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.885 | 1,900 |
| 3017250 | Creatinine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.884 | 35,760,710 |
| 645314 | Parathyrin.intact [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3040510 | Creatinine [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.879 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3038830 | Creatinine [Moles/volume] in Urine --baseline | LOINC | TRUE | mmol/L | 0.878 | 0 |
| 3002463 | Red top grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 38,150 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 645251 | Iodine [Measurement] in Urine | LOINC | FALSE |  | 0.877 | 0 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.876 | 6,797,280 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 37208491 | Albumin mass concentration in serum | SNOMED | TRUE |  | 0.875 | 0 |
| 40758958 | Chloride [Moles/volume] in 24 hour Stool | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3017165 | Sweet Vernal grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 66,120 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.873 | 34,820 |
| 3022675 | Perennial rye grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 93,370 |
| 3050605 | Nucleolar nuclear Ab pattern [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.873 | 0 |
| 3008230 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 5,430 |
| 3040905 | Dermatophagoides sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.872 | 6,820 |
| 3022260 | Johnson grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.871 | 269,630 |
| 3006420 | Alfalfa Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 0 |
| 3015731 | Bermuda grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.869 | 497,020 |
| 3012537 | Nuclear Ab pattern [Interpretation] in Serum | LOINC | TRUE |  | 0.869 | 781,830 |
| 3035233 | Borrelia burgdorferi C6 Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | [arb'U] | 0.868 | 0 |
| 3050604 | Nuclear dots nuclear Ab pattern [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.867 | 0 |
| 3012516 | Albumin [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.867 | 18,841,060 |
| 3028045 | Nuclear Ab pattern [Interpretation] in Body fluid by Immunofluorescence | LOINC | TRUE |  | 0.867 | 82,710 |
| 3031814 | Bromide [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.867 | 0 |
| 3037371 | Bromide [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.867 | 0 |
| 3037311 | Chloride [Moles/volume] in Urine collected for unspecified duration | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 3018086 | Chloride [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.865 | 28,740 |
| 3038614 | Chromosomal nuclear Ab pattern [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.865 | 0 |
| 3034367 | Borrelia burgdorferi C6 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.863 | 0 |
| 3017812 | Koehlers grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.863 | 0 |
| 3038338 | Multiple nuclear dots nuclear Ab pattern [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.863 | 0 |
| 3003645 | Borrelia burgdorferi Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.863 | 249,450 |
| 3001463 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.862 | 6,430 |
| 3036605 | Salt grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.862 | 1,310 |
| 3051714 | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.861 | 1,760,430 |
| 3048559 | Fetal Nuchal fold [Multiple of the median] Thickness US | LOINC | TRUE |  | 0.861 | 145,370 |
| 3035728 | Oat pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.861 | 10,160 |
| 3010301 | Wild rye grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.861 | 0 |
| 3044883 | Borrelia burgdorferi IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.860 | 362,220 |
| 3015597 | Iodine [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.858 | 2,310 |
| 36660507 | Chloride [Moles/volume] in Urine from Fetus | LOINC | TRUE | mmol/L | 0.857 | 0 |
| 3017228 | Iodine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.856 | 0 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.855 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.855 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.854 | 72,776,170 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.854 | 1,518,890 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.854 | 16,821,960 |
| 40757478 | Albumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.854 | 613,550 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.854 | 127,870 |
| 647499 | Fibrin D-dimer [Mass/volume] in Serum, Plasma or Blood by Immunoassay.FEU | LOINC | FALSE |  | 0.851 | 0 |
| 40757504 | Cholesterol.non-esterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.849 | 0 |
| 3052716 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.847 | 3,550 |
| 3001260 | Chloride [Moles/volume] in Stool | LOINC | TRUE | mmol/L | 0.847 | 11,010 |
| 37174452 | Icterus index ordinal value in serum | SNOMED | TRUE |  | 0.845 | 0 |
| 3044491 | Cholesterol non HDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.843 | 60,248,620 |
| 36305571 | Albumin goal [Mass/volume] Serum or Plasma | LOINC | TRUE |  | 0.842 | 0 |
| 37172928 | D-dimer mass concentration in plasma | SNOMED | TRUE |  | 0.842 | 0 |
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.840 | 1,860,420 |
| 37166967 | Iodine molar concentration in urine | SNOMED | TRUE |  | 0.839 | 0 |
| 647581 | Insulin-like growth factor-I [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.839 | 0 |
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.838 | 3,139,390 |
| 37174475 | Haemolysis index | SNOMED | TRUE |  | 0.836 | 0 |
| 1761323 | Chloride [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 3022893 | Aspartate aminotransferase/Alanine aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.833 | 4,675,240 |
| 3052427 | Insulin-like growth factor-I [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.832 | 4,600 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.832 | 0 |
| 37169010 | Bromide molar concentration in plasma | SNOMED | TRUE |  | 0.830 | 0 |
| 40763531 | Fetal Nuchal fold [Multiple of the median] Thickness adjusted for maternal weight | LOINC | TRUE |  | 0.830 | 0 |
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.829 | 24,831,800 |
| 36661377 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by Sequencing | LOINC | TRUE |  | 0.826 | 101,230 |
| 706160 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.826 | 220,570 |
| 3052648 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.FEU | LOINC | TRUE | mg/L | 0.826 | 176,770 |
| 3037202 | Fibrin+Fibrinogen fragments [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.826 | 66,690 |
| 3024445 | Bromide [Mass/volume] in Specimen | LOINC | TRUE | mg/L | 0.826 | 0 |
| 37172859 | Bromide molar concentration in blood | SNOMED | TRUE |  | 0.824 | 0 |
| 3013273 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.823 | 397,450 |
| 3033284 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.821 | 0 |
| 40757500 | Chloride [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.821 | 6,590 |
| 3014326 | Insulin-like growth factor-I [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.821 | 17,620 |
| 3012673 | Bromide [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.818 | 0 |
| 40761863 | Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.816 | 4,160 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.815 | 3,073,020 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.815 | 28,650 |
| 3051651 | Icteric interference index of Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.814 | 24,380 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.810 | 3,110,520 |
| 3019056 | Alanine aminotransferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.803 | 20,710 |
| 37209010 | D-dimer FEU (fibrinogen equivalent units) mass concentration in whole blood | SNOMED | TRUE |  | 0.803 | 0 |
| 3011007 | Insulin-like growth factor-II [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.797 | 42,820 |
| 3047352 | Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.797 | 257,130 |
| 44816886 | Osteocalcin [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 0.796 | 0 |
| 3043238 | Trisomy 21 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.796 | 253,240 |
| 4014887 | Adenosine deaminase measurement | SNOMED | TRUE |  | 0.795 | 41,080 |
| 1616828 | Hemolysis interference index of Urine | LOINC | TRUE | 1 | 0.792 | 0 |
| 3005561 | Cholesterol in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.788 | 0 |
| 3009960 | Adenosine deaminase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.788 | 1,650 |
| 3019083 | Insulin-like growth factor [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.787 | 3,940 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.785 | 0 |
| 4083070 | Acoustic reflectometry | SNOMED | TRUE |  | 0.783 | 0 |
| 37473904 | Insulin-like growth factor 1 mass concentration in serum | SNOMED | FALSE |  | 0.781 | 0 |
| 3020189 | Cholesterol in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.780 | 9,530 |
| 1617428 | Lipemic interference index of Urine | LOINC | TRUE | 1 | 0.779 | 0 |
| 3048264 | Fibrosis score | LOINC | TRUE | 1 | 0.779 | 181,520 |
| 3050452 | Leukogram panel - Blood | LOINC | TRUE |  | 0.778 | 0 |
| 43533991 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.777 | 4,840 |
| 46235161 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.777 | 0 |
| 4019456 | Aspartate amino transferase/alanine amino transferase ratio measurement | SNOMED | TRUE |  | 0.776 | 0 |
| 1616617 | Liver fibrosis score panel by Calculated by FIB4 | LOINC | TRUE |  | 0.776 | 0 |
| 40761508 | Leukocyte morphology panel - Blood | LOINC | TRUE |  | 0.772 | 0 |
| 46235164 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA Narrative | LOINC | TRUE |  | 0.771 | 1,920 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 0 |
| 36676223 | NAFLD (Non-Alcoholic Fatty Liver Disease) fibrosis score | SNOMED | TRUE |  | 0.769 | 0 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 44806062 | Aspartate transaminase/alanine transaminase ratio measurement | SNOMED | TRUE |  | 0.768 | 0 |
| 21495030 | Cell count and Differential panel - Dialysis fluid | LOINC | TRUE |  | 0.765 | 0 |
| 3052649 | Adenosine deaminase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.764 | 9,710 |
| 3036428 | Adenosine deaminase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.764 | 19,740 |
| 3051052 | Adenosine deaminase [Entitic Catalytic Activity] in Leukocytes | LOINC | TRUE |  | 0.763 | 0 |
| 3030960 | Fetal nuchal translucency measured by US | LOINC | TRUE |  | 0.763 | 0 |
| 3029040 | Trisomy 18 risk cutoff in Fetus | LOINC | TRUE |  | 0.763 | 39,420 |
| 1616554 | Liver fibrosis score in Serum Calculated by FIB4 | LOINC | TRUE | 1 | 0.762 | 10,600 |
| 46235163 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.758 | 1,920 |
| 40770418 | Trisomy 18 + Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.758 | 6,510 |
| 4020121 | Urea measurement | SNOMED | TRUE |  | 0.757 | 1,086,400 |
| 37172534 | Adenosine deaminase enzyme activity in whole blood | SNOMED | TRUE |  | 0.756 | 0 |
| 43533990 | Fetal Trisomy 18 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.756 | 4,840 |
| 3010307 | Gamma glutamyl transferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE |  | 0.756 | 0 |
| 37393316 | Differential white cell count | SNOMED | TRUE |  | 0.755 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 3049860 | Trisomy 21+Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.753 | 0 |
| 46235165 | Fetal Trisomy 13 risk [Interpretation] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA Qualitative | LOINC | TRUE |  | 0.753 | 0 |
| 43533847 | Fetal Trisomy 13 risk [Interpretation] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA Qualitative | LOINC | TRUE |  | 0.751 | 58,390 |
| 46235159 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.750 | 0 |
| 40763641 | Cell count and Differential panel - Peritoneal dialysis fluid | LOINC | TRUE |  | 0.749 | 0 |
| 3044045 | Cell count and Differential panel - Body fluid | LOINC | TRUE |  | 0.749 | 130,020 |
| 1616507 | Trisomy 13, trisomy 18 or triploidy risk [Likelihood] in Plasma cell-free+WBC DNA by calculation | LOINC | TRUE | 1 | 0.748 | 0 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.747 | 0 |
| 36303380 | Trisomy 18 risk based on maternal age + Pregnancy associated plasma protein A + Choriogonadotropin + Nuchal translucency [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.747 | 0 |
| 3013721 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.746 | 244,847,400 |
| 46235239 | Fetal Trisomy 18 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.746 | 0 |
| 3050401 | Trisomy 21 risk based on maternal age+Pregnancy associated plasma protein A+Choriogonadotropin+Nuchal translucency [Likelihood] in Fetus | LOINC | TRUE |  | 0.745 | 0 |
| 3032190 | Trisomy 21 risk cutoff in Fetus | LOINC | TRUE |  | 0.745 | 38,260 |
| 3041244 | Adenosine deaminase [Enzymatic activity/volume] in Synovial fluid | LOINC | TRUE | U/L | 0.745 | 0 |
| 37173073 | ADA (adenosine deaminase) enzyme activity in fluid | SNOMED | TRUE |  | 0.745 | 0 |
| 21492815 | Adenosine deaminase [Enzymatic activity/mass] in Leukocytes | LOINC | TRUE | mmol/h/kg | 0.744 | 0 |
| 3051868 | Trisomy 21 risk based on maternal age+Alpha-1-Fetoprotein+Choriogonadotropin+Estriol.unconjugated [Likelihood] in Fetus | LOINC | TRUE |  | 0.744 | 5,420 |
| 46235241 | Fetal Trisomy 18 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA Narrative | LOINC | TRUE |  | 0.744 | 1,920 |
| 3037437 | Adenosine deaminase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.742 | 4,130 |
| 3039326 | INR in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | 1 | 0.740 | 0 |
| 46235240 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.740 | 1,920 |
| 43533992 | Fetal Trisomy 21 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.738 | 4,840 |
| 4074649 | Urea nitrogen measurement | SNOMED | TRUE |  | 0.737 | 45,387,550 |
| 43533848 | Fetal Trisomy 18 risk [Interpretation] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA Qualitative | LOINC | TRUE |  | 0.736 | 8,490 |
| 1616752 | Hemolysis interference index of Cerebral spinal fluid | LOINC | TRUE | 1 | 0.734 | 0 |
| 46235245 | Fetal Trisomy 21 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.733 | 0 |
| 46235246 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.733 | 1,960 |
| 3049207 | Fetal Trisomy 21 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.732 | 248,480 |
| 3044282 | Cell count and Differential panel - Pleural fluid | LOINC | TRUE |  | 0.732 | 0 |
| 1616803 | Icteric interference index of Urine | LOINC | TRUE | 1 | 0.731 | 0 |
| 3005435 | Aspartate aminotransferase [Enzymatic activity/volume] in Red Blood Cells | LOINC | TRUE | U/L | 0.729 | 0 |
| 46235247 | Fetal Trisomy 21 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA Narrative | LOINC | TRUE |  | 0.729 | 1,960 |
| 4153272 | Urine urea measurement | SNOMED | TRUE |  | 0.727 | 14,010 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.727 | 192,170 |
| 37208565 | Aspartate aminotransferase enzyme activity in plasma | SNOMED | TRUE |  | 0.726 | 0 |
| 3037081 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma by With P-5'-P | LOINC | TRUE | U/L | 0.726 | 5,489,070 |
| 3005033 | Fetal Nuchal fold Thickness US | LOINC | TRUE |  | 0.724 | 160,580 |
| 3004943 | Alpha-1-Fetoprotein [Multiple of the median] in Amniotic fluid | LOINC | TRUE | 1 | 0.722 | 4,620 |
| 37208512 | Aspartate aminotransferase enzyme activity in serum | SNOMED | TRUE |  | 0.721 | 0 |
| 1616892 | Lipemic interference index of Cerebral spinal fluid | LOINC | TRUE | 1 | 0.721 | 0 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.721 | 3,020 |
| 3045777 | Cell count and Differential panel - Synovial fluid | LOINC | TRUE |  | 0.720 | 0 |
| 40762348 | Cell count and Differential panel - Pericardial fluid | LOINC | TRUE |  | 0.720 | 0 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 3044320 | Cell count and Differential panel - Peritoneal fluid | LOINC | TRUE |  | 0.719 | 0 |
| 4017362 | Urea nitrogen measurement, semi-quantitative | SNOMED | TRUE |  | 0.716 | 12,510 |
| 3046629 | Coagulation factor II inhibitor [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.716 | 1,050 |
| 3044298 | Cell count and Differential panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.714 | 30,610 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.713 | 30,113,660 |
| 3004905 | Lipase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.712 | 23,907,220 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 42528881 | Intravenous lipid emulsion [Mass/volume] in Serum by Nephelometry | LOINC | TRUE | g/L | 0.711 | 0 |
| 44807243 | Alpha fetoprotein multiple of median measurement | SNOMED | TRUE |  | 0.711 | 0 |
| 3003624 | Lipids [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.711 | 282,740 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.710 | 795,060 |
| 1761756 | Cell count and Differential panel - Amniotic fluid by Manual count | LOINC | TRUE |  | 0.710 | 0 |
| 3032989 | Alpha-1-Fetoprotein multiple of the median cutoff [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.707 | 20,430 |
| 3002536 | Hemolysin cold [Mass/volume] in Plasma | LOINC | TRUE |  | 0.706 | 0 |
| 4269025 | Urine protein/creatinine index | SNOMED | TRUE |  | 0.706 | 0 |
| 4013251 | Differential white blood cell count procedure | SNOMED | TRUE |  | 0.705 | 120,780 |
| 40765016 | Lipoprotein insulin resistance score in Serum or Plasma | LOINC | TRUE | 1 | 0.704 | 446,620 |
| 3002656 | Lipoproteins [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.704 | 33,730 |
| 3004309 | Sample hemolyzed [Presence] of Serum or Plasma Qualitative | LOINC | TRUE |  | 0.704 | 6,822,150 |
| 3045800 | Lipoprotein.beta/Lipoprotein.alpha [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.703 | 13,400 |
| 3003150 | Sample lipemic [Presence] of Serum or Plasma Qualitative | LOINC | TRUE |  | 0.703 | 7,122,300 |
| 4313003 | Autopsy review for teaching | SNOMED | TRUE |  | 0.701 | 0 |
| 3007359 | Bilirubin.indirect [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.700 | 5,673,930 |
| 4092505 | Urea reduction ratio | SNOMED | TRUE |  | 0.698 | 0 |
| 44807240 | Human chorionic gonadotrophin multiple of median measurement | SNOMED | TRUE |  | 0.697 | 0 |
| 36674756 | Liver transient elastography fibrosis score | SNOMED | TRUE |  | 0.695 | 0 |
| 2212611 | Urea nitrogen; quantitative | CPT4 | TRUE |  | 0.695 | 50,898,030 |
| 3022269 | Alpha-1-Fetoprotein [Multiple of the median] adjusted in Amniotic fluid | LOINC | TRUE | 1 | 0.695 | 9,080 |
| 4095345 | Determination of amount of hemolysis | SNOMED | TRUE |  | 0.694 | 0 |
| 3024128 | Bilirubin.total [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.692 | 239,247,560 |
| 3001446 | Hemolysin warm [Mass/volume] in Plasma | LOINC | TRUE |  | 0.691 | 0 |
| 3004173 | Bilirubin.delta [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.690 | 31,030 |
| 3035521 | Bilirubin.direct/Bilirubin.total in Serum or Plasma | LOINC | TRUE | % | 0.689 | 1,532,330 |
| 44808570 | Urea output measurement | SNOMED | TRUE |  | 0.689 | 0 |
| 3044599 | Bilirubin.conjugated/Bilirubin.total in Serum or Plasma | LOINC | TRUE | 1 | 0.688 | 0 |
| 4020122 | Urea nitrogen measurement, urine | SNOMED | TRUE |  | 0.686 | 1,913,670 |
| 4193438 | Plasma urea measurement | SNOMED | TRUE |  | 0.686 | 0 |
| 646017 | Liver fibrosis progression [Interpretation] in Serum or Blood by Calculated by FIB4 Narrative | LOINC | FALSE |  | 0.677 | 0 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.672 | 2,719,960 |
| 1761797 | Liver fibrosis score in Serum or Plasma by Calculated.Agile4 | LOINC | TRUE | 1 | 0.671 | 0 |
| 1761552 | Liver fibrosis score in Serum or Plasma by Calculated.Agile3+ | LOINC | TRUE | 1 | 0.668 | 0 |
| 46236279 | Liver fibrosis score in Serum or Plasma Calculated by FibroMeter | LOINC | TRUE | 1 | 0.666 | 5,250 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.656 | 0 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.651 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.650 | 164,060 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.644 | 57,870 |
| 4263852 | Autopsy review for conference | SNOMED | TRUE |  | 0.643 | 0 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.641 | 0 |
| 4120298 | Capillary blood glucose measurement | SNOMED | TRUE |  | 0.640 | 2,073,500 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.636 | 0 |
| 37018329 | Histologic test | SNOMED | TRUE |  | 0.635 | 219,150 |
| 40762528 | Pathologist review of results | LOINC | TRUE |  | 0.634 | 430,610 |
| 37398966 | Histology laboratory test | SNOMED | TRUE |  | 0.632 | 65,290 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.629 | 682,320 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.626 | 0 |
| 4167674 | Acoustic reflex testing | SNOMED | TRUE |  | 0.614 | 841,510 |
| 21490845 | Respiratory rate by Acoustic measurement | LOINC | TRUE |  | 0.607 | 0 |
| 3964788 | Bone marrow transplant chimerism panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.594 | 0 |
| 4283536 | Acoustic stimulation test | SNOMED | TRUE |  | 0.589 | 0 |
| 36303937 | Lawsonia intracellularis Ab/Negative control in Serum by Immunoassay | LOINC | TRUE | 1 | 0.588 | 0 |
| 4091884 | Sonotubometry | SNOMED | TRUE |  | 0.584 | 0 |
| 42742321 | Chimerism (engraftment) analysis, post transplantation specimen (eg, hematopoietic stem cell), includes comparison to previously performed baseline analyses; with cell selection (eg, CD3, CD33), each cell type | CPT4 | TRUE |  | 0.584 | 111,620 |
| 4091876 | Rudmose audiometry | SNOMED | TRUE |  | 0.583 | 0 |
| 42742320 | Chimerism (engraftment) analysis, post transplantation specimen (eg, hematopoietic stem cell), includes comparison to previously performed baseline analyses; without cell selection | CPT4 | TRUE |  | 0.581 | 116,440 |
| 3005533 | CD34+DR+ cells/cells in Blood | LOINC | TRUE | % | 0.574 | 0 |
| 3037816 | CD4+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.571 | 33,660 |
| 44817113 | Chediak-Higashi cells [Presence] in Blood | LOINC | TRUE |  | 0.571 | 0 |
| 36306044 | Toxoplasma gondii Ab/Negative control in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.570 | 0 |
| 36659982 | Bluetongue virus Ag/Negative control in Serum by Immunoassay | LOINC | TRUE | % | 0.569 | 0 |
| 3964954 | Salmonella dublin Ab in Specimen by Immunoassay | LOINC | TRUE | % | 0.568 | 0 |
| 3030305 | CD1 blasts/Blasts in Blood | LOINC | TRUE | % | 0.566 | 0 |
| 3044446 | CD20+CD52+ cells/cells in Blood | LOINC | TRUE | % | 0.566 | 0 |
| 36660020 | Neospora caninum Ab/Negative control in Serum by Immunoassay | LOINC | TRUE | % | 0.564 | 0 |
| 36304642 | Porcine circovirus type 2 Ab/Negative control in Serum by Immunoassay | LOINC | TRUE | 1 | 0.563 | 0 |
| 3030535 | CD1a blasts/Blasts in Blood | LOINC | TRUE | % | 0.563 | 0 |
| 4091135 | Audioscan audiometry | SNOMED | TRUE |  | 0.560 | 0 |
| 36660420 | Anaplasma marginale Ab/Negative control in Serum by Immunoassay | LOINC | TRUE | % | 0.558 | 0 |
| 36303611 | Transmissible gastroenteritis virus Ab/Negative control in Serum by Immunoassay | LOINC | TRUE | 1 | 0.555 | 0 |
| 4099247 | Electric response audiometry | SNOMED | TRUE |  | 0.554 | 44,510 |
| 36305179 | Porcine respiratory coronavirus Ab/Negative control in Serum by Immunoassay | LOINC | TRUE | 1 | 0.547 | 0 |
| 4237233 | Tympanometry testing | SNOMED | TRUE |  | 0.546 | 8,901,950 |
| 40769875 | Acoustic immittance [Pressure] Ear - right [PhenX] | LOINC | TRUE |  | 0.543 | 0 |
| 44786922 | Gamma interferon negative control spot count [#] in Blood | LOINC | TRUE | 1 | 0.537 | 72,850 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5164 | -h-ind |  | index | 41191 | 12426 | 100% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.03, 0.05, 0.09, 2, 6] |  | N[9267] |  |  |  |  | Index | Hemolysis index in Serum or Plasma |
| 5165 | -i-ind |  | index | 9851 | 2548 | 100% | name+unit+values | 0.02 | [0, 0, 0, 1, 1, 1, 1, 1, 2] |  | N[58] |  |  |  |  | Index | Icterus index in Serum or Plasma |
| 5166 | -ifkuvio |  |  | 330 | 261 | 100% | name | 100 |  |  |  |  |  |  |  |  | Nuclear Ab pattern in Serum by Immunofluorescence |
| 5167 | -l-ind |  | index | 15091 | 4295 | 100% | name+unit+values | 0.01 | [0.01, 0.09, 0.25, 7, 8, 10, 13, 16, 22] |  | N[4749] |  |  |  |  | Index | Lipemia index in Serum or Plasma |
| 5168 | ab-cl | mmol/l | mmol/l | 1123 | 636 | 100% | name+unit+values | 0 | [97, 100, 102, 104, 105, 106, 108, 109, 111] | AM[96,111] | A[193] |  |  | Kloridi | Arterial blood | Clearance | Chloride [Moles/volume] in Arterial blood |
| 5169 | ab-kloridi | mmol/l | mmol/l | 656 | 404 | 99% | name+unit+values | 0 | [95, 99, 101, 103, 105, 106, 107, 109, 111] |  | L[73];H[58] |  |  |  | Arterial blood |  | Chloride [Moles/volume] in Arterial blood |
| 5170 | afer-diffi |  |  | 204 | 151 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cell count and differential panel - Apheresis product |
| 5171 | akustrhino |  |  | 256 | 254 | 100% | name | 100 |  |  |  |  |  |  |  |  | Acoustic rhinometry |
| 5172 | asat/trombosyytit-indeksi |  |  | 203 | 127 | 100% | name+values | 1.48 | [0.17, 0.2, 0.21, 0.25, 0.3, 0.32, 0.4, 0.5, 0.8] |  | N[15];A[12];H[22] |  |  |  |  |  | Aspartate aminotransferase/Platelets [Ratio] |
| 5173 | b-cl | mmol/l | mmol/l | 51876 | 8127 | 87% | name+unit+values | 0 | [99, 102, 104, 105, 106, 107, 108, 110, 112] | AF[99,109] AM[99,109] MF[99,109] MM[99,109] | A[15283] |  |  | Kloridi | Blood | Clearance | Chloride [Moles/volume] in Blood |
| 5174 | b-cl |  |  | 8069 | 1488 | 13% | name | 100 |  | AF[99,109] AM[99,109] | A[2840] |  |  | Kloridi | Blood | Clearance | Chloride [Moles/volume] in Blood |
| 5175 | b-d-dimer | mg/l | mg/l | 538 | 423 | 92% | name+unit+values | 0 | [0.16, 0.2, 0.24, 0.3, 0.35, 0.48, 0.64, 0.89, 1.67] | AF[,0.5] AM[,0.5] | N[18];A[180];H[20] |  |  |  | Blood |  | Fibrin D-dimer [Mass/volume] in Blood |
| 5176 | b-kloridi | mmol/l | mmol/l | 11703 | 2776 | 99% | name+unit+values | 0 | [97, 100, 102, 104, 105, 106, 107, 108, 110] | AF[99,109] AM[99,109] | N[2510];A[2206];L[604];H[354] |  |  |  | Blood |  | Chloride [Moles/volume] in Blood |
| 5177 | b-mkimer |  |  | 948 | 97 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Chimerism in Blood |
| 5178 | bu-diffi |  |  | 117 | 105 | 100% | name | 100 |  |  |  |  |  | Solut, erittelylaskenta; Leukosyytit, erittelylaskenta |  |  | Leukocytes differential panel |
| 5179 | c6-indeksi |  |  | 1795 | 1205 | 100% | name+values | 1.62 | [0.19, 0.33, 0.49, 0.82, 1.63, 3.4, 6.12, 7.96, 9.34] | AF[,1.09] AM[,1.09] | N[7];A[982] | ABOVE <1% |  |  |  |  | Borrelia burgdorferi C6 peptide Ab [Units/volume] in Serum |
| 5180 | cb-inr-o |  |  | 711 | 32 | 100% | name | 0 |  |  |  |  |  |  | Capillary blood | Qualitative test (also semi-quantitative) | INR in Capillary blood |
| 5181 | ckd-epi-yhtälö | ml/min/173m2 | ml/min/173m2 | 12952 | 2200 | 100% | name+unit+values | 0 | [38, 50, 59, 66, 72, 79, 85, 91, 99] | AF[59,] AM[59,] | N[134];A[4541] |  |  |  |  |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 5182 | covid-19aghoi |  |  | 476 | 335 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay |
| 5183 | d-dimer | mg/l | mg/l | 466 | 294 | 74% | name+unit+values | 0.21 | [0.16, 0.21, 0.27, 0.34, 0.42, 0.51, 0.65, 0.97, 1.6] | AF[0,0.5] AM[0,0.5] | N[266];A[161] |  |  |  |  |  | Fibrin D-dimer [Mass/volume] in Serum or Plasma |
| 5184 | d-dimer |  |  | 165 | 140 | 26% | name | 100 |  | AF[0,0.5] AM[0,0.5] | N[27];A[6] | ABOVE 4%, BELOW 12% |  |  |  |  | Fibrin D-dimer [Mass/volume] in Serum or Plasma |
| 5185 | down-riskisuhde,2.-sikiö |  |  | 118 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 21 risk [Ratio] in Serum |
| 5186 | du-cl | mmol | mmol | 423 | 369 | 81% | name+unit+values | 0 | [82, 103, 124, 139, 159, 174, 205, 248, 309] | AF[85,260] AM[85,260] | N[71];A[114];L[16];H[26] |  | dU-Kloridi |  | 24-hour urine | Clearance | Chloride [Moles/time] in 24 hour Urine |
| 5187 | fibrosis-4-indeksi |  |  | 4511 | 3678 | 100% | name+values | 1.31 | [0.74, 0.93, 1.08, 1.23, 1.4, 1.57, 1.79, 2.07, 2.55] |  | N[225] |  |  |  |  |  | Fibrosis-4 index |
| 5188 | fibrosis-4indeksi |  |  | 1024 | 896 | 100% | name+values | 22.56 | [0.54, 0.72, 0.85, 0.99, 1.17, 1.35, 1.6, 1.87, 2.53] |  | N[481];A[66] |  |  |  |  |  | Fibrosis-4 index |
| 5189 | fibrosis-4indeksi,klooni |  |  | 258 | 258 | 100% | name+values | 0 | [0.73, 0.87, 1.01, 1.16, 1.32, 1.52, 1.77, 1.97, 2.47] | AF[,2.67] AM[,2.67] | N[237];A[21] |  |  |  |  |  | Fibrosis-4 index |
| 5190 | fp-kol-ind |  | mmol/l | 5096 | 3107 | 100% | name+unit+values | 0.55 | [2.3, 2.6, 2.9, 3.1, 3.4, 3.6, 4, 4.4, 5.2] | AF[,4] AM[,4] MF[,4] MM[,4] | N[1887];A[1486] |  |  |  | Fasting plasma | Index | Cholesterol.non HDL [Moles/volume] in Serum or Plasma --fasting |
| 5191 | fp-pthint | pmol/l | pmol/l | 1198 | 304 | 98% | name+unit+values | 0 | [4.2, 6, 8.2, 10.4, 13.6, 18.8, 25.6, 37.5, 60.4] | AF[1,6.8] AM[1,6.8] | A[819] |  |  |  | Fasting plasma |  | Parathyrin.intact [Moles/volume] in Serum or Plasma --fasting |
| 5192 | hc-diffi |  |  | 158 | 98 | 100% | name | 100 |  |  | N[158] |  |  | Solut, erittelylaskenta; Leukosyytit, erittelylaskenta |  |  | Leukocytes differential panel |
| 5193 | hemolyysi-indeksi |  |  | 1432 | 872 | 100% | name+values | 0.98 | [0, 0.02, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.1] |  | N[1432] |  |  |  |  |  | Hemolysis index in Serum or Plasma |
| 5194 | igf1-pitoisuudensd-score |  |  | 130 | 109 | 100% | name+values | 0 | [-2, -0.9, -0.6, -0.3, 0.1, 0.6, 1, 1.5, 2.5] |  | N[27];A[30] |  |  |  |  |  | Insulin-like growth factor-I [Z-score] in Serum or Plasma |
| 5195 | ikäryhmä | mmol/l | mmol/l | 154 | 52 | 40% | name+unit | 0 |  |  | H[40] |  |  |  |  |  |  |
| 5196 | koira,hils | u/ml | u/ml | 165 | 163 | 22% | name+unit+values | 0 | [0.37, 0.48, 0.61, 0.88, 1.8, 2.4, 3.8, 9.5, 29] | AF[,0.35] | A[151] |  |  |  |  |  | Dog dander IgE Ab [Units/volume] in Serum |
| 5197 | koira,hils |  |  | 596 | 565 | 78% | name+values | 78.86 | [0.39, 0.55, 0.82, 1.2, 2.2, 3, 4.5, 7.5, 16] | AF[,0.35] AM[,0.35] | A[120] | BELOW 79% |  |  |  |  | Dog dander IgE Ab [Units/volume] in Serum |
| 5198 | lipemia-indeksi |  |  | 1100 | 797 | 100% | name+values | 1 | [-0.04, -0.02, 0, 0.02, 0.04, 0.06, 0.08, 0.12, 0.17] |  | N[1100] |  |  |  |  |  | Lipemia index in Serum or Plasma |
| 5199 | ntmomk2,2.-sikiö |  |  | 118 | 118 | 100% | name | 86.44 |  |  |  |  |  |  |  |  | Nuchal translucency [Multiple of the median] in Fetus |
| 5200 | p-cl | mmol/l | mmol/l | 456928 | 58130 | 100% | name+unit+values | 0.01 | [98, 101, 103, 104, 105, 107, 108, 109, 111] | AF[99,111] AM[99,111] MF[93,113] MM[93,113] | N[228595];A[21642];L[31166];LL[402];H[31980];HH[16] |  | P -Kloridi |  | Plasma | Clearance | Chloride [Moles/volume] in Serum or Plasma |
| 5201 | p-cl |  |  | 2114 | 1693 | 0% | name+values | 75.21 | [97, 100, 102, 104, 105, 106, 107, 108, 110] | AF[96,111] AM[96,111] MF[96,111] MM[96,111] | N[179];A[153];L[21];H[6] | BELOW <1% | P -Kloridi |  | Plasma | Clearance | Chloride [Moles/volume] in Serum or Plasma |
| 5202 | p-einr | inr | inr | 2709 | 90 | 100% | name+unit+values | 0 | [1.8, 2, 2.2, 2.3, 2.4, 2.5, 2.7, 2.9, 3.2] |  | A[844] |  |  |  | Plasma |  | INR in Plasma by Coagulation assay |
| 5203 | p-inr | form | form | 229 | 25 | 0% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | INR in Plasma by Coagulation assay |
| 5204 | p-inr | inr | inr | 1170946 | 50327 | 99% | name+unit+values | 0 | [1.5, 1.9, 2.1, 2.3, 2.4, 2.6, 2.7, 3, 3.3] | AF[2,3] AM[2,3] MF[2,3] MM[2,3.5] | N[39049];A[230470];AA[45];L[107874];H[77827];HH[968] |  |  |  | Plasma |  | INR in Plasma by Coagulation assay |
| 5205 | p-inr | ng | ng | 382 | 38 | 0% | name+unit | 0 |  |  | A[67] |  |  |  | Plasma |  | INR in Plasma by Coagulation assay |
| 5206 | p-inr |  |  | 10278 | 6206 | 1% | name | 100 |  | AF[2,3.5] AM[2,3] | N[126];A[1233];L[249];H[46];HH[185] | ABOVE 5%, BELOW 10% |  |  | Plasma |  | INR in Plasma by Coagulation assay |
| 5207 | p-inr-o |  |  | 1061 | 870 | 100% | name+values | 37.13 | [1, 1, 1.1, 1.1, 1.3, 1.6, 1.8, 2.2, 2.8] |  |  |  |  |  | Plasma | Qualitative test (also semi-quantitative) | INR in Plasma by Coagulation assay |
| 5208 | p-kloridi | mmol/l | mmol/l | 342 | 259 | 97% | name+unit+values | 0 | [94, 98, 100, 102, 103, 104, 106, 107, 108] | AF[96,111] AM[96,111] | N[217];A[10];L[38] |  |  |  | Plasma |  | Chloride [Moles/volume] in Serum or Plasma |
| 5209 | p-tkfiddo | mg/l | mg/l | 192 | 147 | 52% | name+unit+values | 0 | [0.14, 0.19, 0.22, 0.26, 0.33, 0.46, 0.54, 0.74, 1.27] | AF[,0.5] AM[,0.5] | N[108];A[65] |  |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Plasma |
| 5210 | p-tkfiddo |  |  | 180 | 158 | 48% | name+values | 15.56 | [0.18, 0.24, 0.3, 0.34, 0.39, 0.49, 0.7, 1, 1.7] |  | N[100];A[62] | BELOW 4% |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Plasma |
| 5211 | pika-covid-19ag |  |  | 294 | 178 | 100% | name | 100 |  |  |  | POS 2%, NEG 91% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay |
| 5212 | ps-inr |  |  | 319 | 14 | 100% | name | 5.02 |  |  |  |  |  |  | Pharyngeal secretion |  | INR in Blood by Coagulation assay |
| 5213 | pt-ada-ind |  |  | 626 | 455 | 100% | name+values | 2.56 | [0.3, 0.5, 0.6, 0.7, 0.9, 1, 1.2, 1.5, 2.3] |  | A[226] |  |  |  | Patient | Index | Adenosine deaminase [Ratio] |
| 5214 | pt-fibrosis-4indeksi | 1 | 1 | 1084 | 941 | 90% | name+unit+values | 0 | [0.65, 0.8, 0.96, 1.1, 1.25, 1.41, 1.62, 1.94, 2.52] | AF[,2.67] AM[,2.67] | N[201];A[220];H[11] |  |  |  | Patient |  | Fibrosis-4 index |
| 5215 | pt-obd-his |  |  | 877 | 877 | 100% | name | 100 |  |  | N[316];A[7];AA[60] |  |  |  | Patient |  | Autopsy histology study |
| 5216 | pt-ureaindeksi |  |  | 208 | 35 | 100% | name | 52.4 |  |  |  |  |  |  | Patient |  | Urea index |
| 5217 | s-albind | g/l | g/l | 815 | 754 | 84% | name+unit+values | 0.12 | [34.4, 37.6, 39.4, 40.8, 42.1, 43.1, 44.1, 45.2, 47.1] |  | A[186] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum |
| 5218 | s-albind |  |  | 156 | 141 | 16% | name+values | 25.64 | [33.3, 36.6, 39, 39.9, 41, 42, 42.9, 43.4, 46] | AF[34.8,46.1] AM[36.1,47.5] | A[23] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum |
| 5219 | s-br | mmol/l | mmol/l | 136 | 9 | 100% | name+unit | 2.21 |  |  | N[58] |  | S -Bromidi |  | Serum |  | Bromide [Moles/volume] in Serum |
| 5220 | s-cl | mmol/l | mmol/l | 213 | 128 | 100% | name+unit+values | 0 | [98, 100, 101, 102, 103, 104, 105, 106, 108] | AF[99,111] AM[99,111] | N[68];A[6];L[13] |  | S -Kloridi |  | Serum | Clearance | Chloride [Moles/volume] in Serum or Plasma |
| 5221 | s-eläiner | u/ml | u/ml | 220 | 218 | 63% | name+unit+values | 0 | [0.01, 0.02, 0.02, 0.03, 0.04, 0.07, 0.11, 0.32, 1.97] | AF[,0.35] AM[,0.35] MF[,0.35] | N[25];A[30];H[14] |  |  |  | Serum |  | Animal dander IgE Ab [Units/volume] in Serum |
| 5222 | s-eläiner |  |  | 129 | 113 | 37% | name+values | 52.71 | [0.01, 0.01, 0.02, 0.02, 0.02, 0.03, 0.03, 0.07, 0.23] | AF[0,0.35] | N[37] | BELOW 29% |  |  | Serum |  | Animal dander IgE Ab [Units/volume] in Serum |
| 5223 | s-heinäer | u/ml | u/ml | 176 | 175 | 83% | name+unit+values | 0 | [0.01, 0.02, 0.02, 0.02, 0.03, 0.04, 0.1, 0.66, 5.15] | AF[,0.35] AM[,0.35] MF[,0.35] | N[34];A[26];H[14] |  |  |  | Serum |  | Grass pollen IgE Ab [Units/volume] in Serum |
| 5224 | s-kubico |  |  | 571 | 495 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 5225 | saline |  |  | 946 | 621 | 100% | name+values | 3.38 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  |  |  | Negative control |
| 5226 | tr13riskisuhde,2.-sikiö |  |  | 118 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 13 risk [Ratio] in Serum |
| 5227 | tr18riskisuhde,2.-sikiö |  |  | 118 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 18 risk [Ratio] in Serum |
| 5228 | u-cl | mmol/l | mmol/l | 211 | 131 | 86% | name+unit+values | 1.42 | [30, 50, 63, 74, 86, 96, 113, 132, 174] |  | N[36] |  | U -Kloridi |  | Urine | Clearance | Chloride [Moles/volume] in Urine |
| 5229 | u-i | ug/l | ug/l | 322 | 251 | 92% | name+unit+values | 0 | [45, 61, 77, 96, 115, 135, 161, 202, 307] | AF[100,199] | N[251];L[24];H[15] |  | U -Jodidi |  | Urine |  | Iodine [Mass/volume] in Urine |
| 5230 | u-kreintp | mmol/l | mmol/l | 913 | 606 | 98% | name+unit+values | 0 | [2.4, 3.3, 4, 4.9, 5.9, 6.9, 8.3, 10.3, 13.5] | AF[2.7,19] | N[443];A[42];L[138];H[56] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 5231 | u-odling |  |  | 238 | 118 | 100% | name | 100 |  |  | N[238] | NEG 27% |  |  | Urine |  | Bacteria identified in Urine by Culture |

