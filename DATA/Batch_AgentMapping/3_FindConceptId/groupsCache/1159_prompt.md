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
Here is group 1159.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3013201 | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 409,800 |
| 3018081 | Beta-2-Microglobulin [Mass/volume] in Urine | LOINC | TRUE | ug/L | 1.000 | 142,840 |
| 3028653 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 1.000 | 4,826,990 |
| 3012336 | Haptoglobin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 605,260 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 1.000 | 545,330 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 1.000 | 0 |
| 3033923 | Metanephrine [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 1.000 | 0 |
| 3000213 | Normetanephrine [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 1.000 | 5,830 |
| 3009340 | Metanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 11,300 |
| 3026179 | Normetanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 14,960 |
| 3006217 | Methemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 1.000 | 4,375,210 |
| 3007930 | Methemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 785,300 |
| 3024889 | Methemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 1.000 | 331,590 |
| 3001076 | Trimethoprim [Susceptibility] | LOINC | TRUE |  | 1.000 | 84,950 |
| 3021253 | Trimethoprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 1.000 | 1,579,940 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3015916 | Alpha-1-Fetoprotein [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 103,590 |
| 3019920 | Amitriptyline [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3026926 | Nortriptyline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3021367 | Citalopram [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3002719 | Hemoglobin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 2,338,500 |
| 3044011 | Niacin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3003101 | Alpha 1 antitrypsin [Mass/mass] in Stool | LOINC | TRUE | /10*3 | 0.986 | 1,950 |
| 3012403 | Metanephrines [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.979 | 0 |
| 3012602 | Metanephrines [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.979 | 13,150 |
| 3009588 | Normetanephrine [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.966 | 0 |
| 3026576 | Metanephrine [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.963 | 0 |
| 1988934 | Metanephrine Free [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.960 | 0 |
| 3003648 | SERPINA1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.958 | 17,300 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 40757487 | Beta-2-Microglobulin [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.957 | 0 |
| 3042027 | Normetanephrine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.953 | 21,900 |
| 42529189 | Alpha-1-Fetoprotein [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.953 | 0 |
| 42528615 | Etanercept [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.951 | 0 |
| 42868555 | Amyloid beta 40 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.950 | 0 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.948 | 11,465,700 |
| 3014717 | Alpha 1 antitrypsin [Mass/volume] in Stool | LOINC | TRUE | mg/L | 0.948 | 1,080 |
| 3032155 | Metanephrine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.947 | 4,520 |
| 3023081 | Carboxyhemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.946 | 1,158,940 |
| 3019965 | Metanephrine [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.945 | 67,930 |
| 3025412 | Methemoglobin/Hemoglobin.total in Red Blood Cells | LOINC | TRUE | % | 0.945 | 0 |
| 42869546 | Metanephrines [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.944 | 0 |
| 2212460 | Metanephrines | CPT4 | TRUE |  | 0.943 | 823,870 |
| 3041041 | Hemoglobin [Mass/volume] in Cord blood | LOINC | TRUE | g/L | 0.943 | 2,080 |
| 3022165 | Nortrimipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.943 | 0 |
| 42529195 | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.942 | 13,620 |
| 3051287 | Alpha 1 antitrypsin [Mass/mass] in 24 hour Stool | LOINC | TRUE | /10*3 | 0.941 | 0 |
| 3035015 | Normetanephrine [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.941 | 78,140 |
| 3013965 | Amitriptyline+Nortriptyline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.940 | 0 |
| 3019108 | Free Hemoglobin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.940 | 0 |
| 3038911 | Alpha-1-fetoprotein.tumor marker [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.939 | 61,060 |
| 3019055 | Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.938 | 0 |
| 3001797 | Niacin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.937 | 9,040 |
| 3015200 | Metanephrine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.936 | 58,940 |
| 3007857 | Nortriptyline [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.935 | 63,310 |
| 3030552 | Citalopram [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.935 | 0 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 3017597 | Amitriptyline [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.932 | 40,440 |
| 3027505 | Alpha-1-Fetoprotein [Units/volume] in Amniotic fluid | LOINC | TRUE | 10*3.[iU]/L | 0.932 | 0 |
| 3029461 | Hemoglobin [Mass/volume] in Arterial cord blood by calculation | LOINC | TRUE | g/L | 0.928 | 5,240 |
| 3004839 | Deoxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.928 | 555,650 |
| 3009306 | Alpha-1-Fetoprotein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.928 | 2,558,300 |
| 3016851 | Normetanephrine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.927 | 71,820 |
| 36305056 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.927 | 0 |
| 1175777 | Alpha-1-Fetoprotein Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3006636 | Metanephrines [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.926 | 57,830 |
| 46234769 | Beta-2-Microglobulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.925 | 0 |
| 3036303 | Beta-2-Microglobulin [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.925 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3015737 | Metanephrines [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.923 | 40,600 |
| 3026820 | Hemoglobin [Mass/volume] in Venous cord blood | LOINC | TRUE | g/L | 0.922 | 0 |
| 3052829 | Alpha 1 antitrypsin [Mass/mass] in 72 hour Stool | LOINC | TRUE | /10*3 | 0.922 | 0 |
| 44816888 | Alpha 1 antitrypsin [Mass/mass] in Stool.dried | LOINC | TRUE | /10*3 | 0.922 | 0 |
| 3021236 | Streptolysin O Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.922 | 227,730 |
| 3045191 | Normetanephrine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.922 | 0 |
| 42529194 | Beta-2-Microglobulin [Mass/volume] in Urine by Immunoassay | LOINC | TRUE | ug/L | 0.921 | 0 |
| 3045958 | Alpha-1-Fetoprotein [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 0 |
| 3005050 | Acylcarnitine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.921 | 65,010 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 3043000 | Haptoglobin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.921 | 33,980 |
| 3003700 | Normetanephrine [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.920 | 36,310 |
| 43054903 | Holo-transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.920 | 0 |
| 40771884 | SERPINA10 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.919 | 0 |
| 3044327 | Metanephrine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.919 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.918 | 562,590 |
| 42528614 | Etanercept Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.917 | 0 |
| 3021607 | Alpha-1-Fetoprotein [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.916 | 0 |
| 3025543 | Methemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.916 | 4,740 |
| 3000064 | Acylcarnitine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.916 | 0 |
| 3051640 | Alpha 1 antitrypsin [Mass/mass] in 48 hour Stool | LOINC | TRUE | /10*3 | 0.916 | 0 |
| 3032593 | Metanephrine and Normetanephrine panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.916 | 1,610 |
| 3013748 | Metanephrine [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.915 | 7,970 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.913 | 38,655,570 |
| 3022097 | Beta-2-Microglobulin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.912 | 0 |
| 3024317 | Carboxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.911 | 4,530 |
| 44816881 | Alpha 1 antitrypsin [Mass/time] in 24 hour Stool | LOINC | TRUE | mg/(24.h) | 0.911 | 0 |
| 40763379 | Nortriptyline [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.910 | 0 |
| 3048467 | Beta-2-Microglobulin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.910 | 0 |
| 3031282 | Methemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 0.908 | 2,840 |
| 1616557 | Methemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.908 | 0 |
| 3046603 | Metanephrine Free [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.907 | 0 |
| 648835 | Beta-2-Microglobulin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.907 | 0 |
| 3010517 | Carboxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.906 | 328,480 |
| 40763338 | Amitriptyline [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.906 | 0 |
| 42868683 | Haptoglobin [Moles/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.906 | 8,270 |
| 1617524 | Alpha-1-Fetoprotein [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 40766250 | Carboxyhemoglobin/Hemoglobin.total in Arterial cord blood | LOINC | TRUE | % | 0.903 | 0 |
| 1616317 | Hemoglobin [Mass/volume] in Capillary blood by Oximetry | LOINC | TRUE | g/L | 0.903 | 0 |
| 42529191 | Alpha-1-Fetoprotein [Units/volume] in Amniotic fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 0 |
| 3021531 | Metanephrines [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.903 | 0 |
| 40763350 | Citalopram [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 43533618 | Ormetroprim+Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.902 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 42869637 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.899 | 0 |
| 646802 | Beta-2-Microglobulin [Measurement] in Urine | LOINC | FALSE |  | 0.899 | 0 |
| 3009759 | Haptoglobin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.899 | 3,400 |
| 42529193 | Beta-2-Microglobulin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 0 |
| 3025890 | Beta-2-Microglobulin [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.896 | 2,190 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3042810 | Amyloid beta 42 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3044151 | Nortriptyline [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.894 | 0 |
| 21492680 | Niacin [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.893 | 0 |
| 3016703 | Haptoglobin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.892 | 0 |
| 42869634 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.892 | 0 |
| 3029600 | Beta-2-Microglobulin [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.892 | 0 |
| 43054992 | Methemoglobin/Hemoglobin.total in Venous cord blood | LOINC | TRUE | % | 0.891 | 0 |
| 3048233 | Platelet aggregation panel - Platelet rich plasma | LOINC | TRUE |  | 0.891 | 6,960 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.890 | 83,500 |
| 3006003 | Nicotinamide [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.890 | 2,320 |
| 3030699 | Amitriptyline [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.889 | 0 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 646803 | Haptoglobin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 43054993 | Methemoglobin/Hemoglobin.total in Arterial cord blood | LOINC | TRUE | % | 0.888 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3052329 | SERPINE1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.886 | 0 |
| 3052796 | Metanephrine Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.885 | 80,110 |
| 42869644 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE |  | 0.883 | 0 |
| 44816815 | Nortriptyline [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.882 | 0 |
| 3049939 | SERPINA1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.882 | 1,820 |
| 40760574 | Normetanephrine Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.881 | 34,470 |
| 42869594 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE |  | 0.880 | 5,200 |
| 3043349 | Beta-2-Microglobulin [Presence] in Urine | LOINC | TRUE |  | 0.880 | 0 |
| 647124 | Alpha 1 antitrypsin [Measurement] in Stool | LOINC | FALSE |  | 0.880 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3017821 | Norclomipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.880 | 0 |
| 3019707 | SERPINA1 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.880 | 5,160 |
| 3013664 | Amitriptyline [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.878 | 0 |
| 3005829 | Sulfonamide [Susceptibility] | LOINC | TRUE |  | 0.876 | 0 |
| 36306084 | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.876 | 0 |
| 3036255 | Didesmethylcitalopram [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.875 | 0 |
| 3013635 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.875 | 336,720 |
| 42869638 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE | % | 0.874 | 0 |
| 46236071 | Metanephrine.free and Normetanephrine.free and 3-Methoxytyramine.free panel - Serum or Plasma | LOINC | TRUE |  | 0.873 | 1,380 |
| 3008915 | Nortrimipramine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.873 | 0 |
| 3037275 | Staphylococcus aureus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 0 |
| 40759063 | Methemoglobin/Hemoglobin.total in Cord blood | LOINC | TRUE | % | 0.871 | 0 |
| 3030267 | Hemoglobin [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.871 | 604,640 |
| 3004739 | Amitriptyline+Nortriptyline [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.871 | 32,020 |
| 40762946 | Citalopram [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.871 | 0 |
| 3048144 | Acylcarnitine short chain [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.870 | 0 |
| 3007061 | Streptolysin O Ab [Units/volume] in Serum by Latex agglutination | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 5,000 |
| 3045508 | Acylcarnitine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.870 | 0 |
| 3029214 | Acylcarnitine [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.869 | 0 |
| 647513 | Nortriptyline [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.868 | 0 |
| 3033315 | Trimethoprim [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.868 | 0 |
| 1616670 | Carboxyhemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.865 | 0 |
| 3034030 | Carboxyhemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 0.864 | 11,410 |
| 3035947 | Staphylolysin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.863 | 0 |
| 3027515 | Transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.863 | 0 |
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 0.862 | 0 |
| 646244 | Amitriptyline [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.862 | 0 |
| 46236032 | Amitriptyline+Nortriptyline [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.862 | 0 |
| 3044052 | Escitalopram [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.861 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 37163394 | Haptoglobin mass concentration in serum | SNOMED | TRUE |  | 0.861 | 0 |
| 36303309 | Sulfathiazole [Susceptibility] | LOINC | TRUE |  | 0.860 | 0 |
| 37169096 | Haptoglobin mass concentration in plasma | SNOMED | TRUE |  | 0.860 | 0 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 40771486 | SERPINA10 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.859 | 0 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3018522 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.857 | 0 |
| 42869642 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial cord blood | LOINC | TRUE |  | 0.857 | 0 |
| 3018037 | Trimethoprim [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.857 | 0 |
| 3029469 | Hemoglobin [Mass/volume] in Venous cord blood by calculation | LOINC | TRUE | g/L | 0.856 | 13,790 |
| 21491055 | Catecholamine metabolites panel - Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 3032998 | Acylcarnitine [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.856 | 0 |
| 3001453 | SERPINA1 gene p.Glu342Lys [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.855 | 1,720 |
| 42869636 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Capillary blood | LOINC | TRUE | % | 0.855 | 0 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.855 | 634,720 |
| 37168953 | alpha-1 Antitrypsin mass content in faeces | SNOMED | TRUE |  | 0.854 | 0 |
| 42869635 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.852 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3002554 | SERPINA1 gene p.Glu264Val [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.852 | 0 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.851 | 9,018,420 |
| 3034406 | Trimethoprim [Susceptibility] by Serum bactericidal titer | LOINC | TRUE | 1 | 0.851 | 0 |
| 3013676 | Sertraline [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.850 | 0 |
| 3011592 | Carotene [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.850 | 1,140 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.849 | 11,072,790 |
| 3051833 | Acylcarnitine [Moles/volume] in DBS | LOINC | TRUE | umol/L | 0.848 | 0 |
| 3015128 | Streptolysin O Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.848 | 7,480 |
| 1259766 | Hemoglobin [Moles/volume] in Venous cord blood | LOINC | TRUE |  | 0.847 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3020043 | Norcitalopram [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.846 | 0 |
| 3040752 | Haptoglobin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.845 | 8,010 |
| 36304622 | Ormetoprim+Sulfadimethoxine [Susceptibility] | LOINC | TRUE |  | 0.845 | 0 |
| 36303396 | Sulfadimethoxine [Susceptibility] | LOINC | TRUE |  | 0.845 | 0 |
| 1617024 | Amyloid beta 42 peptide/Amyloid beta 40 peptide [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.844 | 2,500 |
| 3000173 | Oxyhemoglobin/Hemoglobin.total (8 hour minimum) in Arterial blood | LOINC | TRUE |  | 0.844 | 0 |
| 3039093 | Metanephrine and Normetanephrine panel - Urine | LOINC | TRUE |  | 0.843 | 0 |
| 40762947 | Citalopram [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.842 | 0 |
| 3014174 | Alpha-1-Antichymotrypsin [Units/volume] in Stool | LOINC | TRUE | 10*3.[arb'U]/L | 0.840 | 0 |
| 3046750 | Metanephrine and Normetanephrine [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.839 | 12,440 |
| 36659930 | SERPINA1 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.832 | 0 |
| 44786752 | Didesmethylcitalopram [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.832 | 0 |
| 3038170 | Oxyhemoglobin/Hemoglobin.total (8 hour maximum) in Arterial blood | LOINC | TRUE |  | 0.832 | 110,050 |
| 40760080 | Nicotinamide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.831 | 7,020 |
| 4055338 | Platelet aggregation test | SNOMED | TRUE |  | 0.831 | 3,211,880 |
| 42868556 | Amyloid beta 40 peptide [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.829 | 3,790 |
| 40760882 | Metanephrine.free and Normetanephrine.free panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.829 | 2,600 |
| 42869609 | Deoxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE |  | 0.827 | 0 |
| 1176352 | Trichomonas vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.827 | 0 |
| 3011287 | Niacin [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.826 | 0 |
| 3005831 | Streptolysin O Ab [Units/volume] in Synovial fluid | LOINC | TRUE | 10*3.[iU]/L | 0.823 | 0 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.823 | 10,020 |
| 3046268 | Streptolysin O Ab [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.821 | 106,530 |
| 3047112 | Acrylylcarnitine (C3:1) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.819 | 0 |
| 40763631 | SERPINE1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.817 | 0 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.816 | 45,060 |
| 1616954 | Amphetamines panel - Urine by Confirmatory method | LOINC | TRUE |  | 0.816 | 0 |
| 646874 | Metanephrine [Measurement] in Urine | LOINC | FALSE |  | 0.816 | 0 |
| 3011689 | Deoxyhemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.816 | 336,840 |
| 647790 | Streptolysin O Ab [Measurement] in Serum | LOINC | FALSE |  | 0.816 | 0 |
| 3004078 | Dimetamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.816 | 0 |
| 3045500 | Acylcarnitine [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.815 | 0 |
| 37170733 | Acylcarnitine molar concentration in plasma | SNOMED | TRUE |  | 0.815 | 0 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.815 | 14,130 |
| 3024004 | Hemopexin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.814 | 0 |
| 42869595 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.814 | 149,840 |
| 3011066 | Myoglobin [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.813 | 42,840 |
| 42869593 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Capillary blood | LOINC | TRUE |  | 0.813 | 0 |
| 3003099 | Streptolysin O Ab [Units/volume] in Serum --1st specimen | LOINC | TRUE | 10*3.[iU]/L | 0.809 | 0 |
| 3028050 | Streptolysin O Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.809 | 164,160 |
| 40763941 | Hemoglobin [Mass/volume] in Blood from Fetus | LOINC | TRUE | g/L | 0.808 | 16,760 |
| 37474014 | 6-methylmercaptopurine molar concentration in red blood cell | SNOMED | FALSE |  | 0.808 | 0 |
| 40762302 | Transcobalamin I+Transcobalamin III [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.807 | 0 |
| 3041440 | Amphetamine+Methamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.807 | 13,700 |
| 3017647 | Transcobalamin [Mass/volume] in Serum | LOINC | TRUE |  | 0.807 | 0 |
| 43055271 | Nicotinurate [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.806 | 0 |
| 3009460 | Staphylococcus aureus enterotoxin A IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.805 | 1,520 |
| 43054900 | Apo-transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.805 | 0 |
| 3023022 | Amphetaminil [Presence] in Urine | LOINC | TRUE |  | 0.804 | 0 |
| 4076931 | Amphetamine in urine | SNOMED | TRUE |  | 0.803 | 0 |
| 43054901 | Apo-transcobalamin I [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.803 | 0 |
| 3008214 | Nickel [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.803 | 0 |
| 3049189 | Streptococcus sp exoenzyme Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.802 | 0 |
| 4220858 | Antistreptolysin O titer | SNOMED | TRUE |  | 0.801 | 745,130 |
| 3015881 | Streptolysin O Ab [Units/volume] in Serum --2nd specimen | LOINC | TRUE | 10*3.[iU]/L | 0.800 | 0 |
| 3033770 | Staphylococcus aureus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.800 | 0 |
| 37173284 | Beta carotene molar concentration in plasma | SNOMED | TRUE |  | 0.799 | 0 |
| 37172591 | 6-Methylmercaptopurine nucleotide mass concentration in plasma | SNOMED | TRUE |  | 0.799 | 0 |
| 3000144 | Amphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.798 | 3,980,010 |
| 1175178 | Eculizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.798 | 0 |
| 3007771 | Amphetamines [Presence] in Specimen | LOINC | TRUE |  | 0.798 | 51,190 |
| 3011933 | Metanephrine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.798 | 6,440 |
| 4274014 | Platelet aggregation with drug test | SNOMED | TRUE |  | 0.798 | 0 |
| 3042151 | Tau protein/Amyloid beta 42 peptide [Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.798 | 1,850 |
| 646504 | Metanephrines [Measurement] in Urine | LOINC | FALSE |  | 0.797 | 0 |
| 3001599 | Carotene [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.796 | 17,750 |
| 40770910 | Meperidine and Normeperidine panel - Serum or Plasma | LOINC | TRUE |  | 0.796 | 0 |
| 3019902 | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.796 | 5,977,360 |
| 3053333 | Metanephrine and Normetanephrine [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.796 | 0 |
| 1091996 | Metanephrine, Normetanephrine and Total metanephrines panel - 24 hour Urine | LOINC | TRUE |  | 0.795 | 0 |
| 3013624 | Dextroamphetamine/Levoamphetamine [Mass Ratio] in Urine | LOINC | TRUE |  | 0.794 | 0 |
| 3023595 | Staphylococcus aureus enterotoxin B IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.794 | 11,000 |
| 3006844 | Transcobalamin I [Mass/volume] in Serum | LOINC | TRUE |  | 0.793 | 0 |
| 36031836 | Tocilizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.793 | 0 |
| 3044992 | 6-Methylmercaptopurine [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.790 | 0 |
| 37173011 | beta-Carotene molar concentration in serum | SNOMED | TRUE |  | 0.788 | 0 |
| 3042585 | Pyridoxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.787 | 2,970 |
| 42528752 | Staphylococcus aureus enterotoxin E IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.787 | 0 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.786 | 1,050,440 |
| 3043102 | Amyloid beta 42 peptide [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.786 | 3,850 |
| 21491451 | Anakinra [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.786 | 0 |
| 3032026 | Corynebacterium diphtheriae toxin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.786 | 1,160 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.785 | 0 |
| 3009035 | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.785 | 175,910 |
| 1091897 | Risankizumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.784 | 0 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.784 | 7,420 |
| 3048833 | Staphylolysin Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.783 | 0 |
| 4261071 | Methicillin resistant Staphylococcus aureus isolated by culture | SNOMED | TRUE |  | 0.782 | 4,550 |
| 3020423 | Staphylococcus aureus enterotoxin C IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.782 | 0 |
| 1091581 | Methicillin resistant Staphylococcus aureus [Presence] in Skin by Organism specific culture | LOINC | TRUE |  | 0.782 | 0 |
| 3044028 | Biotin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.782 | 0 |
| 37172766 | 6-Mercaptopurine molar concentration in red blood cells | SNOMED | TRUE |  | 0.780 | 0 |
| 1091633 | Metanephrine [Mass/time] in 24 hour Urine by LC/MS/MS | LOINC | TRUE | ug/(24.h) | 0.779 | 0 |
| 4040636 | Platelet aggregation with ADP test | SNOMED | TRUE |  | 0.779 | 0 |
| 4207305 | Methicillin resistant Staphylococcus aureus detected | SNOMED | TRUE |  | 0.779 | 6,850 |
| 46234777 | Amphetamine+Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.778 | 0 |
| 648476 | Amphetamine+Methamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.778 | 0 |
| 3033402 | Oxacillin Resistant Staphylococcus sp isolate [Presence] in Isolate by Latex agglutination | LOINC | TRUE |  | 0.777 | 0 |
| 37019610 | Trichomonas vaginalis [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.777 | 0 |
| 3028671 | Hemopexin [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.776 | 0 |
| 647359 | Yeast [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.775 | 0 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.774 | 61,170 |
| 3016088 | Carotene.alpha [Moles/volume] in Plasma | LOINC | TRUE | umol/L | 0.773 | 0 |
| 40771543 | Amphetamines panel - Meconium by Confirmatory method | LOINC | TRUE |  | 0.773 | 0 |
| 44816799 | Beta sitosterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.773 | 0 |
| 37021134 | Methicillin resistance mecA+mecC genes [Presence] in Isolate or Specimen by Molecular genetics method | LOINC | TRUE |  | 0.772 | 6,560 |
| 3042717 | Mercaptopurine [Presence] in Blood | LOINC | TRUE |  | 0.771 | 0 |
| 3039355 | Methicillin resistant Staphylococcus aureus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 0.770 | 44,330 |
| 37473905 | Beta-carotene mass concentration in plasma | SNOMED | FALSE |  | 0.770 | 0 |
| 3007796 | Mercaptopurine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.769 | 1,780 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.769 | 82,760 |
| 1176102 | Trichomonas vaginalis [Presence] in Vaginal fluid by Light microscopy | LOINC | TRUE |  | 0.769 | 0 |
| 40759002 | Hydroxocobalamin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.768 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.768 | 15,520 |
| 1617460 | Apolipoprotein E [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.768 | 0 |
| 3050167 | Methicillin resistance mecA gene [Presence] by Molecular method | LOINC | TRUE |  | 0.768 | 15,810 |
| 40758442 | Yeast [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.767 | 7,100 |
| 46235760 | Methicillin resistant Staphylococcus aureus [Presence] in Pharynx by Organism specific culture | LOINC | TRUE |  | 0.767 | 0 |
| 42527819 | Staphylococcus aureus glycopeptide resistant identified [Type] in Isolate | LOINC | TRUE |  | 0.765 | 0 |
| 40761507 | Platelet morphology panel - Blood | LOINC | TRUE |  | 0.764 | 1,420 |
| 3032246 | Trichomonas vaginalis Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.764 | 11,020 |
| 4095114 | Platelet aggregation with collagen test | SNOMED | TRUE |  | 0.762 | 0 |
| 44814130 | Amphetamine screening test | SNOMED | TRUE |  | 0.762 | 0 |
| 3050583 | Platelets panel - Blood by Automated count | LOINC | TRUE |  | 0.762 | 0 |
| 3024474 | Albumin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.762 | 109,580 |
| 3040705 | Amphetamine+Methamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 3034456 | Yeast [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.758 | 14,660 |
| 3009385 | Beta-2-Microglobulin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.757 | 4,840 |
| 4094433 | Platelet aggregation ratio measurement | SNOMED | TRUE |  | 0.757 | 0 |
| 36660484 | Platelet and HLA glycoprotein antibody panel - Blood | LOINC | TRUE |  | 0.756 | 0 |
| 1091801 | Beta-Amyloid 1-42 and 1-40 panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.754 | 0 |
| 21492880 | Trichomonas vaginalis [Presence] in Urine sediment by Organism specific culture | LOINC | TRUE |  | 0.753 | 0 |
| 648527 | Amphetamines [Measurement] in Urine | LOINC | FALSE |  | 0.752 | 0 |
| 3013005 | Retinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.751 | 13,370 |
| 40759788 | Carotene.alpha [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.749 | 0 |
| 44812021 | Red blood cell 6-methylmercaptopurine measurement | SNOMED | TRUE |  | 0.748 | 0 |
| 3029161 | 6-Methylmercaptopurine [Entitic substance] in Red Blood Cells | LOINC | TRUE |  | 0.748 | 14,820 |
| 44809313 | 6-methylmercaptopurine nucleotide measurement | SNOMED | TRUE |  | 0.743 | 0 |
| 37173434 | 6-Methylmercaptopurine/6-thioguanine molar concentration ratio in red blood cells | SNOMED | TRUE |  | 0.740 | 0 |
| 3000208 | Alpha tocopherol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.740 | 1,000 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6939 | -mrsrivi |  |  | 262 | 98 | 100% | name | 100 |  |  |  | NEG 54% |  |  |  |  | Methicillin resistant Staphylococcus aureus [Presence] in Isolate |
| 6940 | -sulfa-trimetopriimi |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trimethoprim+Sulfamethoxazole [Susceptibility] |
| 6941 | -trimethopriimi |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trimethoprim [Susceptibility] |
| 6942 | ab-hbo2 | % | % | 323634 | 30441 | 100% | name+unit+values | 0 | [90.7, 93, 94, 95, 95.5, 96, 97, 97, 98] | AF[94,98] AM[94,98] MF[94,98] MM[94,98] | N[163379];A[6366];L[78133];H[25017] |  | aB-Oksihemoglobiini |  | Arterial blood |  | Oxyhemoglobin/Hemoglobin.total in Arterial blood |
| 6943 | ab-hbo2 |  |  | 331 | 276 | 0% | name | 94.56 |  | AF[94,98] | N[83] |  | aB-Oksihemoglobiini |  | Arterial blood |  | Oxyhemoglobin/Hemoglobin.total in Arterial blood |
| 6944 | ab-hiilimonoksidihemoglobiini | % | % | 301 | 151 | 96% | name+unit+values | 0 | [0.3, 0.6, 0.8, 1, 1.2, 1.4, 1.6, 1.9, 2.3] |  |  |  |  |  | Arterial blood |  | Carboxyhemoglobin/Hemoglobin.total in Arterial blood |
| 6945 | ab-methemoglobiini | % | % | 5709 | 2666 | 97% | name+unit+values | 0 | [0.2, 0.4, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1] | AF[0,1] AM[0,1] | N[2886];A[250];H[14] |  |  |  | Arterial blood |  | Methemoglobin/Hemoglobin.total in Arterial blood |
| 6946 | ab-methemoglobiini |  |  | 177 | 139 | 3% | name | 62.15 |  | AF[0,1] AM[0,1] | N[6];A[93] | BELOW 47% |  |  | Arterial blood |  | Methemoglobin/Hemoglobin.total in Arterial blood |
| 6947 | alfa-1-fetoproteiini | u/ml | u/ml | 111 | 41 | 83% | name+unit | 0 |  |  | A[43] |  |  |  |  |  | Alpha-1-fetoprotein [Units/volume] in Serum or Plasma |
| 6948 | alfa-1-fetoproteiini,seerumista | u/ml | u/ml | 126 | 65 | 73% | name+unit+values | 0 | [2.2, 2.6, 3, 3.4, 4.4, 5.4, 14, 63.3, 2074] |  | A[46] |  |  |  |  |  | Alpha-1-fetoprotein [Units/volume] in Serum or Plasma |
| 6949 | b-6-metyyli-merkaptopuriini | pmol/02ml | pmol/02ml | 202 | 131 | 72% | name+unit+values | 0 | [85, 173, 268, 482, 941, 1240, 2010, 3750, 6140] |  |  |  |  |  | Blood |  | 6-Methylmercaptopurine [Moles/volume] in Blood |
| 6950 | b-asyykar |  |  | 103 | 69 | 100% | name | 100 |  |  | N[16] |  | B -Asyylikarnitiini |  | Blood |  | Acylcarnitine [Moles/volume] in Blood |
| 6951 | b-atrytyd |  |  | 299 | 292 | 98% | name | 100 |  |  | N[48] |  | B -Alfa-1-antitrypsiinin genotyypitys, DNA-tutkimus |  | Blood |  | SERPINA1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method |
| 6952 | b-hb-o |  |  | 230 | 159 | 86% | name+values | 2.17 | [95, 106, 114, 121, 127, 131, 137, 143, 149] |  |  |  |  | Hemoglobiini (kval); Veri mahanesteestä (kval) | Blood | Qualitative test (also semi-quantitative) | Hemoglobin [Mass/volume] in Blood |
| 6953 | b-hemoglopiini | g/l | g/l | 466 | 131 | 100% | name+unit+values | 0 | [108, 118, 128, 134, 138, 142, 145, 149, 153] |  | N[103];A[96] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 6954 | b-trmulti |  |  | 396 | 104 | 100% | name | 100 |  |  | N[301] |  |  |  | Blood |  | Platelet aggregation panel - Blood |
| 6955 | b3-vitamiini(niasiini) | umol/l | umol/l | 103 | 87 | 100% | name+unit+values | 0 | [0.06, 0.07, 0.08, 0.1, 0.1, 0.12, 0.14, 0.17, 0.21] |  | N[92];A[11] |  |  |  |  |  | Niacin [Moles/volume] in Serum or Plasma |
| 6956 | cb-hemoglobiini | g/l | g/l | 191 | 150 | 74% | name+unit+values | 0 | [117, 122, 130, 134, 137, 141, 143, 150, 156] |  |  |  |  |  | Capillary blood |  | Hemoglobin [Mass/volume] in Capillary blood |
| 6957 | docratessytostaattirutiinit1 |  |  | 231 | 61 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6958 | du-metnef | umol | umol | 933 | 844 | 50% | name+unit+values | 0.43 | [0.3, 0.4, 0.4, 0.5, 0.6, 0.6, 0.7, 0.8, 1] | AF[0.1,1.4] AM[0.1,1.4] | N[120];A[28] |  | dU-Metanefriini |  | 24-hour urine |  | Metanephrine [Moles/time] in 24 hour Urine |
| 6959 | du-metnef | umol/24h | umol/24h | 463 | 427 | 25% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.58, 0.6, 0.7, 0.8, 0.9, 1.2] |  | N[25] |  | dU-Metanefriini |  | 24-hour urine |  | Metanephrine [Moles/time] in 24 hour Urine |
| 6960 | du-metnef |  |  | 486 | 445 | 26% | name+values | 30.86 | [0.3, 0.3, 0.4, 0.42, 0.5, 0.6, 0.6, 0.7, 0.9] | AF[0,1.4] AM[0,1.7] | N[30] | BELOW 5% | dU-Metanefriini |  | 24-hour urine |  | Metanephrine [Moles/time] in 24 hour Urine |
| 6961 | du-normet | umol | umol | 948 | 841 | 50% | name+unit+values | 0.21 | [0.9, 1.1, 1.3, 1.5, 1.7, 1.9, 2.2, 2.6, 3.3] | AF[0.5,4.2] AM[0.5,4.2] | N[102];A[55] |  | dU-Normetanefriini |  | 24-hour urine |  | Normetanephrine [Moles/time] in 24 hour Urine |
| 6962 | du-normet | umol/24h | umol/24h | 466 | 427 | 24% | name+unit+values | 0 | [0.9, 1.1, 1.2, 1.4, 1.5, 1.7, 2, 2.3, 2.8] |  | N[24];A[57] |  | dU-Normetanefriini |  | 24-hour urine |  | Normetanephrine [Moles/time] in 24 hour Urine |
| 6963 | du-normet |  |  | 470 | 433 | 25% | name+values | 25.96 | [0.8, 1, 1.2, 1.3, 1.5, 1.7, 1.8, 2.1, 2.6] | AF[0,4] AM[0,4] | N[26];A[10] |  | dU-Normetanefriini |  | 24-hour urine |  | Normetanephrine [Moles/time] in 24 hour Urine |
| 6964 | f-antitry | ug/g | ug/g | 568 | 309 | 80% | name+unit+values | 0.88 | [43, 70, 100, 120, 150, 180, 220, 290, 440] | AF[,268] | N[226];A[95];H[27] |  | F -Alfa-1-antitrypsiini |  | Feces |  | Alpha-1-antitrypsin [Mass/mass] in Stool |
| 6965 | f-antitry |  |  | 142 | 86 | 20% | name | 100 |  |  | N[26];A[54];H[17] | ABOVE 50%, BELOW 36% | F -Alfa-1-antitrypsiini |  | Feces |  | Alpha-1-antitrypsin [Mass/mass] in Stool |
| 6966 | fl-trhi-vi |  |  | 264 | 150 | 100% | name | 100 |  |  |  | NEG 59% |  |  | Vaginal discharge | Culture | Trichomonas vaginalis and Yeast [Presence] in Vaginal fluid by Culture |
| 6967 | fs-bkarot | umol/l | umol/l | 318 | 259 | 94% | name+unit+values | 0 | [0.24, 0.45, 0.59, 0.76, 0.87, 1.06, 1.29, 1.6, 2.2] |  | N[318] |  | fS-Beetakaroteeni |  | Fasting serum |  | Beta carotene [Moles/volume] in Serum or Plasma --fasting |
| 6968 | li-beeta-amyloidi40proteiini |  |  | 111 | 110 | 86% | name+values | 2.7 | [3600, 4960, 5980, 6830, 7930, 8430, 9620, 11700, 13100] |  | N[25] |  |  |  | Cerebrospinal fluid |  | Beta amyloid 40 [Mass/volume] in Cerebral spinal fluid |
| 6969 | metanefriini | nmol/l | nmol/l | 295 | 261 | 71% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[0,0.5] AM[0,0.5] | N[234] |  |  |  |  |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 6970 | metanefriini |  |  | 119 | 105 | 29% | name | 100 |  |  | N[48] |  |  |  |  |  | Metanephrine |
| 6971 | metanefriinijanormetanefriini,seerumi |  |  | 198 | 176 | 100% | name | 100 |  |  |  |  |  |  |  |  | Metanephrine and Normetanephrine panel - Serum or Plasma |
| 6972 | methemoglobiini,veri | % | % | 8243 | 4095 | 95% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.2] | AF[,2] AM[,2] MF[,2] MM[,2] | N[298];A[89] |  |  |  |  |  | Methemoglobin/Hemoglobin.total in Blood |
| 6973 | methemoglobiini,veri |  |  | 444 | 373 | 5% | name | 92.12 |  | AF[,2] AM[,2] |  |  |  |  |  |  | Methemoglobin/Hemoglobin.total in Blood |
| 6974 | p-haptoglobiini | g/l | g/l | 3202 | 2485 | 87% | name+unit+values | 0 | [0.5, 0.8, 1, 1.2, 1.4, 1.65, 1.9, 2.3, 2.9] | AF[0.3,2] AM[0.3,2] | N[1449];A[893];L[7];H[91] |  |  |  | Plasma |  | Haptoglobin [Mass/volume] in Serum or Plasma |
| 6975 | p-haptoglobiini |  |  | 480 | 295 | 13% | name+values | 79.58 | [0.47, 0.8, 1.05, 1.3, 1.5, 1.7, 1.9, 2.2, 2.5] | AF[0.3,2] AM[0.3,2] | N[72];A[378] | BELOW 72% |  |  | Plasma |  | Haptoglobin [Mass/volume] in Serum or Plasma |
| 6976 | poliklinikkatroponiinit |  |  | 392 | 262 | 100% | name | 88.27 |  |  |  | BELOW 88% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 6977 | s-alfa-1-fetoproteiini | u/ml | u/ml | 718 | 370 | 76% | name+unit+values | 0 | [1.8, 2.3, 2.7, 3, 3.7, 4.6, 5.7, 7.7, 29.7] | AM[0,7] | N[19];A[164];H[15] |  |  |  | Serum |  | Alpha-1-fetoprotein [Units/volume] in Serum or Plasma |
| 6978 | s-alfa-1-fetoproteiini |  |  | 231 | 128 | 24% | name | 100 |  |  | N[8] | BELOW 74% |  |  | Serum |  | Alpha-1-fetoprotein [Units/volume] in Serum or Plasma |
| 6979 | s-amitrip | nmol/l | nmol/l | 133 | 95 | 60% | name+unit+values | 0 | [47, 65, 76, 108, 133, 173, 220, 292, 497] |  | N[21] |  | S -Amitriptyliini |  | Serum |  | Amitriptyline [Moles/volume] in Serum or Plasma |
| 6980 | s-ast | iu/ml | iu/ml | 2545 | 2308 | 45% | name+unit+values | 0 | [53, 67.2, 79, 94, 113, 141, 179, 244, 415] | AF[,200] AM[,300] | N[576];A[239];H[252];HH[11] |  | S -Antistreptolysiini |  | Serum |  | Antistreptolysin O [Units/volume] in Serum or Plasma |
| 6981 | s-ast | u/ml | u/ml | 438 | 394 | 8% | name+unit+values | 3.88 | [31, 41, 53, 71, 94, 136, 200, 409, 904] | AF[0,199] AM[0,199] | N[40];A[76];H[50] |  | S -Antistreptolysiini |  | Serum |  | Antistreptolysin O [Units/volume] in Serum or Plasma |
| 6982 | s-ast |  |  | 2725 | 2536 | 48% | name+values | 94.09 | [62, 73, 91, 106, 143, 200, 237, 400, 721] | AF[,300] AM[,300] MF[,200] MM[,300] | N[645];A[29];H[19] | BELOW 91% | S -Antistreptolysiini |  | Serum |  | Antistreptolysin O [Units/volume] in Serum or Plasma |
| 6983 | s-asta | iu/ml | iu/ml | 256 | 227 | 10% | name+unit+values | 16.41 | [2, 2, 2, 2, 3, 4, 4, 6, 8] | AF[,2] AM[,2] | N[18];A[94];H[24] |  | S -Antistafylolysiini |  | Serum |  | Staphylococcus aureus alpha toxin Ab [Units/volume] in Serum |
| 6984 | s-asta |  |  | 2348 | 2117 | 90% | name | 99.36 |  | AF[,2] AM[,2] | N[642];A[18];H[11] | POS <1%, NEG 11%, ABOVE <1%, BELOW 83% | S -Antistafylolysiini |  | Serum |  | Staphylococcus aureus alpha toxin Ab [Units/volume] in Serum |
| 6985 | s-b12-vitamiini,transkobalamiiniii:eensit. |  |  | 194 | 175 | 67% | name | 100 |  | AF[50,] AM[50,] | N[184] | ABOVE 95% |  |  | Serum |  | Holotranscobalamin [Moles/volume] in Serum or Plasma |
| 6986 | s-b2miglo | mg/l | mg/l | 6171 | 3523 | 94% | name+unit+values | 0.02 | [1.6, 1.8, 2.1, 2.3, 2.6, 3, 3.5, 4.4, 6.5] | AF[0.8,2.2] AM[0.8,2.2] | N[528];A[2617];H[1005] |  | S -Beeta-2-mikroglobuliini |  | Serum |  | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma |
| 6987 | s-b2miglo |  |  | 425 | 264 | 6% | name+values | 48 | [1.5, 1.8, 2, 2.1, 2.3, 2.8, 3.1, 4.1, 6] | AF[0.8,2.2] AM[0.8,2.2] | A[165];H[17] |  | S -Beeta-2-mikroglobuliini |  | Serum |  | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma |
| 6988 | s-beeta-2-mikroglobuliini | mg/l | mg/l | 132 | 120 | 100% | name+unit+values | 0 | [1.7, 2, 2.2, 2.4, 2.6, 3, 3.5, 4.2, 6.7] |  | A[71] |  |  |  | Serum |  | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma |
| 6989 | s-etane | mg/l | mg/l | 274 | 210 | 84% | name+unit+values | 2.55 | [0.6, 1, 1.2, 1.4, 1.6, 1.9, 2.1, 2.4, 3.2] |  | N[30];A[46] |  | S -Etanersepti |  | Serum |  | Etanercept [Mass/volume] in Serum or Plasma |
| 6990 | s-haptoglobiini | g/l | g/l | 232 | 193 | 90% | name+unit+values | 0 | [0.72, 0.95, 1.23, 1.5, 1.75, 1.98, 2.29, 2.57, 3.12] | AM[0.29,2] | N[6];A[96] |  |  |  | Serum |  | Haptoglobin [Mass/volume] in Serum or Plasma |
| 6991 | s-metanefriini | nmol/l | nmol/l | 469 | 402 | 79% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[,0.5] | N[239];A[11] |  |  |  | Serum |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 6992 | s-metanefriini |  |  | 126 | 117 | 21% | name | 100 |  |  | N[77] | BELOW 90% |  |  | Serum |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 6993 | s-metanefriinijanormetanefriini |  |  | 140 | 127 | 100% | name | 100 |  |  | N[9] |  |  |  | Serum |  | Metanephrine and Normetanephrine panel - Serum or Plasma |
| 6994 | s-metnefriini | nmol/l | nmol/l | 185 | 157 | 73% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[,0.5] AM[,0.5] | N[124] |  |  |  | Serum |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 6995 | s-normet | nmol/l | nmol/l | 8836 | 6658 | 96% | name+unit+values | 0.06 | [0.3, 0.4, 0.4, 0.5, 0.6, 0.6, 0.7, 0.9, 1.1] | AF[0,0.9] AM[0,0.9] MF[,0.9] MM[,0.9] | N[1994];A[1120];H[433] |  | S -Normetanefriini |  | Serum |  | Normetanephrine [Moles/volume] in Serum or Plasma |
| 6996 | s-normet |  |  | 321 | 298 | 4% | name+values | 19.94 | [0.3, 0.4, 0.5, 0.5, 0.6, 0.7, 0.8, 1, 1.2] | AF[0,0.9] AM[0,0.9] | N[33];A[45];H[20] | BELOW 4% | S -Normetanefriini |  | Serum |  | Normetanephrine [Moles/volume] in Serum or Plasma |
| 6997 | s-normetanefriini | nmol/l | nmol/l | 275 | 251 | 100% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.5, 0.6, 0.6, 0.7, 0.8, 1] | AF[,0.9] AM[,0.9] | N[50];A[37] |  |  |  | Serum |  | Normetanephrine [Moles/volume] in Serum or Plasma |
| 6998 | s-nortrip | nmol/l | nmol/l | 176 | 115 | 68% | name+unit+values | 0.57 | [49, 72, 91, 114, 143, 171, 213, 338, 444] | AF[270,650] | A[75];L[38] |  | S -Nortriptyliini |  | Serum |  | Nortriptyline [Moles/volume] in Serum or Plasma |
| 6999 | s-sital | nmol/l | nmol/l | 117 | 94 | 68% | name+unit+values | 0 | [34, 54, 68, 78, 103, 131, 169, 225, 370] |  | N[17];A[11] |  | S -Sitalopraami |  | Serum |  | Citalopram [Moles/volume] in Serum or Plasma |
| 7000 | u-amfetamiini,enantiomeerit |  |  | 400 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | d-Amphetamine and l-Amphetamine [Presence] in Urine |
| 7001 | u-amfetamiinijametamfetamiini,enantiomeerienerittely |  |  | 190 | 15 | 100% | name | 100 |  |  |  | NEG 6% |  |  | Urine |  | Amphetamine and Methamphetamine enantiomers panel - Urine |
| 7002 | u-b2miglo | mg/l | mg/l | 158 | 105 | 90% | name+unit+values | 0 | [0.04, 0.08, 0.13, 0.27, 0.49, 1.46, 6.9, 26.36, 53.72] |  | N[13];A[89] |  | U -Beeta-2-mikroglobuliini |  | Urine |  | Beta-2-Microglobulin [Mass/volume] in Urine |
| 7003 | u-hb |  |  | 104 | 89 | 100% | name | 92.31 |  |  | N[14] | NEG 46%, BELOW 38% | U -Hemoglobiini |  | Urine |  | Hemoglobin [Mass/volume] in Urine |
| 7004 | ua-hb | g/l | g/l | 181 | 180 | 100% | name+unit+values | 0 | [140, 147, 154, 161, 165, 169, 175, 180, 187] |  | N[51] |  |  | Hemoglobiini; Hemoglobiini, kokonais | Umbilical artery blood |  | Hemoglobin [Mass/volume] in Arterial cord blood |
| 7005 | vb-hb-met | % | % | 66702 | 21355 | 99% | name+unit+values | 0 | [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.1] | AF[0,2] AM[0,2] MF[0,2] MM[0,2] | N[35134];A[36];L[357];H[91] |  |  | Methemoglobiini | Venous blood |  | Methemoglobin/Hemoglobin.total in Venous blood |
| 7006 | vb-hb-met |  |  | 341 | 318 | 1% | name | 78.59 |  | AM[0,2] | N[15] | BELOW 3% |  | Methemoglobiini | Venous blood |  | Methemoglobin/Hemoglobin.total in Venous blood |
| 7007 | vb-methemoglobiini | % | % | 17874 | 6409 | 99% | name+unit+values | 0.01 | [0.3, 0.4, 0.5, 0.6, 0.6, 0.7, 0.8, 0.9, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[9942];A[877] |  |  |  | Venous blood |  | Methemoglobin/Hemoglobin.total in Venous blood |
| 7008 | vb-methemoglobiini |  |  | 135 | 118 | 1% | name | 91.11 |  | AF[0,1] AM[0,1] | N[27];A[63] | BELOW 53% |  |  | Venous blood |  | Methemoglobin/Hemoglobin.total in Venous blood |

