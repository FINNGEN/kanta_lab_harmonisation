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
Here is group 1133.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3016431 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 288,870 |
| 3039602 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,440,160 |
| 3041671 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3033705 | Calcium.ionized [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 349,580 |
| 3035279 | Calcium.ionized [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 544,330 |
| 3046516 | Calcium.ionized [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3021197 | Magnesium Ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.973 | 249,540 |
| 3020059 | Calcium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.954 | 2,606,180 |
| 3048816 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Blood | LOINC | TRUE | mmol/L | 0.952 | 10,440 |
| 3041706 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Arterial blood | LOINC | TRUE | mmol/L | 0.944 | 0 |
| 40762533 | Calcium.ionized [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.944 | 1,691,830 |
| 3027694 | Calcium.ionized [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.940 | 1,648,920 |
| 3015774 | Calcium.ionized [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.934 | 71,120 |
| 3039352 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Nonbiological fluid | LOINC | TRUE | mmol/L | 0.931 | 0 |
| 3013784 | Calcium.ionized [Moles/volume] in Serum or Plasma by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.930 | 42,760 |
| 3002991 | Calcium [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.928 | 0 |
| 40757497 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Cord blood | LOINC | TRUE | mmol/L | 0.926 | 0 |
| 3021119 | Calcium.ionized [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.922 | 5,502,240 |
| 3032271 | Calcium.ionized [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.922 | 68,400 |
| 3042811 | Magnesium Ionized [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 2,808,100 |
| 3031020 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Body fluid | LOINC | TRUE | mmol/L | 0.916 | 0 |
| 3032543 | Calcium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.915 | 0 |
| 647174 | Calcium.ionized [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.913 | 0 |
| 3044331 | Calcium.ionized [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.911 | 2,055,570 |
| 3012095 | Magnesium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.906 | 4,765,280 |
| 3034988 | Calcium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.905 | 1,230 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 6,801,420 |
| 3047107 | Calcium [Mass/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mg/L | 0.897 | 734,480 |
| 40760451 | Calcium.ionized [Mass/volume] adjusted to pH 7.4 in Serum or Plasma by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mg/L | 0.897 | 98,890 |
| 3004064 | Calcium [Moles/volume] corrected for total protein in Serum or Plasma | LOINC | TRUE | mmol/L | 0.895 | 439,500 |
| 3015205 | Calcium.ionized [Moles/volume] in Serum or Plasma --5th specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.884 | 0 |
| 40757498 | Calcium.ionized [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.883 | 0 |
| 3029431 | Calcium.ionized [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.867 | 0 |
| 3013523 | Calcium.ionized [Moles/volume] in Serum or Plasma --2nd specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 3036773 | Calcium [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.863 | 0 |
| 1450379 | Calcium molar concentration in dialysis fluid | SNOMED | TRUE |  | 0.855 | 0 |
| 42529185 | Calcium.ionized [Moles/volume] in Blood drawn from CRRT circuit | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 3049241 | Calcium [Moles/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mmol/L | 0.842 | 0 |
| 3049461 | Calcium [Moles/volume] corrected for total protein in Blood | LOINC | TRUE | mmol/L | 0.842 | 0 |
| 3001420 | Magnesium [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.836 | 79,472,720 |
| 3030597 | Calcium [Mass/volume] corrected for total protein in Serum or Plasma | LOINC | TRUE | mg/L | 0.835 | 0 |
| 43533595 | Magnesium Ionized [Moles/volume] in Blood by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.834 | 91,290 |
| 3032782 | Calcium.ionized/Calcium.total corrected for albumin in Serum or Plasma | LOINC | TRUE | % | 0.819 | 0 |
| 43533596 | Magnesium Ionized [Moles/volume] adjusted to pH 7.4 in Blood by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.811 | 0 |
| 40768058 | Magnesium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.801 | 0 |
| 3033836 | Magnesium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.799 | 312,000 |
| 3007393 | Calcium/Albumin [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.797 | 26,150 |
| 3040757 | Calcium [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.783 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6023 | cb-ca-ion | mmol/l | mmol/l | 1892 | 749 | 88% | name+unit+values | 0 | [1.11, 1.15, 1.17, 1.19, 1.2, 1.22, 1.24, 1.26, 1.3] |  | A[38] |  |  | Kalsium, ionisoitunut | Capillary blood | Ionized | Calcium.ionized [Moles/volume] in Capillary blood |
| 6024 | cb-ca-ion |  |  | 252 | 124 | 12% | name | 100 |  |  | N[6] |  |  | Kalsium, ionisoitunut | Capillary blood | Ionized | Calcium.ionized [Moles/volume] in Capillary blood |
| 6025 | cb-kalsium,ionisoitunut | mmol/l | mmol/l | 234 | 122 | 91% | name+unit+values | 0 | [1.13, 1.15, 1.18, 1.19, 1.22, 1.24, 1.26, 1.27, 1.32] |  |  |  |  |  | Capillary blood |  | Calcium.ionized [Moles/volume] in Capillary blood |
| 6026 | cb-kalsium,ionisoitunut,ph7.4-korjattu | mmol/l | mmol/l | 302 | 157 | 93% | name+unit+values | 0 | [1.12, 1.16, 1.19, 1.2, 1.22, 1.24, 1.27, 1.3, 1.32] |  | N[11];A[120] |  |  |  | Capillary blood |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Capillary blood |
| 6027 | di-ca-ion | mmol/l | mmol/l | 450 | 34 | 98% | name+unit | 0 |  |  |  |  |  | Kalsium, ionisoitunut | Dialysis fluid | Ionized | Calcium.ionized [Moles/volume] in Dialysis fluid |
| 6028 | fp-kalsium,ionisoitunut | mmol/l | mmol/l | 172 | 113 | 86% | name+unit+values | 0 | [1.15, 1.18, 1.19, 1.21, 1.22, 1.23, 1.25, 1.27, 1.32] |  | A[38] |  |  |  | Fasting plasma |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 6029 | fs-kalsium-ioni.aktuaali | mmol/l | mmol/l | 216 | 182 | 87% | name+unit+values | 0 | [1.16, 1.18, 1.19, 1.2, 1.22, 1.23, 1.24, 1.26, 1.3] |  | N[216] |  |  |  | Fasting serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 6030 | kalsium,albumiinikorjattu(p-,sis.p-alb) | mmol/l | mmol/l | 405 | 353 | 90% | name+unit+values | 0 | [2.3, 2.34, 2.36, 2.39, 2.41, 2.43, 2.45, 2.49, 2.52] | AF[2.15,2.51] AM[2.15,2.51] | N[359];A[46] |  |  |  |  |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 6031 | kalsium,albumiinikorjattu,plasma | mmol/l | mmol/l | 4253 | 1825 | 90% | name+unit+values | 0 | [2.33, 2.37, 2.4, 2.43, 2.46, 2.48, 2.51, 2.55, 2.62] | AF[2.15,2.51] AM[2.15,2.51] | N[53];A[966];H[313] |  |  |  |  |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 6032 | kalsium,albumiinikorjattu,plasma |  |  | 484 | 111 | 10% | name | 100 |  | AM[2.15,2.51] |  |  |  |  |  |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 6033 | kalsium,ionisoitunut |  |  | 129 | 90 | 73% | name | 100 |  |  | N[90] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 6034 | kalsium,ionisoitunut(7.4) | mmol/l | mmol/l | 16091 | 6593 | 98% | name+unit+values | 0 | [1.11, 1.16, 1.19, 1.21, 1.22, 1.24, 1.25, 1.28, 1.32] | AF[1.15,1.3] AM[1.15,1.3] MF[1.15,1.3] MM[1.15,1.3] | N[6443];A[2937];L[1022];H[675] |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 6035 | kalsium,ionisoitunut(7.4) |  |  | 412 | 280 | 2% | name | 95.87 |  | AF[1.15,1.3] AM[1.15,1.3] |  |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 6036 | kalsium,ionisoitunut(7.4),pl | mmol/l | mmol/l | 1264 | 707 | 90% | name+unit+values | 0 | [1.07, 1.1, 1.12, 1.14, 1.15, 1.17, 1.19, 1.2, 1.23] | AM[1.15,1.3] | N[676];A[341];L[229];H[18] |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 6037 | kalsium,ionisoitunut(7.4),pl |  |  | 145 | 121 | 10% | name | 100 |  |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 6038 | kalsium,ionisoitunut(7.4),seerumi | mmol/l | mmol/l | 13402 | 4903 | 98% | name+unit+values | 0 | [1.15, 1.18, 1.2, 1.21, 1.23, 1.24, 1.26, 1.28, 1.32] | AF[1.15,1.3] AM[1.15,1.3] | N[99];A[2669];L[193];H[182] |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 6039 | kalsium,ionisoitunut(7.4),seerumi |  |  | 245 | 186 | 2% | name | 81.63 |  | AF[1.15,1.3] AM[1.15,1.3] | A[45] |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 6040 | kalsium,ionisoitunut(akt) | mmol/l | mmol/l | 3798 | 1874 | 97% | name+unit+values | 0 | [1.07, 1.12, 1.16, 1.19, 1.21, 1.23, 1.24, 1.27, 1.31] | AF[1.15,1.3] AM[1.15,1.3] | N[2227];A[1416] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 6041 | kalsium,ionisoitunut(akt) |  |  | 137 | 98 | 3% | name | 87.59 |  |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 6042 | kalsium,ionisoitunut(akt),plasma | mmol/l | mmol/l | 2981 | 1556 | 94% | name+unit+values | 0 | [1.13, 1.16, 1.17, 1.19, 1.2, 1.22, 1.23, 1.25, 1.28] | AF[1.15,1.3] AM[1.15,1.3] | A[597] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 6043 | kalsium,ionisoitunut(akt),plasma |  |  | 180 | 166 | 6% | name | 100 |  | AF[1.15,1.3] |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 6044 | kalsium,ionisoitunut,aktuaali | mmol/l | mmol/l | 282 | 214 | 100% | name+unit+values | 0 | [1.2, 1.22, 1.24, 1.25, 1.26, 1.27, 1.28, 1.3, 1.33] |  | N[282] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 6045 | kalsium,ionisoitunut,ph7.4-korjattu,seerumista | mmol/l | mmol/l | 107 | 93 | 100% | name+unit+values | 0 | [1.23, 1.24, 1.25, 1.26, 1.27, 1.28, 1.28, 1.3, 1.32] | AF[1.2,1.33] AM[1.2,1.33] | N[98];A[9] |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 6046 | kalsium,ionisoitunut,ph7.4-korjattu,venaverestä,osatutk | mmol/l | mmol/l | 115 | 49 | 100% | name+unit | 0 |  |  | A[38];L[8] |  |  |  |  |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Venous blood |
| 6047 | kalsium,ionisoitunut,plasmasta | mmol/l | mmol/l | 162 | 121 | 100% | name+unit+values | 0 | [1.1, 1.12, 1.14, 1.16, 1.18, 1.19, 1.22, 1.25, 1.28] | AF[1.16,1.3] AM[1.16,1.3] | N[93];L[59];H[10] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 6048 | kalsium,ionisoitunut,venaverestä,osatutk | mmol/l | mmol/l | 115 | 49 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Venous blood |
| 6049 | p-kalsium,albumiinikorjattu | mmol/l | mmol/l | 9229 | 6809 | 98% | name+unit+values | 0 | [2.32, 2.37, 2.4, 2.43, 2.46, 2.48, 2.52, 2.56, 2.62] | AF[2.15,2.51] AM[2.15,2.51] | N[3163];A[1524];L[15];H[1331] |  |  |  | Plasma |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 6050 | p-kalsium,albumiinikorjattu |  |  | 209 | 194 | 2% | name | 95.22 |  | AF[2.15,2.51] | N[11] |  |  |  | Plasma |  | Calcium corrected for albumin [Moles/volume] in Serum or Plasma |
| 6051 | paastoseeruminkalsium-ioni.aktuaali | mmol/l | mmol/l | 371 | 166 | 100% | name+unit+values | 0 | [1.13, 1.16, 1.17, 1.19, 1.2, 1.22, 1.23, 1.26, 1.31] |  | N[8] |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma --fasting |
| 6052 | plasmankalsium-ioni,aktuaali | mmol/l | mmol/l | 395 | 317 | 100% | name+unit+values | 0 | [1.11, 1.15, 1.17, 1.19, 1.2, 1.22, 1.24, 1.26, 1.31] |  |  |  |  |  |  |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 6053 | s-kalsium,ionisoitunut(osatutkimus) | mmol/l | mmol/l | 224 | 220 | 100% | name+unit+values | 0 | [1.2, 1.21, 1.23, 1.25, 1.25, 1.26, 1.28, 1.3, 1.32] | AF[1.16,1.3] | N[182] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 6054 | s-kalsium,ionisoitunut,ph7,4 |  |  | 158 | 127 | 100% | name | 100 |  |  | N[105] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 6055 | s-kalsium,ionisoitunut,ph7.4-korjattu | mmol/l | mmol/l | 22806 | 7944 | 99% | name+unit+values | 0.01 | [1.14, 1.17, 1.19, 1.21, 1.22, 1.24, 1.25, 1.27, 1.31] | AF[1.2,1.33] AM[1.2,1.33] | N[3767];A[5995];L[2365];H[373] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 6056 | s-kalsium,ionisoitunut,ph7.4-korjattu |  |  | 199 | 174 | 1% | name | 100 |  |  | N[6] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma |
| 6057 | s-kalsium-ioni.aktuaali | mmol/l | mmol/l | 13654 | 3901 | 99% | name+unit+values | 0 | [1.13, 1.16, 1.18, 1.2, 1.21, 1.23, 1.24, 1.26, 1.3] |  | N[24] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 6058 | s-kalsium-ioni.aktuaali |  |  | 101 | 75 | 1% | name | 100 |  |  |  |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 6059 | s-mg-ion | mmol/l | mmol/l | 4664 | 1644 | 95% | name+unit+values | 0 | [0.5, 0.54, 0.56, 0.58, 0.6, 0.62, 0.64, 0.67, 0.71] | AF[0.57,0.7] AM[0.57,0.7] | N[247];A[1747];L[103];H[57] |  |  | Magnesium, ionisoitunut | Serum | Ionized | Magnesium.ionized [Moles/volume] in Serum or Plasma |
| 6060 | s-mg-ion |  |  | 253 | 192 | 5% | name+values | 20.55 | [0.55, 0.58, 0.6, 0.62, 0.63, 0.65, 0.67, 0.69, 0.74] | AF[0.57,0.7] AM[0.57,0.7] | A[60];H[7] |  |  | Magnesium, ionisoitunut | Serum | Ionized | Magnesium.ionized [Moles/volume] in Serum or Plasma |

