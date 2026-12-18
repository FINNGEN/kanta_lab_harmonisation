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
Here is group 1057.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,139,390 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,110,520 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,073,020 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 28,650 |
| 3000690 | Aldosterone [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 1.000 | 0 |
| 3001788 | Aldosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 3,460 |
| 3003171 | Aldosterone [Moles/volume] in Serum or Plasma --upright | LOINC | TRUE | pmol/L | 1.000 | 0 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 394,272,380 |
| 3041918 | Cholesterol [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 1.000 | 14,550 |
| 3025577 | Chromium [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 8,720 |
| 3012920 | Ethanol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 8,811,250 |
| 3020191 | Ethanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 167,900 |
| 3008402 | Methanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 1.000 | 394,980,000 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,729,720 |
| 3015616 | Isopropanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3005082 | Progesterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 47,990 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 67,010 |
| 3045284 | traMADol [Presence] in Urine | LOINC | TRUE |  | 1.000 | 23,580 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3020710 | Acetone [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 7,400 |
| 3035256 | Chromium [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3035055 | Methadone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 59,900 |
| 3039744 | RNA polymerase III Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 8,890 |
| 3042837 | Troponin T.cardiac [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 218,840 |
| 36032269 | Testosterone Free [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | pmol/L | 0.983 | 3,660 |
| 3018301 | Testosterone Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.975 | 32,580 |
| 3014339 | Estrone (E1) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.971 | 0 |
| 40766061 | RNA polymerase III Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 4,040 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3019985 | Aldosterone [Moles/volume] in 24 hour Urine | LOINC | TRUE | pmol/L | 0.962 | 0 |
| 42868678 | Cholesterol non HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.962 | 483,670 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 3040905 | Dermatophagoides sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.956 | 6,820 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.955 | 1,125,480 |
| 3000831 | Aldosterone [Mass/volume] in Serum or Plasma --upright | LOINC | TRUE | ng/L | 0.954 | 5,470 |
| 3044583 | Methadone.R [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.953 | 0 |
| 3004280 | Aldosterone [Moles/volume] in Serum or Plasma --supine | LOINC | TRUE | pmol/L | 0.950 | 0 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.948 | 11,465,700 |
| 42868677 | Cholesterol in VLDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.947 | 0 |
| 3014230 | Methadone [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.946 | 0 |
| 36305035 | RNA polymerase III Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 3048733 | Chromium [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.943 | 0 |
| 3012002 | Dermatophagoides microceras IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 0 |
| 3020189 | Cholesterol in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.939 | 9,530 |
| 3052931 | Troponin T.cardiac [Presence] in Blood | LOINC | TRUE |  | 0.937 | 0 |
| 3051382 | Methadone+Metabolite [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.937 | 9,520 |
| 3033364 | Cholesterol [Mass/volume] in Pleural fluid | LOINC | TRUE | mg/L | 0.936 | 21,530 |
| 1175998 | Cholesterol in LDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.934 | 0 |
| 3011337 | Aldosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.934 | 319,330 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 1175889 | Cholesterol in LDL 1 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.931 | 0 |
| 647718 | RNA polymerase III Ab [Measurement] in Serum | LOINC | FALSE |  | 0.931 | 0 |
| 3019677 | Aldosterone [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.930 | 19,790 |
| 3005561 | Cholesterol in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.930 | 0 |
| 3013542 | traMADol [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.930 | 223,770 |
| 3009710 | Isopropanol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.928 | 22,650 |
| 1175571 | Cholesterol in LDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.928 | 0 |
| 3019531 | Acetone [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 27,080 |
| 3009272 | traMADol [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.925 | 728,920 |
| 1175617 | Cholesterol in LDL 5 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.925 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3010884 | Ethanol [Mass/volume] in Serum or Plasma by Gas chromatography | LOINC | TRUE | mg/L | 0.924 | 154,780 |
| 3018173 | Methanol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.924 | 15,100 |
| 21492326 | RNA polymerase III IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.923 | 6,120 |
| 3966536 | Testosterone Free [Mass/volume] in Serum or Plasma by Calculation | LOINC | TRUE | ng/L | 0.922 | 0 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.922 | 0 |
| 3015116 | Methadone [Presence] in Specimen | LOINC | TRUE |  | 0.922 | 253,490 |
| 36304353 | Dermatophagoides pteronyssinus recombinant (rDer p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 0 |
| 649415 | Methadone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.921 | 0 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 36031188 | Dermatophagoides pteronyssinus recombinant (rDer p) 23 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.920 | 0 |
| 1260020 | traMADol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.920 | 0 |
| 3028437 | Cholesterol in LDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.919 | 124,476,490 |
| 42529227 | Progesterone [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.919 | 0 |
| 1175794 | Cholesterol in LDL 7 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.919 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.918 | 562,590 |
| 3027114 | Cholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 125,403,880 |
| 3023640 | Estrone (E1) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.916 | 244,410 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.915 | 9,094,230 |
| 3005962 | Chromium [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.914 | 0 |
| 3038920 | Triglyceride in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.914 | 1,410 |
| 645949 | Ethanol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.914 | 0 |
| 3007352 | Cholesterol in VLDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 4,535,580 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.913 | 38,655,570 |
| 3007171 | Chromium [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.913 | 0 |
| 21494265 | Dermatophagoides pteronyssinus native (nDer p) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.913 | 0 |
| 3052633 | Methadone.R [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.911 | 0 |
| 1175225 | Cholesterol in LDL 6 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.911 | 0 |
| 42529563 | Testosterone [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.910 | 0 |
| 42870529 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by Direct assay | LOINC | TRUE | mmol/L | 0.909 | 316,650 |
| 40758648 | Testosterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 3007070 | Cholesterol in HDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.907 | 120,196,300 |
| 3027144 | Progesterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.905 | 1,865,960 |
| 3052251 | Progesterone [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 36305957 | RNA polymerase III RP11 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.905 | 2,600 |
| 40759253 | Cholesterol in HDL 2a [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.904 | 1,620 |
| 3037013 | Methadone [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | ug/L | 0.903 | 15,440 |
| 40768809 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.902 | 155,520 |
| 44787075 | Cholestanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.902 | 0 |
| 3008893 | Testosterone [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.901 | 6,572,560 |
| 36304876 | RNA polymerase III RP155 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.901 | 2,600 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 3005294 | Aldosterone [Mass/volume] in Serum or Plasma --supine | LOINC | TRUE | ng/L | 0.899 | 2,930 |
| 42868681 | Estrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.899 | 0 |
| 40757504 | Cholesterol.non-esterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 0 |
| 3035526 | Acetoacetate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.897 | 17,930 |
| 3016049 | Testosterone Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.897 | 3,283,860 |
| 43533877 | Aldosterone-18-glucuronide [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.897 | 0 |
| 3040481 | Chromium [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.895 | 0 |
| 3026725 | Estradiol (E2) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.895 | 50,210 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3007225 | Aldosterone free [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.895 | 0 |
| 40759254 | Cholesterol in HDL 2b [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.894 | 0 |
| 40766060 | RNA polymerase III Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.894 | 0 |
| 3024457 | Aldosterone [Mass/volume] in 24 hour Urine | LOINC | TRUE | ng/L | 0.893 | 1,820 |
| 3008269 | Chromium [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.893 | 13,290 |
| 44817191 | Cholesterol sulfate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.893 | 0 |
| 3033517 | Chromium [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.892 | 3,170,000 |
| 3013830 | Methadone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.892 | 770,660 |
| 3004541 | Aldosterone [Moles/volume] in Urine | LOINC | TRUE | pmol/L | 0.892 | 0 |
| 21493230 | Methadone [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.892 | 0 |
| 21491001 | Cholesterol [Moles/volume] in Pericardial fluid | LOINC | TRUE | mmol/L | 0.891 | 0 |
| 3038571 | Testosterone.free+weakly bound [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.890 | 0 |
| 645740 | traMADol [Measurement] in Urine | LOINC | FALSE |  | 0.890 | 0 |
| 3011419 | Ethanolamine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.889 | 30,200 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 529,850 |
| 3015548 | Cholesterol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.888 | 17,040 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.888 | 6,720,790 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.887 | 6,580,830 |
| 3036030 | Mite dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.887 | 0 |
| 3027536 | Estrone sulfate [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.887 | 5,430 |
| 40758600 | Aldosterone [Moles/volume] in Serum or Plasma --1 hour post dose corticotropin | LOINC | TRUE | pmol/L | 0.887 | 0 |
| 3016585 | Aldosterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.885 | 8,420 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 3052261 | Cholesterol in VLDL 3 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.885 | 77,770 |
| 3044491 | Cholesterol non HDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.885 | 60,248,620 |
| 3053018 | Methadone [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.884 | 10,190 |
| 3034832 | Methadone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 114,070 |
| 648209 | Aldosterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 40757502 | Cholesterol [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.883 | 0 |
| 3015953 | Ethanolamine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.883 | 21,600 |
| 3033031 | Aldosterone [Moles/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | pmol/L | 0.880 | 0 |
| 645624 | Troponin T.cardiac [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.879 | 0 |
| 3026400 | Ethanol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.879 | 50,870 |
| 21492215 | traMADol [Presence] in Blood by Confirmatory method | LOINC | TRUE |  | 0.879 | 2,480 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 143,900 |
| 645164 | Isopropanol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.878 | 0 |
| 3012631 | Estriol (E3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.878 | 0 |
| 3016306 | Chromium [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.878 | 0 |
| 1617651 | Dermatophagoides pteronyssinus recombinant (rDer p) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.878 | 0 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.878 | 15,852,820 |
| 37168954 | Ethanol mass concentration in serum | SNOMED | TRUE |  | 0.877 | 0 |
| 646946 | Methanol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.877 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 37169094 | Chromium molar concentration in urine | SNOMED | TRUE |  | 0.877 | 0 |
| 3027641 | Methadone [Presence] in Stool | LOINC | TRUE |  | 0.876 | 0 |
| 3048229 | Cholesterol in VLDL [Mass/volume] in Serum or Plasma ultracentrifugate | LOINC | TRUE | mg/L | 0.875 | 0 |
| 646956 | Acetone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.875 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3001626 | Ethanol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.875 | 19,090 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.873 | 34,820 |
| 3002050 | Chromium [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.873 | 0 |
| 46235895 | Troponin I.cardiac [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.873 | 0 |
| 3000157 | Propranolol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.872 | 0 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.872 | 544,310 |
| 3050025 | Chromium [Moles/volume] in Body fluid | LOINC | TRUE | nmol/L | 0.872 | 0 |
| 3036664 | Testosterone Free [Moles/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | pmol/L | 0.872 | 7,350 |
| 43533876 | Aldosterone-18-glucuronide [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.871 | 0 |
| 3030792 | Cholesterol in HDL [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.871 | 0 |
| 3008938 | Methanol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.871 | 23,120 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 554,860 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3041537 | Cholesterol [Moles/volume] in Synovial fluid | LOINC | TRUE | mmol/L | 0.869 | 0 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.869 | 232,970 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 21492216 | traMADol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.868 | 21,860 |
| 3008692 | Estrone (E1) [Moles/volume] in Urine | LOINC | TRUE | pmol/L | 0.868 | 0 |
| 648045 | Methadone [Measurement] in Urine | LOINC | FALSE |  | 0.867 | 0 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.867 | 64,470 |
| 648106 | Testosterone Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.867 | 0 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.867 | 0 |
| 46234794 | Acetone [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 3046816 | Methadone [Presence] in Meconium | LOINC | TRUE |  | 0.865 | 8,470 |
| 42868714 | Testosterone Free [Moles/volume] in Serum or Plasma by Detection limit <= 3.47 pmol/L | LOINC | TRUE | pmol/L | 0.864 | 0 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.864 | 0 |
| 3009623 | Estrone (E1).unconjugated [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.864 | 0 |
| 645942 | Chromium [Measurement] in Urine | LOINC | FALSE |  | 0.863 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3030162 | Aldosterone [Moles/volume] in Serum or Plasma --pre or post XXX challenge | LOINC | TRUE | pmol/L | 0.862 | 0 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.862 | 487,640 |
| 3023530 | 17-Hydroxyprogesterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.862 | 3,310 |
| 3030011 | Isopropanol [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.861 | 0 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3017500 | Isopropanol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3034662 | Methadone+Metabolite [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.860 | 7,670 |
| 36303286 | RNA polymerase III Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.859 | 0 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.858 | 118,510 |
| 645536 | Testosterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.858 | 0 |
| 3019273 | Chromium [Mass/volume] in Specimen | LOINC | TRUE | mg/L | 0.858 | 0 |
| 3002322 | Acetone [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.857 | 0 |
| 3037781 | Chromium [Mass/volume] in Water | LOINC | TRUE | /10*6 | 0.856 | 0 |
| 3035161 | Testosterone [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.855 | 0 |
| 40762331 | Testosterone [Moles/volume] in Body fluid | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 3029311 | Acetone [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.855 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 1001608 | traMADol [Presence] in Meconium by Screen method | LOINC | TRUE |  | 0.853 | 2,330 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 3003581 | Estrone (E1).bioavailable [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.851 | 0 |
| 42870622 | 2-Methylacetoacetate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.851 | 0 |
| 3029348 | Methyl ethyl ketone [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.851 | 0 |
| 3013534 | RNA polymerase I+II+III Ab [Presence] in Serum | LOINC | TRUE |  | 0.850 | 1,040 |
| 3040682 | Aldosterone [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.850 | 0 |
| 3022859 | Acetone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.849 | 169,680 |
| 3034213 | Progesterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | g/L | 0.849 | 0 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.849 | 4,788,950 |
| 3009803 | traMADol [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.849 | 630,690 |
| 44786767 | traMADol [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.849 | 44,600 |
| 3000321 | Chromium [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.848 | 0 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3030028 | Progesterone [Moles/volume] in Serum or Plasma --1st specimen post XXX challenge | LOINC | TRUE | nmol/L | 0.848 | 0 |
| 3001888 | Ethyl acetate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.848 | 0 |
| 645424 | Progesterone [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.848 | 0 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.848 | 252,300 |
| 3018349 | Isopropanol [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3011570 | Cholesterol [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.847 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.847 | 544,340 |
| 3039094 | Chromium [Mass/volume] in Air | LOINC | TRUE | ng/L | 0.847 | 0 |
| 40761929 | Testosterone [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.846 | 0 |
| 3016106 | Ethanol [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 26,390 |
| 3017085 | Methionine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.845 | 30,640 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.845 | 78,560 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.844 | 2,453,870 |
| 37168981 | Ethanol mass concentration in plasma | SNOMED | TRUE |  | 0.843 | 0 |
| 3010774 | Pregnenolone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.842 | 0 |
| 37173398 | Aldosterone mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.842 | 0 |
| 3017633 | Methanol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.842 | 8,430 |
| 3036203 | Isopropanol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.842 | 6,080 |
| 42529226 | Progesterone [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.841 | 15,450 |
| 3052202 | Cholesterol non HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.841 | 882,520 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.841 | 534,400 |
| 44816751 | Ethanol [Mass/volume] in Blood Estimated from serum or plasma level | LOINC | TRUE | mg/L | 0.840 | 10,740 |
| 646173 | Estrone (E1) [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.840 | 0 |
| 3006619 | Chromium [Mass/volume] in Saliva (oral fluid) | LOINC | TRUE | ug/L | 0.839 | 0 |
| 1092223 | Testosterone [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ng/L | 0.839 | 0 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.838 | 350,670 |
| 3002869 | Propylene glycol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.838 | 0 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.834 | 1,267,800 |
| 3052052 | Ethanol+Methanol+Isopropyl alcohol+Acetone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 647353 | Troponin I.cardiac [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.829 | 0 |
| 36304662 | Troponin T.cardiac [Interpretation] in Serum or Plasma Qualitative by High sensitivity method | LOINC | TRUE |  | 0.825 | 303,020 |
| 44787076 | Cholestanol/Cholesterol in Serum or Plasma | LOINC | TRUE | % | 0.822 | 0 |
| 40757500 | Chloride [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.821 | 6,590 |
| 3002651 | Cholesterol [Mass/volume] in Peritoneal fluid | LOINC | TRUE | mg/L | 0.816 | 5,080 |
| 37170198 | Calculated free testosterone molar concentration in serum | SNOMED | TRUE |  | 0.814 | 0 |
| 3000670 | Propranolol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.813 | 0 |
| 645821 | Cholesterol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.812 | 0 |
| 40760031 | Cholesterol [Mass/volume] in Pericardial fluid | LOINC | TRUE | mg/L | 0.810 | 0 |
| 3015966 | Propanol [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.802 | 0 |
| 40758959 | Cholesterol/Phospholipid [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.798 | 0 |
| 3037598 | Cholesterol esters/Cholesterol.total in Serum or Plasma | LOINC | TRUE | % | 0.792 | 0 |
| 3024723 | Cholesterol/Triglyceride [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.791 | 401,380 |
| 43533953 | Propanol [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.789 | 0 |
| 44787078 | Cholesterol.non-esterified/Cholesterol.total in Serum or Plasma by Gas chromatography | LOINC | TRUE | % | 0.788 | 0 |
| 3011163 | Cholesterol.total/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.779 | 75,064,970 |
| 3008254 | Cholesterol esters [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.778 | 0 |
| 3016087 | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.774 | 1,334,960 |
| 3028195 | Cholesterol.non-esterified [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.772 | 0 |
| 3013104 | Cholesterol.total/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.768 | 9,710 |
| 3049873 | Cholesterol [Mass/volume] in Serum or Plasma ultracentrifugate | LOINC | TRUE | mg/L | 0.766 | 0 |
| 3010132 | Cholesterol in LDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.757 | 111,830 |
| 40759010 | 3-Hydroxyanthranilate [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.740 | 0 |
| 3013643 | Uroporphyrin [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.718 | 0 |
| 3031588 | 3-Methoxy-4-Hydroxyphenylglycol [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.716 | 0 |
| 3017374 | Hydroxyproline [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.714 | 0 |
| 3026316 | Pyrroles [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.712 | 2,070 |
| 1616619 | Hexacarboxylporphyrins [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.711 | 0 |
| 43055059 | 4-Hydroxyphenylpyruvate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.708 | 0 |
| 3045522 | Heptacarboxylporphyrin [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.708 | 0 |
| 3024702 | Uroporphyrin 1 isomer [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.706 | 0 |
| 3032707 | 5-Hydroxytryptophan [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.705 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2559 | b-hkrhoi |  |  | 155 | 130 | 90% | name+values | 0 | [0.3, 0.32, 0.36, 0.38, 0.4, 0.42, 0.44, 0.46, 0.49] |  | A[65] |  |  |  | Blood |  | Hematocrit [Volume Fraction] of Blood |
| 2560 | b-kromi | ug/l | ug/l | 323 | 270 | 78% | name+unit+values | 0 | [0.7, 1, 1.3, 1.4, 1.7, 2.1, 2.6, 3.6, 5.3] |  | N[36];A[251] |  |  |  | Blood |  | Chromium [Mass/volume] in Blood |
| 2561 | d.pteronys | u/ml | u/ml | 111 | 108 | 15% | name+unit+values | 0 | [0.39, 0.47, 0.56, 0.66, 0.91, 1.2, 1.7, 2.64, 5.69] |  | A[101] |  |  |  |  |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 2562 | d.pteronys |  |  | 603 | 574 | 82% | name+values | 80.43 | [0.35, 0.48, 0.54, 0.82, 1.2, 1.79, 2.77, 4.21, 11.1] | AF[,0.35] AM[,0.35] | N[10];A[104] | BELOW 80% |  |  |  |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 2563 | du-aldos | nmol | nmol | 1171 | 1019 | 81% | name+unit+values | 1.2 | [10.3, 16, 20, 25, 31, 37, 43, 54, 75] | AF[2.1,40] AM[,40] | N[155];A[263];H[116] |  | dU-Aldosteroni |  | 24-hour urine |  | Aldosterone [Moles/time] in 24 hour Urine |
| 2564 | du-aldos |  |  | 197 | 179 | 14% | name+values | 50.25 | [8, 16, 20, 25, 30, 35, 49, 71, 89] | AF[,40] AM[,40] | N[21];A[29];H[13] | BELOW 23% | dU-Aldosteroni |  | 24-hour urine |  | Aldosterone [Moles/time] in 24 hour Urine |
| 2565 | fp-kolesteroli | mmol/l | mmol/l | 22402 | 14626 | 99% | name+unit+values | 0 | [2.9, 3.3, 3.6, 3.9, 4.2, 4.5, 4.9, 5.3, 5.9] | AF[,5] AM[,5] MF[,5] MM[,5] | N[1814];A[6122];H[46] |  |  |  | Fasting plasma |  | Cholesterol [Moles/volume] in Serum or Plasma --fasting |
| 2566 | fp-kolesteroli |  |  | 324 | 222 | 1% | name | 94.14 |  | AF[,5] AM[,5] |  |  |  |  | Fasting plasma |  | Cholesterol [Moles/volume] in Serum or Plasma --fasting |
| 2567 | fp-non-hdl | mmol/l | mmol/l | 7128 | 6499 | 94% | name+unit+values | 0.01 | [1.6, 1.9, 2.1, 2.4, 2.6, 2.9, 3.2, 3.6, 4.1] | AF[,3.8] AM[,3.8] MF[,3.8] MM[,3.8] | N[5382];A[555];H[598] |  | fP-non-HDL-kolesteroli |  | Fasting plasma |  | Cholesterol.non HDL [Moles/volume] in Serum or Plasma --fasting |
| 2568 | fp-non-hdl |  |  | 438 | 428 | 6% | name+values | 3.42 | [1.8, 2.1, 2.4, 2.7, 2.9, 3.1, 3.5, 3.8, 4.3] | AF[,3.8] AM[,3.8] | N[333];H[89] |  | fP-non-HDL-kolesteroli |  | Fasting plasma |  | Cholesterol.non HDL [Moles/volume] in Serum or Plasma --fasting |
| 2569 | fs-non-hdl | % | % | 563 | 547 | 28% | name+unit+values | 0 | [22, 26, 28, 30, 33, 35, 38, 41, 46] |  | N[563] |  | fS-non-HDL-kolesteroli |  | Fasting serum |  | Cholesterol.non HDL/Cholesterol.total in Serum or Plasma --fasting |
| 2570 | fs-non-hdl | mmol/l | mmol/l | 1032 | 975 | 50% | name+unit+values | 0 | [2, 2.4, 2.7, 3, 3.2, 3.5, 3.8, 4.1, 4.6] | AF[,3.8] AM[,3.8] | N[579];A[40];H[97] |  | fS-non-HDL-kolesteroli |  | Fasting serum |  | Cholesterol.non HDL [Moles/volume] in Serum or Plasma --fasting |
| 2571 | fs-non-hdl |  |  | 450 | 444 | 22% | name | 96.22 |  |  | N[14] |  | fS-non-HDL-kolesteroli |  | Fasting serum |  | Cholesterol.non HDL [Moles/volume] in Serum or Plasma --fasting |
| 2572 | fs-non-hdl-kolesteroli | mmol/l | mmol/l | 432 | 383 | 77% | name+unit+values | 0 | [2.3, 2.6, 2.9, 3.1, 3.4, 3.7, 3.9, 4.4, 4.9] |  |  |  |  |  | Fasting serum |  | Cholesterol.non HDL [Moles/volume] in Serum or Plasma --fasting |
| 2573 | fs-non-hdl-kolesteroli |  |  | 132 | 125 | 23% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Cholesterol.non HDL [Moles/volume] in Serum or Plasma --fasting |
| 2574 | ikäryhmä | mmol/l | mmol/l | 154 | 52 | 40% | name+unit | 0 |  |  | H[40] |  |  |  |  |  |  |
| 2575 | kolesteroli | mmol/l | mmol/l | 28078 | 21007 | 99% | name+unit+values | 0 | [3, 3.4, 3.7, 4, 4.3, 4.6, 5, 5.4, 5.9] | AF[,5] AM[,5] | N[8695];A[2564];H[3591] |  |  |  |  |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 2576 | kolesteroli |  |  | 205 | 199 | 1% | name | 96.59 |  |  |  |  |  |  |  |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 2577 | metadoni |  |  | 104 | 53 | 100% | name | 100 |  |  |  | NEG 73% |  |  |  |  | Methadone [Presence] in Urine |
| 2578 | non-hdl-kolesteroli | mmol/l | mmol/l | 4043 | 3496 | 91% | name+unit+values | 0 | [2, 2.3, 2.6, 2.9, 3.2, 3.5, 3.7, 4.1, 4.6] |  | N[49];A[8] |  |  |  |  |  | Cholesterol.non HDL [Moles/volume] in Serum or Plasma |
| 2579 | non-hdl-kolesteroli |  |  | 402 | 378 | 9% | name | 100 |  |  |  |  |  |  |  |  | Cholesterol.non HDL [Moles/volume] in Serum or Plasma |
| 2580 | p-asetoni | mmol/l | mmol/l | 172 | 127 | 36% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1.1, 1.7, 3.4] |  | A[49] |  |  | Asetoni | Plasma |  | Acetone [Moles/volume] in Serum or Plasma |
| 2581 | p-asetoni |  |  | 308 | 255 | 64% | name | 100 |  |  |  | BELOW 10% |  | Asetoni | Plasma |  | Acetone [Moles/volume] in Serum or Plasma |
| 2582 | p-clhoi | mmol/l | mmol/l | 161 | 125 | 100% | name+unit+values | 0 | [97, 99, 101, 102, 103, 105, 106, 107, 108] |  | A[17] |  |  |  | Plasma |  | Chloride [Moles/volume] in Serum or Plasma |
| 2583 | p-etanoli | promille | promille | 213 | 158 | 49% | name+unit+values | 0 | [0.23, 0.91, 1.6, 2, 2.3, 2.7, 2.9, 3.4, 3.8] |  | A[37] |  |  |  | Plasma |  | Ethanol [Mass/volume] in Serum or Plasma |
| 2584 | p-etanoli |  |  | 209 | 186 | 48% | name | 100 |  |  | A[17] | BELOW 78% |  |  | Plasma |  | Ethanol [Mass/volume] in Serum or Plasma |
| 2585 | p-etoh | mmol/l | mmol/l | 1073 | 821 | 10% | name+unit+values | 25.82 | [18.8, 31, 39.7, 47.3, 52, 58.4, 65, 74.8, 88.7] |  | A[153] |  | P -Etanoli |  | Plasma |  | Ethanol [Moles/volume] in Serum or Plasma |
| 2586 | p-etoh | promille | promille | 4635 | 2768 | 45% | name+unit+values | 0.45 | [0, 0, 0, 0.63, 1.57, 2.1, 2.6, 3, 3.7] |  | N[559];A[651];H[105] |  | P -Etanoli |  | Plasma |  | Ethanol [Mass/volume] in Serum or Plasma |
| 2587 | p-etoh | promillea | promillea | 196 | 152 | 2% | name+unit+values | 0 | [1, 1.4, 1.8, 2.1, 2.4, 2.6, 3, 3.5, 4] |  |  |  | P -Etanoli |  | Plasma |  | Ethanol [Mass/volume] in Serum or Plasma |
| 2588 | p-etoh |  |  | 4309 | 3508 | 42% | name | 99.61 |  | AM[,0.11] | N[477];A[97];H[97] | BELOW 87% | P -Etanoli |  | Plasma |  | Ethanol [Mass/volume] in Serum or Plasma |
| 2589 | p-ipro | mmol/l | mmol/l | 297 | 228 | 49% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | A[22] |  |  | Isopropanoli | Plasma |  | Isopropanol [Moles/volume] in Serum or Plasma |
| 2590 | p-ipro |  |  | 309 | 250 | 51% | name | 100 |  |  |  | BELOW 2% |  | Isopropanoli | Plasma |  | Isopropanol [Moles/volume] in Serum or Plasma |
| 2591 | p-khoi |  |  | 242 | 195 | 84% | name+values | 0 | [3.4, 3.6, 3.7, 3.9, 4, 4.1, 4.3, 4.5, 4.7] |  | A[28] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 2592 | p-kolesteroli-ldl | mmol/l | mmol/l | 136 | 102 | 100% | name+unit+values | 0 | [1.3, 1.6, 1.7, 2, 2.2, 2.4, 2.8, 3.2, 3.8] | AF[,3] AM[,3] | N[99];A[37] |  |  |  | Plasma |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma |
| 2593 | p-meoh | mmol/l | mmol/l | 332 | 256 | 49% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[20] |  | P -Metanoli |  | Plasma |  | Methanol [Moles/volume] in Serum or Plasma |
| 2594 | p-meoh |  |  | 347 | 281 | 51% | name | 100 |  |  |  | BELOW 12% | P -Metanoli |  | Plasma |  | Methanol [Moles/volume] in Serum or Plasma |
| 2595 | p-nahoi | mmol/l | mmol/l | 289 | 235 | 100% | name+unit+values | 0 | [132, 134, 135, 137, 139, 140, 141, 142, 144] |  | A[121] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 2596 | p-non-hdl | mmol/l | mmol/l | 24011 | 21442 | 98% | name+unit+values | 0 | [1.7, 1.9, 2.2, 2.5, 2.7, 3, 3.3, 3.7, 4.2] | AF[,3.8] AM[,3.8] MF[,3.8] MM[,3.8] | N[18442];A[703];H[3602] |  | P -non-HDL-kolesteroli |  | Plasma |  | Cholesterol.non HDL [Moles/volume] in Serum or Plasma |
| 2597 | p-non-hdl |  |  | 393 | 380 | 2% | name | 100 |  |  |  |  | P -non-HDL-kolesteroli |  | Plasma |  | Cholesterol.non HDL [Moles/volume] in Serum or Plasma |
| 2598 | p-proh |  |  | 243 | 186 | 100% | name | 100 |  |  |  |  |  | Propanoli | Plasma |  | Propanol [Moles/volume] in Serum or Plasma |
| 2599 | p-tnt-hoi |  |  | 157 | 93 | 89% | name | 94.27 |  |  |  | BELOW 92% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 2600 | p-tnthoi |  |  | 202 | 174 | 95% | name | 100 |  |  |  | NEG 50%, BELOW 45% |  |  | Plasma |  | Troponin T.cardiac [Presence] in Serum or Plasma |
| 2601 | pf-kol | mmol/l | mmol/l | 674 | 545 | 63% | name+unit+values | 0 | [0.67, 0.95, 1.1, 1.3, 1.5, 1.8, 2, 2.3, 2.8] |  | H[22] |  | Pf-Kolesteroli |  | Pleural fluid |  | Cholesterol [Moles/volume] in Pleural fluid |
| 2602 | pf-kol |  |  | 390 | 349 | 37% | name | 98.46 |  |  |  | BELOW 2% | Pf-Kolesteroli |  | Pleural fluid |  | Cholesterol [Moles/volume] in Pleural fluid |
| 2603 | s-aldos-p | pmol/l | pmol/l | 824 | 707 | 71% | name+unit+values | 0 | [78, 113, 152, 192, 235, 291, 365, 472, 643] | AF[,520] AM[,520] | N[7];A[126];H[14] |  | S -Aldosteroni, pysty |  | Serum | Upright (standing) | Aldosterone [Moles/volume] in Serum or Plasma --upright |
| 2604 | s-aldos-p |  |  | 329 | 271 | 29% | name+values | 21.88 | [81, 123, 173, 225, 283, 335, 403, 554, 806] | AF[,520] AM[,520] | A[30];H[23] | BELOW 21% | S -Aldosteroni, pysty |  | Serum | Upright (standing) | Aldosterone [Moles/volume] in Serum or Plasma --upright |
| 2605 | s-aldosteroni | pmol/l | pmol/l | 153 | 137 | 69% | name+unit+values | 0 | [95, 134, 172, 208, 250, 288, 376, 464, 602] | AF[0,520] AM[,520] | N[30];A[12] |  |  |  | Serum |  | Aldosterone [Moles/volume] in Serum or Plasma |
| 2606 | s-asetoni |  |  | 429 | 302 | 90% | name | 100 |  |  | N[138] | BELOW 98% | S -Asetoni |  | Serum |  | Acetone [Moles/volume] in Serum or Plasma |
| 2607 | s-e1 | pmol/l | pmol/l | 125 | 111 | 80% | name+unit+values | 0 | [70, 112, 137, 181, 225, 281, 351, 433, 625] |  | N[17];A[14] |  | S -Estroni |  | Serum |  | Estrone [Moles/volume] in Serum or Plasma |
| 2608 | s-hdl-kolesteroli | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.9, 2.1] | AF[1.2,] AM[1,] | N[225];L[42] |  |  |  | Serum |  | Cholesterol in HDL [Moles/volume] in Serum or Plasma |
| 2609 | s-kol | mmol/l | mmol/l | 54860 | 42194 | 99% | name+unit+values | 0 | [3.5, 3.9, 4.2, 4.5, 4.8, 5, 5.3, 5.7, 6.1] | AF[,5] AM[,5] | N[31049];A[341];H[22247] |  | S -Kolesteroli |  | Serum |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 2610 | s-kol |  |  | 460 | 400 | 1% | name | 91.52 |  | AF[0,5] AM[0,5] | H[40] |  | S -Kolesteroli |  | Serum |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 2611 | s-kolesterolitasapaino |  |  | 267 | 245 | 100% | name+values | 0 | [50, 60, 65, 70, 76, 80, 83, 87, 92] |  |  |  |  |  | Serum |  | Cholesterol balance in Serum or Plasma |
| 2612 | s-ldl-kolesteroli | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [1.9, 2.1, 2.4, 2.6, 2.8, 3, 3.2, 3.5, 3.8] | AF[,3] AM[,3] | N[159];H[108] |  |  |  | Serum |  | Cholesterol in LDL [Moles/volume] in Serum or Plasma |
| 2613 | s-metad | mg/l | mg/l | 215 | 82 | 69% | name+unit+values | 0 | [0.13, 0.16, 0.18, 0.21, 0.25, 0.28, 0.32, 0.37, 0.46] |  | N[29] |  | S -Metadoni |  | Serum |  | Methadone [Mass/volume] in Serum or Plasma |
| 2614 | s-ngkokonaiskolesteroli | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [3.8, 4.1, 4.5, 4.7, 4.9, 5.2, 5.4, 5.7, 6.3] | AF[,5] AM[,5] | N[147];H[120] |  |  |  | Serum |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 2615 | s-nproh |  |  | 420 | 281 | 100% | name | 100 |  |  | N[152] |  |  | Propanoli-N | Serum |  | 1-Propanol [Moles/volume] in Serum or Plasma |
| 2616 | s-prog | nmol/l | nmol/l | 4601 | 3131 | 91% | name+unit+values | 0 | [1.4, 8.1, 20.3, 27.7, 35, 41.3, 49.7, 61.4, 82.8] |  | N[861];A[35] |  | S -Progesteroni |  | Serum |  | Progesterone [Moles/volume] in Serum or Plasma |
| 2617 | s-prog |  |  | 431 | 378 | 9% | name+values | 65.43 | [0.5, 1.6, 4.1, 12.9, 23.9, 29.6, 35.9, 45, 52.9] |  | N[18];A[7] | ABOVE 2%, BELOW 35% | S -Progesteroni |  | Serum |  | Progesterone [Moles/volume] in Serum or Plasma |
| 2618 | s-rnapol3 |  |  | 261 | 248 | 91% | name | 100 |  | AF[,7] |  |  |  |  | Serum |  | RNA polymerase III Ab [Units/volume] in Serum |
| 2619 | s-testo-v | pmol/l | pmol/l | 1396 | 1083 | 75% | name+unit+values | 0 | [12, 20.1, 25.3, 29.5, 34.3, 41.8, 56.2, 121, 214] | AF[2.9,11.8] AM[24.3,104] | N[93];A[253];L[91];H[74] |  | S -Testosteroni, vapaa |  | Serum | Free or unconjugated | Testosterone.free [Moles/volume] in Serum or Plasma |
| 2620 | s-testo-v |  |  | 449 | 253 | 24% | name+values | 62.81 | [15.3, 20.8, 27, 41.6, 82, 104, 145, 175, 244] | AM[135,360] | N[42];A[86] | BELOW 2% | S -Testosteroni, vapaa |  | Serum | Free or unconjugated | Testosterone.free [Moles/volume] in Serum or Plasma |
| 2621 | s-testosteroni,herkkä | nmol/l | nmol/l | 166 | 158 | 90% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.8, 1, 1.1, 1.3, 1.6, 10.8] | AM[10,38] | N[153] |  |  |  | Serum |  | Testosterone [Moles/volume] in Serum or Plasma |
| 2622 | s-testosteroni,vapaa,laskettu | pmol/l | pmol/l | 3508 | 2575 | 97% | name+unit+values | 0 | [127, 162, 184, 205, 225, 245, 271, 300, 361] | AF[9,30] AM[220,800] | N[1931];A[165];L[1265];H[19] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 2623 | s-testosteroni,vapaa,laskettu |  |  | 119 | 99 | 3% | name | 74.79 |  |  | N[43];A[7] | ABOVE 31%, BELOW 10% |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 2624 | s-testosteronivapaalaskettu | pmol/l | pmol/l | 102 | 77 | 100% | name+unit+values | 0 | [45, 132, 155, 185, 208, 231, 255, 284, 340] | AF[9,30] AM[155,800] | N[81];A[21] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 2625 | s-testosterooni,vapaa,lask. | pmol/l | pmol/l | 209 | 143 | 100% | name+unit+values | 0 | [107, 141, 162, 181, 195, 215, 234, 276, 330] |  | N[153] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 2626 | s-testostervapaalaske | pmol/l | pmol/l | 208 | 138 | 100% | name+unit+values | 0 | [128, 155, 182, 203, 226, 254, 281, 329, 431] | AF[9,30] AM[220,800] | N[112] |  |  |  | Serum |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 2627 | s-vldl-kolesteroli | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.32, 0.39, 0.46, 0.52, 0.56, 0.62, 0.68, 0.76, 0.93] | AF[0.1,1.7] AM[0.1,1.7] | N[267] |  |  |  | Serum |  | Cholesterol in VLDL [Moles/volume] in Serum or Plasma |
| 2628 | testosteroni | nmol/l | nmol/l | 249 | 156 | 86% | name+unit+values | 0 | [7.9, 10.2, 12, 13.5, 15.2, 17.2, 19.4, 22.5, 29.1] | AF[0.4,2] AM[10,38] | N[200];A[49] |  |  |  |  |  | Testosterone [Moles/volume] in Serum or Plasma |
| 2629 | testosteroni,herkkä | nmol/l | nmol/l | 128 | 99 | 100% | name+unit+values | 0 | [2.7, 7.6, 9.5, 10.8, 12.2, 14, 17.2, 21.9, 24.9] | AM[10,38] | N[88];L[32] |  |  |  |  |  | Testosterone [Moles/volume] in Serum or Plasma |
| 2630 | testosteroni,vapaalaskettu | pmol/l | pmol/l | 586 | 339 | 85% | name+unit+values | 0 | [112, 153, 180, 205, 229, 259, 292, 351, 449] | AF[9,30] AM[155,800] | N[387];A[175] |  |  |  |  |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 2631 | testosteroni,vapaalaskettu |  |  | 103 | 69 | 15% | name | 100 |  |  | N[90] |  |  |  |  |  | Testosterone.free [Moles/volume] in Serum or Plasma by calculation |
| 2632 | tramadoli |  |  | 191 | 66 | 100% | name | 100 |  |  |  | NEG 91% |  |  |  |  | Tramadol [Presence] in Urine |
| 2633 | u-cr | umol/l | umol/l | 221 | 137 | 39% | name+unit+values | 1.36 | [0.01, 0.01, 0.01, 0.02, 0.02, 0.03, 0.05, 0.06, 0.1] | AM[0,0.01] | N[42];A[15];H[39] |  | U -Kromi |  | Urine |  | Chromium [Moles/volume] in Urine |
| 2634 | u-cr |  |  | 304 | 224 | 53% | name | 95.72 |  |  | N[51] | BELOW 36% | U -Kromi |  | Urine |  | Chromium [Moles/volume] in Urine |
| 2635 | u-pyr |  |  | 110 | 65 | 91% | name | 100 |  |  | N[18] | BELOW 55% | U -Pyrenoli (1) |  | Urine |  | 1-Hydroxypyrene [Moles/volume] in Urine |

