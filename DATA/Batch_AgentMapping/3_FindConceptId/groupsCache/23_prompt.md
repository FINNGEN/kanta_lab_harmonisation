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
Here is group 23.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3004376 | Choriogonadotropin [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 23,990 |
| 3005785 | Creatine kinase.MB [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 8,158,990 |
| 3008558 | Creatine kinase.MM/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 1.000 | 5,890 |
| 3033236 | Creatine kinase.MB [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 12,645,080 |
| 3010375 | cycloSPORINE [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 293,940 |
| 40758897 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 1.000 | 19,000 |
| 40758898 | Direct antiglobulin test.IgM specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 1.000 | 0 |
| 40758896 | Direct antiglobulin test.IgA specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 1.000 | 2,180 |
| 3011372 | Choriogonadotropin.beta subunit free [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.970 | 0 |
| 3022907 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.969 | 88,920 |
| 40758895 | Direct antiglobulin test.complement C3d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.957 | 2,280 |
| 3018950 | cycloSPORINE [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.954 | 31,440 |
| 3008714 | Choriogonadotropin [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.953 | 205,500 |
| 42529209 | Creatine kinase.MB [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.947 | 957,450 |
| 40759592 | Direct antiglobulin test.complement C3c specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.947 | 0 |
| 3042505 | cycloSPORINE [Mass/volume] in Blood --trough | LOINC | TRUE | ug/L | 0.946 | 157,500 |
| 3010612 | cycloSPORINE [Mass/volume] in Serum | LOINC | TRUE |  | 0.944 | 7,920 |
| 3029790 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.942 | 756,270 |
| 3020219 | cycloSPORINE+Metabolites [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.942 | 8,390 |
| 40757541 | Direct antiglobulin test.complement C3 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.942 | 18,900 |
| 40762049 | Direct antiglobulin test.complement C3b+C4d specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.941 | 6,500 |
| 649335 | Creatine kinase.MB [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.940 | 0 |
| 3021888 | Direct antiglobulin test.IgG specific reagent [Interpretation] on Red Blood Cells | LOINC | TRUE |  | 0.935 | 87,420 |
| 3043871 | Choriogonadotropin.intact [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.934 | 0 |
| 3016311 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.933 | 829,190 |
| 40758989 | Choriogonadotropin.beta subunit [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.933 | 12,870 |
| 3040003 | cycloSPORINE [Mass/volume] in Blood --post dose | LOINC | TRUE | ug/L | 0.932 | 0 |
| 3019462 | cycloSPORINE [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.932 | 0 |
| 3048252 | Creatine kinase.MiMi/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.927 | 0 |
| 3007220 | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.926 | 25,107,120 |
| 3040985 | Direct antiglobulin test.IgG specific reagent [presence] on Cord red blood cells | LOINC | TRUE |  | 0.926 | 62,350 |
| 1175791 | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells --after transfusion reaction | LOINC | TRUE |  | 0.926 | 0 |
| 3013480 | cycloSPORINE [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ug/L | 0.924 | 57,870 |
| 40758926 | cycloSPORINE [Mass/volume] in Blood by LC/MS/MS | LOINC | TRUE | ug/L | 0.923 | 18,700 |
| 3016913 | Creatine kinase.MM [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.923 | 10,080 |
| 40757540 | Direct antiglobulin test.complement C3+C4 specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.922 | 0 |
| 3027833 | Creatine kinase.MM/Creatine kinase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.921 | 79,840 |
| 3015040 | Creatine kinase.BB/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.920 | 8,830 |
| 43055007 | Hepatitis C virus Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.917 | 13,340 |
| 46237011 | cycloSPORINE [Mass/volume] in Blood --1 hour post dose | LOINC | TRUE | ug/L | 0.917 | 0 |
| 3029984 | BRCA1+BRCA2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.916 | 3,380 |
| 3048150 | Creatine kinase.MB [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 2,250 |
| 3015531 | Creatine kinase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.909 | 0 |
| 3048559 | Fetal Nuchal fold [Multiple of the median] Thickness US | LOINC | TRUE |  | 0.908 | 145,370 |
| 3030170 | Creatine kinase [Mass/volume] in Blood | LOINC | TRUE |  | 0.905 | 0 |
| 43055396 | Creatine kinase.MM/Creatine kinase.total [Pure catalytic fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.904 | 0 |
| 3045564 | Choriogonadotropin.intact [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.903 | 0 |
| 3965683 | Creatine kinase.MB [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 3052303 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells --after transfusion reaction | LOINC | TRUE |  | 0.902 | 33,610 |
| 3010164 | Choriogonadotropin.beta subunit [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.901 | 60,790 |
| 3010475 | Direct antiglobulin test.complement specific reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.897 | 21,140 |
| 36306041 | Hepatitis C virus IgG Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.896 | 0 |
| 3014635 | Creatine Kinase.macromolecular type 2/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.892 | 54,110 |
| 3002832 | BRCA1 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.891 | 3,300 |
| 3049254 | BRCA2 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.890 | 3,420 |
| 40762134 | BRCA1+BRCA2 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.889 | 3,200 |
| 3041269 | Direct antiglobulin test.polyspecific reagent [presence] on Cord red blood cells | LOINC | TRUE |  | 0.888 | 22,270 |
| 3002751 | Creatine Kinase.macromolecular type 1/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.888 | 54,250 |
| 3029581 | Direct antiglobulin test.unspecified reagent [Presence] on Red Blood Cells | LOINC | TRUE |  | 0.886 | 928,130 |
| 3016070 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.882 | 42,220 |
| 648227 | cycloSPORINE [Moles/volume] in Blood by LC/MS/MS | LOINC | FALSE |  | 0.882 | 0 |
| 3027227 | Creatine kinase.BB/Creatine kinase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.882 | 81,190 |
| 3008994 | Creatine kinase.BB [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.882 | 10,080 |
| 1260040 | Direct antiglobulin test.polyspecific reagent [Presence] on Red Blood Cells from Fetus | LOINC | TRUE |  | 0.879 | 0 |
| 36660362 | BRCA1+BRCA2 gene deletion+duplication and full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.879 | 39,790 |
| 648986 | Creatine kinase.MM [Enzymatic activity/volume] in DBS | LOINC | FALSE |  | 0.878 | 0 |
| 1616323 | Hereditary breast and gynecologic cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.872 | 0 |
| 44807138 | Nuchal translucency multiple of median | SNOMED | TRUE |  | 0.872 | 0 |
| 3006044 | Creatine kinase.total/Creatine kinase.MB [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.869 | 268,020 |
| 3048863 | Creatine kinase.MB/Creatine kinase.total [Ratio] in Serum or Plasma | LOINC | TRUE | % | 0.869 | 91,670 |
| 21492350 | BRCA1 gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.868 | 0 |
| 3011465 | Choriogonadotropin.beta subunit free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.868 | 17,610 |
| 21492351 | BRCA2 gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.866 | 0 |
| 3019497 | Choriogonadotropin.beta subunit free [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.864 | 2,860 |
| 3045854 | Choriogonadotropin [Multiple of the median] in Amniotic fluid | LOINC | TRUE | 1 | 0.863 | 0 |
| 3019145 | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.861 | 53,260 |
| 3018171 | Choriogonadotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.859 | 8,059,370 |
| 3013801 | Hepatitis C virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.858 | 5,576,950 |
| 3031166 | Choriogonadotropin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.857 | 12,330 |
| 3030960 | Fetal nuchal translucency measured by US | LOINC | TRUE |  | 0.855 | 0 |
| 43055399 | Creatine kinase.BB/Creatine kinase.total [Pure catalytic fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.855 | 0 |
| 1092197 | Hereditary nonpolyposis colorectal cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.852 | 0 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.848 | 0 |
| 1616537 | Hereditary cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.847 | 0 |
| 37208598 | Cyclosporin mass concentration in whole blood | SNOMED | TRUE |  | 0.843 | 0 |
| 46234931 | Hepatitis B virus surface Ag [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.841 | 0 |
| 21492332 | Hepatitis C virus core Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.841 | 0 |
| 645830 | Hereditary gastrointestinal cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.838 | 0 |
| 3030282 | Creatine kinase.total/Creatine kinase.MB [Enzymatic activity ratio] in Blood | LOINC | TRUE | 1 | 0.837 | 0 |
| 3965879 | Gastrointestinal stromal tumor multigene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.836 | 0 |
| 3048544 | cycloSPORINE [Mass/volume] in Blood by Immunoassay --trough | LOINC | TRUE | ug/L | 0.834 | 0 |
| 3041870 | Hepatitis C virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.833 | 332,110 |
| 1989047 | Myeloproliferative neoplasm multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.833 | 0 |
| 46234899 | Hepatitis B virus core Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.832 | 0 |
| 46234930 | Hepatitis B virus surface Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.830 | 15,810 |
| 40763531 | Fetal Nuchal fold [Multiple of the median] Thickness adjusted for maternal weight | LOINC | TRUE |  | 0.830 | 0 |
| 21494565 | Hepatitis C virus core Ab+Ag [Presence] in Serum | LOINC | TRUE |  | 0.828 | 0 |
| 3017143 | Hepatitis C virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.825 | 11,539,260 |
| 43533999 | Cancer related multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.814 | 2,080 |
| 3005033 | Fetal Nuchal fold Thickness US | LOINC | TRUE |  | 0.807 | 160,580 |
| 3014662 | BRCA2 gene c.6174delT [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.807 | 0 |
| 647789 | Hematologic malignancy gene fusion panel - Specimen by Molecular genetics method | LOINC | FALSE |  | 0.796 | 0 |
| 1469923 | Hereditary pancreatic cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.795 | 0 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.794 | 0 |
| 1091656 | Hereditary multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.793 | 0 |
| 21493868 | CYP3A4 and CYP3A5 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.791 | 0 |
| 1469760 | Hereditary renal cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.788 | 0 |
| 40757578 | FLT3 gene targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.788 | 1,840 |
| 1091097 | Acute myeloid Leukemia multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.787 | 0 |
| 43534060 | CYP2D6 gene and CYP2C19 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.786 | 0 |
| 1260009 | Histiocytic neoplasm multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.784 | 0 |
| 3051704 | Genechip kit panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.783 | 0 |
| 3030515 | HPA-1 [Type] in Blood | LOINC | TRUE |  | 0.783 | 3,380 |
| 3040040 | HTT gene mutation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.780 | 0 |
| 3025311 | HLA-B [Type] | LOINC | TRUE |  | 0.778 | 35,120 |
| 1617723 | MLH1 gene methylation analysis in Blood by Molecular genetics method | LOINC | TRUE |  | 0.777 | 0 |
| 3024471 | HLA-A [Type] | LOINC | TRUE |  | 0.775 | 34,740 |
| 3007245 | HLA-A+B [Type] | LOINC | TRUE |  | 0.775 | 0 |
| 1469948 | Hereditary thyroid cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.774 | 0 |
| 3049172 | Sequence variation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.774 | 0 |
| 40758363 | Alpha thalassemia gene panel - Blood by Molecular genetics method | LOINC | TRUE |  | 0.771 | 0 |
| 3029285 | HLA Ab [Type] in Serum | LOINC | TRUE |  | 0.771 | 9,140 |
| 646344 | Bone marrow failure multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.770 | 0 |
| 44816924 | MPL gene mutations tested for in Bone marrow by Molecular genetics method Nominal | LOINC | TRUE |  | 0.766 | 0 |
| 3029295 | HPA-1a [Type] in Blood | LOINC | TRUE |  | 0.766 | 0 |
| 46235504 | MSH2 gene+MLH1 gene+MSH6 gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.764 | 0 |
| 3027924 | HLA-A+B+C (class I) [Type] | LOINC | TRUE |  | 0.762 | 10,020 |
| 42869858 | Acute and chronic leukemia fusion transcript panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.761 | 0 |
| 3049135 | FLT3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.759 | 1,200 |
| 36660194 | Myeloid neoplasm chromosome analysis in Blood or Marrow by Mate pair sequencing | LOINC | TRUE |  | 0.757 | 0 |
| 1092341 | POLE targeted gene mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.754 | 0 |
| 36031489 | HLA-A [Type] in Donor | LOINC | TRUE |  | 0.749 | 0 |
| 3026777 | HLA-C [Type] | LOINC | TRUE |  | 0.748 | 33,690 |
| 44816925 | NPM1 gene mutations found [Identifier] in Bone marrow by Molecular genetics method Nominal | LOINC | TRUE |  | 0.748 | 0 |
| 1259483 | Plasma cell myeloma multigene analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.747 | 0 |
| 1091239 | IDH1 and IDH2 genes and TERT genes targeted mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.745 | 0 |
| 3002529 | ABO group [Type] in Blood | LOINC | TRUE |  | 0.741 | 5,546,280 |
| 3015370 | Fetal Nuchal fold Study observation US | LOINC | TRUE |  | 0.740 | 0 |
| 3966328 | TCRB gene and TCRG gene rearrangements in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.730 | 0 |
| 40763634 | TCRG gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.722 | 2,390 |
| 3037009 | MLL gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.717 | 0 |
| 21494290 | RMRP gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.715 | 3,440 |
| 1552090 | Oncology (minimal residual disease [MRD]), next-generation targeted sequencing analysis of a patient-specific panel, cell-free DNA, subsequent assessment with comparison to previously analyzed patient specimens to evaluate for MRD | CPT4 | TRUE |  | 0.714 | 0 |
| 3008803 | Fetal Nuchal fold Narrative Study observation US | LOINC | TRUE |  | 0.705 | 0 |
| 44807243 | Alpha fetoprotein multiple of median measurement | SNOMED | TRUE |  | 0.698 | 0 |
| 44807240 | Human chorionic gonadotrophin multiple of median measurement | SNOMED | TRUE |  | 0.689 | 0 |
| 3004943 | Alpha-1-Fetoprotein [Multiple of the median] in Amniotic fluid | LOINC | TRUE | 1 | 0.681 | 4,620 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1075 | b-brcamut |  |  | 130 | 129 | 100% | name | 100 |  |  | N[30] |  |  |  | Blood |  | BRCA1 and BRCA2 gene mutations tested in Blood or Tissue by Molecular genetics method |
| 1076 | b-brovmut |  |  | 975 | 973 | 100% | name | 100 |  |  | N[524] |  |  |  | Blood |  | Hereditary breast and ovarian cancer gene panel - Blood by Molecular genetics method |
| 1077 | b-ckmbmv |  |  | 265 | 155 | 100% | name+values | 34.34 | [1.1, 1.2, 1.3, 1.5, 1.7, 1.9, 2.1, 3, 4.5] |  | A[18] | BELOW 34% |  |  | Blood |  | Creatine kinase.MB [Mass/volume] in Blood |
| 1078 | b-crcmut |  |  | 159 | 158 | 100% | name | 100 |  |  | N[117] |  |  |  | Blood |  | Hereditary colorectal cancer gene panel - Blood by Molecular genetics method |
| 1079 | b-cya-mit | ug/l | ug/l | 765 | 163 | 99% | name+unit+values | 0 | [88, 119, 146, 170, 202, 228, 259, 291, 337] |  |  |  |  |  | Blood |  | Cyclosporine [Mass/volume] in Blood |
| 1080 | b-cya-ms | ug/l | ug/l | 34823 | 1175 | 97% | name+unit+values | 0.01 | [59, 73, 84, 96, 112, 137, 170, 212, 270] |  | N[10400] |  |  |  | Blood |  | Cyclosporine [Mass/volume] in Blood by Tandem mass spectrometry |
| 1081 | b-cya-ms |  |  | 992 | 545 | 3% | name | 94.66 |  |  | N[336] | BELOW 85% |  |  | Blood |  | Cyclosporine [Mass/volume] in Blood by Tandem mass spectrometry |
| 1082 | b-hla1mun |  |  | 863 | 810 | 100% | name | 100 |  |  | N[142] |  |  |  | Blood |  | HLA class I [Type] in Blood |
| 1083 | b-myelmut |  |  | 510 | 424 | 100% | name | 100 |  |  | N[269] |  |  |  | Blood |  | Myeloid neoplasm gene mutation panel - Blood by Molecular genetics method |
| 1084 | bm-mrdmut |  |  | 227 | 41 | 100% | name | 100 |  |  | N[138] |  |  |  | Bone marrow |  | Minimal residual disease gene mutation analysis in Bone marrow by Molecular genetics method |
| 1085 | bm-myelmut |  |  | 603 | 517 | 100% | name | 100 |  |  | N[332] |  |  |  | Bone marrow |  | Myeloid neoplasm gene mutation panel - Bone marrow by Molecular genetics method |
| 1086 | coombs,suora |  |  | 161 | 121 | 100% | name | 100 |  |  |  | POS 8%, NEG 75% |  |  |  |  | Direct antiglobulin test [Presence] on Red Blood Cells |
| 1087 | e-cmbc3c |  |  | 875 | 783 | 100% | name | 100 |  |  | N[247] | NEG 99% |  |  | Erythrocyte |  | Direct antiglobulin test.C3c specific reagent [Presence] on Red Blood Cells |
| 1088 | e-cmbc3d |  |  | 891 | 797 | 100% | name | 100 |  |  | N[251] | POS 2%, NEG 96% |  |  | Erythrocyte |  | Direct antiglobulin test.C3d specific reagent [Presence] on Red Blood Cells |
| 1089 | e-cmbiga |  |  | 902 | 806 | 100% | name | 100 |  |  | N[254] | NEG 98% |  |  | Erythrocyte |  | Direct antiglobulin test.IgA specific reagent [Presence] on Red Blood Cells |
| 1090 | e-cmbigg |  |  | 902 | 806 | 100% | name | 100 |  |  | N[254];A[11] | POS 9%, NEG 88% |  |  | Erythrocyte |  | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells |
| 1091 | e-cmbigm |  |  | 902 | 806 | 100% | name | 100 |  |  | N[254] | NEG 98% |  |  | Erythrocyte |  | Direct antiglobulin test.IgM specific reagent [Presence] on Red Blood Cells |
| 1092 | e-coombs,suora(kval) |  |  | 155 | 106 | 100% | name | 100 |  |  |  | POS 19%, NEG 52% |  |  | Erythrocyte |  | Direct antiglobulin test.poly specific reagent [Presence] on Red Blood Cells |
| 1093 | e-coombs-c3d |  |  | 296 | 244 | 100% | name | 100 |  |  |  | POS 12% |  |  | Erythrocyte |  | Direct antiglobulin test.C3d specific reagent [Presence] on Red Blood Cells |
| 1094 | e-coombs-igg |  |  | 296 | 244 | 100% | name | 100 |  |  |  | POS 20% |  |  | Erythrocyte |  | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells |
| 1095 | e-coombso |  |  | 150 | 119 | 100% | name | 100 |  |  |  | POS 14%, NEG 81% |  |  | Erythrocyte |  | Direct antiglobulin test [Presence] on Red Blood Cells |
| 1096 | e-coomc3d |  |  | 3676 | 2365 | 100% | name | 100 |  |  | N[1394];A[75] | POS 11%, NEG 15% |  |  | Erythrocyte |  | Direct antiglobulin test.C3d specific reagent [Presence] on Red Blood Cells |
| 1097 | e-coomigg |  |  | 3678 | 2366 | 100% | name | 100 |  |  | N[1391];A[190] | POS 32%, NEG 6% |  |  | Erythrocyte |  | Direct antiglobulin test.IgG specific reagent [Presence] on Red Blood Cells |
| 1098 | e-coomspr |  |  | 385 | 257 | 100% | name | 100 |  |  |  | NEG 59% |  |  | Erythrocyte |  | Direct antiglobulin test [Presence] on Red Blood Cells |
| 1099 | hcgbvkmom |  | ratio | 22241 | 14861 | 100% | name+unit+values | 5.3 | [0.48, 0.62, 0.74, 0.87, 1.01, 1.18, 1.39, 1.68, 2.19] |  | N[4345] |  |  |  |  |  | Choriogonadotropin.beta free [Multiple of the median] in Serum or Plasma |
| 1100 | ntkmom |  | ratio | 22336 | 14900 | 100% | name+unit+values | 5.3 | [0.67, 0.75, 0.83, 0.89, 0.95, 1.02, 1.09, 1.19, 1.35] |  | N[4346] |  |  |  |  |  | Fetal Nuchal translucency [Multiple of the median] by US |
| 1101 | p-ckmbm | ug/l | ug/l | 372 | 292 | 98% | name+unit+values | 0 | [1, 2, 2, 3, 3, 4, 5, 6, 9] |  | A[94] |  |  |  | Plasma |  | Creatine kinase.MB [Mass/volume] in Serum or Plasma |
| 1102 | s-ck-bb |  |  | 266 | 148 | 78% | name | 94.36 |  |  | N[76] | BELOW 89% |  |  | Serum |  | Creatine kinase.BB in Serum or Plasma |
| 1103 | s-ck-mm | % | % | 114 | 105 | 34% | name+unit+values | 0 | [91, 95, 96, 97, 98, 98, 99, 99, 100] |  | N[33] |  |  |  | Serum |  | Creatine kinase.MM/Creatine kinase.total in Serum or Plasma |
| 1104 | s-ck-mm | u/l | u/l | 172 | 163 | 51% | name+unit+values | 0 | [56, 76, 108, 140, 201, 277, 361, 446, 641] |  | N[33];A[10] |  |  |  | Serum |  | Creatine kinase.MM [Enzymatic activity/volume] in Serum or Plasma |
| 1105 | s-hcgxmom | mom | mom | 478 | 453 | 100% | name+unit+values | 0 | [0.45, 0.59, 0.71, 0.83, 1, 1.18, 1.38, 1.73, 2.16] |  |  |  |  |  | Serum |  | Choriogonadotropin [Multiple of the median] in Serum or Plasma |
| 1106 | s-ntmom | mom | mom | 987 | 857 | 100% | name+unit+values | 0 | [0.8, 0.89, 0.96, 1.02, 1.08, 1.16, 1.21, 1.3, 1.45] |  |  |  |  |  | Serum |  | Fetal Nuchal translucency [Multiple of the median] by US |
| 1107 | ts-brcamut |  |  | 544 | 480 | 100% | name | 100 |  |  | N[362] |  |  |  | Tissue |  | BRCA1 and BRCA2 gene mutations tested in Blood or Tissue by Molecular genetics method |
| 1108 | ts-ca1mut |  |  | 944 | 839 | 100% | name | 100 |  |  | N[696] |  |  |  | Tissue |  | Cancer gene mutation panel - Tissue by Molecular genetics method |
| 1109 | ts-hs1mut |  |  | 265 | 183 | 100% | name | 100 |  |  | N[92] |  |  |  | Tissue |  | Solid tumor hotspot gene mutation panel - Tissue by Molecular genetics method |
| 1110 | vt-hcvkomb |  |  | 319 | 285 | 100% | name | 100 |  |  | N[94] |  |  |  | Point-of-care test |  | Hepatitis C virus Ab and Ag [Presence] in Blood by Rapid immunoassay |

