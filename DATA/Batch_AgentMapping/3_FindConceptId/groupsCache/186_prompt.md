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
Here is group 186.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044331 | Calcium.ionized [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 2,055,570 |
| 3021119 | Calcium.ionized [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 5,502,240 |
| 3035279 | Calcium.ionized [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 544,330 |
| 3033705 | Calcium.ionized [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 349,580 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,440,160 |
| 3046516 | Calcium.ionized [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3018418 | pH of Serum or Plasma | LOINC | TRUE | [pH] | 1.000 | 2,714,570 |
| 3039602 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Capillary blood | LOINC | TRUE | mmol/L | 0.977 | 0 |
| 3016431 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma | LOINC | TRUE | mmol/L | 0.976 | 288,870 |
| 3041671 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Venous blood | LOINC | TRUE | mmol/L | 0.975 | 0 |
| 3048816 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Blood | LOINC | TRUE | mmol/L | 0.975 | 10,440 |
| 3021197 | Magnesium Ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.973 | 249,540 |
| 3041706 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Arterial blood | LOINC | TRUE | mmol/L | 0.967 | 0 |
| 40762533 | Calcium.ionized [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.944 | 1,691,830 |
| 3027694 | Calcium.ionized [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.940 | 1,648,920 |
| 3015774 | Calcium.ionized [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.934 | 71,120 |
| 40762532 | Calcium.ionized [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.932 | 1,625,070 |
| 3013784 | Calcium.ionized [Moles/volume] in Serum or Plasma by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.930 | 42,760 |
| 3002991 | Calcium [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.928 | 0 |
| 3036426 | Calcium.ionized [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.927 | 24,992,550 |
| 3032271 | Calcium.ionized [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.922 | 68,400 |
| 3042811 | Magnesium Ionized [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 2,808,100 |
| 3032543 | Calcium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.915 | 0 |
| 647174 | Calcium.ionized [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.913 | 0 |
| 3029431 | Calcium.ionized [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.911 | 0 |
| 3039352 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Nonbiological fluid | LOINC | TRUE | mmol/L | 0.910 | 0 |
| 1092214 | Calcium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 0 |
| 3012095 | Magnesium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.906 | 4,765,280 |
| 3034988 | Calcium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.905 | 1,230 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 6,801,420 |
| 40757497 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Cord blood | LOINC | TRUE | mmol/L | 0.903 | 0 |
| 3031020 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Body fluid | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 40757498 | Calcium.ionized [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.891 | 0 |
| 3015205 | Calcium.ionized [Moles/volume] in Serum or Plasma --5th specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.884 | 0 |
| 40760451 | Calcium.ionized [Mass/volume] adjusted to pH 7.4 in Serum or Plasma by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mg/L | 0.877 | 98,890 |
| 3013523 | Calcium.ionized [Moles/volume] in Serum or Plasma --2nd specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 3036773 | Calcium [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.863 | 0 |
| 1450379 | Calcium molar concentration in dialysis fluid | SNOMED | TRUE |  | 0.855 | 0 |
| 42529185 | Calcium.ionized [Moles/volume] in Blood drawn from CRRT circuit | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 3049241 | Calcium [Moles/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mmol/L | 0.842 | 0 |
| 3001420 | Magnesium [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.836 | 79,472,720 |
| 43533595 | Magnesium Ionized [Moles/volume] in Blood by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.834 | 91,290 |
| 43533596 | Magnesium Ionized [Moles/volume] adjusted to pH 7.4 in Blood by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.811 | 0 |
| 3033836 | Magnesium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.799 | 312,000 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.754 | 3,403,090 |
| 40491344 | Measurement of pH of serum or plasma of fetal blood specimen | SNOMED | TRUE |  | 0.732 | 0 |
| 3038908 | pH of Blood product unit | LOINC | TRUE | [pH] | 0.730 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.730 | 682,320 |
| 40485069 | Measurement of pH of plasma of arterial blood specimen at 37 degrees Celsius | SNOMED | TRUE |  | 0.728 | 0 |
| 3018672 | pH of Body fluid | LOINC | TRUE | [pH] | 0.720 | 3,876,790 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.720 | 1,537,530 |
| 3019225 | pH of Specimen | LOINC | TRUE | [pH] | 0.713 | 881,140 |
| 3030171 | Hydrogen ion [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.712 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8098 | ab-ca-ion | mmol/l | mmol/l | 52852 | 8408 | 87% | name+unit+values | 0 | [1, 1.04, 1.07, 1.1, 1.12, 1.14, 1.16, 1.18, 1.22] |  |  |  |  | Kalsium, ionisoitunut | Arterial blood | Ionized | Calcium.ionized [Moles/volume] in Arterial blood |
| 8099 | ab-ca-ion |  |  | 8108 | 1516 | 13% | name | 100 |  |  |  |  |  | Kalsium, ionisoitunut | Arterial blood | Ionized | Calcium.ionized [Moles/volume] in Arterial blood |
| 8100 | ab-kalsium,ionisoitunut,aktuaalinen | mmol/l | mmol/l | 656 | 404 | 99% | name+unit+values | 0 | [1.07, 1.1, 1.12, 1.14, 1.15, 1.17, 1.19, 1.21, 1.23] |  |  |  |  |  | Arterial blood |  | Calcium.ionized [Moles/volume] in Arterial blood |
| 8101 | ab-kalsium,ionisoitunut,eitilattava | mmol/l | mmol/l | 11752 | 2781 | 100% | name+unit+values | 0 | [1.02, 1.07, 1.1, 1.12, 1.14, 1.16, 1.18, 1.2, 1.24] |  |  |  |  |  | Arterial blood |  | Calcium.ionized [Moles/volume] in Arterial blood |
| 8102 | ab-kalsium,ionisoitunut,ph7.4-korjattu | mmol/l | mmol/l | 11750 | 2780 | 100% | name+unit+values | 0 | [1.01, 1.07, 1.1, 1.13, 1.15, 1.17, 1.19, 1.22, 1.26] | AF[1.15,1.27] AM[1.15,1.27] | N[1697];A[4517];L[1538];H[255] |  |  |  | Arterial blood |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Arterial blood |
| 8103 | ab-kalsium,ionisoitunut,ph7.4:ssa | mmol/l | mmol/l | 630 | 399 | 100% | name+unit+values | 0 | [1.07, 1.11, 1.14, 1.16, 1.17, 1.19, 1.21, 1.23, 1.25] |  | L[316];H[16] |  |  |  | Arterial blood |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Arterial blood |
| 8104 | ca-ion | mmol/l | mmol/l | 126947 | 31397 | 100% | name+unit+values | 0 | [1.15, 1.19, 1.21, 1.23, 1.24, 1.26, 1.27, 1.29, 1.33] |  | N[2976] |  |  |  |  | Ionized | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8105 | ca-ion |  |  | 550 | 506 | 0% | name | 100 |  |  | N[6] |  |  |  |  | Ionized | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8106 | cb-ca-ion | mmol/l | mmol/l | 1892 | 749 | 88% | name+unit+values | 0 | [1.11, 1.15, 1.17, 1.19, 1.2, 1.22, 1.24, 1.26, 1.3] |  | A[38] |  |  | Kalsium, ionisoitunut | Capillary blood | Ionized | Calcium.ionized [Moles/volume] in Capillary blood |
| 8107 | cb-ca-ion |  |  | 252 | 124 | 12% | name | 100 |  |  | N[6] |  |  | Kalsium, ionisoitunut | Capillary blood | Ionized | Calcium.ionized [Moles/volume] in Capillary blood |
| 8108 | cb-kalsium,ionisoitunut | mmol/l | mmol/l | 234 | 122 | 91% | name+unit+values | 0 | [1.13, 1.15, 1.18, 1.19, 1.22, 1.24, 1.26, 1.27, 1.32] |  |  |  |  |  | Capillary blood |  | Calcium.ionized [Moles/volume] in Capillary blood |
| 8109 | cb-kalsium,ionisoitunut,ph7.4-korjattu | mmol/l | mmol/l | 302 | 157 | 93% | name+unit+values | 0 | [1.12, 1.16, 1.19, 1.2, 1.22, 1.24, 1.27, 1.3, 1.32] |  | N[11];A[120] |  |  |  | Capillary blood |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Capillary blood |
| 8110 | di-ca-ion | mmol/l | mmol/l | 450 | 34 | 98% | name+unit | 0 |  |  |  |  |  | Kalsium, ionisoitunut | Dialysis fluid | Ionized | Calcium.ionized [Moles/volume] in Dialysis fluid |
| 8111 | fp-ca-ion | mmol/l | mmol/l | 1040 | 557 | 99% | name+unit+values | 0 | [1.12, 1.15, 1.17, 1.19, 1.2, 1.21, 1.23, 1.25, 1.28] |  | A[257] |  |  | Kalsium, ionisoitunut | Fasting plasma | Ionized | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 8112 | fp-kalsium,ionisoitunut | mmol/l | mmol/l | 172 | 113 | 86% | name+unit+values | 0 | [1.15, 1.18, 1.19, 1.21, 1.22, 1.23, 1.25, 1.27, 1.32] |  | A[38] |  |  |  | Fasting plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 8113 | fs-ca-ion | mmol/l | mmol/l | 21962 | 10714 | 39% | name+unit+values | 0 | [1.18, 1.2, 1.22, 1.24, 1.25, 1.26, 1.28, 1.3, 1.34] | AF[1.16,1.3] AM[1.16,1.3] | N[138];A[341];L[11];H[37] |  |  | Kalsium, ionisoitunut | Fasting serum | Ionized | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 8114 | fs-ca-ion |  |  | 33897 | 16425 | 61% | name | 100 |  | AF[1.16,1.3] AM[1.16,1.3] | N[278] |  |  | Kalsium, ionisoitunut | Fasting serum | Ionized | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 8115 | fs-kalsium,ionisoitunut |  | mmol/l | 7101 | 4272 | 100% | name+unit | 100 |  |  | N[2606] |  |  |  | Fasting serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 8116 | fs-kalsium,ionisoitunut,aktuaal. | mmol/l | mmol/l | 2661 | 1019 | 99% | name+unit+values | 0 | [1.16, 1.19, 1.21, 1.23, 1.24, 1.26, 1.27, 1.3, 1.35] |  | N[39] |  |  |  | Fasting serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 8117 | fs-kalsium,ionisoitunut,ph7.4:ssa | mmol/l | mmol/l | 2653 | 1018 | 99% | name+unit+values | 0 | [1.16, 1.19, 1.21, 1.22, 1.23, 1.25, 1.26, 1.29, 1.34] | AF[1.18,1.3] AM[1.18,1.3] MM[1.18,1.3] | N[50];L[402];H[428] |  |  |  | Fasting serum |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma --fasting |
| 8118 | kalsium,ionisoitunut |  |  | 129 | 90 | 73% | name | 100 |  |  | N[90] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8119 | kalsium,ionisoitunut(7.4) | mmol/l | mmol/l | 16091 | 6593 | 98% | name+unit+values | 0 | [1.11, 1.16, 1.19, 1.21, 1.22, 1.24, 1.25, 1.28, 1.32] | AF[1.15,1.3] AM[1.15,1.3] MF[1.15,1.3] MM[1.15,1.3] | N[6443];A[2937];L[1022];H[675] |  |  |  |  |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8120 | kalsium,ionisoitunut(7.4) |  |  | 412 | 280 | 2% | name | 95.87 |  | AF[1.15,1.3] AM[1.15,1.3] |  |  |  |  |  |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8121 | kalsium,ionisoitunut(7.4),pl | mmol/l | mmol/l | 1264 | 707 | 90% | name+unit+values | 0 | [1.07, 1.1, 1.12, 1.14, 1.15, 1.17, 1.19, 1.2, 1.23] | AM[1.15,1.3] | N[676];A[341];L[229];H[18] |  |  |  |  |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8122 | kalsium,ionisoitunut(7.4),pl |  |  | 145 | 121 | 10% | name | 100 |  |  |  |  |  |  |  |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8123 | kalsium,ionisoitunut(7.4),plasma | mmol/l | mmol/l | 8505 | 4327 | 94% | name+unit+values | 0 | [1.1, 1.13, 1.15, 1.17, 1.19, 1.2, 1.22, 1.23, 1.26] | AF[1.15,1.3] AM[1.15,1.3] MF[1.15,1.3] MM[1.15,1.3] | N[321];A[2139];L[282];H[22] |  |  |  |  |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8124 | kalsium,ionisoitunut(7.4),plasma |  |  | 501 | 410 | 6% | name | 100 |  | AF[1.15,1.3] AM[1.15,1.3] |  |  |  |  |  |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8125 | kalsium,ionisoitunut(7.4),seerumi | mmol/l | mmol/l | 13402 | 4903 | 98% | name+unit+values | 0 | [1.15, 1.18, 1.2, 1.21, 1.23, 1.24, 1.26, 1.28, 1.32] | AF[1.15,1.3] AM[1.15,1.3] | N[99];A[2669];L[193];H[182] |  |  |  |  |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8126 | kalsium,ionisoitunut(7.4),seerumi |  |  | 245 | 186 | 2% | name | 81.63 |  | AF[1.15,1.3] AM[1.15,1.3] | A[45] |  |  |  |  |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8127 | kalsium,ionisoitunut(akt) | mmol/l | mmol/l | 3798 | 1874 | 97% | name+unit+values | 0 | [1.07, 1.12, 1.16, 1.19, 1.21, 1.23, 1.24, 1.27, 1.31] | AF[1.15,1.3] AM[1.15,1.3] | N[2227];A[1416] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8128 | kalsium,ionisoitunut(akt) |  |  | 137 | 98 | 3% | name | 87.59 |  |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8129 | kalsium,ionisoitunut(akt),plasma | mmol/l | mmol/l | 2981 | 1556 | 94% | name+unit+values | 0 | [1.13, 1.16, 1.17, 1.19, 1.2, 1.22, 1.23, 1.25, 1.28] | AF[1.15,1.3] AM[1.15,1.3] | A[597] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8130 | kalsium,ionisoitunut(akt),plasma |  |  | 180 | 166 | 6% | name | 100 |  | AF[1.15,1.3] |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8131 | kalsium,ionisoitunut(s-) | mmol/l | mmol/l | 1739 | 1290 | 100% | name+unit+values | 0 | [1.18, 1.2, 1.21, 1.22, 1.23, 1.24, 1.25, 1.27, 1.29] | AF[1.16,1.3] AM[1.16,1.3] | N[1600];A[139] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8132 | kalsium,ionisoitunut,aktuaali | mmol/l | mmol/l | 282 | 214 | 100% | name+unit+values | 0 | [1.2, 1.22, 1.24, 1.25, 1.26, 1.27, 1.28, 1.3, 1.33] |  | N[282] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8133 | kalsium,ionisoitunut,aktuaaliosatutk. | mmol/l | mmol/l | 1749 | 599 | 99% | name+unit+values | 0 | [1.13, 1.17, 1.18, 1.2, 1.21, 1.23, 1.24, 1.27, 1.31] |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8134 | kalsium,ionisoitunut,koneveri | mmol/l | mmol/l | 503 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Blood |
| 8135 | kalsium,ionisoitunut,ph7.4-korjattu | mmol/l | mmol/l | 545 | 403 | 100% | name+unit+values | 0 | [1.2, 1.23, 1.24, 1.25, 1.26, 1.27, 1.29, 1.3, 1.34] | AF[1.2,1.33] AM[1.2,1.33] | N[440];A[105] |  |  |  |  |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8136 | kalsium,ionisoitunut,ph7.4-korjattu,seerumista | mmol/l | mmol/l | 107 | 93 | 100% | name+unit+values | 0 | [1.23, 1.24, 1.25, 1.26, 1.27, 1.28, 1.28, 1.3, 1.32] | AF[1.2,1.33] AM[1.2,1.33] | N[98];A[9] |  |  |  |  |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8137 | kalsium,ionisoitunut,ph7.4-korjattu,seerumista,osatutk | mmol/l | mmol/l | 1747 | 598 | 99% | name+unit+values | 0 | [1.15, 1.18, 1.19, 1.21, 1.22, 1.24, 1.25, 1.27, 1.31] | AF[1.2,1.33] AM[1.2,1.33] | A[551];L[82];H[14] |  |  |  |  |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8138 | kalsium,ionisoitunut,ph7.4-korjattu,venaverestä,osatutk | mmol/l | mmol/l | 115 | 49 | 100% | name+unit | 0 |  |  | A[38];L[8] |  |  |  |  |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Venous blood |
| 8139 | kalsium,ionisoitunut,plasmasta | mmol/l | mmol/l | 162 | 121 | 100% | name+unit+values | 0 | [1.1, 1.12, 1.14, 1.16, 1.18, 1.19, 1.22, 1.25, 1.28] | AF[1.16,1.3] AM[1.16,1.3] | N[93];L[59];H[10] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8140 | kalsium,ionisoitunut,venaverestä,osatutk | mmol/l | mmol/l | 115 | 49 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Venous blood |
| 8141 | kalsium,ionisoitunutph | ph | ph | 5806 | 1862 | 98% | name+unit+values | 0 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.42, 7.44] |  | N[77] |  |  |  |  |  | pH of Serum or Plasma |
| 8142 | kalsium,ionsoitunut(7.4),koneveri | mmol/l | mmol/l | 502 | 33 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Blood |
| 8143 | p-ca-ion | mmol/l | mmol/l | 40367 | 17244 | 30% | name+unit+values | 0.13 | [1.09, 1.13, 1.15, 1.17, 1.18, 1.2, 1.21, 1.23, 1.27] | AF[1.15,1.3] AM[1.15,1.3] MF[1.15,1.3] MM[1.15,1.3] | N[2637];A[11600];L[1413];LL[8];H[233];HH[20] |  | P -Kalsium, ionisoitunut |  | Plasma | Ionized | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8144 | p-ca-ion |  |  | 93498 | 24402 | 70% | name+values | 99.74 | [1.1, 1.13, 1.16, 1.18, 1.2, 1.21, 1.25, 1.29, 1.33] | AF[1.15,1.3] AM[1.15,1.3] MF[1.15,1.3] | N[588];A[57];L[14];H[15] |  | P -Kalsium, ionisoitunut |  | Plasma | Ionized | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8145 | p-kalsium,ionisoitunut | mmol/l | mmol/l | 17656 | 6173 | 96% | name+unit+values | 0 | [1.04, 1.08, 1.1, 1.12, 1.14, 1.16, 1.17, 1.2, 1.23] | AF[1.16,1.32] AM[1.16,1.32] MF[1.16,1.32] MM[1.16,1.3] | N[5049];A[10614];L[37];H[20] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8146 | p-kalsium,ionisoitunut |  |  | 655 | 518 | 4% | name | 100 |  | AF[1.16,1.32] AM[1.16,1.3] | N[33] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8147 | p-kalsium,ionisoitunut,aktuaalinen | mmol/l | mmol/l | 1881 | 942 | 100% | name+unit+values | 0 | [1.09, 1.13, 1.15, 1.17, 1.19, 1.2, 1.22, 1.23, 1.26] |  |  |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8148 | p-kalsium,ionisoitunutpika,hoitoyksiköt |  |  | 278 | 188 | 83% | name+values | 0 | [1.11, 1.14, 1.16, 1.18, 1.2, 1.22, 1.24, 1.26, 1.31] |  | A[91] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8149 | pt-kalsium,ionisoitunut | mmol/l | mmol/l | 978 | 590 | 100% | name+unit+values | 0 | [1.15, 1.19, 1.21, 1.23, 1.24, 1.25, 1.27, 1.28, 1.33] |  | N[39];L[87];H[140] |  |  |  | Patient |  | Calcium.ionized [Moles/volume] in Blood |
| 8150 | pt-kalsiumionisoitunutph7.4 | mmol/l | mmol/l | 976 | 589 | 99% | name+unit+values | 0 | [1.14, 1.18, 1.2, 1.22, 1.23, 1.24, 1.26, 1.28, 1.31] |  | N[39];L[99];H[103] |  |  |  | Patient |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Blood |
| 8151 | s-ca-ion | mmol/l | mmol/l | 548003 | 136849 | 73% | name+unit+values | 4.03 | [1.14, 1.18, 1.2, 1.21, 1.23, 1.24, 1.26, 1.28, 1.32] | AF[1.16,1.3] AM[1.16,1.3] MF[1.16,1.3] MM[1.16,1.3] | N[157144];A[71283];L[26449];LL[117];H[27856];HH[734] |  | S -Kalsium, ionisoitunut |  | Serum | Ionized | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8152 | s-ca-ion |  |  | 204269 | 57359 | 27% | name | 100 |  | AF[1.15,1.3] AM[1.15,1.3] | N[5521];A[20];L[59] |  | S -Kalsium, ionisoitunut |  | Serum | Ionized | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8153 | s-kalsium,ionisoitunut | mmol/l | mmol/l | 52615 | 19297 | 91% | name+unit+values | 0.01 | [1.14, 1.18, 1.21, 1.22, 1.24, 1.25, 1.27, 1.29, 1.33] | AF[1.16,1.3] AM[1.16,1.3] | N[8988];A[2840] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8154 | s-kalsium,ionisoitunut |  |  | 5004 | 3526 | 9% | name | 100 |  | AF[1.15,1.3] AM[1.15,1.3] | N[2236] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8155 | s-kalsium,ionisoitunut(osatutkimus) | mmol/l | mmol/l | 224 | 220 | 100% | name+unit+values | 0 | [1.2, 1.21, 1.23, 1.25, 1.25, 1.26, 1.28, 1.3, 1.32] | AF[1.16,1.3] | N[182] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8156 | s-kalsium,ionisoitunut,aktuaali | mmol/l | mmol/l | 22839 | 8197 | 97% | name+unit+values | 0 | [1.13, 1.17, 1.19, 1.2, 1.22, 1.23, 1.25, 1.27, 1.31] |  | N[376] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8157 | s-kalsium,ionisoitunut,aktuaali |  |  | 728 | 493 | 3% | name+values | 28.98 | [1.1, 1.15, 1.17, 1.18, 1.2, 1.21, 1.23, 1.25, 1.28] |  | N[530] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8158 | s-kalsium,ionisoitunut,aktuaalinen | mmol/l | mmol/l | 18492 | 8127 | 100% | name+unit+values | 0 | [1.18, 1.2, 1.22, 1.23, 1.25, 1.26, 1.27, 1.29, 1.33] |  | N[2115] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 8159 | s-kalsium,ionisoitunut,ph7,4 |  |  | 158 | 127 | 100% | name | 100 |  |  | N[105] |  |  |  | Serum |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8160 | s-kalsium,ionisoitunut,ph7.4-korjattu | mmol/l | mmol/l | 22806 | 7944 | 99% | name+unit+values | 0.01 | [1.14, 1.17, 1.19, 1.21, 1.22, 1.24, 1.25, 1.27, 1.31] | AF[1.2,1.33] AM[1.2,1.33] | N[3767];A[5995];L[2365];H[373] |  |  |  | Serum |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8161 | s-kalsium,ionisoitunut,ph7.4-korjattu |  |  | 199 | 174 | 1% | name | 100 |  |  | N[6] |  |  |  | Serum |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8162 | s-kalsium,ionisoitunut,ph7.4korjattu | mmol/l | mmol/l | 9007 | 3036 | 99% | name+unit+values | 0 | [1.16, 1.2, 1.21, 1.22, 1.24, 1.25, 1.26, 1.28, 1.31] | AF[1.16,1.3] AM[1.16,1.3] | N[447];A[1617];L[40];H[52] |  |  |  | Serum |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8163 | s-kalsium,ionisoitunutph7.4korjattu |  |  | 529 | 320 | 100% | name+values | 1.7 | [1.12, 1.16, 1.18, 1.19, 1.2, 1.22, 1.24, 1.26, 1.28] | AF[1.2,1.33] | N[302] |  |  |  | Serum |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Serum or Plasma |
| 8164 | s-mg-ion | mmol/l | mmol/l | 4664 | 1644 | 95% | name+unit+values | 0 | [0.5, 0.54, 0.56, 0.58, 0.6, 0.62, 0.64, 0.67, 0.71] | AF[0.57,0.7] AM[0.57,0.7] | N[247];A[1747];L[103];H[57] |  |  | Magnesium, ionisoitunut | Serum | Ionized | Magnesium.ionized [Moles/volume] in Serum or Plasma |
| 8165 | s-mg-ion |  |  | 253 | 192 | 5% | name+values | 20.55 | [0.55, 0.58, 0.6, 0.62, 0.63, 0.65, 0.67, 0.69, 0.74] | AF[0.57,0.7] AM[0.57,0.7] | A[60];H[7] |  |  | Magnesium, ionisoitunut | Serum | Ionized | Magnesium.ionized [Moles/volume] in Serum or Plasma |
| 8166 | vb-ca-ion | mmol/l | mmol/l | 2474 | 949 | 81% | name+unit+values | 0 | [1.02, 1.08, 1.12, 1.14, 1.16, 1.18, 1.2, 1.23, 1.27] |  |  |  |  | Kalsium, ionisoitunut | Venous blood | Ionized | Calcium.ionized [Moles/volume] in Venous blood |
| 8167 | vb-ca-ion |  |  | 567 | 172 | 19% | name | 100 |  |  |  |  |  | Kalsium, ionisoitunut | Venous blood | Ionized | Calcium.ionized [Moles/volume] in Venous blood |
| 8168 | vb-kalsium,ionisoitunut,eitilattava | mmol/l | mmol/l | 804 | 490 | 99% | name+unit+values | 0 | [1.07, 1.13, 1.16, 1.18, 1.2, 1.22, 1.23, 1.25, 1.28] |  |  |  |  |  | Venous blood |  | Calcium.ionized [Moles/volume] in Venous blood |
| 8169 | vb-kalsium,ionisoitunut,ph7.4-korjattu | mmol/l | mmol/l | 818 | 493 | 98% | name+unit+values | 0 | [1.04, 1.11, 1.15, 1.17, 1.19, 1.2, 1.22, 1.24, 1.27] |  | N[270];A[160];L[109];H[50] |  |  |  | Venous blood |  | Calcium.ionized adjusted to pH 7.4 [Moles/volume] in Venous blood |

