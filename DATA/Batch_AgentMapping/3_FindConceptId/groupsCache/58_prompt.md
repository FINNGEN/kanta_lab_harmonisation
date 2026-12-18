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
Here is group 58.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3026493 | Urate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,228,620 |
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 24,831,800 |
| 3006576 | Bicarbonate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 9,677,810 |
| 3015235 | Bicarbonate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 953,280 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 1,240,060 |
| 3016293 | Bicarbonate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 32,866,510 |
| 3021347 | Calcium.ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,440,160 |
| 3026470 | Cobalt [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 7,880 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 4,651,140 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 1.000 | 197,850 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 102,780 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 836,870 |
| 3005949 | Lactate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 1.000 | 27,320 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 28,332,170 |
| 3035999 | Lactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 1.000 | 16,790 |
| 3023383 | Lactate [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3027570 | Oxalate [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 1.000 | 5,760 |
| 3009466 | Valproate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 22,610 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.971 | 144,830 |
| 3022915 | Valproate Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.970 | 0 |
| 3045207 | Oxalate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.956 | 0 |
| 3027694 | Calcium.ionized [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.940 | 1,648,920 |
| 3016201 | Valproate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.938 | 2,305,500 |
| 3007628 | Bicarbonate [Moles/volume] standard in Venous blood | LOINC | TRUE | mmol/L | 0.938 | 1,034,110 |
| 3014218 | Bicarbonate [Moles/volume] standard in Arterial blood | LOINC | TRUE | mmol/L | 0.937 | 3,062,860 |
| 3004490 | Bicarbonate [Moles/volume] standard in Capillary blood | LOINC | TRUE | mmol/L | 0.936 | 0 |
| 3015774 | Calcium.ionized [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.934 | 71,120 |
| 3025848 | Cobalt [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.932 | 0 |
| 3016431 | Calcium.ionized [Moles/volume] adjusted to pH 7.4 in Serum or Plasma | LOINC | TRUE | mmol/L | 0.932 | 288,870 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 3013784 | Calcium.ionized [Moles/volume] in Serum or Plasma by Ion-selective membrane electrode (ISE) | LOINC | TRUE | mmol/L | 0.930 | 42,760 |
| 3021960 | Folate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.930 | 172,080 |
| 3025886 | Oxalate [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.929 | 100,770 |
| 3006270 | Folate [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.927 | 0 |
| 3003458 | Phosphate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.923 | 2,606,590 |
| 3021600 | Valproate Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.923 | 38,110 |
| 3037556 | Urate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.921 | 38,093,470 |
| 3019309 | Folate [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.920 | 5,340 |
| 43054903 | Holo-transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.920 | 0 |
| 3002106 | Lactate [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.918 | 2,740 |
| 3025022 | Lactate [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.917 | 4,620 |
| 647174 | Calcium.ionized [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.913 | 0 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.913 | 2,660 |
| 3020138 | Lactate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.913 | 1,082,580 |
| 3040968 | Lactate [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.912 | 2,370 |
| 3021119 | Calcium.ionized [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.911 | 5,502,240 |
| 3035561 | Lactate [Mass/volume] in Arterial blood | LOINC | TRUE | mg/L | 0.911 | 277,570 |
| 40763125 | Cobalt [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.910 | 0 |
| 44816931 | D-Lactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.909 | 0 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.907 | 2,402,890 |
| 21491077 | Lactyl lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.907 | 0 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.904 | 919,580 |
| 3015377 | Calcium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 6,801,420 |
| 1616794 | Bicarbonate [Moles/volume] in Central venous blood | LOINC | TRUE | mmol/L | 0.902 | 0 |
| 40762097 | Lactate [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.900 | 0 |
| 3020156 | D-Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 483,130 |
| 3031021 | Cobalt [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.897 | 0 |
| 3028447 | Cobalt [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.896 | 8,780 |
| 44786992 | Lactose [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 42868453 | Bicarbonate [Moles/volume] standard in Plasma | LOINC | TRUE | mmol/L | 0.895 | 0 |
| 3018650 | Bicarbonate [Moles/volume] in Venous cord blood | LOINC | TRUE | mmol/L | 0.895 | 105,290 |
| 3035279 | Calcium.ionized [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.894 | 544,330 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 3025817 | Bicarbonate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.892 | 275,350 |
| 3017809 | Bicarbonate [Moles/volume] in Arterial cord blood | LOINC | TRUE | mmol/L | 0.892 | 584,490 |
| 3038056 | Oxalate [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.889 | 9,480 |
| 3028566 | Urate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.886 | 0 |
| 3015205 | Calcium.ionized [Moles/volume] in Serum or Plasma --5th specimen post XXX challenge | LOINC | TRUE | mmol/L | 0.884 | 0 |
| 3022620 | Valproate [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.883 | 0 |
| 40760489 | Oxalate [Mass/time] in 12 hour Urine | LOINC | TRUE | mg/(24.h) | 0.881 | 0 |
| 3023456 | Valproate Free/Valproate.total in Serum or Plasma | LOINC | TRUE | % | 0.880 | 6,870 |
| 37168947 | Oxalate molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.879 | 0 |
| 3024655 | Bicarbonate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.878 | 110,840 |
| 1617100 | Bicarbonate [Moles/volume] standard in Central venous blood | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3001204 | Oxalate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.877 | 0 |
| 3024085 | Cobalt [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.876 | 2,320 |
| 3027874 | Urate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.874 | 27,490 |
| 3027389 | Bicarbonate [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.872 | 0 |
| 3009179 | Lactate [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.872 | 0 |
| 3036987 | Folate [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.871 | 15,426,500 |
| 647936 | Urate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.870 | 0 |
| 36304718 | Metabolic panel.dialysis patient - Serum or Plasma | LOINC | TRUE |  | 0.868 | 0 |
| 40762910 | Lactate [Moles/volume] in Serum or Plasma --post exercise | LOINC | TRUE | mmol/L | 0.868 | 0 |
| 3035201 | Calcium oxalate [Mass/time] in 24 hour Urine | LOINC | TRUE |  | 0.867 | 20,250 |
| 3027515 | Transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.863 | 0 |
| 40759053 | Lactate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.861 | 0 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.860 | 7,220 |
| 3014637 | Bicarbonate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.859 | 2,843,630 |
| 36305033 | Bicarbonate goal [Moles/volume] Blood | LOINC | TRUE |  | 0.859 | 0 |
| 3009693 | Lactate [Mass/volume] in Blood --fasting | LOINC | TRUE | mg/L | 0.858 | 0 |
| 3008520 | Urate [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.858 | 1,860 |
| 3019205 | Cobalt [Mass/volume] in Specimen | LOINC | TRUE | mg/L | 0.856 | 0 |
| 3006538 | Bicarbonate [Moles/volume] standard in Mixed venous blood | LOINC | TRUE | mmol/L | 0.855 | 0 |
| 37169118 | Lactate molar concentration in CSF | SNOMED | TRUE |  | 0.853 | 0 |
| 43533702 | Valproate [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.853 | 0 |
| 3041008 | Bicarbonate [Moles/volume] standard in Arterial cord blood | LOINC | TRUE | mmol/L | 0.850 | 0 |
| 3011904 | Phosphate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.850 | 54,640,470 |
| 40757364 | Metabolic panel.small animal - Serum or Plasma | LOINC | TRUE |  | 0.849 | 0 |
| 3037749 | Bicarbonate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.849 | 41,200 |
| 3040637 | Bicarbonate [Moles/volume] standard in Venous cord blood | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3022035 | Basic metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.847 | 4,632,130 |
| 3026023 | Comprehensive metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.847 | 2,101,220 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.846 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.845 | 0 |
| 3029886 | Cobalt [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.844 | 0 |
| 40759093 | Phosphate [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.844 | 0 |
| 3021311 | Cobalt [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.844 | 0 |
| 3035569 | Folate [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.844 | 903,400 |
| 40760487 | Oxalate [Mass/volume] in 12 hour Urine | LOINC | TRUE | mg/L | 0.843 | 0 |
| 3002112 | Folate [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.842 | 9,457,600 |
| 40760488 | Oxalate [Mass/volume] in 2 hour Urine | LOINC | TRUE | mg/L | 0.839 | 0 |
| 40761050 | Cobalt [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ug/L | 0.838 | 0 |
| 3009015 | Lactate [Moles/volume] in Synovial fluid | LOINC | TRUE | mmol/L | 0.837 | 0 |
| 40760885 | Valproate.free and Valproate panel - Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 3020155 | Valproate Free [Mass/volume] in Saliva (oral fluid) | LOINC | TRUE | mg/L | 0.835 | 92,940 |
| 40757363 | Metabolic panel.large animal - Serum or Plasma | LOINC | TRUE |  | 0.835 | 0 |
| 3012713 | Urate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.833 | 0 |
| 646693 | Folate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.833 | 0 |
| 3035173 | Hydrogen ion [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 3018913 | Phosphate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.831 | 0 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.830 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.829 | 534,400 |
| 40762098 | Lactate [Moles/volume] in Serum or Plasma --1 minute post XXX challenge | LOINC | TRUE | mmol/L | 0.829 | 0 |
| 3029288 | Lactate [Moles/volume] in Serum or Plasma --pre or post XXX challenge | LOINC | TRUE | mmol/L | 0.829 | 0 |
| 3006343 | Basic metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.829 | 20,170 |
| 3042301 | Urate [Moles/volume] in Synovial fluid | LOINC | TRUE | umol/L | 0.828 | 0 |
| 21491327 | Allopurinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 0 |
| 3031349 | 5-Methyltetrahydrofolate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 0 |
| 3966389 | Mitochondrial metabolites panel - Serum or Plasma | LOINC | TRUE |  | 0.826 | 0 |
| 1761753 | Glucose [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.826 | 0 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.824 | 207,270 |
| 37172550 | Valproate mass concentration in serum | SNOMED | TRUE |  | 0.824 | 0 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.821 | 394,272,380 |
| 3049552 | Phosphate [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.818 | 0 |
| 40757440 | Lactate/Pyruvate [Molar ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.818 | 3,820 |
| 3018279 | Valproate.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.817 | 63,240 |
| 3019923 | Valproate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.816 | 0 |
| 3030171 | Hydrogen ion [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.816 | 0 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 3025200 | Comprehensive metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 159,590 |
| 3040836 | Bicarbonate [Moles/volume] in Nonbiological fluid | LOINC | TRUE | mmol/L | 0.814 | 0 |
| 43055127 | Homocyst(e)ine [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | umol/L | 0.811 | 0 |
| 3011531 | Valproate [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.811 | 3,750 |
| 649431 | Phosphate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.810 | 0 |
| 3013294 | Phosphate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.810 | 3,840 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.809 | 0 |
| 3661627 | Serum metabolic panel | SNOMED | TRUE |  | 0.808 | 0 |
| 43055060 | 4-Hydroxyphenyllactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.808 | 0 |
| 40762302 | Transcobalamin I+Transcobalamin III [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.807 | 0 |
| 3017647 | Transcobalamin [Mass/volume] in Serum | LOINC | TRUE |  | 0.807 | 0 |
| 43054900 | Apo-transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.805 | 0 |
| 3036275 | Valproate.bound/Valproate.total in Serum or Plasma | LOINC | TRUE | % | 0.804 | 0 |
| 43054901 | Apo-transcobalamin I [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.803 | 0 |
| 3012113 | Leucine [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.802 | 0 |
| 37170326 | Bicarbonate molar concentration in arterial blood | SNOMED | TRUE |  | 0.800 | 0 |
| 645985 | Folate [Measurement] in Blood | LOINC | FALSE |  | 0.800 | 0 |
| 3006844 | Transcobalamin I [Mass/volume] in Serum | LOINC | TRUE |  | 0.793 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 871,840 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.786 | 1,050,440 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.786 | 0 |
| 3009035 | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.785 | 175,910 |
| 37172678 | Folate molar concentration in whole blood | SNOMED | TRUE |  | 0.783 | 0 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 3050450 | Phosphate [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.780 | 0 |
| 3022229 | Phosphate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.778 | 16,340 |
| 3026160 | Phosphate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.777 | 0 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.776 | 2,080,280 |
| 3005794 | Folate [Presence] in Blood | LOINC | TRUE |  | 0.775 | 0 |
| 37208755 | Folate mass concentration in red blood cells | SNOMED | TRUE |  | 0.775 | 0 |
| 37208756 | Folate mass concentration in serum | SNOMED | TRUE |  | 0.772 | 0 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.769 | 0 |
| 40759002 | Hydroxocobalamin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.768 | 0 |
| 3030105 | 5-Methyltetrahydrofolate/Folate in Serum or Plasma | LOINC | TRUE | % | 0.767 | 0 |
| 3033826 | Folate [Interpretation] in Blood | LOINC | TRUE |  | 0.764 | 0 |
| 40484161 | Measurement of blood gases in venous cord blood | SNOMED | TRUE |  | 0.763 | 37,530 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.752 | 0 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.740 | 2,326,960 |
| 21494138 | Phytanate and pristanate panel - Serum or Plasma | LOINC | TRUE |  | 0.738 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2654 | ab-aktuaalibikarbonaatti | mmol/l | mmol/l | 18272 | 5665 | 100% | name+unit+values | 0 | [19, 21, 22.7, 24, 24.9, 25.9, 27, 28.2, 31] | AF[21,28] AM[21,28] | N[4488];A[4675];L[808];H[878] |  |  |  | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 2655 | ab-bikarbonaatti | mmol/l | mmol/l | 848 | 480 | 99% | name+unit+values | 0 | [18.9, 21, 22, 23.5, 24.3, 25, 27, 28, 31] |  | A[113];L[177];H[236] |  |  |  | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 2656 | ab-hco3 | mmol/l | mmol/l | 5989 | 2456 | 97% | name+unit+values | 0 | [20.6, 22.3, 23.5, 24.5, 25.2, 26, 27.1, 28.9, 31.8] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | A[3195] |  |  | Bikarbonaatti | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 2657 | ab-laktaat | mmol/l | mmol/l | 5664 | 2554 | 94% | name+unit+values | 0.9 | [0.6, 0.7, 0.9, 1, 1.1, 1.3, 1.6, 1.9, 2.7] | AM[0.5,1.6] | A[1688] |  |  | Laktaatti; -Laktaatti | Arterial blood |  | Lactate [Moles/volume] in Arterial blood |
| 2658 | ab-laktaatti | mmol/l | mmol/l | 653 | 403 | 98% | name+unit+values | 0 | [0.6, 0.7, 0.8, 1, 1.1, 1.3, 1.6, 2, 3] |  | L[90];H[154] |  |  |  | Arterial blood |  | Lactate [Moles/volume] in Arterial blood |
| 2659 | ab-standardibikarbonaatti | mmol/l | mmol/l | 5929 | 2824 | 99% | name+unit+values | 0 | [19.8, 21.8, 23, 23.8, 24.5, 25.3, 26, 27.1, 28.9] | AF[22,26] AM[22,26] | N[1839];A[2198];L[401];H[452] |  |  |  | Arterial blood |  | Standard bicarbonate [Moles/volume] in Arterial blood |
| 2660 | ap-lakt | mmol/l | mmol/l | 1456 | 704 | 99% | name+unit+values | 0 | [0.7, 0.8, 0.97, 1.1, 1.3, 1.5, 1.8, 2.3, 3.2] | AF[0.5,1.6] AM[0.5,1.6] | A[539] |  |  |  |  |  | Lactate [Moles/volume] in Arterial plasma |
| 2661 | ap-laktaat | mmol/l | mmol/l | 49219 | 10416 | 99% | name+unit+values | 0.02 | [0.7, 0.8, 0.9, 1, 1.2, 1.3, 1.6, 1.9, 2.6] | AF[0.5,1.6] AM[0.5,1.6] MF[0.5,1.6] MM[0.5,1.6] | A[10523];L[126];H[2759] |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Arterial plasma |
| 2662 | ap-laktaatti | mmol/l | mmol/l | 5262 | 2303 | 99% | name+unit+values | 0 | [0.6, 0.7, 0.8, 1, 1.1, 1.3, 1.5, 1.9, 2.9] | AF[0.5,1.6] AM[0.5,1.6] | N[2519];A[954];L[31];H[561] |  |  |  |  |  | Lactate [Moles/volume] in Arterial plasma |
| 2663 | b-co | ug/l | ug/l | 4409 | 2035 | 89% | name+unit+values | 0.02 | [0.6, 0.8, 1.1, 1.4, 1.9, 2.8, 4.2, 6.6, 11] | AF[0.5,3.9] AM[0.5,3.9] | N[300];A[2032];H[312] |  | B -Koboltti |  | Blood |  | Cobalt [Mass/volume] in Blood |
| 2664 | b-co |  |  | 540 | 439 | 11% | name+values | 83.7 | [0.9, 1, 1, 1.1, 1.6, 2, 3.1, 4.1, 6] | AF[0.5,3.9] AM[0.5,3.9] | N[120];A[142];H[21] | BELOW 68% | B -Koboltti |  | Blood |  | Cobalt [Mass/volume] in Blood |
| 2665 | b-hco3 | mmol/l | mmol/l | 3017 | 650 | 96% | name+unit+values | 0 | [18.9, 20.7, 22, 23, 23.9, 25, 26.1, 27.5, 30.2] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | A[1583] |  |  | Bikarbonaatti | Blood |  | Bicarbonate [Moles/volume] in Blood |
| 2666 | cb-bikarbonaatti | mmol/l | mmol/l | 754 | 304 | 98% | name+unit+values | 0 | [19, 21, 23, 23.5, 24.3, 25.1, 27, 29, 33] |  | A[196];L[67];H[139] |  |  |  | Capillary blood |  | Bicarbonate [Moles/volume] in Capillary blood |
| 2667 | cb-hco3 | mmol/l | mmol/l | 6213 | 2023 | 99% | name+unit+values | 0 | [18.4, 20.3, 21.9, 23, 24, 25, 26.5, 28, 32] | AF[22,26] AM[22,26] MF[22,26] MM[22,26] | A[3953] |  |  | Bikarbonaatti | Capillary blood |  | Bicarbonate [Moles/volume] in Capillary blood |
| 2668 | cb-laktaat | mmol/l | mmol/l | 12061 | 6482 | 98% | name+unit+values | 1.64 | [0.9, 1.1, 1.2, 1.4, 1.5, 1.7, 2, 2.3, 2.9] | AF[0.5,1.6] AM[0.5,1.6] MF[0.5,1.6] MM[0.5,1.6] | A[4919];H[252] |  |  | Laktaatti; -Laktaatti | Capillary blood |  | Lactate [Moles/volume] in Capillary blood |
| 2669 | cb-standardibikarbonaatti | mmol/l | mmol/l | 15822 | 6592 | 99% | name+unit+values | 0 | [20, 22.1, 23.3, 24.1, 24.9, 25.6, 26.5, 27.8, 30.1] | AF[22,26] AM[22,26] MF[22,26] | N[7019];A[8208];L[56];H[148] |  |  |  | Capillary blood |  | Standard bicarbonate [Moles/volume] in Capillary blood |
| 2670 | du-oksal | umol/24h | umol/24h | 794 | 535 | 78% | name+unit+values | 0 | [157, 212, 253, 290, 330, 371, 429, 504, 636] | AF[46,353] AM[80,502] | N[252];A[177];H[78] |  | dU-Oksalaatti |  | 24-hour urine |  | Oxalate [Moles/time] in 24 hour Urine |
| 2671 | fb-folaat | nmol/l | nmol/l | 2987 | 2572 | 84% | name+unit+values | 0.03 | [138, 182, 234, 297, 359, 419, 481, 547, 647] | AF[150,] AM[280,] | N[156];A[10];L[13] |  | fB-Folaatti |  | Fasting blood; Foreign body / implant |  | Folate [Moles/volume] in Blood --fasting |
| 2672 | fb-folaat |  |  | 581 | 533 | 16% | name+values | 54.04 | [233, 280, 323, 359, 386, 419, 470, 544, 641] |  | N[255];A[9] | ABOVE 2%, BELOW 5% | fB-Folaatti |  | Fasting blood; Foreign body / implant |  | Folate [Moles/volume] in Blood --fasting |
| 2673 | fe-folaat | nmol/l | nmol/l | 103929 | 69609 | 83% | name+unit+values | 0.17 | [342, 435, 540, 687.5, 910, 1220, 1518, 1799, 2234] | AF[285,1475] AM[285,1475] MF[285,1475] MM[640,2854] | N[4382];A[11569];AA[48];L[352];H[2593];HH[166] |  | fE-Folaatti |  | Fasting erythrocyte |  | Folate [Moles/volume] in Red Blood Cells --fasting |
| 2674 | fe-folaat |  |  | 21403 | 15148 | 17% | name | 100 |  | AF[285,1475] AM[285,1475] | N[572];A[1646];L[43];H[121];HH[26] | ABOVE 8%, BELOW <1% | fE-Folaatti |  | Fasting erythrocyte |  | Folate [Moles/volume] in Red Blood Cells --fasting |
| 2675 | fp-folaat | nmol/l | nmol/l | 855 | 701 | 97% | name+unit+values | 0 | [7.5, 10.4, 12.6, 14.9, 18.1, 22, 28.5, 36, 45.4] | AF[7,40] AM[7,40] | N[39];A[270] |  | fP-Folaatti |  | Fasting plasma |  | Folate [Moles/volume] in Serum or Plasma --fasting |
| 2676 | fp-fosfaatti | mmol/l | mmol/l | 1954 | 515 | 91% | name+unit+values | 0 | [0.81, 0.93, 1.02, 1.1, 1.18, 1.28, 1.4, 1.53, 1.74] | AM[0.71,1.23] | A[816] |  |  |  | Fasting plasma |  | Phosphate [Moles/volume] in Serum or Plasma --fasting |
| 2677 | fp-kol-paketti |  |  | 1281 | 1078 | 100% | name | 100 |  |  | N[1281] |  |  |  | Fasting plasma |  | Lipid panel - Serum or Plasma --fasting |
| 2678 | fp-laktaat | mmol/l | mmol/l | 308301 | 33918 | 99% | name+unit+values | 0.01 | [0.5, 0.7, 0.8, 0.9, 1, 1.2, 1.4, 1.7, 2.3] | AF[0.5,2.2] AM[0.5,2.2] MF[0.5,2.2] MM[0.5,2.2] | N[241598];A[4579];L[13925];H[30092];HH[11] |  | fP-Laktaatti |  | Fasting plasma |  | Lactate [Moles/volume] in Serum or Plasma --fasting |
| 2679 | fp-laktaat |  |  | 1661 | 854 | 1% | name | 100 |  | AF[0.5,2.2] AM[0.5,2.2] | N[1248];A[20] | BELOW <1% | fP-Laktaatti |  | Fasting plasma |  | Lactate [Moles/volume] in Serum or Plasma --fasting |
| 2680 | fp-laktaatti | mmol/l | mmol/l | 2461 | 1401 | 100% | name+unit+values | 0 | [0.8, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2.1, 2.7] | AF[0.5,2.2] AM[0.5,2.2] MM[0.5,2.2] | A[449] |  |  |  | Fasting plasma |  | Lactate [Moles/volume] in Serum or Plasma --fasting |
| 2681 | fs-folaat | nmol/l | nmol/l | 222038 | 131118 | 93% | name+unit+values | 0.05 | [7.4, 9.6, 11.7, 14, 16.9, 20.8, 26.1, 33.5, 43.6] | AF[7,46] AM[7,42.4] MF[8,40] MM[8,40] | N[82438];A[13733];L[8108];H[777];HH[10] |  | fS-Folaatti |  | Fasting serum |  | Folate [Moles/volume] in Serum or Plasma --fasting |
| 2682 | fs-folaat |  |  | 16017 | 12769 | 7% | name | 100 |  | AF[8,] AM[8,42.4] MF[8,] MM[8,] | N[5944];A[1519];L[981];H[171] | ABOVE 64%, BELOW 12% | fS-Folaatti |  | Fasting serum |  | Folate [Moles/volume] in Serum or Plasma --fasting |
| 2683 | fs-folaatti | nmol/l | nmol/l | 12083 | 10199 | 91% | name+unit+values | 0 | [6.9, 8.9, 11, 13.4, 16.6, 21, 27.7, 36.8, 48.5] | AF[7,] AM[7,] | N[5521];A[911];L[426] |  |  |  | Fasting serum |  | Folate [Moles/volume] in Serum or Plasma --fasting |
| 2684 | fs-folaatti |  |  | 1244 | 1084 | 9% | name | 100 |  | AF[7,] AM[7,] | N[256];A[252] | ABOVE 60%, BELOW 20% |  |  | Fasting serum |  | Folate [Moles/volume] in Serum or Plasma --fasting |
| 2685 | li-laktaat | mmol/l | mmol/l | 4275 | 3525 | 92% | name+unit+values | 0.26 | [1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.2, 2.5, 3.3] | AF[0.6,2.7] AM[0.6,2.7] | N[295];A[503];H[16] |  | Li-Laktaatti |  | Cerebrospinal fluid |  | Lactate [Moles/volume] in Cerebral spinal fluid |
| 2686 | lipidipaketti |  |  | 672 | 574 | 100% | name | 100 |  |  | N[631] |  |  |  |  |  | Lipid panel - Serum or Plasma |
| 2687 | mb-laktaat | mmol/l | mmol/l | 2454 | 51 | 94% | name+unit | 0 |  |  |  |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Mixed venous blood |
| 2688 | metaboliapaketti |  |  | 2990 | 2400 | 100% | name | 100 |  |  |  |  |  |  |  |  | Metabolic panel - Serum or Plasma |
| 2689 | p-aktuaalinenbikarbonaatti | mmol/l | mmol/l | 1912 | 905 | 100% | name+unit+values | 0 | [21, 23, 25, 26, 27, 28, 29, 30, 33] |  |  |  |  |  | Plasma |  | Bicarbonate [Moles/volume] in Serum or Plasma |
| 2690 | p-hco3 | mmol/l | mmol/l | 303605 | 33439 | 100% | name+unit+values | 0.22 | [20, 22, 23, 24, 25, 26, 27, 28, 30] | AF[22,27] AM[22,27] MF[22,27] MM[22,27] | N[154018];A[16929] |  |  | Bikarbonaatti | Plasma |  | Bicarbonate [Moles/volume] in Serum or Plasma |
| 2691 | p-hco3 |  |  | 1402 | 949 | 0% | name+values | 57.7 | [20.2, 21.9, 23.4, 25, 25.8, 27, 28.4, 30.7, 34.2] | AF[22,27] AM[22,27] | N[38];A[355] |  |  | Bikarbonaatti | Plasma |  | Bicarbonate [Moles/volume] in Serum or Plasma |
| 2692 | p-laktaat | mmol/l | mmol/l | 21538 | 7392 | 99% | name+unit+values | 0 | [0.7, 0.9, 1, 1.1, 1.3, 1.5, 1.7, 2.1, 2.7] | AF[0.6,2.4] AM[0.6,2.4] MF[0.6,2.4] MM[0.6,2.4] | A[2165];L[120];H[1017] |  |  | Laktaatti; -Laktaatti | Plasma |  | Lactate [Moles/volume] in Serum or Plasma |
| 2693 | p-laktaatti | mmol/l | mmol/l | 18054 | 6560 | 100% | name+unit+values | 0 | [0.7, 0.9, 1, 1.1, 1.3, 1.5, 1.7, 2.1, 2.7] | AF[0.6,2.4] AM[0.6,2.4] MF[0.6,2.4] MM[0.6,2.4] | N[9440];A[1906];L[154];H[849] |  |  |  | Plasma |  | Lactate [Moles/volume] in Serum or Plasma |
| 2694 | p-uraat | mmol/l | mmol/l | 2952 | 1329 | 1% | name+unit+values | 0 | [244, 281, 311, 339, 363, 389, 418, 451, 503] | AF[155,400] AM[230,480] | N[1312];A[468];L[31];H[195] |  | P -Uraatti |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 2695 | p-uraat | umol/l | umol/l | 277115 | 96885 | 97% | name+unit+values | 0.01 | [227, 268, 300, 329, 358, 389, 423, 466, 529] | AF[155,400] AM[230,480] MF[120,330] MM[120,330] | N[51270];A[54357];L[3937];H[24435] |  | P -Uraatti |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 2696 | p-uraat |  |  | 4785 | 3083 | 2% | name | 100 |  | AF[155,400] AM[230,480] MF[120,330] MM[120,330] | N[101];A[860];L[134] | BELOW 10% | P -Uraatti |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 2697 | p-uraatti | umol/l | umol/l | 9913 | 6108 | 88% | name+unit+values | 0.03 | [232, 269, 298, 324, 351, 380, 411, 453, 512] | AF[155,400] AM[230,480] | N[881];A[2340];L[23];H[242] |  |  |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 2698 | p-uraatti |  |  | 1325 | 1139 | 12% | name+values | 49.43 | [229, 259, 288, 318, 343, 368, 398, 430, 495] | AF[155,400] AM[230,480] | N[522];A[143];H[16] |  |  |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 2699 | pf-laktaat | mmol/l | mmol/l | 996 | 774 | 92% | name+unit+values | 0.8 | [1.22, 1.5, 1.8, 2.2, 2.7, 3.3, 4.16, 5.5, 8.14] |  | N[25];A[332];H[33] |  |  | Laktaatti; -Laktaatti | Pleural fluid |  | Lactate [Moles/volume] in Pleural fluid |
| 2700 | s-b12-akt | pmol/l | pmol/l | 3424 | 1989 | 91% | name+unit+values | 0 | [63, 78, 92, 104, 118, 133, 148, 171, 210] | AF[50,] AM[50,] | A[129] |  |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 2701 | s-ca(akt) | mmol/l | mmol/l | 98737 | 23109 | 99% | name+unit+values | 0.52 | [1.11, 1.16, 1.18, 1.2, 1.22, 1.24, 1.25, 1.27, 1.31] | AF[1.2,1.35] AM[1.2,1.35] MF[1.2,1.35] MM[1.2,1.35] | N[621];A[37144] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 2702 | s-ca(akt) |  |  | 1035 | 762 | 1% | name | 100 |  | AF[1.2,1.35] AM[1.2,1.35] | A[22] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 2703 | s-ca-akt | mmol/l | mmol/l | 5289 | 2755 | 100% | name+unit+values | 0 | [1.17, 1.2, 1.21, 1.23, 1.24, 1.25, 1.26, 1.28, 1.32] | AF[1,1.5] AM[1,1.5] | A[54] |  |  |  | Serum |  | Calcium.ionized [Moles/volume] in Serum or Plasma |
| 2704 | s-uraat | umol/l | umol/l | 39564 | 25316 | 99% | name+unit+values | 0 | [237, 269, 293, 316, 340, 363, 390, 425, 474] | AF[155,400] AM[230,480] | N[9160];A[261];L[470];H[5551] |  | S -Uraatti |  | Serum |  | Urate [Moles/volume] in Serum or Plasma |
| 2705 | s-uraatti | umol/l | umol/l | 625 | 547 | 94% | name+unit+values | 0 | [233, 258, 279, 298, 318, 345, 368, 403, 449] | AF[155,400] AM[230,480] | N[536];A[89] |  |  |  | Serum |  | Urate [Moles/volume] in Serum or Plasma |
| 2706 | s-valpr | umol/l | umol/l | 38022 | 6715 | 96% | name+unit+values | 0.07 | [217, 280, 328, 368, 405, 443, 484, 530, 598] | AF[340,700] AM[350,700] MF[300,600] MM[300,600] | N[5830];A[8111];L[4056];H[894] |  | S -Valproaatti |  | Serum |  | Valproate [Moles/volume] in Serum or Plasma |
| 2707 | s-valpr |  |  | 1685 | 1223 | 4% | name | 100 |  | AF[300,700] AM[300,700] MM[300,600] | N[10];A[562];L[320] | BELOW 50% | S -Valproaatti |  | Serum |  | Valproate [Moles/volume] in Serum or Plasma |
| 2708 | s-valpr-v | umol/l | umol/l | 887 | 510 | 78% | name+unit+values | 0 | [26, 30, 35, 40, 45, 50, 57, 68, 86] | AF[30,60] AM[30,60] | N[294];A[135];L[149];H[121] |  | S -Valproaatti, vapaa |  | Serum | Free or unconjugated | Valproate.free [Moles/volume] in Serum or Plasma |
| 2709 | s-valproaatti | umol/l | umol/l | 758 | 316 | 97% | name+unit+values | 0 | [215, 292, 347, 390, 418, 456, 494, 543, 622] | AF[350,700] AM[350,700] | N[138];A[202];L[52];H[8] |  |  |  | Serum |  | Valproate [Moles/volume] in Serum or Plasma |
| 2710 | tarkastuspaketti1 |  |  | 1122 | 971 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2711 | tarkastuspaketti3 |  |  | 559 | 464 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2712 | tth-pakettia |  |  | 2221 | 2070 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2713 | uraatti | umol/l | umol/l | 5308 | 3142 | 100% | name+unit+values | 0 | [230, 266, 295, 322, 349, 379, 410, 452, 512] | AF[155,400] AM[230,480] | N[1488];A[954];L[71];H[340] |  |  |  |  |  | Urate [Moles/volume] in Serum or Plasma |
| 2714 | vb-aktuaalibikarbonaatti | mmol/l | mmol/l | 2275 | 849 | 89% | name+unit+values | 0 | [17, 20, 22, 24, 25, 26, 27, 29, 31] | AF[22,29] AM[22,29] MF[22,29] MM[22,29] | N[598];A[559];L[222];H[189] |  |  |  | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 2715 | vb-hco3 | mmol/l | mmol/l | 1209 | 334 | 89% | name+unit+values | 0 | [20.5, 22, 23, 24, 24.9, 25.6, 26.8, 28, 30] | AF[24,28] AM[23,28] | N[56];A[223];L[16];H[7] |  |  | Bikarbonaatti | Venous blood |  | Bicarbonate [Moles/volume] in Venous blood |
| 2716 | vb-laktaat | mmol/l | mmol/l | 17600 | 6205 | 96% | name+unit+values | 0.07 | [0.8, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2.1, 2.8] | AF[0.5,2.2] AM[0.5,2.2] MF[0.5,2.2] MM[0.5,2.2] | A[3058] |  |  | Laktaatti; -Laktaatti | Venous blood |  | Lactate [Moles/volume] in Venous blood |
| 2717 | vb-laktaat |  |  | 703 | 598 | 4% | name+values | 83.21 | [0.8, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2, 2.4] | AF[0.5,2.2] AM[0.5,2.2] | A[17] |  |  | Laktaatti; -Laktaatti | Venous blood |  | Lactate [Moles/volume] in Venous blood |
| 2718 | vb-standardibikarbonaatti | mmol/l | mmol/l | 21042 | 7694 | 100% | name+unit+values | 0 | [20.1, 22, 23.1, 24, 24.8, 25.4, 26.1, 27.1, 28.9] | AF[24,28] AM[24,28] MF[24,28] MM[24,28] | N[5516];A[7630];L[2045];H[916];HH[10] |  |  |  | Venous blood |  | Standard bicarbonate [Moles/volume] in Venous blood |
| 2719 | vb-verikaasupaketti |  |  | 1512 | 776 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Blood gas panel - Venous blood |
| 2720 | vp-laktaat | mmol/l | mmol/l | 10893 | 4607 | 98% | name+unit+values | 0 | [0.9, 1.1, 1.2, 1.3, 1.5, 1.7, 1.9, 2.3, 2.9] | AF[0.5,2.2] AM[0.5,2.2] MF[0.5,2.2] MM[0.5,2.2] | A[2203] |  |  | Laktaatti; -Laktaatti |  |  | Lactate [Moles/volume] in Venous plasma |

