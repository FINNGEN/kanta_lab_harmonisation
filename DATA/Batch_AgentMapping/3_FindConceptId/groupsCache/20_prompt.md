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
Here is group 20.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3041706 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3041671 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3039602 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3044331 | Calcium.ionized [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 2,055,570 |
| 3016431 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 288,870 |
| 3021119 | Calcium.ionized [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 5,502,240 |
| 3032271 | Calcium.ionized [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 1.000 | 68,400 |
| 3033705 | Calcium.ionized [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 349,580 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,440,160 |
| 3046516 | Calcium.ionized [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3048816 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Blood | LOINC | TRUE | mmol/L | 0.954 | 10,440 |
| 40762533 | Calcium.ionized [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.944 | 1,691,830 |
| 3027694 | Calcium.ionized [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.940 | 1,648,920 |
| 3035279 | Calcium.ionized [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.936 | 544,330 |
| 3015774 | Calcium.ionized [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.934 | 71,120 |
| 40762532 | Calcium.ionized [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.932 | 1,625,070 |
| 3039352 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Nonbiological fluid | LOINC | TRUE | mmol/L | 0.931 | 0 |
| 3013784 | Calcium.ionized [Moles/volume] in Serum or Plasma by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.930 | 42,760 |
| 3002991 | Calcium [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.928 | 0 |
| 3036426 | Calcium.ionized [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.927 | 24,992,550 |
| 40757497 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Cord blood | LOINC | TRUE | mmol/L | 0.926 | 0 |
| 3031020 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Body fluid | LOINC | TRUE | mmol/L | 0.916 | 0 |
| 3032543 | Calcium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.915 | 0 |
| 647174 | Calcium.ionized [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.913 | 0 |
| 3029431 | Calcium.ionized [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.911 | 0 |
| 1092214 | Calcium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 0 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 6,801,420 |
| 40760451 | Calcium.ionized [Mass/volume] adjusted to pH 7.4 in Serum or Plasma by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mg/L | 0.897 | 98,890 |
| 40757498 | Calcium.ionized [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.891 | 0 |
| 3015205 | Calcium.ionized [Moles/volume] in Serum or Plasma --5th specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.884 | 0 |
| 3018418 | pH of Serum or Plasma | LOINC | TRUE | [pH] | 0.877 | 2,714,570 |
| 3013523 | Calcium.ionized [Moles/volume] in Serum or Plasma --2nd specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 3036773 | Calcium [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.863 | 0 |
| 1450379 | Calcium molar concentration in dialysis fluid | SNOMED | TRUE |  | 0.855 | 0 |
| 42529185 | Calcium.ionized [Moles/volume] in Blood drawn from CRRT circuit | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 3049241 | Calcium [Moles/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mmol/L | 0.842 | 0 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.727 | 0 |
| 3024762 | Glucose [Mass/volume] in Serum or Plasma --8 hours fasting | LOINC | TRUE | mg/L | 0.720 | 437,840 |
| 3025211 | Glucose [Mass/volume] in Serum or Plasma --10 hours fasting | LOINC | TRUE | mg/L | 0.715 | 82,150 |
| 1002133 | Osmolality of Serum or Plasma--5 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.714 | 0 |
| 3002009 | Glucose [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.713 | 161,860 |
| 3009482 | Gastrin [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.711 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.710 | 0 |
| 1002379 | Osmolality of Serum or Plasma--7 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.709 | 0 |
| 1002040 | Osmolality of Serum or Plasma--6 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.709 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 933 | ab-ca++7.4 | mmol/l | mmol/l | 1106 | 618 | 100% | name+unit+values | 0 | [1.08, 1.12, 1.14, 1.16, 1.18, 1.2, 1.21, 1.23, 1.26] | AM[1.18,1.3] | A[550] |  |  |  | Arterial blood |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Arterial blood |
| 934 | ab-ca-i7.4 | mmol/l | mmol/l | 52782 | 8383 | 87% | name+unit+values | 0 | [1, 1.05, 1.08, 1.11, 1.13, 1.15, 1.17, 1.2, 1.24] | AF[1.15,1.27] AM[1.15,1.27] MF[1.15,1.27] MM[1.15,1.27] | A[32695] |  |  |  | Arterial blood |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Arterial blood |
| 935 | ab-ca-i7.4 |  |  | 8124 | 1528 | 13% | name | 99.85 |  | AF[1.16,1.32] AM[1.16,1.32] | A[5387] |  |  |  | Arterial blood |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Arterial blood |
| 936 | ab-caionvt |  |  | 124 | 88 | 60% | name+values | 1.61 | [1.1, 1.14, 1.15, 1.17, 1.19, 1.2, 1.23, 1.25, 1.28] |  | A[43] |  |  |  | Arterial blood |  | Calcium.ionized [Moles/volume] in Arterial blood |
| 937 | ap-ca-ion | mmol/l | mmol/l | 1484 | 747 | 94% | name+unit+values | 0 | [1.08, 1.11, 1.13, 1.14, 1.16, 1.17, 1.19, 1.2, 1.23] | AF[1.18,1.3] AM[1.18,1.3] | A[908] |  |  | Kalsium, ionisoitunut |  | Ionized | Calcium.ionized [Moles/volume] in Plasma |
| 938 | ap-ca-ion |  |  | 102 | 98 | 6% | name | 100 |  |  |  |  |  | Kalsium, ionisoitunut |  | Ionized | Calcium.ionized [Moles/volume] in Plasma |
| 939 | b-caionpf | mmol/l | mmol/l | 647 | 35 | 85% | name+unit | 0 |  |  | A[265] |  |  |  | Blood |  | Calcium.ionized [Moles/volume] in Blood |
| 940 | b-caionpf |  |  | 111 | 8 | 15% | name | 100 |  |  | A[55] |  |  |  | Blood |  | Calcium.ionized [Moles/volume] in Blood |
| 941 | ca++/7.40 | mmol/l | mmol/l | 126654 | 31319 | 100% | name+unit+values | 0 | [1.15, 1.18, 1.2, 1.22, 1.23, 1.25, 1.26, 1.28, 1.31] | AF[1.16,1.3] AM[1.16,1.3] MF[1.16,1.3] MM[1.16,1.3] | N[2795];A[29473] |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 942 | ca++/7.40 |  |  | 570 | 510 | 0% | name | 100 |  | AF[1.16,1.3] AM[1.16,1.3] | N[7] |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 943 | ca++/ph7.4 | mmol/l | mmol/l | 20208 | 4881 | 97% | name+unit+values | 0 | [1.11, 1.16, 1.18, 1.2, 1.22, 1.23, 1.25, 1.27, 1.31] | AF[1.16,1.3] AM[1.16,1.3] MF[1.16,1.3] | N[77];A[6267] |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 944 | ca++/ph7.4 |  |  | 606 | 446 | 3% | name+values | 16.34 | [1.08, 1.12, 1.13, 1.14, 1.15, 1.16, 1.21, 1.26, 1.34] | AF[1.16,1.3] AM[1.16,1.3] | A[385] |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 945 | ca++ph7.4 | mmol/l | mmol/l | 16678 | 4213 | 99% | name+unit+values | 0 | [1.13, 1.16, 1.18, 1.2, 1.21, 1.23, 1.24, 1.26, 1.29] | AF[1.15,1.3] AM[1.15,1.3] MF[1.15,1.3] MM[1.15,1.3] | N[757];A[3556] |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 946 | ca++ph7.4 |  |  | 184 | 129 | 1% | name | 100 |  | AF[1.15,1.3] AM[1.15,1.3] | N[8] |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 947 | cb-ca-i7.4 | mmol/l | mmol/l | 1462 | 648 | 89% | name+unit+values | 0 | [1.11, 1.15, 1.17, 1.19, 1.21, 1.22, 1.23, 1.26, 1.29] |  | A[425] |  |  |  | Capillary blood |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Capillary blood |
| 948 | cb-ca-i7.4 |  |  | 187 | 75 | 11% | name | 100 |  |  | A[28] |  |  |  | Capillary blood |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Capillary blood |
| 949 | cp-ca-ion | mmol/l | mmol/l | 307 | 140 | 92% | name+unit+values | 0 | [1.04, 1.1, 1.13, 1.15, 1.16, 1.18, 1.2, 1.22, 1.25] |  | A[179] |  |  | Kalsium, ionisoitunut |  | Ionized | Calcium.ionized [Moles/volume] in Plasma |
| 950 | di-ca-iona | mmol/l | mmol/l | 456 | 35 | 100% | name+unit | 0 |  |  |  |  |  |  | Dialysis fluid |  | Calcium.ionized [Moles/volume] in Dialysis fluid |
| 951 | fp-ca-ion. | mmol/l | mmol/l | 24113 | 4344 | 99% | name+unit+values | 0.12 | [1.05, 1.09, 1.11, 1.13, 1.15, 1.16, 1.18, 1.2, 1.23] | AF[1.16,1.3] AM[1.16,1.3] MF[1.16,1.3] MM[1.16,1.3] | L[12620];LL[635];H[581] |  |  |  | Fasting plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 952 | fp-ca-ion. |  |  | 240 | 154 | 1% | name | 72.5 |  | AF[1.16,1.3] AM[1.16,1.3] | L[26] |  |  |  | Fasting plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 953 | fp-ca-iona | mmol/l | mmol/l | 383 | 279 | 97% | name+unit+values | 0 | [1.16, 1.19, 1.2, 1.21, 1.22, 1.23, 1.25, 1.26, 1.29] |  | N[16] |  |  |  | Fasting plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 954 | fs-ca++/7.40 |  |  | 10907 | 6526 | 100% | name+values | 3.63 | [1.18, 1.21, 1.22, 1.23, 1.24, 1.25, 1.27, 1.28, 1.32] | AF[1.16,1.3] AM[1.16,1.3] | A[1791] |  |  |  | Fasting serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma --fasting |
| 955 | fs-ca++7.4 | mmol/l | mmol/l | 8088 | 2339 | 99% | name+unit+values | 0 | [1.15, 1.19, 1.21, 1.22, 1.23, 1.25, 1.26, 1.28, 1.33] | AF[1.18,1.3] AM[1.18,1.3] MF[1.18,1.3] MM[1.18,1.3] | A[2409] |  |  |  | Fasting serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma --fasting |
| 956 | fs-ca-7.40 | mmol/l | mmol/l | 987 | 387 | 100% | name+unit+values | 0 | [1.19, 1.23, 1.25, 1.26, 1.28, 1.29, 1.31, 1.34, 1.38] |  | A[297] |  |  |  | Fasting serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma --fasting |
| 957 | fs-ca-ion/ph7.40 | mmol/l | mmol/l | 38397 | 12776 | 99% | name+unit+values | 0 | [1.13, 1.17, 1.19, 1.21, 1.23, 1.24, 1.26, 1.28, 1.31] | AF[1.16,1.3] AM[1.16,1.3] MF[1.16,1.3] | N[25825];A[10103] |  |  |  | Fasting serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma --fasting |
| 958 | fs-ca-ion/ph7.40 |  |  | 276 | 218 | 1% | name+values | 55.8 | [1.14, 1.31, 1.32, 1.33, 1.33, 1.34, 1.36, 1.38, 1.42] | AF[1.16,1.3] AM[1.16,1.3] | N[147];A[122] |  |  |  | Fasting serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma --fasting |
| 959 | fs-ca-iona | mmol/l | mmol/l | 1060 | 408 | 87% | name+unit+values | 0 | [1.14, 1.17, 1.19, 1.2, 1.22, 1.23, 1.26, 1.28, 1.35] |  |  |  |  |  | Fasting serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 960 | fs-ca-iona |  |  | 162 | 149 | 13% | name+values | 2.47 | [1.15, 1.16, 1.18, 1.19, 1.2, 1.21, 1.22, 1.24, 1.3] |  |  |  |  |  | Fasting serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 961 | fs-ph(ca-ion) |  |  | 2651 | 998 | 100% | name+values | 0.49 | [7.33, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.42, 7.44] | AF[7.32,7.42] AM[7.32,7.42] MM[7.32,7.42] | N[21];A[108];L[138];H[396] |  |  |  | Fasting serum |  | pH of Serum or Plasma --fasting |
| 962 | mb-ca(7.4) | mmol/l | mmol/l | 2504 | 51 | 96% | name+unit | 0 |  |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Mixed venous blood |
| 963 | mb-ca(7.4) |  |  | 108 | 30 | 4% | name | 100 |  |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Mixed venous blood |
| 964 | mb-ca-ion | mmol/l | mmol/l | 2506 | 51 | 96% | name+unit | 0 |  |  |  |  |  | Kalsium, ionisoitunut |  | Ionized | Calcium.ionized [Moles/volume] in Mixed venous blood |
| 965 | mb-ca-ion |  |  | 105 | 30 | 4% | name | 100 |  |  |  |  |  | Kalsium, ionisoitunut |  | Ionized | Calcium.ionized [Moles/volume] in Mixed venous blood |
| 966 | p-ca(7.4) | mmol/l | mmol/l | 23254 | 8840 | 95% | name+unit+values | 0 | [1.1, 1.14, 1.16, 1.17, 1.18, 1.2, 1.21, 1.23, 1.26] | AF[1.15,1.3] AM[1.15,1.3] MF[1.15,1.3] MM[1.15,1.3] | A[6094];L[258];H[24] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 967 | p-ca(7.4) |  |  | 1269 | 1007 | 5% | name | 98.5 |  | AF[1.15,1.3] AM[1.15,1.3] |  |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 968 | p-ca-ion. | mmol/l | mmol/l | 393534 | 42639 | 100% | name+unit+values | 0 | [1.03, 1.08, 1.11, 1.13, 1.16, 1.18, 1.2, 1.22, 1.25] | AF[1.16,1.3] AM[1.16,1.3] MF[1.16,1.3] MM[1.16,1.3] | N[140195];A[40789];L[156471];H[8134] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 969 | p-ca-ion. |  |  | 809 | 624 | 0% | name | 100 |  | AF[1.16,1.3] AM[1.16,1.3] MM[1.16,1.3] | N[161];A[23] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 970 | p-ca-ion: | mmol/l | mmol/l | 626 | 281 | 100% | name+unit+values | 0 | [1.1, 1.14, 1.15, 1.17, 1.18, 1.19, 1.2, 1.22, 1.24] |  | A[207] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 971 | p-ca-iona | mmol/l | mmol/l | 442718 | 48820 | 100% | name+unit+values | 0.01 | [1.04, 1.08, 1.11, 1.13, 1.15, 1.17, 1.19, 1.21, 1.25] |  | N[234167] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 972 | p-ca-iona |  |  | 995 | 861 | 0% | name | 100 |  |  | N[167] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 973 | p-caio7.4: | mmol/l | mmol/l | 608 | 277 | 100% | name+unit+values | 0 | [1.09, 1.13, 1.15, 1.17, 1.19, 1.2, 1.21, 1.23, 1.25] |  | A[209] |  |  |  | Plasma |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 974 | s-ca(7.4) | mmol/l | mmol/l | 134637 | 34536 | 99% | name+unit+values | 0.38 | [1.13, 1.17, 1.19, 1.21, 1.23, 1.24, 1.25, 1.27, 1.31] | AF[1.15,1.3] AM[1.15,1.3] MF[1.15,1.3] MM[1.15,1.3] | N[9291];A[12714];L[245];H[902] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 975 | s-ca(7.4) |  |  | 1639 | 1234 | 1% | name | 100 |  | AF[1.15,1.3] AM[1.15,1.3] | N[21] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 976 | s-ca++/7.40 |  |  | 7463 | 5333 | 100% | name+values | 0.4 | [1.18, 1.2, 1.22, 1.23, 1.24, 1.25, 1.27, 1.29, 1.32] | AF[1.16,1.3] AM[1.16,1.3] | A[1345] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 977 | s-ca-17.4 | mmol/l | mmol/l | 835 | 393 | 100% | name+unit+values | 0 | [1.18, 1.21, 1.22, 1.24, 1.25, 1.27, 1.28, 1.3, 1.33] | AF[1.2,1.33] AM[1.2,1.33] | N[164];A[204] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 978 | s-ca-i7.4 | mmol/l | mmol/l | 48174 | 15157 | 92% | name+unit+values | 0 | [1.17, 1.2, 1.22, 1.24, 1.25, 1.27, 1.28, 1.3, 1.34] | AF[1.2,1.33] AM[1.2,1.33] MF[1.2,1.33] MM[1.2,1.33] | N[1339];A[13288] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 979 | s-ca-i7.4 |  |  | 4123 | 1723 | 8% | name | 100 |  | AF[1.2,1.33] AM[1.2,1.33] MM[1.16,1.32] | N[11];A[1252] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 980 | s-ca-ion/ph7.40 |  |  | 1644 | 1464 | 100% | name+values | 0.3 | [1.19, 1.21, 1.22, 1.24, 1.25, 1.26, 1.28, 1.3, 1.33] | AF[1.16,1.3] | N[1297] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 981 | s-ca-iona | mmol/l | mmol/l | 416822 | 95675 | 99% | name+unit+values | 0 | [1.14, 1.18, 1.2, 1.22, 1.23, 1.25, 1.27, 1.29, 1.32] |  | N[116346] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 982 | s-ca-iona |  |  | 3056 | 1883 | 1% | name | 100 |  |  | N[187] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 983 | s-caio7.4 | mmol/l | mmol/l | 860 | 372 | 100% | name+unit+values | 0 | [1.17, 1.2, 1.22, 1.23, 1.25, 1.26, 1.28, 1.3, 1.35] |  | A[270] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 984 | s-caion7.4 | mmol/l | mmol/l | 5309 | 1512 | 99% | name+unit+values | 0 | [1.16, 1.19, 1.21, 1.22, 1.23, 1.24, 1.25, 1.27, 1.29] | AF[1.16,1.3] AM[1.16,1.3] | A[847] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 985 | s-caionac | mmol/l | mmol/l | 863 | 372 | 98% | name+unit+values | 0 | [1.17, 1.2, 1.22, 1.23, 1.24, 1.26, 1.28, 1.3, 1.34] |  | A[256] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 986 | s-caph7.4 | mmol/l | mmol/l | 5238 | 2741 | 99% | name+unit+values | 0 | [1.16, 1.19, 1.21, 1.22, 1.23, 1.25, 1.26, 1.28, 1.31] | AF[1.15,1.3] AM[1.15,1.3] | A[915] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 987 | vb-ca-i7.4 | mmol/l | mmol/l | 2473 | 948 | 81% | name+unit+values | 0 | [0.99, 1.06, 1.1, 1.13, 1.15, 1.17, 1.19, 1.22, 1.26] | AF[1.15,1.27] AM[1.15,1.27] MF[1.15,1.27] MM[1.15,1.27] | A[1360] |  |  |  | Venous blood |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Venous blood |
| 988 | vb-ca-i7.4 |  |  | 580 | 185 | 19% | name | 98.45 |  |  | A[234] |  |  |  | Venous blood |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Venous blood |
| 989 | vb-ca-ion-vt |  |  | 113 | 97 | 100% | name+values | 0 | [1.07, 1.11, 1.14, 1.17, 1.18, 1.2, 1.22, 1.24, 1.28] |  |  |  |  |  | Venous blood |  | Calcium.ionized [Moles/volume] in Venous blood |
| 990 | vb-caionvt | mmol/l | mmol/l | 307 | 222 | 39% | name+unit+values | 0 | [1.11, 1.13, 1.15, 1.18, 1.19, 1.21, 1.22, 1.24, 1.27] |  | A[97] |  |  |  | Venous blood |  | Calcium.ionized [Moles/volume] in Venous blood |
| 991 | vb-caionvt |  |  | 422 | 301 | 53% | name+values | 0.24 | [1.12, 1.15, 1.17, 1.18, 1.2, 1.22, 1.23, 1.25, 1.27] |  | A[113] |  |  |  | Venous blood |  | Calcium.ionized [Moles/volume] in Venous blood |
| 992 | vp-ca-ion | mmol/l | mmol/l | 10808 | 4526 | 98% | name+unit+values | 0 | [1.13, 1.16, 1.17, 1.19, 1.2, 1.21, 1.23, 1.24, 1.27] | AF[1.15,1.3] AM[1.15,1.3] | A[2110] |  |  | Kalsium, ionisoitunut |  | Ionized | Calcium.ionized [Moles/volume] in Plasma |
| 993 | vp-ca-ion |  |  | 173 | 168 | 2% | name | 100 |  |  |  |  |  | Kalsium, ionisoitunut |  | Ionized | Calcium.ionized [Moles/volume] in Plasma |

