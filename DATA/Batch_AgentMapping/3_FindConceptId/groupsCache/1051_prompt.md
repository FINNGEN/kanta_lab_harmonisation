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
Here is group 1051.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40771922 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by based on 1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 407,178,970 |
| 40764999 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 12,293,620 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 185,449,030 |
| 36660257 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI)/1.73 sq M | LOINC | TRUE | mL/min | 1.000 | 5,620,990 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 36714577 | Fibrosis-4 index | SNOMED | TRUE |  | 1.000 | 0 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 124,044,480 |
| 3004202 | Nitrofurantoin [Susceptibility] | LOINC | TRUE |  | 1.000 | 1,500,250 |
| 4147583 | Specific gravity of urine | SNOMED | TRUE |  | 1.000 | 0 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 1.000 | 0 |
| 3023143 | Ciprofloxacin [Susceptibility] | LOINC | TRUE |  | 1.000 | 1,740,340 |
| 3029569 | Fibrillarin Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 7,990 |
| 1092112 | Fibrillarin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 1.000 | 7,649,810 |
| 43055190 | Macrophages [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 1619026 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.966 | 512,980 |
| 1619025 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI 2021)/1.73 sq M | LOINC | TRUE | mL/min | 0.962 | 19,297,660 |
| 3030104 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (Schwartz)/1.73 sq M | LOINC | TRUE | mL/min | 0.954 | 300,519,620 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.952 | 3,676,940 |
| 3029859 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Cystatin C-based formula/1.73 sq M | LOINC | TRUE | mL/min | 0.951 | 1,502,770 |
| 3041416 | Fibrillarin Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.948 | 0 |
| 46236054 | Everolimus [Mass/volume] in Blood by LC/MS/MS --trough | LOINC | TRUE | ug/L | 0.948 | 1,750 |
| 3965919 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine, Cystatin C and Urea-based formula (CKiD)/1.73 sq M | LOINC | TRUE | mL/min | 0.947 | 0 |
| 36303797 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI)/1.73 sq M among non black population | LOINC | TRUE | mL/min | 0.946 | 25,689,800 |
| 42529531 | Fibrillarin Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.946 | 0 |
| 42869913 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among male population | LOINC | TRUE | mL/min | 0.945 | 16,400 |
| 3030703 | Everolimus [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.944 | 30,850 |
| 3049187 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among non black population | LOINC | TRUE | mL/min | 0.941 | 119,983,520 |
| 42529590 | Platelet-derived growth factor receptor Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.941 | 0 |
| 3024226 | Microscopic observation [Identifier] in Specimen by Other stain | LOINC | TRUE |  | 0.940 | 2,881,070 |
| 3029829 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M among female population | LOINC | TRUE | mL/min | 0.932 | 65,860 |
| 42529050 | Fibrillarin IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.929 | 1,570 |
| 46236184 | Clostridium perfringens [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.923 | 0 |
| 42529530 | Fibrillarin Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 3,020 |
| 647779 | Fibrillarin Ab [Measurement] in Serum | LOINC | FALSE |  | 0.918 | 0 |
| 3052964 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation.derived | LOINC | TRUE | g/L | 0.912 | 243,480 |
| 4090960 | Arginine stimulation test | SNOMED | TRUE |  | 0.912 | 0 |
| 3016628 | Fibrinogen Ag [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | mg/L | 0.911 | 16,840 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 0.910 | 8,603,460 |
| 3018156 | Microscopic observation [Identifier] in Specimen by Trichrome stain | LOINC | TRUE |  | 0.909 | 0 |
| 3031309 | Prolactin monomeric/Prolactin.total in Serum or Plasma | LOINC | TRUE | % | 0.909 | 3,590 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 46235671 | Sterols panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.906 | 0 |
| 3003905 | Microscopic observation [Identifier] in Specimen by Smear | LOINC | TRUE |  | 0.906 | 10,540 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3020963 | Microscopic observation [Identifier] in Specimen by Giemsa stain | LOINC | TRUE |  | 0.906 | 0 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.904 | 6,760,160 |
| 3027744 | Microscopic observation [Identifier] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.904 | 123,230 |
| 3037167 | Microscopic observation [Identifier] in Specimen by Gram stain | LOINC | TRUE |  | 0.901 | 9,176,750 |
| 3037950 | Fibrinogen Ag [Mass/volume] in Platelet poor plasma by Nephelometry | LOINC | TRUE | mg/L | 0.900 | 22,600 |
| 3025986 | Microscopic observation [Identifier] in Specimen by Cyto stain | LOINC | TRUE |  | 0.898 | 43,000 |
| 3037418 | Microscopic observation [Identifier] in Specimen by Carbol-fuchsin stain | LOINC | TRUE |  | 0.897 | 0 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.894 | 192,550 |
| 3006770 | Pefloxacin [Susceptibility] | LOINC | TRUE |  | 0.893 | 0 |
| 3023921 | Ofloxacin [Susceptibility] | LOINC | TRUE |  | 0.891 | 66,940 |
| 43055280 | Platelet-derived growth factor receptor IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.889 | 0 |
| 3012236 | Microscopic observation [Identifier] in Specimen by Wet preparation | LOINC | TRUE |  | 0.888 | 175,490 |
| 36303984 | Clostridium botulinum [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.888 | 0 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.888 | 0 |
| 1988906 | Fluoroquinolone [Susceptibility] | LOINC | TRUE |  | 0.886 | 0 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.884 | 60,350 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 3039126 | Fibrillarin Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.884 | 0 |
| 3000745 | Histiocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.882 | 0 |
| 3002218 | Nitrofurazone [Susceptibility] | LOINC | TRUE | mm | 0.881 | 0 |
| 646825 | Fibrinogen [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.879 | 0 |
| 44816780 | Sterols panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.879 | 0 |
| 37172731 | Everolimus mass concentration in whole blood | SNOMED | TRUE |  | 0.879 | 0 |
| 43055505 | Everolimus [Mass/volume] in Plasma --trough | LOINC | TRUE | ug/L | 0.878 | 0 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.876 | 880,220 |
| 1001737 | Fibrin monomer [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | g/L | 0.876 | 0 |
| 3037501 | Nitrofurantoin [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.875 | 173,500 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3033320 | Enrofloxacin [Susceptibility] | LOINC | TRUE |  | 0.871 | 0 |
| 3031996 | Naegleria fowleri DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.868 | 0 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.867 | 7,160 |
| 3018928 | Fibrinogen [Mass/volume] in Platelet poor plasma by Heat denaturation | LOINC | TRUE | g/L | 0.866 | 0 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.866 | 0 |
| 3006899 | Norfloxacin [Susceptibility] | LOINC | TRUE |  | 0.863 | 76,070 |
| 3001391 | Mycobacterium sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.863 | 0 |
| 42529589 | Platelet-derived growth factor receptor Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [iU]/L | 0.863 | 0 |
| 3021481 | Nitrofurantoin [Susceptibility] by Serum bactericidal titer | LOINC | TRUE | 1 | 0.862 | 0 |
| 3020959 | Nitrofurantoin [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.859 | 0 |
| 3036628 | Sparfloxacin [Susceptibility] | LOINC | TRUE |  | 0.858 | 0 |
| 3009401 | levoFLOXacin [Susceptibility] | LOINC | TRUE |  | 0.857 | 1,671,670 |
| 36305080 | Acanthamoeba sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.855 | 0 |
| 3037474 | Gatifloxacin [Susceptibility] | LOINC | TRUE |  | 0.855 | 5,200 |
| 1988744 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.854 | 0 |
| 3019095 | Fleroxacin [Susceptibility] | LOINC | TRUE |  | 0.854 | 0 |
| 1989638 | Mycoplasma pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.853 | 0 |
| 3033386 | Bacteria [Presence] in Cerebral spinal fluid by Light microscopy | LOINC | TRUE |  | 0.853 | 0 |
| 3026131 | Fibrinogen Ag/Fibrinogen [Mass Ratio] in Platelet poor plasma | LOINC | TRUE |  | 0.850 | 0 |
| 3035583 | Leukocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.849 | 76,162,200 |
| 1988730 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.849 | 0 |
| 21491980 | Prolactin monomeric/Prolactin in Serum or Plasma | LOINC | TRUE | % | 0.847 | 0 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.846 | 0 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.846 | 4,420 |
| 3027858 | Mycobacterium tuberculosis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.844 | 1,540 |
| 3011927 | Cytomegalovirus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.844 | 5,260 |
| 21492417 | Steroid fractions panel - Serum or Plasma | LOINC | TRUE |  | 0.844 | 0 |
| 1761492 | Campylobacter sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.844 | 0 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.842 | 102,610 |
| 1988643 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.841 | 0 |
| 3021374 | Sirolimus [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.835 | 80,270 |
| 21493350 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.835 | 14,420 |
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.834 | 71,435,870 |
| 3036913 | Nitrofurantoin [Susceptibility] by Minimum lethal concentration (MLC) | LOINC | TRUE |  | 0.832 | 0 |
| 3006284 | Serpulina hyodysenteria [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.831 | 0 |
| 3000401 | Fibrin+Fibrinogen fragments [Mass/volume] in Platelet poor plasma | LOINC | TRUE | mg/L | 0.829 | 54,090 |
| 21493227 | Everolimus [Mass/volume] in DBS | LOINC | TRUE | ug/L | 0.829 | 0 |
| 3024976 | Plasminogen Ag [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ng/L | 0.828 | 0 |
| 3051303 | Mucus [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.828 | 1,335,990 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.826 | 44,370 |
| 36304847 | Helicobacter pylori [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.826 | 0 |
| 3034076 | Specific gravity of 24 hour Urine | LOINC | TRUE |  | 0.823 | 8,130 |
| 3048886 | First and Second trimester integrated maternal screen panel | LOINC | TRUE |  | 0.822 | 0 |
| 3038047 | Nitrofurantoin [Susceptibility] by Disk diffusion (KB) | LOINC | TRUE |  | 0.821 | 24,960 |
| 3965689 | Arginine stimulation challenge panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.821 | 0 |
| 3050402 | First trimester maternal screen with nuchal translucency panel | LOINC | TRUE |  | 0.820 | 0 |
| 35609595 | Urine specific gravity | SNOMED | TRUE |  | 0.820 | 0 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.819 | 0 |
| 40759842 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.819 | 0 |
| 44786754 | Tacrolimus [Mass/volume] in Blood by LC/MS/MS | LOINC | TRUE | ug/L | 0.819 | 328,140 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.819 | 3,768,370 |
| 3025255 | Bacteria [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.818 | 17,025,660 |
| 3010991 | Clostridioides difficile [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.818 | 0 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.818 | 29,610 |
| 43055189 | Lymphocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.817 | 0 |
| 609162 | Atherosclerotic cardiovascular disease risk assessment score | SNOMED | TRUE |  | 0.815 | 0 |
| 3050658 | Leukocyte clumps [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.815 | 2,169,020 |
| 21491865 | Prolactin.dimeric/Prolactin in Serum or Plasma | LOINC | TRUE | % | 0.814 | 0 |
| 3020322 | Bladder cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.813 | 0 |
| 3027190 | Salmonella enteritidis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.812 | 0 |
| 3019055 | Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.810 | 0 |
| 44807217 | Diabetes UK diabetes risk score | SNOMED | TRUE |  | 0.810 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.809 | 0 |
| 1091758 | Aeromonas sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.809 | 0 |
| 3028655 | Mycoplasma putrefaciens Ab [Presence] in Serum | LOINC | TRUE |  | 0.807 | 0 |
| 44808357 | QKidney disease risk calculator | SNOMED | TRUE |  | 0.807 | 0 |
| 3028053 | Eosinophils [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.807 | 28,720 |
| 36676223 | NAFLD (Non-Alcoholic Fatty Liver Disease) fibrosis score | SNOMED | TRUE |  | 0.807 | 0 |
| 36032083 | Sirolimus [Moles/volume] in Blood by Immunoassay | LOINC | TRUE | nmol/L | 0.807 | 0 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.805 | 0 |
| 44808352 | QCancer lung cancer risk | SNOMED | TRUE |  | 0.805 | 0 |
| 3002846 | Reticulin Ab [Presence] in Serum | LOINC | TRUE |  | 0.804 | 0 |
| 3034476 | Nitroxoline [Susceptibility] | LOINC | TRUE |  | 0.803 | 0 |
| 3017324 | Toxicology panel - Blood | LOINC | TRUE |  | 0.801 | 4,180 |
| 4235821 | QRISK cardiovascular disease risk score | SNOMED | TRUE |  | 0.801 | 0 |
| 1616617 | Liver fibrosis score panel by Calculated by FIB4 | LOINC | TRUE |  | 0.801 | 0 |
| 37172658 | Organism susceptibility to nitrofurantoin | SNOMED | TRUE |  | 0.801 | 0 |
| 4175470 | Specific gravity | SNOMED | TRUE |  | 0.801 | 108,390 |
| 3040948 | Yeast [Presence] in Cerebral spinal fluid by Light microscopy | LOINC | TRUE |  | 0.799 | 0 |
| 3020811 | Streptococcus sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.799 | 2,240 |
| 44808252 | QCancer lung cancer risk calculator | SNOMED | TRUE |  | 0.799 | 0 |
| 3019732 | Mycoplasma hominis Ab [Presence] in Serum | LOINC | TRUE |  | 0.796 | 0 |
| 602833 | Framingham cardiovascular disease 30 year risk score | SNOMED | TRUE |  | 0.796 | 0 |
| 3040084 | Epidermal growth factor receptor Ag [Presence] in Tissue | LOINC | TRUE |  | 0.796 | 0 |
| 44792509 | QRISK cardiovascular disease 10 year risk score | SNOMED | TRUE |  | 0.795 | 0 |
| 3044767 | Platelet glycoprotein Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.795 | 9,980 |
| 3047007 | Chlamydophila sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.794 | 0 |
| 3010633 | Mycoplasma sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.794 | 130,720 |
| 44812101 | Whole blood everolimus concentration measurement | SNOMED | TRUE |  | 0.794 | 0 |
| 3016819 | Reticulin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.792 | 2,490 |
| 36659912 | Diabetes risk [Score] Calculated | LOINC | TRUE |  | 0.792 | 0 |
| 3005462 | Campylobacter sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.792 | 10,200 |
| 3966492 | External Steroid panel Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3007370 | Saccharopolyspora rectivirgula Ab [Presence] in Serum | LOINC | TRUE |  | 0.791 | 8,120 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 1,300 |
| 35621952 | QRISK cardiovascular disease 10 year risk calculator score | SNOMED | TRUE |  | 0.790 | 0 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.789 | 15,320 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.789 | 9,380 |
| 1616554 | Liver fibrosis score in Serum Calculated by FIB4 | LOINC | TRUE | 1 | 0.788 | 10,600 |
| 4195512 | Toxicology screening test | SNOMED | TRUE |  | 0.788 | 468,850 |
| 36204303 | Neisseria meningitidis [Presence] in Cerebral spinal fluid by Organism specific culture | LOINC | TRUE |  | 0.788 | 0 |
| 3032802 | Second trimester triple maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.788 | 9,020 |
| 36674756 | Liver transient elastography fibrosis score | SNOMED | TRUE |  | 0.787 | 0 |
| 40760091 | Prolactin [Mass/volume] in Serum or Plasma --post precipitation | LOINC | TRUE | ug/L | 0.787 | 0 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.787 | 0 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.786 | 0 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.786 | 2,313,390 |
| 3053322 | Second trimester quad maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.786 | 4,920 |
| 1091380 | TIF1-gamma Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.784 | 0 |
| 40768547 | Cardiovascular disease 10Y risk [#] SCORE.Quick.Conroy 2003 | LOINC | TRUE |  | 0.784 | 0 |
| 40761558 | Sulfites [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.784 | 0 |
| 3027301 | Mycoplasma putrefaciens Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.783 | 0 |
| 43533875 | 7-Dehydrocholesterol and 8-Dehydrocholesterol panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 3009393 | Reticulin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.782 | 1,060 |
| 3012528 | Ribosomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.782 | 190,160 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.782 | 0 |
| 1617222 | Ryanodine receptor Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.780 | 0 |
| 3004245 | Escherichia coli K1 Ag [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.779 | 0 |
| 649213 | Mycobacterium preliminary growth [Presence] in Cerebral spinal fluid by Organism specific culture | LOINC | FALSE |  | 0.779 | 0 |
| 4337272 | Arginine tolerance test | SNOMED | TRUE |  | 0.779 | 0 |
| 3016231 | Epidermal growth factor receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.779 | 11,360 |
| 4057441 | Identification of microorganisms in CSF | SNOMED | TRUE |  | 0.779 | 0 |
| 3048264 | Fibrosis score | LOINC | TRUE | 1 | 0.779 | 181,520 |
| 40768546 | Cardiovascular disease 10Y risk [#] SCORE.PC.Conroy 2003 | LOINC | TRUE |  | 0.778 | 0 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 0.777 | 125,271,600 |
| 4133682 | Monomeric/total prolactin ratio measurement | SNOMED | TRUE |  | 0.777 | 0 |
| 3008382 | Chlamydia trachomatis [Presence] in Cerebral spinal fluid by Organism specific culture | LOINC | TRUE |  | 0.777 | 0 |
| 44787076 | Cholestanol/Cholesterol in Serum or Plasma | LOINC | TRUE | % | 0.777 | 0 |
| 40758297 | Mycoplasma sp Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.776 | 0 |
| 3018291 | Platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.776 | 12,370 |
| 36303261 | Leukocytes [Presence] in Cerebral spinal fluid by Gram stain | LOINC | TRUE |  | 0.774 | 0 |
| 37208678 | Sirolimus mass concentration in whole blood | SNOMED | TRUE |  | 0.774 | 0 |
| 3020057 | Protein [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.774 | 1,940 |
| 37171541 | Monomeric prolactin/total prolactin ratio in serum | SNOMED | TRUE |  | 0.772 | 0 |
| 37020281 | 7-Alpha,12-alpha dihydroxycholest-4-en-3-one and 7-Alpha hydroxy-4-cholesten-3-one panel - Serum or Plasma | LOINC | TRUE |  | 0.771 | 0 |
| 3046619 | Specific gravity of Specimen | LOINC | TRUE |  | 0.771 | 396,160 |
| 37155033 | PLCOm2012 (Prostate, Lung, Colorectal, and Ovarian modified 2012) 6-year lung cancer risk calculator for smokers | SNOMED | TRUE |  | 0.771 | 0 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.770 | 0 |
| 3040478 | Histiocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.770 | 0 |
| 40760552 | Platelet Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.769 | 0 |
| 44802392 | Work ability index | SNOMED | TRUE |  | 0.769 | 0 |
| 21491863 | Macroprolactin/Prolactin in Serum or Plasma | LOINC | TRUE | % | 0.769 | 0 |
| 36684442 | Chronic Obstructive Pulmonary Disease Assessment Test scale | SNOMED | TRUE |  | 0.768 | 0 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.766 | 0 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.766 | 2,660 |
| 3032767 | Platelet glycoprotein IIb/IIIa Ab [Presence] in Serum | LOINC | TRUE |  | 0.765 | 0 |
| 1761552 | Liver fibrosis score in Serum or Plasma by Calculated.Agile3+ | LOINC | TRUE | 1 | 0.764 | 0 |
| 3037850 | Specific gravity of Body fluid | LOINC | TRUE |  | 0.763 | 217,740 |
| 4057304 | Serology detected | SNOMED | TRUE |  | 0.763 | 0 |
| 4064928 | Chronic obstructive pulmonary disease screening | SNOMED | TRUE |  | 0.763 | 42,230 |
| 3033365 | Platelet IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.762 | 5,390 |
| 40758887 | EGFR gene c.2573T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.761 | 2,430 |
| 40481009 | Finnish diabetes risk score | SNOMED | TRUE |  | 0.761 | 0 |
| 3052587 | Platelet glycoprotein IIb/IIIa Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.760 | 11,710 |
| 36306212 | Acetaminophen [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.760 | 0 |
| 3040237 | Opiates [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.759 | 41,420 |
| 21491594 | Liver fibrosis score in Serum or Plasma Calculated by HepaScore | LOINC | TRUE | 1 | 0.759 | 0 |
| 3049557 | Second trimester penta maternal screen [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.759 | 7,280 |
| 46236279 | Liver fibrosis score in Serum or Plasma Calculated by FibroMeter | LOINC | TRUE | 1 | 0.758 | 5,250 |
| 1761797 | Liver fibrosis score in Serum or Plasma by Calculated.Agile4 | LOINC | TRUE | 1 | 0.757 | 0 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.757 | 3,737,220 |
| 36305093 | Veterinary toxicology panel [Presence] - Specimen | LOINC | TRUE |  | 0.756 | 0 |
| 36305723 | Liver fibrosis score in Serum or Plasma by Calculated by ELF | LOINC | TRUE | 1 | 0.753 | 3,910 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.753 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.751 | 0 |
| 37393255 | Triple screening test | SNOMED | TRUE |  | 0.751 | 0 |
| 4196272 | Framingham coronary heart disease 10 year risk score | SNOMED | TRUE |  | 0.750 | 0 |
| 4201634 | Framingham coronary heart disease 5 year risk score | SNOMED | TRUE |  | 0.746 | 0 |
| 40758891 | EGFR gene exon 20 insertion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.745 | 2,430 |
| 40758890 | EGFR gene c.2369C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.745 | 2,430 |
| 4233242 | Bacterial serologic study | SNOMED | TRUE |  | 0.743 | 0 |
| 4221377 | Toxicology screen, sedatives | SNOMED | TRUE |  | 0.743 | 0 |
| 43055033 | oxyCODONE [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.742 | 1,710 |
| 37477253 | Work and Social Adjustment Scale ability to work score | SNOMED | FALSE |  | 0.742 | 0 |
| 3004053 | ERBB2 gene duplication [Presence] in Tissue by FISH | LOINC | TRUE |  | 0.742 | 7,920 |
| 4193716 | Serum arginine measurement | SNOMED | TRUE |  | 0.741 | 0 |
| 3042247 | Macrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.740 | 0 |
| 4013981 | Antibody studies | SNOMED | TRUE |  | 0.740 | 0 |
| 40758885 | EGFR gene exon 19 deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.740 | 2,430 |
| 3039691 | Amphetamines [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.740 | 24,500 |
| 40758889 | EGFR gene c.2303G>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.739 | 2,430 |
| 4229297 | Viral serologic study | SNOMED | TRUE |  | 0.739 | 0 |
| 35609806 | Framingham Cardiovascular Disease 10 year risk score calculator | SNOMED | TRUE |  | 0.739 | 0 |
| 43055031 | Methadone [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.738 | 31,380 |
| 3034612 | Epidermal growth factor receptor.phosphorylated Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.737 | 0 |
| 40758888 | EGFR gene c.2582T>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.736 | 2,430 |
| 4213164 | Parasite serologic study | SNOMED | TRUE |  | 0.736 | 283,030 |
| 3012782 | Monocytes+Macrophages [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.732 | 0 |
| 43055038 | Benzoylecgonine [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.731 | 4,040 |
| 645983 | Clonal frequency in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.730 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.727 | 0 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.727 | 0 |
| 608557 | Kidney Failure Risk Equation (4 Variable) | SNOMED | TRUE |  | 0.727 | 0 |
| 21491383 | Alfentanil [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.727 | 0 |
| 3034667 | Cannabinoids [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.726 | 35,900 |
| 44811406 | Thrombolysis In Myocardial Infarction risk score for unstable angina or non-ST-segment-elevation myocardial infarction | SNOMED | TRUE |  | 0.724 | 0 |
| 37169021 | Serology immunology laboratory observable | SNOMED | TRUE |  | 0.723 | 0 |
| 4014900 | Arginine measurement | SNOMED | TRUE |  | 0.722 | 27,340 |
| 36032200 | Hepatotocellular carcinoma risk [Score] GALAD | LOINC | TRUE | 1 | 0.722 | 0 |
| 40760526 | Reticulin Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.721 | 9,820 |
| 4135553 | Urine arginine measurement | SNOMED | TRUE |  | 0.718 | 0 |
| 3047159 | Hypnotics [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.718 | 354,480 |
| 42528593 | TIF1-gamma Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.716 | 4,730 |
| 37394055 | Leicester Diabetes Risk Score | SNOMED | TRUE |  | 0.715 | 0 |
| 4285602 | Serologic test | SNOMED | TRUE |  | 0.715 | 58,720 |
| 3010714 | Monocytes+Macrophages [Presence] in Peritoneal fluid by Light microscopy | LOINC | TRUE |  | 0.713 | 0 |
| 40770446 | Leukocyte clumps [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.713 | 493,940 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.709 | 0 |
| 21493223 | Uroflowmetry panel | LOINC | TRUE |  | 0.708 | 0 |
| 40766280 | Leukocytes in 24 hour Urine sediment by Microscopy | LOINC | TRUE | /(24.h) | 0.708 | 0 |
| 4136601 | Plasma arginine measurement | SNOMED | TRUE |  | 0.707 | 0 |
| 1761575 | Hepatocellular carcinoma risk [Score] by GAAD | LOINC | TRUE | 1 | 0.707 | 0 |
| 44811212 | QDiabetes risk calculator | SNOMED | TRUE |  | 0.705 | 0 |
| 3022547 | Leukocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.704 | 407,940 |
| 37155032 | MyLungRisk questionnaire | SNOMED | TRUE |  | 0.703 | 0 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.703 | 0 |
| 4169759 | Bacterial serologic study, paired samples | SNOMED | TRUE |  | 0.703 | 0 |
| 1469562 | Drug toxicology panel - Specimen | LOINC | TRUE |  | 0.702 | 0 |
| 3051038 | Chromosome [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.700 | 20,870 |
| 4276282 | Serology: organism - finding | SNOMED | TRUE |  | 0.696 | 0 |
| 4240100 | Viral serologic study, paired samples | SNOMED | TRUE |  | 0.696 | 0 |
| 1617190 | Total risk score FINDRISC | LOINC | TRUE |  | 0.695 | 0 |
| 36203455 | Kidney failure 2-year and 5-year risk panel by KFRE | LOINC | TRUE |  | 0.695 | 0 |
| 3017312 | HC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.694 | 2,600 |
| 3965814 | Lung cancer panel | LOINC | TRUE |  | 0.694 | 0 |
| 648776 | Combined humoral and cell-mediated immunodeficiency multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.693 | 0 |
| 3964788 | Bone marrow transplant chimerism panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.686 | 0 |
| 3008182 | Arginine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.686 | 0 |
| 4236292 | Framingham coronary heart disease 10 year adjusted risk score | SNOMED | TRUE |  | 0.685 | 1,680 |
| 44808251 | QCancer risk calculator | SNOMED | TRUE |  | 0.684 | 0 |
| 645338 | Gene mutations present/reference genome sequence in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.680 | 0 |
| 3050645 | TCRB and HC gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.680 | 0 |
| 1091656 | Hereditary multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.679 | 0 |
| 3029298 | HC gene rearrangements in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.678 | 47,490 |
| 2212153 | Growth hormone stimulation panel (eg, arginine infusion, l-dopa administration) This panel must include the following: Human growth hormone (HGH) (83003 x 4) | CPT4 | TRUE |  | 0.678 | 8,760 |
| 40482942 | Clinical chronic obstructive pulmonary disease questionnaire | SNOMED | TRUE |  | 0.678 | 0 |
| 646017 | Liver fibrosis progression [Interpretation] in Serum or Blood by Calculated by FIB4 Narrative | LOINC | FALSE |  | 0.677 | 0 |
| 645489 | Gastric cancer risk [Score] in Serum by calculation | LOINC | FALSE |  | 0.676 | 0 |
| 3051395 | Arginine/Amino acids.total in Serum or Plasma | LOINC | TRUE | % | 0.676 | 0 |
| 36203454 | Kidney failure 5-year risk [Likelihood] by KFRE | LOINC | TRUE | % | 0.673 | 0 |
| 40488922 | Revised cardiac risk index | SNOMED | TRUE |  | 0.673 | 0 |
| 3046142 | Model for end-stage liver disease score | LOINC | TRUE |  | 0.672 | 0 |
| 36203453 | Kidney failure 2-year risk [Likelihood] by KFRE | LOINC | TRUE | % | 0.671 | 0 |
| 3037009 | MLL gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.670 | 0 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.670 | 0 |
| 43527958 | Endocrinology (type 2 diabetes), biochemical assays of seven analytes (glucose, HbA1c, insulin, hs-CRP, adiponectin, ferritin, interleukin 2-receptor alpha), utilizing serum or plasma, algorithm reporting a risk score | CPT4 | TRUE |  | 0.670 | 0 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.668 | 0 |
| 1616756 | Finnish diabetes risk score panel FINDRISC | LOINC | TRUE |  | 0.668 | 0 |
| 36304968 | Acute kidney injury risk [Likelihood] by Calculated by NephroCheck | LOINC | TRUE | 1 | 0.667 | 0 |
| 37016292 | Child-Pugh score | SNOMED | TRUE |  | 0.666 | 0 |
| 4164967 | Goldman cardiac risk index | SNOMED | TRUE |  | 0.665 | 0 |
| 3034937 | Oxygen saturation device panel | LOINC | TRUE |  | 0.665 | 0 |
| 45772884 | Disabilities of the arm shoulder and hand outcome measure work module score | SNOMED | TRUE |  | 0.661 | 0 |
| 4157397 | Ischemia score | SNOMED | TRUE |  | 0.660 | 0 |
| 1002455 | Nonalcoholic steatohepatitis score in Serum or Plasma | LOINC | TRUE | 1 | 0.659 | 3,920 |
| 507444 | Respiratory Care for Chronic Obstructive Pulmonary Disease TOM (Therapy Outcome Measure) impairment score | SNOMED | TRUE |  | 0.657 | 0 |
| 4012649 | Physical disability assessment score | SNOMED | TRUE |  | 0.655 | 0 |
| 36306168 | Chronic kidney disease education panel | LOINC | TRUE |  | 0.654 | 0 |
| 3965967 | Solitary lung nod malignancy risk [Scale] Qualitative by Calculated.Nodify CDT | LOINC | TRUE |  | 0.653 | 0 |
| 1761876 | Nonalcoholic steatohepatitis score in Serum or Plasma Calculated by FAST | LOINC | TRUE | 1 | 0.653 | 0 |
| 3964661 | Solitary lung nod malignancy risk [Scale] Qualitative by Calculated.Nodify XL2 | LOINC | TRUE |  | 0.652 | 0 |
| 759437 | Liver disease, analysis of 3 biomarkers (hyaluronic acid [HA], procollagen III amino terminal peptide [PIIINP], tissue inhibitor of metalloproteinase 1 [TIMP-1]), using immunoassays, utilizing serum, prognostic algorithm reported as a risk... (Deprecated) | CPT4 | TRUE |  | 0.649 | 1,660 |
| 44808255 | QCancer renal cancer risk calculator | SNOMED | TRUE |  | 0.648 | 0 |
| 37477252 | Work and Social Adjustment Scale total score | SNOMED | FALSE |  | 0.647 | 0 |
| 1733799 | Nephrology (diabetic chronic kidney disease), enzyme-linked immunosorbent assay (ELISA) of apolipoprotein A4 (APOA4), CD5 antigen-like (CD5L) combined with estimated glomerular filtration rate (GFR), age, plasma, algorithm reported as a risk score for... | CPT4 | FALSE |  | 0.643 | 0 |
| 46284058 | ELF (Enhanced Liver Fibrosis) score | SNOMED | TRUE |  | 0.642 | 0 |
| 36674484 | Alcohol Use Disorders Identification Test for Primary Care score | SNOMED | TRUE |  | 0.640 | 0 |
| 507445 | Respiratory Care for Chronic Obstructive Pulmonary Disease TOM (Therapy Outcome Measure) participation score | SNOMED | TRUE |  | 0.639 | 0 |
| 36685447 | GOLD (Global Initiative for Chronic Obstructive Lung Disease) 2017 ABCD assessment tool | SNOMED | TRUE |  | 0.639 | 0 |
| 44788325 | United Kingdom Prospective Diabetes Study 10 year coronary heart disease risk score | SNOMED | TRUE |  | 0.639 | 0 |
| 46285137 | Estimated glomerular filtration rate using cystatin C Chronic Kidney Disease Epidemiology Collaboration equation | SNOMED | TRUE |  | 0.638 | 0 |
| 37477093 | Systematic Coronary Risk Evaluation 2 score | SNOMED | FALSE |  | 0.636 | 0 |
| 46285138 | Estimated glomerular filtration rate using creatinine Chronic Kidney Disease Epidemiology Collaboration equation | SNOMED | TRUE |  | 0.636 | 0 |
| 45771346 | Improving Access to Psychological Therapies programme Work and Social Adjustment Scale - work | SNOMED | TRUE |  | 0.635 | 0 |
| 507442 | Respiratory Care for Chronic Obstructive Pulmonary Disease TOM (Therapy Outcome Measure) activity score | SNOMED | TRUE |  | 0.635 | 0 |
| 36684305 | Assessment score | SNOMED | TRUE |  | 0.632 | 0 |
| 40762360 | Respiratory severity score | LOINC | TRUE |  | 0.632 | 0 |
| 21491088 | Daily activity score [AM-PAC] | LOINC | TRUE |  | 0.626 | 0 |
| 21491091 | Applied cognitive score [AM-PAC] | LOINC | TRUE |  | 0.623 | 0 |
| 36303287 | Karnofsky Performance Status score | LOINC | TRUE |  | 0.621 | 0 |
| 37310510 | iPCQ (Institute for Medical Technology Assessment Productivity Cost Questionnaire) - question 8 score | SNOMED | TRUE |  | 0.561 | 0 |
| 37310509 | iPCQ (Institute for Medical Technology Assessment Productivity Cost Questionnaire) - question 9 score | SNOMED | TRUE |  | 0.552 | 0 |
| 37310511 | iPCQ (Institute for Medical Technology Assessment Productivity Cost Questionnaire) - question 7 score | SNOMED | TRUE |  | 0.548 | 0 |
| 742577 | MOS SF-36 Health change: Compared to one year ago, how would you rate your health in general now: 2 (Somewhat better now than one year ago) | OMOP Extension | TRUE |  | 0.545 | 0 |
| 742565 | MOS SF-36 General health: How TRUE or FALSE is the following statement for you: I expect my health to get worse: 2 (Mostly true) | OMOP Extension | TRUE |  | 0.545 | 0 |
| 35622725 | Salford Rheumatoid Arthritis Foot Evaluation Instrument Part B: Patient Preference Scale - Impact on career domain total score | SNOMED | TRUE |  | 0.543 | 0 |
| 4198061 | Centrifugation following chemical treatment | SNOMED | TRUE |  | 0.525 | 0 |
| 4196354 | Liquefaction of specimen with chemical treatment | SNOMED | TRUE |  | 0.516 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2201 | -aldrc |  |  | 147 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  | Alcoholic liver disease risk score |
| 2202 | -ckdrc |  |  | 147 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chronic kidney disease risk score |
| 2203 | -copdrc |  |  | 147 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chronic obstructive pulmonary disease risk score |
| 2204 | -cvdrc |  |  | 147 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cardiovascular disease risk score |
| 2205 | -ervr |  |  | 185 | 157 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Special stain |
| 2206 | -fibrc |  |  | 132 | 132 | 100% | name | 100 |  |  |  |  |  |  |  |  | Liver fibrosis risk score |
| 2207 | -fibrillarin(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | Fibrillarin Ab [Presence] in Serum by Immunoblot |
| 2208 | -lcrc |  |  | 147 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  | Lung cancer risk score |
| 2209 | -mirc |  |  | 148 | 148 | 100% | name | 100 |  |  |  |  |  |  |  |  | Myocardial infarction risk score |
| 2210 | -myrkyt |  |  | 442 | 377 | 100% | name | 100 |  |  | N[94] |  |  |  |  |  | Toxicology screen [Presence] |
| 2211 | -pdgfr(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] | NEG 100% |  |  |  |  | Platelet derived growth factor receptor Ab [Presence] in Serum by Immunoblot |
| 2212 | -t2drc |  |  | 147 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  | Type 2 diabetes risk score |
| 2213 | b-egfr-pt |  |  | 117 | 96 | 100% | name+values | 0.85 | [33, 48, 54, 60, 64, 69, 77, 83, 89] |  | N[117] |  |  |  | Blood |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood |
| 2214 | b-everoms | ug/l | ug/l | 1357 | 87 | 86% | name+unit+values | 0 | [2.7, 3.2, 3.7, 4.1, 4.6, 5.2, 5.9, 6.9, 8.3] |  | N[384] |  |  |  | Blood |  | Everolimus [Mass/volume] in Blood by LC/MS/MS |
| 2215 | b-everoms |  |  | 218 | 55 | 14% | name | 84.86 |  |  | N[36] | BELOW 65% |  |  | Blood |  | Everolimus [Mass/volume] in Blood by LC/MS/MS |
| 2216 | b-myrkky |  |  | 108 | 77 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Toxicology screen [Presence] in Blood |
| 2217 | b-myrkkyveri |  |  | 170 | 136 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Toxicology screen [Presence] in Blood |
| 2218 | b-myrkyt |  |  | 220 | 172 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Toxicology screen [Presence] in Blood |
| 2219 | b-pcr-kim |  |  | 378 | 102 | 100% | name | 100 |  |  | N[233] |  |  |  | Blood |  | Chimerism in Blood by Molecular genetics method |
| 2220 | f-perfrvi |  |  | 206 | 152 | 100% | name | 100 |  |  | A[18] |  |  |  | Feces |  | Clostridium perfringens [Presence] in Stool by Organism specific culture |
| 2221 | fibrillar |  |  | 466 | 436 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Fibrillarin Ab [Presence] in Serum |
| 2222 | li-mikrobinho |  |  | 176 | 147 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Microorganism nucleic acid [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 2223 | li-mikrobx |  |  | 247 | 211 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Microorganism [Presence] in Cerebral spinal fluid |
| 2224 | nitr |  |  | 107 | 68 | 100% | name | 100 |  |  | N[97];A[10] | NEG 90% |  |  |  |  | Nitrite [Presence] in Urine by Test strip |
| 2225 | nitrf |  |  | 204 | 117 | 100% | name | 100 |  |  |  |  |  |  |  |  | Nitrofurantoin [Susceptibility] |
| 2226 | p-fibrspr | g/l | g/l | 138 | 132 | 77% | name+unit+values | 0.72 | [2.7, 3.1, 3.4, 3.6, 3.8, 4, 4.2, 4.6, 5.3] | AF[1.8,4] | A[54] |  |  |  | Plasma |  | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay |
| 2227 | p-gfr-kre |  |  | 132 | 62 | 85% | name+values | 1.52 | [46, 55, 67, 74, 82, 89, 94, 101, 109] |  | A[15] |  |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula |
| 2228 | p-krea+gfr,pt-gfre-md | ml/min/173m2 | ml/min/173m2 | 501 | 259 | 67% | name+unit+values | 0 | [40, 51, 58, 64, 70, 76, 82, 90, 103] | AF[60,] AM[60,] | N[270];L[169] |  |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD) |
| 2229 | p-krea+gfr,pt-gfre-md |  |  | 245 | 137 | 33% | name | 97.14 |  | AF[60,] | N[230];L[8] | ABOVE 94% |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD) |
| 2230 | p-krea+gfrviitasaar,p-krea | umol/l | umol/l | 258 | 171 | 100% | name+unit+values | 0 | [61, 66, 69, 73, 79, 84, 91, 102, 127] | AF[40,90] AM[60,100] | N[192];H[66] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 2231 | p-krea+gfrviitasaar,pt-gfre | ml/min/173m2 | ml/min/173m2 | 274 | 180 | 100% | name+unit+values | 0 | [38, 53, 60, 67, 74, 78, 83, 87, 93] | AF[60,] AM[60,] | N[178];L[96] |  |  |  | Plasma |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 2232 | pt-ar-r |  |  | 167 | 112 | 100% | name | 100 |  |  |  |  |  |  | Patient | Exercise / functional test | Arginine stimulation test panel |
| 2233 | pt-fibrosis-4 |  |  | 198 | 158 | 100% | name+values | 1.01 | [0.6, 0.76, 0.86, 0.98, 1.2, 1.39, 1.71, 2.22, 3.27] |  | A[17];H[12] |  |  |  | Patient |  | Fibrosis-4 index |
| 2234 | pt-gfrekce | ml/min/173m2 | ml/min/173m2 | 9922 | 3634 | 98% | name+unit+values | 0 | [19, 25, 31, 37, 43, 50, 58, 68, 84] | AF[77,] AM[77,] | N[1228];A[570];L[7972] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 2235 | pt-gfrekce |  |  | 220 | 192 | 2% | name+values | 5.45 | [22, 27, 31, 38, 43, 51, 58, 71, 87] | AF[59,] AM[59,] | N[11];A[59];L[113] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (CKD-EPI) |
| 2236 | pt-gfreyhd | ml/min/173m2 | ml/min/173m2 | 283 | 253 | 100% | name+unit+values | 0 | [22, 30, 39, 44, 53, 59, 66, 75, 92] |  | N[61];L[222] |  |  |  | Patient |  | Glomerular filtration rate/1.73 sq M.predicted [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine and Cystatin C-based formula (CKD-EPI) |
| 2237 | pt-spiro-b |  |  | 103 | 95 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Spirometry panel |
| 2238 | pt-vitrif |  |  | 276 | 147 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Vitrification procedure |
| 2239 | s-fibrilla | u/ml | u/ml | 150 | 147 | 55% | name+unit+values | 0 | [1, 1, 1, 1, 1, 2, 2, 2, 3] | AF[,7] | A[6] |  |  |  | Serum |  | Fibrillarin Ab [Units/volume] in Serum |
| 2240 | s-fibrilla |  |  | 124 | 122 | 45% | name | 100 |  |  |  |  |  |  | Serum |  | Fibrillarin Ab in Serum |
| 2241 | s-mikrobx |  |  | 358 | 307 | 100% | name | 100 |  |  | N[103] |  |  |  | Serum |  | Microorganism Ab [Presence] in Serum |
| 2242 | s-prlrec | % | % | 2667 | 1878 | 96% | name+unit+values | 0.04 | [63, 69, 71, 74, 76, 77, 79, 82, 86] | AF[60,] | N[613] |  |  |  | Serum |  | Prolactin.monomeric/Prolactin.total in Serum or Plasma by Polyethylene glycol precipitation |
| 2243 | s-prlrec |  |  | 123 | 116 | 4% | name+values | 29.27 | [59, 63, 66, 69, 72, 74, 76, 79, 81] |  | N[10] |  |  |  | Serum |  | Prolactin.monomeric/Prolactin.total in Serum or Plasma by Polyethylene glycol precipitation |
| 2244 | s-prlrec,saanto | % | % | 112 | 80 | 100% | name+unit+values | 0 | [71.6, 75, 77, 78, 79, 80, 82, 83, 86] |  |  |  |  |  | Serum |  | Prolactin.monomeric/Prolactin.total in Serum or Plasma by Polyethylene glycol precipitation |
| 2245 | s-serol-n |  |  | 190 | 182 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Serology studies in Serum |
| 2246 | s-sterols |  |  | 238 | 135 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Sterols panel - Serum or Plasma |
| 2247 | s-tr1kem |  |  | 157 | 77 | 100% | name | 100 |  |  | N[56] |  |  |  | Serum |  | First trimester maternal screening panel - Serum |
| 2248 | sipro |  |  | 179 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Ciprofloxacin [Susceptibility] |
| 2249 | siproflok |  |  | 109 | 66 | 100% | name | 100 |  |  |  |  |  |  |  |  | Ciprofloxacin [Susceptibility] |
| 2250 | ts-egfrish |  |  | 178 | 163 | 100% | name | 100 |  |  | N[13] |  |  |  | Tissue |  | EGFR gene [Presence] in Tissue by In situ hybridization |
| 2251 | työkyky | form | form | 207 | 206 | 91% | name+unit+values | 0 | [7, 8, 8, 8, 9, 9, 9, 9, 10] |  |  |  |  |  |  |  | Work ability score [Score] |
| 2252 | työkyky0-10 | form | form | 369 | 366 | 92% | name+unit+values | 0 | [7, 8, 8, 8, 9, 9, 9, 10, 10] |  |  |  |  |  |  |  | Work ability score [Score] |
| 2253 | työkyky2 | form | form | 165 | 165 | 87% | name+unit+values | 0 | [2, 2, 2, 2, 2, 2, 7, 9, 9] |  |  |  |  |  |  |  | Own prognosis of work ability 2 years from now [Score] |
| 2254 | työkyky2vuotta | form | form | 265 | 262 | 84% | name+unit+values | 0 | [1, 2, 2, 2, 2, 2, 8, 9, 10] |  |  |  |  |  |  |  | Own prognosis of work ability 2 years from now [Score] |
| 2255 | u-makrof | u/field | u/field | 130 | 113 | 58% | name+unit+values | 6.92 | [0, 1, 1, 1, 1, 1, 1, 1, 2] |  |  |  |  |  | Urine |  | Macrophages [#/area] in Urine sediment by Microscopy high power field |
| 2256 | u-makrof. | u/field | u/field | 194 | 143 | 9% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 1, 1] |  | N[194] |  |  |  | Urine |  | Macrophages [#/area] in Urine sediment by Microscopy high power field |
| 2257 | u-makrof. |  |  | 1958 | 577 | 91% | name | 100 |  |  | N[1958] |  |  |  | Urine |  | Macrophages in Urine sediment by Microscopy |
| 2258 | u-nitr-de |  |  | 152 | 150 | 100% | name+values | 0 | [1009, 1019, 1030, 1038, 1049, 1058, 1066, 1087, 1127] |  |  |  |  |  | Urine |  | Specific gravity of Urine |
| 2259 | u-nitr-pi |  |  | 419 | 271 | 100% | name | 100 |  |  |  | NEG 90% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |
| 2260 | u-nitr-pika |  |  | 246 | 185 | 100% | name | 100 |  |  |  | POS 10%, NEG 87% |  |  | Urine |  | Nitrite [Presence] in Urine by Test strip |

