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
Here is group 24.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3009306 | Alpha-1-Fetoprotein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,558,300 |
| 3015916 | Alpha-1-Fetoprotein [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 103,590 |
| 3000242 | Tau protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 1.000 | 0 |
| 3018980 | carBAMazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,570 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 534,400 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 6,720,790 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 394,272,380 |
| 3000081 | cloZAPine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3008832 | Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3010375 | cycloSPORINE [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 293,940 |
| 3011335 | Digoxin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,379,080 |
| 3027456 | Digoxin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 17,170,840 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,050,440 |
| 3037826 | lamoTRIgine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3033923 | Metanephrine [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 1.000 | 0 |
| 3000213 | Normetanephrine [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 1.000 | 5,830 |
| 3009340 | Metanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 11,300 |
| 3026179 | Normetanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 14,960 |
| 3022551 | Methylenedioxymethamphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 157,010 |
| 3040370 | OLANZapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3019779 | Phenytoin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 4,720 |
| 3046279 | Procalcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 3,378,780 |
| 40758705 | QUEtiapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3035509 | Tobramycin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 94,320 |
| 3052708 | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 1.000 | 5,860 |
| 3005715 | Vancomycin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,198,530 |
| 3026285 | Alpha 1 antitrypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.984 | 522,450 |
| 3003101 | Alpha 1 antitrypsin [Mass/mass] in Stool | LOINC | TRUE | /10*3 | 0.981 | 1,950 |
| 3012403 | Metanephrines [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.979 | 0 |
| 3012602 | Metanephrines [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.979 | 13,150 |
| 3021236 | Streptolysin O Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.978 | 227,730 |
| 3042810 | Amyloid beta 42 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.977 | 0 |
| 3009588 | Normetanephrine [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.966 | 0 |
| 1091996 | Metanephrine, Normetanephrine and Total metanephrines panel - 24 hour Urine | LOINC | TRUE |  | 0.966 | 0 |
| 3034154 | Transferrin.carbohydrate deficient.trisialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.966 | 0 |
| 3003031 | Transferrin.carbohydrate deficient.disialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.965 | 10,830 |
| 3965633 | Metanephrine, Normetanephrine, 3-Methoxytyramine panel - 24 hour Urine | LOINC | TRUE |  | 0.963 | 0 |
| 3026576 | Metanephrine [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.963 | 0 |
| 1988934 | Metanephrine Free [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.960 | 0 |
| 3023261 | lamoTRIgine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.957 | 96,420 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.955 | 1,125,480 |
| 3018950 | cycloSPORINE [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.954 | 31,440 |
| 3038215 | Transferrin.carbohydrate deficient.tetrasialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.953 | 0 |
| 3042027 | Normetanephrine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.953 | 21,900 |
| 3001139 | carBAMazepine free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.953 | 0 |
| 42529189 | Alpha-1-Fetoprotein [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.953 | 0 |
| 3028639 | carBAMazepine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.952 | 585,630 |
| 3039093 | Metanephrine and Normetanephrine panel - Urine | LOINC | TRUE |  | 0.950 | 0 |
| 3032155 | Metanephrine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.947 | 4,520 |
| 3042505 | cycloSPORINE [Mass/volume] in Blood --trough | LOINC | TRUE | ug/L | 0.946 | 157,500 |
| 3019965 | Metanephrine [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.945 | 67,930 |
| 3010612 | cycloSPORINE [Mass/volume] in Serum | LOINC | TRUE |  | 0.944 | 7,920 |
| 36303464 | Metanephrine, Normetanephrine and Creatinine panel - 24 hour Urine | LOINC | TRUE |  | 0.944 | 0 |
| 42869546 | Metanephrines [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.944 | 0 |
| 3009482 | Gastrin [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.943 | 0 |
| 3014717 | Alpha 1 antitrypsin [Mass/volume] in Stool | LOINC | TRUE | mg/L | 0.943 | 1,080 |
| 1617628 | carBAMazepine [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.942 | 0 |
| 3965947 | Tau protein [Mass/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | ng/L | 0.942 | 0 |
| 3020219 | cycloSPORINE+Metabolites [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.942 | 8,390 |
| 3035015 | Normetanephrine [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.941 | 78,140 |
| 21491199 | Metanephrine, Normetanephrine, 3-Methoxytyramine and Creatinine panel - 24 hour Urine | LOINC | TRUE |  | 0.940 | 0 |
| 3004511 | QUEtiapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.939 | 2,220 |
| 3016728 | Homocystine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.939 | 37,650 |
| 3038911 | Alpha-1-fetoprotein.tumor marker [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.939 | 61,060 |
| 3051287 | Alpha 1 antitrypsin [Mass/mass] in 24 hour Stool | LOINC | TRUE | /10*3 | 0.938 | 0 |
| 3007061 | Streptolysin O Ab [Units/volume] in Serum by Latex agglutination | LOINC | TRUE | 10*3.[iU]/L | 0.938 | 5,000 |
| 3027045 | Alpha 1 antitrypsin MS [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.938 | 0 |
| 3000185 | Iron saturation [Mass Fraction] in Serum or Plasma | LOINC | TRUE | % | 0.937 | 9,230,980 |
| 3009264 | Phenytoin Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.936 | 0 |
| 3010935 | Vancomycin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.936 | 0 |
| 42529190 | Alpha-1-Fetoprotein [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.936 | 445,050 |
| 3015200 | Metanephrine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.936 | 58,940 |
| 3021494 | OLANZapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.935 | 7,660 |
| 3001919 | Transferrin.carbohydrate deficient.monosialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.934 | 0 |
| 40763812 | Methylenedioxyethylamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.934 | 338,020 |
| 3018840 | Calcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.933 | 0 |
| 3006638 | Tobramycin [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.933 | 42,180 |
| 3013751 | cloZAPine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.933 | 44,920 |
| 3029979 | Tobramycin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.932 | 3,310 |
| 3002960 | cloZAPine+Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.932 | 0 |
| 3027505 | Alpha-1-Fetoprotein [Units/volume] in Amniotic fluid | LOINC | TRUE | 10*3.[iU]/L | 0.932 | 0 |
| 3040003 | cycloSPORINE [Mass/volume] in Blood --post dose | LOINC | TRUE | ug/L | 0.932 | 0 |
| 3019462 | cycloSPORINE [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.932 | 0 |
| 1617081 | carBAMazepine [Moles/volume] in Serum or Plasma --peak | LOINC | TRUE | umol/L | 0.931 | 0 |
| 3015128 | Streptolysin O Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.931 | 7,480 |
| 3022616 | Phenytoin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.930 | 1,442,670 |
| 3041060 | Methylenedioxymethamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 25,560 |
| 3021607 | Alpha-1-Fetoprotein [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.929 | 0 |
| 44817130 | Procalcitonin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.929 | 412,750 |
| 3010370 | Gastrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.929 | 0 |
| 42868555 | Amyloid beta 40 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.928 | 0 |
| 3030929 | Transferrin.carbohydrate deficient.XXX/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.928 | 0 |
| 3016851 | Normetanephrine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.927 | 71,820 |
| 3000587 | Transferrin.carbohydrate deficient.pentasialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.927 | 0 |
| 1988947 | Procalcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.927 | 0 |
| 1175777 | Alpha-1-Fetoprotein Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3029115 | Methylenedioxyamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.926 | 49,500 |
| 3006636 | Metanephrines [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.926 | 57,830 |
| 3039783 | Alpha-1-fetoprotein.tumor marker [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.925 | 561,320 |
| 3007288 | Digitoxin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.925 | 5,150 |
| 3000163 | Transferrin.carbohydrate deficient.asialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.924 | 0 |
| 3046268 | Streptolysin O Ab [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.924 | 106,530 |
| 3013480 | cycloSPORINE [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ug/L | 0.924 | 57,870 |
| 40758926 | cycloSPORINE [Mass/volume] in Blood by LC/MS/MS | LOINC | TRUE | ug/L | 0.923 | 18,700 |
| 3015737 | Metanephrines [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.923 | 40,600 |
| 3018920 | Vancomycin [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.923 | 3,716,970 |
| 46234766 | Alpha 1 antitrypsin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.922 | 0 |
| 648404 | Procalcitonin [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.922 | 0 |
| 3045191 | Normetanephrine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.922 | 0 |
| 3037585 | Homocysteine [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.921 | 101,550 |
| 3012563 | Digitoxin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.921 | 0 |
| 3012984 | Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.921 | 35,440 |
| 3045958 | Alpha-1-Fetoprotein [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 0 |
| 3003700 | Normetanephrine [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.920 | 36,310 |
| 3052829 | Alpha 1 antitrypsin [Mass/mass] in 72 hour Stool | LOINC | TRUE | /10*3 | 0.920 | 0 |
| 3044327 | Metanephrine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.919 | 0 |
| 3010975 | Alpha 1 antitrypsin SS [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.918 | 0 |
| 3004789 | Transferrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 7,008,090 |
| 3034165 | Alpha-1-Fetoprotein [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.917 | 31,510 |
| 46237011 | cycloSPORINE [Mass/volume] in Blood --1 hour post dose | LOINC | TRUE | ug/L | 0.917 | 0 |
| 44816888 | Alpha 1 antitrypsin [Mass/mass] in Stool.dried | LOINC | TRUE | /10*3 | 0.916 | 0 |
| 648067 | Alpha-1-Fetoprotein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.916 | 0 |
| 3032593 | Metanephrine and Normetanephrine panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.916 | 1,610 |
| 3051640 | Alpha 1 antitrypsin [Mass/mass] in 48 hour Stool | LOINC | TRUE | /10*3 | 0.915 | 0 |
| 3013748 | Metanephrine [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.915 | 7,970 |
| 648081 | lamoTRIgine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.915 | 0 |
| 3011961 | Ferritin [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.915 | 188,280 |
| 21494221 | Tobramycin free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 0 |
| 40763367 | lamoTRIgine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.914 | 0 |
| 40761564 | Tau protein/Protein.total in Cerebral spinal fluid | LOINC | TRUE | % | 0.914 | 0 |
| 3001127 | Alpha 1 antitrypsin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | mg/L | 0.913 | 13,250 |
| 3005886 | Vancomycin Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.913 | 0 |
| 3026346 | Alpha 1 antitrypsin SZ [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.913 | 0 |
| 3010296 | Alpha-1-Fetoprotein [Mass/volume] in Amniotic fluid | LOINC | TRUE | ug/L | 0.912 | 11,400 |
| 3020993 | Methylenedioxymethamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.912 | 113,380 |
| 40763353 | cloZAPine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.912 | 0 |
| 3025687 | Alpha-1-Antichymotrypsin [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.911 | 2,330 |
| 44816881 | Alpha 1 antitrypsin [Mass/time] in 24 hour Stool | LOINC | TRUE | mg/(24.h) | 0.911 | 0 |
| 3002148 | Methylenedioxymethamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.911 | 113,560 |
| 3038807 | Methylenedioxymethamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.910 | 7,380 |
| 3004090 | Tobramycin [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.910 | 25,660 |
| 3027569 | carBAMazepine.bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.909 | 40,380 |
| 40763387 | QUEtiapine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.909 | 0 |
| 3035727 | Normephenytoin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.907 | 0 |
| 42529211 | Digoxin [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.907 | 0 |
| 1616674 | Phenytoin [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.907 | 0 |
| 3046603 | Metanephrine Free [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.907 | 0 |
| 46235094 | Transferrin.carbohydrate deficient.pentasialo+hexasialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.906 | 0 |
| 646897 | carBAMazepine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.905 | 0 |
| 3015242 | Ferritin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.905 | 1,296,910 |
| 3030802 | Norclozapine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 649327 | Procalcitonin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.905 | 0 |
| 42529210 | Digoxin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.905 | 11,150 |
| 647790 | Streptolysin O Ab [Measurement] in Serum | LOINC | FALSE |  | 0.905 | 0 |
| 3011461 | Vancomycin [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.904 | 138,710 |
| 1617524 | Alpha-1-Fetoprotein [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 44816835 | lamoTRIgine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.903 | 0 |
| 3010424 | Ferritin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.903 | 132,980 |
| 42529191 | Alpha-1-Fetoprotein [Units/volume] in Amniotic fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 0 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 4,788,950 |
| 3021531 | Metanephrines [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.903 | 0 |
| 3040026 | Transferrin.carbohydrate deficient panel - Serum or Plasma | LOINC | TRUE |  | 0.903 | 0 |
| 43055127 | Homocyst(e)ine [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | umol/L | 0.902 | 0 |
| 3028050 | Streptolysin O Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.902 | 164,160 |
| 1616334 | Vancomycin [Mass/volume] in Serum or Plasma --2 hours post dose | LOINC | TRUE | mg/L | 0.901 | 0 |
| 1988171 | Alpha 1 antitrypsin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.901 | 0 |
| 3037525 | Digoxin Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.901 | 0 |
| 3005831 | Streptolysin O Ab [Units/volume] in Synovial fluid | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 0 |
| 40768057 | Phenytoin [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | umol/L | 0.900 | 110,400 |
| 3027183 | Alpha 1 antitrypsin ZZ [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.899 | 0 |
| 3045127 | Homocystine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.899 | 0 |
| 648763 | Alpha 1 antitrypsin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.898 | 0 |
| 44816864 | carBAMazepine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.897 | 0 |
| 40763380 | OLANZapine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.897 | 0 |
| 3023985 | carBAMazepine free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.897 | 7,440 |
| 3028415 | carBAMazepine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.896 | 0 |
| 40763023 | QUEtiapine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.895 | 0 |
| 3000149 | Gastrin [Moles/volume] in Serum or Plasma --post meal | LOINC | TRUE | pmol/L | 0.895 | 0 |
| 3017019 | Digoxin Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.893 | 11,620 |
| 645265 | Methylenedioxymethamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.891 | 78,560 |
| 43055504 | Metanephrine, Normetanephrine, 3-Methoxytyramine and Creatinine panel - Urine | LOINC | TRUE |  | 0.890 | 0 |
| 645964 | Ferritin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.890 | 0 |
| 42870325 | Hepcidin 25 amino acid peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.890 | 0 |
| 40757479 | Alpha-1-Fetoprotein [Mass/volume] in Cord blood | LOINC | TRUE | ug/L | 0.890 | 0 |
| 648951 | Digoxin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.890 | 0 |
| 1616571 | Phenytoin [Moles/volume] in Serum or Plasma --peak | LOINC | TRUE | umol/L | 0.890 | 0 |
| 36305726 | Ferritin goal [Mass/volume] Serum or Plasma | LOINC | TRUE |  | 0.890 | 0 |
| 40770912 | Metanephrine, Normetanephrine and Creatinine panel - Urine | LOINC | TRUE |  | 0.889 | 0 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.889 | 350,670 |
| 3029389 | cloZAPine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.888 | 0 |
| 40762979 | lamoTRIgine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.887 | 0 |
| 40762471 | Tobramycin [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.886 | 0 |
| 3045688 | Homocysteine cysteine disulfide [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.885 | 1,680 |
| 3052796 | Metanephrine Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.885 | 80,110 |
| 44816827 | QUEtiapine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.885 | 0 |
| 3029138 | lamoTRIgine [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | mg/L | 0.884 | 0 |
| 3003099 | Streptolysin O Ab [Units/volume] in Serum --1st specimen | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 0 |
| 3010661 | Tobramycin [Mass/volume] in Serum or Plasma --trough post extended interval dosing | LOINC | TRUE | mg/L | 0.883 | 0 |
| 3009814 | Iron saturation [Molar fraction] in Serum or Plasma | LOINC | TRUE | % | 0.883 | 308,110 |
| 3014626 | cloZAPine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.883 | 1,050 |
| 3008225 | Digoxin [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.882 | 0 |
| 37208602 | Digoxin mass concentration in serum | SNOMED | TRUE |  | 0.882 | 0 |
| 3000310 | cloZAPine+Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.881 | 9,400 |
| 40760574 | Normetanephrine Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.881 | 34,470 |
| 645619 | QUEtiapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 37208857 | Tobramycin mass concentration in serum | SNOMED | TRUE |  | 0.880 | 0 |
| 40763813 | Methylenedioxyethylamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.880 | 5,550 |
| 647124 | Alpha 1 antitrypsin [Measurement] in Stool | LOINC | FALSE |  | 0.880 | 0 |
| 3041404 | Ferritin [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.879 | 1,065,490 |
| 3011946 | Mephenytoin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.879 | 0 |
| 645421 | cloZAPine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.878 | 0 |
| 3011901 | Tau protein [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.876 | 0 |
| 3005893 | Phenytoin Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.875 | 224,660 |
| 648056 | Phenytoin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.875 | 0 |
| 3003701 | Tobramycin [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.875 | 0 |
| 645478 | OLANZapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.874 | 0 |
| 40762905 | Methylenedioxyethylamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.874 | 9,980 |
| 37161966 | Procalcitonin mass concentration in serum | SNOMED | TRUE |  | 0.874 | 0 |
| 40758998 | Homocysteine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.874 | 8,990 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.873 | 34,820 |
| 40761986 | Calcitonin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.873 | 0 |
| 3029321 | OLANZapine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.873 | 0 |
| 3015881 | Streptolysin O Ab [Units/volume] in Serum --2nd specimen | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 46236071 | Metanephrine.free and Normetanephrine.free and 3-Methoxytyramine.free panel - Serum or Plasma | LOINC | TRUE |  | 0.873 | 1,380 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.872 | 16,730,830 |
| 3043102 | Amyloid beta 42 peptide [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.872 | 3,850 |
| 3052622 | Pro-hepcidin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.871 | 0 |
| 3039257 | Vancomycin [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.871 | 3,100 |
| 1617024 | Amyloid beta 42 peptide/Amyloid beta 40 peptide [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.869 | 2,500 |
| 40762631 | Calcitonin [Moles/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | pmol/L | 0.869 | 0 |
| 3035510 | Gentamicin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.869 | 148,440 |
| 37208752 | Ferritin mass concentration in plasma | SNOMED | TRUE |  | 0.869 | 0 |
| 3010989 | Calcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.869 | 111,180 |
| 37151752 | Vancomycin mass concentration in serum | SNOMED | TRUE |  | 0.868 | 0 |
| 647726 | Homocysteine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.867 | 0 |
| 3039052 | lamoTRIgine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 1,580 |
| 40762472 | Vancomycin [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.867 | 0 |
| 3035947 | Staphylolysin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 0 |
| 3021066 | Homocystine [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 18,380 |
| 37168951 | Procalcitonin mass concentration in plasma | SNOMED | TRUE |  | 0.866 | 0 |
| 37208753 | Ferritin mass concentration in serum | SNOMED | TRUE |  | 0.866 | 0 |
| 37208601 | Digoxin mass concentration in plasma | SNOMED | TRUE |  | 0.866 | 0 |
| 44786740 | Norolanzapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.866 | 0 |
| 3018086 | Chloride [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.865 | 28,740 |
| 3017622 | Homocysteine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.865 | 1,160 |
| 3020208 | cloZAPine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 1,790 |
| 3009927 | Gastrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.864 | 54,120 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.864 | 35,660 |
| 3016906 | Vancomycin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.862 | 0 |
| 40762892 | Gastrin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.860 | 0 |
| 37168953 | alpha-1 Antitrypsin mass content in faeces | SNOMED | TRUE |  | 0.857 | 0 |
| 3017821 | Norclomipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.857 | 0 |
| 46236276 | Calcitonin [Moles/volume] in Serum or Plasma --1 minute post XXX challenge | LOINC | TRUE | pmol/L | 0.857 | 0 |
| 646159 | Norclozapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.856 | 0 |
| 21491055 | Catecholamine metabolites panel - Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 40758658 | Clopenthixol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 46236277 | Calcitonin [Moles/volume] in Serum or Plasma --10 minutes post XXX challenge | LOINC | TRUE | pmol/L | 0.854 | 0 |
| 648872 | Transferrin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.854 | 0 |
| 3026864 | Gastrin [Moles/volume] in Serum or Plasma --1st specimen post XXX challenge | LOINC | TRUE | pmol/L | 0.854 | 0 |
| 46236322 | Calcitonin [Moles/volume] in Serum or Plasma --2 minutes post XXX challenge | LOINC | TRUE | pmol/L | 0.853 | 0 |
| 3018337 | Streptolysin O Ab [Presence] in Serum | LOINC | TRUE |  | 0.853 | 4,380 |
| 3017550 | Digoxin>12 hours post dose [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.852 | 3,690 |
| 46236365 | Calcitonin [Moles/volume] in Serum or Plasma --30 minutes post XXX challenge | LOINC | TRUE | pmol/L | 0.852 | 0 |
| 3037275 | Staphylococcus aureus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.851 | 0 |
| 21492571 | Gastrin [Moles/volume] in Serum or Plasma --pre XXX challenge | LOINC | TRUE | pmol/L | 0.848 | 0 |
| 40762980 | lamoTRIgine [Moles/volume] in Gastric fluid | LOINC | TRUE | umol/L | 0.846 | 0 |
| 46236364 | Calcitonin [Moles/volume] in Serum or Plasma --5 minutes post XXX challenge | LOINC | TRUE | pmol/L | 0.846 | 0 |
| 3964616 | Tau protein/Tau protein.phosphorilated 181 [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | % | 0.845 | 0 |
| 3019473 | Protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.845 | 750,640 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 1,267,800 |
| 3030197 | Calcitonin [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ng/L | 0.844 | 0 |
| 3029395 | Gastrin [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ng/L | 0.844 | 0 |
| 40763024 | QUEtiapine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.843 | 0 |
| 3002602 | Gastrin [Moles/volume] in Serum or Plasma --pre 0.2 U/kg secretin | LOINC | TRUE | pmol/L | 0.843 | 0 |
| 46236366 | Gastrin [Moles/volume] in Serum or Plasma --1 minute post XXX challenge | LOINC | TRUE | pmol/L | 0.843 | 0 |
| 3014174 | Alpha-1-Antichymotrypsin [Units/volume] in Stool | LOINC | TRUE | 10*3.[arb'U]/L | 0.843 | 0 |
| 40763164 | OLANZapine [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.840 | 0 |
| 3046750 | Metanephrine and Normetanephrine [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.839 | 12,440 |
| 1092446 | QUEtiapine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.839 | 0 |
| 3042151 | Tau protein/Amyloid beta 42 peptide [Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.837 | 1,850 |
| 40763006 | OLANZapine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.836 | 0 |
| 1761323 | Chloride [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 37208683 | Iron saturation in serum | SNOMED | TRUE |  | 0.832 | 0 |
| 37208861 | Transferrin mass concentration in serum | SNOMED | TRUE |  | 0.830 | 0 |
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.829 | 24,831,800 |
| 40760882 | Metanephrine.free and Normetanephrine.free panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.829 | 2,600 |
| 3023017 | Iron/Transferrin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | /10*6 | 0.826 | 166,840 |
| 3015399 | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.825 | 26,540 |
| 40757500 | Chloride [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.821 | 6,590 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.821 | 0 |
| 37208860 | Transferrin mass concentration in plasma | SNOMED | TRUE |  | 0.821 | 0 |
| 3007886 | Transferrin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.820 | 0 |
| 1988962 | Transferrin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.820 | 0 |
| 3027159 | OXcarbazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.818 | 0 |
| 42868556 | Amyloid beta 40 peptide [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.816 | 3,790 |
| 3052944 | ARIPiprazole [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 37171532 | Quetiapine mass concentration in serum | SNOMED | TRUE |  | 0.812 | 0 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.809 | 324,020 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 37208684 | Iron saturation in plasma | SNOMED | TRUE |  | 0.805 | 0 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.799 | 0 |
| 3048833 | Staphylolysin Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.797 | 0 |
| 3028938 | Iron [Mass/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | ug/L | 0.797 | 0 |
| 40770910 | Meperidine and Normeperidine panel - Serum or Plasma | LOINC | TRUE |  | 0.796 | 0 |
| 3053333 | Metanephrine and Normetanephrine [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.796 | 0 |
| 1092155 | Tau protein.phosphorylated 217 [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.795 | 0 |
| 3965143 | Calprotectin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.795 | 0 |
| 3045755 | Tau protein [Presence] in Body fluid | LOINC | TRUE |  | 0.792 | 0 |
| 46234960 | Protein [Mass/volume] in Cerebral spinal fluid --3rd tube | LOINC | TRUE | kg/L | 0.790 | 0 |
| 43055225 | Phosphorylated tau 181 [Mass/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | ng/L | 0.790 | 0 |
| 46234959 | Protein [Mass/volume] in Cerebral spinal fluid --2nd tube | LOINC | TRUE | kg/L | 0.788 | 0 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.788 | 0 |
| 1617460 | Apolipoprotein E [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.782 | 0 |
| 3049189 | Streptococcus sp exoenzyme Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.781 | 0 |
| 3008019 | Hyaluronidase Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.780 | 0 |
| 4097887 | Digoxin blood measurement | SNOMED | TRUE |  | 0.776 | 5,520 |
| 1617650 | Phosphorylated tau 181/Amyloid beta 42 peptide [Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.776 | 0 |
| 4023132 | Vanadium measurement | SNOMED | TRUE |  | 0.775 | 0 |
| 3033770 | Staphylococcus aureus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.772 | 0 |
| 1617205 | lamoTRIgine [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.771 | 0 |
| 3051055 | Staphylolysin Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.771 | 0 |
| 4104254 | Digoxin measurement | SNOMED | TRUE |  | 0.770 | 500,430 |
| 3016115 | Histidine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.768 | 30,640 |
| 3040470 | HLA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.761 | 0 |
| 46235396 | Heptacarboxylporphyrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.756 | 0 |
| 3004146 | Actinobacillus pleuropneumoniae Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.755 | 0 |
| 3018561 | Haemophilus influenzae Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.755 | 0 |
| 42868683 | Haptoglobin [Moles/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.753 | 8,270 |
| 3024474 | Albumin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.750 | 109,580 |
| 4275194 | Digoxin level - finding | SNOMED | TRUE |  | 0.742 | 0 |
| 3016332 | Digitoxin [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.718 | 0 |
| 4250652 | Digitoxin measurement | SNOMED | TRUE |  | 0.712 | 0 |
| 647888 | Vanadium [Measurement] in Urine | LOINC | FALSE |  | 0.706 | 0 |
| 3021209 | Vanadium [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.704 | 0 |
| 3016748 | Vanadium [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.697 | 0 |
| 3029928 | Vanadium [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.694 | 0 |
| 3029642 | Vanadium [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.693 | 0 |
| 36304387 | Vanadium [Mass/volume] in Specimen | LOINC | TRUE | ug/L | 0.686 | 0 |
| 3029616 | Vanadium [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.681 | 0 |
| 37169641 | Vanadium molar concentration in urine | SNOMED | TRUE |  | 0.677 | 0 |
| 36305110 | Vanadium [Mass/mass] in Specimen | LOINC | TRUE | /10*6 | 0.676 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 977 | ab-cl | mmol/l | mmol/l | 1123 | 636 | 100% | name+unit+values | 0 | [97, 100, 102, 104, 105, 106, 108, 109, 111] | AM[96,111] | A[193] |  |  | Kloridi | Arterial blood | Clearance | Chloride [Moles/volume] in Arterial blood |
| 978 | ab-kloridi | mmol/l | mmol/l | 656 | 404 | 99% | name+unit+values | 0 | [95, 99, 101, 103, 105, 106, 107, 109, 111] |  | L[73];H[58] |  |  |  | Arterial blood |  | Chloride [Moles/volume] in Arterial blood |
| 979 | b-cl | mmol/l | mmol/l | 51876 | 8127 | 87% | name+unit+values | 0 | [99, 102, 104, 105, 106, 107, 108, 110, 112] | AF[99,109] AM[99,109] MF[99,109] MM[99,109] | A[15283] |  |  | Kloridi | Blood | Clearance | Chloride [Moles/volume] in Blood |
| 980 | b-cl |  |  | 8069 | 1488 | 13% | name | 100 |  | AF[99,109] AM[99,109] | A[2840] |  |  | Kloridi | Blood | Clearance | Chloride [Moles/volume] in Blood |
| 981 | b-cya | ug/l | ug/l | 26833 | 1238 | 95% | name+unit+values | 0.15 | [61, 72, 82, 90, 99, 111, 129, 162, 223] |  | N[241] |  | B -Syklosporiini A |  | Blood |  | Cyclosporine [Mass/volume] in Blood |
| 982 | b-cya |  |  | 1532 | 509 | 5% | name+values | 78.59 | [62, 73, 79, 87, 95, 105, 118, 152, 199] |  |  | BELOW 38% | B -Syklosporiini A |  | Blood |  | Cyclosporine [Mass/volume] in Blood |
| 983 | b-digoks |  |  | 670 | 339 | 100% | name | 100 |  |  | N[21] | POS 84% | B -Digoksiini |  | Blood |  | Digoxin [Presence] in Blood |
| 984 | b-kloridi | mmol/l | mmol/l | 11703 | 2776 | 99% | name+unit+values | 0 | [97, 100, 102, 104, 105, 106, 107, 108, 110] | AF[99,109] AM[99,109] | N[2510];A[2206];L[604];H[354] |  |  |  | Blood |  | Chloride [Moles/volume] in Blood |
| 985 | desmetyyliklotsapiini | nmol/l | nmol/l | 1484 | 101 | 97% | name+unit+values | 0 | [350, 513, 643, 756, 879, 1030, 1168, 1368, 1692] |  | N[20] |  |  |  |  |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 986 | du-metnef | umol | umol | 933 | 844 | 50% | name+unit+values | 0.43 | [0.3, 0.4, 0.4, 0.5, 0.6, 0.6, 0.7, 0.8, 1] | AF[0.1,1.4] AM[0.1,1.4] | N[120];A[28] |  | dU-Metanefriini |  | 24-hour urine |  | Metanephrine [Moles/time] in 24 hour Urine |
| 987 | du-metnor |  |  | 1475 | 1306 | 100% | name | 100 |  |  | N[120] |  | dU-Metanefriini ja normetanefriini |  | 24-hour urine |  | Metanephrine and Normetanephrine panel - 24 hour Urine |
| 988 | du-normet | umol | umol | 948 | 841 | 50% | name+unit+values | 0.21 | [0.9, 1.1, 1.3, 1.5, 1.7, 1.9, 2.2, 2.6, 3.3] | AF[0.5,4.2] AM[0.5,4.2] | N[102];A[55] |  | dU-Normetanefriini |  | 24-hour urine |  | Normetanephrine [Moles/time] in 24 hour Urine |
| 989 | f-antitry | ug/g | ug/g | 568 | 309 | 80% | name+unit+values | 0.88 | [43, 70, 100, 120, 150, 180, 220, 290, 440] | AF[,268] | N[226];A[95];H[27] |  | F -Alfa-1-antitrypsiini |  | Feces |  | Alpha-1-Antitrypsin [Mass/mass] in Stool |
| 990 | fp-transf | g/l | g/l | 175849 | 64067 | 99% | name+unit+values | 0.02 | [1.55, 1.77, 1.9, 2.07, 2.2, 2.35, 2.5, 2.7, 3] | AF[1.9,3.3] AM[1.9,3.3] MF[1.75,3.13] MM[1.9,3.3] | N[54646];A[30506];L[16595];LL[12];H[3276] |  | fP-Transferriini |  | Fasting plasma |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 991 | fp-transf |  |  | 1254 | 1047 | 1% | name | 100 |  | AF[1.9,3.5] AM[1.9,3.5] | N[27];A[12] | BELOW <1% | fP-Transferriini |  | Fasting plasma |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 992 | fp-transferriini | g/l | g/l | 6103 | 3403 | 92% | name+unit+values | 0 | [1.6, 1.8, 1.98, 2.1, 2.25, 2.4, 2.55, 2.75, 3] | AF[1.75,3.13] AM[1.75,3.13] | N[204];A[1526];H[7] |  |  |  | Fasting plasma |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 993 | fp-transferriini |  |  | 528 | 462 | 8% | name+values | 11.55 | [1.8, 2.1, 2.2, 2.4, 2.5, 2.6, 2.8, 2.9, 3.1] | AF[2,3.6] AM[2,3.6] | N[385];A[82] |  |  |  | Fasting plasma |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 994 | fs-ct | pmol/l | pmol/l | 660 | 116 | 60% | name+unit+values | 2.42 | [1.5, 3.8, 8.6, 18.8, 38.9, 80, 173.1, 298, 1121] |  | N[16];A[409];H[112] |  | fS-Kalsitoniini |  | Fasting serum | Confirmation, confirmatory test | Calcitonin [Moles/volume] in Serum or Plasma --fasting |
| 995 | fs-gastr | pmol/l | pmol/l | 1226 | 667 | 84% | name+unit+values | 0.08 | [7, 9, 11, 13, 17, 25, 39, 70.5, 144.4] | AF[6.2,54.8] | N[199];A[270];H[40] |  | fS-Gastriini |  | Fasting serum |  | Gastrin [Moles/volume] in Serum or Plasma --fasting |
| 996 | fs-transf | % | % | 518 | 427 | 2% | name+unit+values | 0 | [13, 18, 21, 24, 27, 30, 33, 38, 45] | AF[15,50] AM[15,50] | N[449] |  | fS-Transferriini |  | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 997 | fs-transf | g/l | g/l | 31803 | 15728 | 96% | name+unit+values | 0 | [1.7, 1.9, 2.1, 2.2, 2.4, 2.5, 2.7, 2.83, 3.11] | AF[1.8,3.2] AM[1.8,3.2] MF[2,3.6] MM[2,3.6] | N[4729];A[5619];L[571];H[541] |  | fS-Transferriini |  | Fasting serum |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 998 | fs-transf |  |  | 769 | 507 | 2% | name+values | 77.37 | [1.9, 2.16, 2.35, 2.49, 2.67, 2.79, 2.98, 3.3, 3.6] | AF[1.8,3.2] AM[1.8,3.2] | N[9];A[160];L[14];H[17] |  | fS-Transferriini |  | Fasting serum |  | Transferrin [Mass/volume] in Serum or Plasma --fasting |
| 999 | klotsapiini | nmol/l | nmol/l | 899 | 190 | 92% | name+unit+values | 0 | [659, 877, 1078, 1293, 1446, 1615, 1817, 2072, 2466] | AF[1100,1800] | N[19];A[552] |  |  |  |  |  | Clozapine [Moles/volume] in Serum or Plasma |
| 1000 | li-bam42 | ng/l | ng/l | 2111 | 2062 | 71% | name+unit+values | 0.38 | [342, 426, 497, 593, 671, 778, 887, 1057, 1331] | AF[598,] AM[598,] | N[317];A[554];L[272];H[6] |  | Li-Beeta-amyloidi 42 proteiini |  | Cerebrospinal fluid |  | Beta amyloid 42 peptide [Mass/volume] in Cerebral spinal fluid |
| 1001 | li-bam42 |  |  | 852 | 834 | 29% | name+values | 77.11 | [302, 375, 447, 506, 570, 617, 710, 811, 1095] | AF[598,] AM[598,] | N[48];A[96];H[12] | ABOVE 6%, BELOW 1% | Li-Beeta-amyloidi 42 proteiini |  | Cerebrospinal fluid |  | Beta amyloid 42 peptide [Mass/volume] in Cerebral spinal fluid |
| 1002 | li-fostau | ng/l | ng/l | 2142 | 2093 | 73% | name+unit+values | 0.33 | [12, 16, 20, 24, 30, 36, 45, 57, 79.8] | AF[,56.6] AM[,63] | N[435];A[369];H[221] |  | Li-Fosfo-tau proteiini |  | Cerebrospinal fluid |  | Tau protein.phosphorylated [Mass/volume] in Cerebral spinal fluid |
| 1003 | li-fostau |  |  | 802 | 786 | 27% | name+values | 75.69 | [30, 38.5, 46.4, 54, 62, 78.8, 88.2, 98, 124] | AF[,56.6] AM[,61] | N[20];A[95];H[10] | BELOW 6% | Li-Fosfo-tau proteiini |  | Cerebrospinal fluid |  | Tau protein.phosphorylated [Mass/volume] in Cerebral spinal fluid |
| 1004 | li-tau | ng/l | ng/l | 2177 | 2127 | 74% | name+unit+values | 0.28 | [130, 162, 189, 216, 246, 288, 347, 424, 550] | AF[,400] AM[,400] | N[409];A[443];H[242] |  | Li-Tau proteiini |  | Cerebrospinal fluid |  | Tau protein [Mass/volume] in Cerebral spinal fluid |
| 1005 | li-tau |  |  | 775 | 758 | 26% | name+values | 74.45 | [204, 247, 301, 362, 421, 505, 566, 641, 763] | AF[,405] AM[,405] | N[17];A[105];H[14] | ABOVE 1%, BELOW 2% | Li-Tau proteiini |  | Cerebrospinal fluid |  | Tau protein [Mass/volume] in Cerebral spinal fluid |
| 1006 | p-cl | mmol/l | mmol/l | 456928 | 58130 | 100% | name+unit+values | 0.01 | [98, 101, 103, 104, 105, 107, 108, 109, 111] | AF[99,111] AM[99,111] MF[93,113] MM[93,113] | N[228595];A[21642];L[31166];LL[402];H[31980];HH[16] |  | P -Kloridi |  | Plasma | Clearance | Chloride [Moles/volume] in Serum or Plasma |
| 1007 | p-cl |  |  | 2114 | 1693 | 0% | name+values | 75.21 | [97, 100, 102, 104, 105, 106, 107, 108, 110] | AF[96,111] AM[96,111] MF[96,111] MM[96,111] | N[179];A[153];L[21];H[6] | BELOW <1% | P -Kloridi |  | Plasma | Clearance | Chloride [Moles/volume] in Serum or Plasma |
| 1008 | p-digoks | nmol/l | nmol/l | 889 | 307 | 82% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.3, 1.7] | AF[1,2.6] AM[1,2.6] | N[147];A[570] |  | P -Digoksiini |  | Plasma |  | Digoxin [Moles/volume] in Serum or Plasma |
| 1009 | p-ferrit | ug/l | ug/l | 540652 | 166097 | 99% | name+unit+values | 0.01 | [14, 23, 33, 47, 65, 92, 134, 210, 389] | AF[13,150] AM[30,400] MF[6,70] MM[6,320] | N[150042];A[101851];L[29528];H[46406] |  | P -Ferritiini |  | Plasma |  | Ferritin [Mass/volume] in Serum or Plasma |
| 1010 | p-ferrit |  |  | 6599 | 5533 | 1% | name | 100 |  | AF[15,125] AM[30,400] MF[6,70] MM[6,320] | N[158];A[470];L[857];H[54] | ABOVE <1%, BELOW 19% | P -Ferritiini |  | Plasma |  | Ferritin [Mass/volume] in Serum or Plasma |
| 1011 | p-ferritiini | ug/l | ug/l | 18667 | 10201 | 100% | name+unit+values | 0 | [15, 23, 33, 45, 61, 84, 122, 185, 327] | AF[13,150] AM[30,400] | N[4857];A[4482];L[590];H[818] |  |  |  | Plasma |  | Ferritin [Mass/volume] in Serum or Plasma |
| 1012 | p-hcyst | umol/l | umol/l | 4597 | 3282 | 96% | name+unit+values | 0.02 | [6.6, 7.8, 8.9, 10, 11, 12, 14, 17, 22] | AF[0,15] AM[0,15] MF[0,15] MM[0,15] | N[1575];A[675];L[11];H[634] |  | P -Homokysteiini |  | Plasma |  | Homocysteine [Moles/volume] in Serum or Plasma |
| 1013 | p-pct | ng/ml | ng/ml | 1499 | 842 | 5% | name+unit+values | 0 | [0.1, 0.1, 0.2, 0.3, 0.4, 0.6, 1.2, 2.7, 9.2] | AF[0,0.5] AM[0,0.5] | A[563] |  | P -Prokalsitoniini |  | Plasma |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 1014 | p-pct | ug/l | ug/l | 27026 | 14028 | 91% | name+unit+values | 0.87 | [0.07, 0.1, 0.13, 0.18, 0.26, 0.39, 0.66, 1.35, 4.91] | AF[0,0.05] AM[0,0.05] MF[0,0.05] MM[,0.05] | N[184];A[16846];H[5003] |  | P -Prokalsitoniini |  | Plasma |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 1015 | p-pct |  |  | 1156 | 925 | 4% | name | 100 |  | AF[0,0.05] AM[0,0.05] | N[100];A[61];H[65] | ABOVE 2%, BELOW 76% | P -Prokalsitoniini |  | Plasma |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 1016 | p-prokalsitoniini | ug/l | ug/l | 2400 | 1480 | 93% | name+unit+values | 0 | [0.07, 0.1, 0.14, 0.19, 0.27, 0.42, 0.68, 1.38, 4.48] | AF[0,0.05] AM[0,0.05] | N[26];A[1470];H[812] |  |  |  | Plasma |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 1017 | pt-v |  |  | 910 | 909 | 100% | name | 100 |  |  |  |  |  | Vanadiini | Patient | Free or unconjugated | Vanadium |
| 1018 | s-afp | u/ml | u/ml | 19371 | 6352 | 74% | name+unit+values | 1.2 | [1.8, 2.1, 2.6, 3, 3.6, 4.3, 5.6, 7.8, 22.2] | AF[0,7] AM[0,7] MF[0,9] MM[0,9] | N[5339];A[2053];H[1600] |  | S -Alfa-1-fetoproteiini |  | Serum |  | Alpha-1-Fetoprotein [Units/volume] in Serum or Plasma |
| 1019 | s-afp | ug/l | ug/l | 2638 | 984 | 10% | name+unit+values | 0.19 | [2, 2, 3, 4, 4, 5, 7, 10, 20] | AF[,8] AM[,8] | N[92];A[617];H[32] |  | S -Alfa-1-fetoproteiini |  | Serum |  | Alpha-1-Fetoprotein [Mass/volume] in Serum or Plasma |
| 1020 | s-afp |  |  | 4293 | 2218 | 16% | name+values | 81.16 | [2, 2, 3, 3, 4, 4, 5, 6.3, 9.9] | AF[0,7] AM[0,7] MF[0,9] MM[0,5.8] | N[1174];A[84];H[28] | ABOVE <1%, BELOW 74% | S -Alfa-1-fetoproteiini |  | Serum |  | Alpha-1-Fetoprotein [Units/volume] in Serum or Plasma |
| 1021 | s-alfa-1-fetoproteiini | u/ml | u/ml | 718 | 370 | 76% | name+unit+values | 0 | [1.8, 2.3, 2.7, 3, 3.7, 4.6, 5.7, 7.7, 29.7] | AM[0,7] | N[19];A[164];H[15] |  |  |  | Serum |  | Alpha-1-Fetoprotein [Units/volume] in Serum or Plasma |
| 1022 | s-antitry | g/l | g/l | 7081 | 6538 | 92% | name+unit+values | 0.11 | [1.11, 1.23, 1.3, 1.4, 1.45, 1.51, 1.6, 1.73, 1.96] | AF[0.96,1.78] AM[0.96,1.78] MF[0.96,1.78] MM[0.96,1.78] | N[1448];A[1122];L[101];H[261] |  | S -Alfa-1-antitrypsiini |  | Serum |  | Alpha-1-Antitrypsin [Mass/volume] in Serum or Plasma |
| 1023 | s-antitry |  |  | 645 | 614 | 8% | name+values | 14.88 | [1, 1.18, 1.3, 1.3, 1.4, 1.5, 1.6, 1.8, 2] | AF[0.96,1.78] AM[0.96,1.78] | N[10];A[156];L[6];H[16] | BELOW 1% | S -Alfa-1-antitrypsiini |  | Serum |  | Alpha-1-Antitrypsin [Mass/volume] in Serum or Plasma |
| 1024 | s-ast | iu/ml | iu/ml | 2545 | 2308 | 45% | name+unit+values | 0 | [53, 67.2, 79, 94, 113, 141, 179, 244, 415] | AF[,200] AM[,300] | N[576];A[239];H[252];HH[11] |  | S -Antistreptolysiini |  | Serum |  | Streptolysin O Ab [Units/volume] in Serum |
| 1025 | s-ast |  |  | 2725 | 2536 | 48% | name+values | 94.09 | [62, 73, 91, 106, 143, 200, 237, 400, 721] | AF[,300] AM[,300] MF[,200] MM[,300] | N[645];A[29];H[19] | BELOW 91% | S -Antistreptolysiini |  | Serum |  | Streptolysin O Ab [Units/volume] in Serum |
| 1026 | s-asta |  |  | 2348 | 2117 | 90% | name | 99.36 |  | AF[,2] AM[,2] | N[642];A[18];H[11] | POS <1%, NEG 11%, ABOVE <1%, BELOW 83% | S -Antistafylolysiini |  | Serum |  | Staphylococcus aureus alpha hemolysin Ab [Units/volume] in Serum |
| 1027 | s-cdt | % | % | 104813 | 59642 | 97% | name+unit+values | 0.03 | [0.8, 1.1, 1.3, 1.4, 1.5, 1.6, 1.7, 1.9, 2.3] | AF[0,2.5] AM[0,2.5] MF[0,2.5] MM[,2.5] | N[21738];A[6025];H[4601];HH[10] |  | S -Desialotransferriini |  | Serum |  | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma |
| 1028 | s-cdt |  |  | 3140 | 2549 | 3% | name | 100 |  | AF[0,2.5] AM[0,2.5] | N[332];A[16] | BELOW 7% | S -Desialotransferriini |  | Serum |  | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma |
| 1029 | s-desialotransferriini | % | % | 1109 | 849 | 93% | name+unit+values | 0.09 | [0.6, 0.7, 0.9, 1.1, 1.3, 1.5, 1.6, 1.8, 2.1] | AF[0,1.29] AM[0,2.5] | N[818];A[67];H[17] |  |  |  | Serum |  | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma |
| 1030 | s-desmetyyliklotsapiini | nmol/l | nmol/l | 2873 | 507 | 96% | name+unit+values | 0 | [262, 462, 582, 705, 837, 964, 1123, 1306, 1594] |  | N[12] |  |  |  | Serum |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 1031 | s-digoks | nmol/l | nmol/l | 24082 | 7304 | 87% | name+unit+values | 0.11 | [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.4] | AF[0.6,1.1] AM[0.6,1.1] | N[3214];A[6328];L[2435];H[1379];HH[27] |  | S -Digoksiini |  | Serum |  | Digoxin [Moles/volume] in Serum or Plasma |
| 1032 | s-digoks | ug/l | ug/l | 652 | 284 | 2% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.1, 1.3] | AF[0.7,1.8] AM[0.8,2] | A[358] |  | S -Digoksiini |  | Serum |  | Digoxin [Mass/volume] in Serum or Plasma |
| 1033 | s-digoks |  |  | 2846 | 2025 | 10% | name | 100 |  | AF[0.6,1.1] AM[0.6,1.1] | N[24];A[1571];L[755] | BELOW 82% | S -Digoksiini |  | Serum |  | Digoxin [Moles/volume] in Serum or Plasma |
| 1034 | s-digoksiini | nmol/l | nmol/l | 818 | 383 | 81% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.1, 1.4] | AF[0.6,1.1] AM[0.6,1.1] | N[249];A[228];L[36];H[32] |  |  |  | Serum |  | Digoxin [Moles/volume] in Serum or Plasma |
| 1035 | s-dmklots | nmol/l | nmol/l | 15797 | 1572 | 59% | name+unit+values | 0.18 | [356, 495, 612, 727, 850, 986, 1141, 1337, 1634] |  | N[661] |  | S -Desmetyyliklotsapiini |  | Serum |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 1036 | s-dmklots | umol/l | umol/l | 9715 | 1092 | 36% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1, 1.2, 1.5] |  | N[704] |  | S -Desmetyyliklotsapiini |  | Serum |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 1037 | s-dmklots |  |  | 1173 | 543 | 4% | name | 100 |  |  | N[27] | BELOW 33% | S -Desmetyyliklotsapiini |  | Serum |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 1038 | s-fenyt | umol/l | umol/l | 1456 | 452 | 82% | name+unit+values | 0.07 | [16, 26, 34, 39, 45, 50, 57, 65, 78] | AF[40,80] AM[40,80] | N[104];A[589];L[108];H[26] |  | S -Fenytoiini |  | Serum |  | Phenytoin [Moles/volume] in Serum or Plasma |
| 1039 | s-ferrit | ug/l | ug/l | 256560 | 105831 | 98% | name+unit+values | 0 | [14, 22, 30.9, 40, 51, 65, 85.3, 120, 194] | AF[13,150] AM[28,370] MF[10,150] MM[22,322] | N[81784];A[18883];AA[8];L[10953];H[14089] |  | S -Ferritiini |  | Serum |  | Ferritin [Mass/volume] in Serum or Plasma |
| 1040 | s-ferrit |  |  | 4646 | 3564 | 2% | name+values | 83.21 | [6, 8, 10, 15, 27.7, 70.7, 145, 224, 371] | AF[15,125] AM[20,195] | N[87];A[954];L[1764] | ABOVE <1%, BELOW 55% | S -Ferritiini |  | Serum |  | Ferritin [Mass/volume] in Serum or Plasma |
| 1041 | s-ferritiini | ug/l | ug/l | 751 | 465 | 98% | name+unit+values | 0.8 | [9, 14, 20, 30, 40, 55, 71, 100, 167] | AF[10,291] | N[603];A[134] |  |  |  | Serum |  | Ferritin [Mass/volume] in Serum or Plasma |
| 1042 | s-hepsid | nmol/l | nmol/l | 946 | 562 | 83% | name+unit+values | 0.42 | [1, 2, 3.1, 4.2, 5.3, 6.8, 8.4, 11.2, 15.9] | AF[0.4,9.2] AM[1.1,15.6] | N[278];A[89];L[17];H[117] |  | S -Hepsidiini |  | Serum |  | Hepcidin [Moles/volume] in Serum or Plasma |
| 1043 | s-karba | umol/l | umol/l | 3581 | 1194 | 76% | name+unit+values | 0.06 | [18, 22, 25, 28, 30, 33, 35, 39, 44] | AF[20,50] AM[20,50] | N[524];A[620];L[113];H[114] |  | S -Karbamatsepiini |  | Serum |  | Carbamazepine [Moles/volume] in Serum or Plasma |
| 1044 | s-karba |  |  | 1125 | 643 | 24% | name+values | 59.64 | [18, 22, 26, 28, 30, 32, 34, 38, 42] | AF[20,40] AM[20,40] | N[27];A[343];L[136];H[12] | BELOW 33% | S -Karbamatsepiini |  | Serum |  | Carbamazepine [Moles/volume] in Serum or Plasma |
| 1045 | s-ketiap | nmol/l | nmol/l | 721 | 439 | 74% | name+unit+values | 0 | [92, 168, 246, 330, 416, 519, 660, 889, 1343] | AF[260,1300] AM[260,1300] | N[95];A[167];L[73];H[27] |  | S -Ketiapiini |  | Serum |  | Quetiapine [Moles/volume] in Serum or Plasma |
| 1046 | s-klotsa | nmol/l | nmol/l | 44279 | 2760 | 66% | name+unit+values | 0.07 | [582, 865, 1092, 1310, 1517, 1734, 1981, 2300, 2780] | AF[1100,1800] AM[1100,1800] | N[9759];A[5066];L[1480];H[1742] |  | S -Klotsapiini |  | Serum |  | Clozapine [Moles/volume] in Serum or Plasma |
| 1047 | s-klotsa | umol/l | umol/l | 10936 | 1193 | 16% | name+unit+values | 0 | [0.5, 0.7, 0.9, 1.1, 1.3, 1.5, 1.8, 2, 2.5] | AF[1.1,1.8] AM[1.1,1.8] | N[587];A[5554];L[186];H[81];HH[6] |  | S -Klotsapiini |  | Serum |  | Clozapine [Moles/volume] in Serum or Plasma |
| 1048 | s-klotsa |  |  | 11944 | 1582 | 18% | name | 100 |  | AF[1.1,1.8] AM[1.1,1.8] | N[140];A[292];L[28] | BELOW 5% | S -Klotsapiini |  | Serum |  | Clozapine [Moles/volume] in Serum or Plasma |
| 1049 | s-klotsapiini | nmol/l | nmol/l | 2618 | 476 | 85% | name+unit+values | 0 | [643, 919, 1160, 1366, 1555, 1771, 2020, 2340, 2890] | AF[1100,1800] AM[1100,1800] | N[198];A[1093];L[109];H[166] |  |  |  | Serum |  | Clozapine [Moles/volume] in Serum or Plasma |
| 1050 | s-lamotri | umol/l | umol/l | 2753 | 1293 | 87% | name+unit+values | 0.07 | [5.1, 7.8, 10, 12.8, 15.2, 18, 22, 26.8, 34] | AF[12,59] AM[12,59] | N[560];A[323];L[22] |  | S -Lamotrigiini |  | Serum |  | Lamotrigine [Moles/volume] in Serum or Plasma |
| 1051 | s-metnef | nmol/l | nmol/l | 5838 | 4565 | 77% | name+unit+values | 2.31 | [0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[0,0.5] AM[0,0.5] MF[,0.5] MM[,0.5] | N[1245];A[89];H[40] |  |  | Metanefriini | Serum |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 1052 | s-metnef |  |  | 1727 | 1372 | 23% | name+values | 87.61 | [0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[0,0.5] AM[0,0.5] | N[367] | BELOW 86% |  | Metanefriini | Serum |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 1053 | s-metnor | nmol/l | nmol/l | 999 | 772 | 13% | name+unit | 100 |  |  |  |  | S -Metanefriini ja normetanefriini |  | Serum |  | Metanephrine and Normetanephrine panel - Serum or Plasma |
| 1054 | s-metnor |  |  | 6622 | 5036 | 87% | name | 100 |  |  | N[124] |  | S -Metanefriini ja normetanefriini |  | Serum |  | Metanephrine and Normetanephrine panel - Serum or Plasma |
| 1055 | s-normet | nmol/l | nmol/l | 8836 | 6658 | 96% | name+unit+values | 0.06 | [0.3, 0.4, 0.4, 0.5, 0.6, 0.6, 0.7, 0.9, 1.1] | AF[0,0.9] AM[0,0.9] MF[,0.9] MM[,0.9] | N[1994];A[1120];H[433] |  | S -Normetanefriini |  | Serum |  | Normetanephrine [Moles/volume] in Serum or Plasma |
| 1056 | s-olants | nmol/l | nmol/l | 4375 | 1714 | 87% | name+unit+values | 0.07 | [53, 75, 97, 119, 142, 166, 195, 235, 289] | AF[64,256] AM[64,256] | N[815];A[776];L[206];H[239] |  | S -Olantsapiini |  | Serum |  | Olanzapine [Moles/volume] in Serum or Plasma |
| 1057 | s-olants |  |  | 647 | 391 | 13% | name+values | 34.47 | [61, 87, 114, 135, 159, 188, 219, 262, 324] | AF[65,260] AM[65,260] | N[27];A[184];L[21];H[40] | BELOW 15% | S -Olantsapiini |  | Serum |  | Olanzapine [Moles/volume] in Serum or Plasma |
| 1058 | s-pct | ug/l | ug/l | 4513 | 2740 | 77% | name+unit+values | 0 | [0.06, 0.09, 0.12, 0.17, 0.23, 0.34, 0.54, 1, 3.05] | AF[,0.05] AM[,0.05] MF[,0.05] | N[8];A[3267];H[655] |  | S -Prokalsitoniini |  | Serum |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 1059 | s-pct |  |  | 1382 | 588 | 23% | name+values | 91.53 | [1.4, 2, 10.1, 11.9, 16, 23.7, 28.7, 42.9, 69.5] | AF[,0.05] AM[,0.05] | N[42];A[544] | ABOVE 1%, BELOW 25% | S -Prokalsitoniini |  | Serum |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 1060 | s-tob | mg/l | mg/l | 845 | 330 | 60% | name+unit+values | 1.18 | [0.3, 0.5, 0.6, 0.8, 1, 1.3, 1.5, 1.9, 2.9] |  | N[141];A[75] |  | S -Tobramysiini |  | Serum |  | Tobramycin [Mass/volume] in Serum or Plasma |
| 1061 | s-tob |  |  | 571 | 251 | 40% | name | 82.14 |  |  | N[86] | BELOW 78% | S -Tobramysiini |  | Serum |  | Tobramycin [Mass/volume] in Serum or Plasma |
| 1062 | s-van | mg/l | mg/l | 39013 | 6289 | 96% | name+unit+values | 0.08 | [7, 8.7, 10, 11.2, 12.5, 13.8, 15, 17, 20] | AF[5,18] AM[5,18] | N[6438];A[3033];L[105];LL[86];H[264] |  | S -Vankomysiini |  | Serum |  | Vancomycin [Mass/volume] in Serum or Plasma |
| 1063 | s-van |  |  | 1816 | 944 | 4% | name | 100 |  | AF[5,18] AM[5,18] | N[143];A[220];L[12] | BELOW 45% | S -Vankomysiini |  | Serum |  | Vancomycin [Mass/volume] in Serum or Plasma |
| 1064 | ts-digoks |  |  | 670 | 339 | 100% | name | 100 |  |  | N[21] | POS 26% | Ts-Digoksiini |  | Tissue |  | Digoxin in Tissue |
| 1065 | u-mdma-o |  |  | 8103 | 3696 | 100% | name | 100 |  |  | N[4347];A[44] | POS 3%, NEG 94% | U -Metyleenidioksimetamfetamiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Methylenedioxymethamphetamine [Presence] in Urine |

