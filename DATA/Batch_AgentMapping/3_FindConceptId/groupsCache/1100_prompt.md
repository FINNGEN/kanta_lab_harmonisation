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
Here is group 1100.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3027035 | Albumin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 1.000 | 136,390 |
| 3012516 | Albumin [Mass/volume] in Urine | LOINC | TRUE | g/L | 1.000 | 18,841,060 |
| 3026692 | Albumin [Mass/volume] in Peritoneal fluid | LOINC | TRUE | g/L | 1.000 | 117,040 |
| 3011544 | Albumin [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 1.000 | 41,740 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 246,772,240 |
| 3022756 | Ceruloplasmin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 426,670 |
| 3014702 | Chromogranin A [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 26,030 |
| 3000081 | cloZAPine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3008832 | Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3027456 | Digoxin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,050,440 |
| 3016244 | Insulin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 993,040 |
| 3009413 | Insulin [Units/volume] in Serum or Plasma --fasting | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 196,340 |
| 3023091 | Interleukin 6 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 48,020 |
| 3004202 | Nitrofurantoin [Susceptibility] | LOINC | TRUE |  | 1.000 | 1,500,250 |
| 3017821 | Norclomipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3006899 | Norfloxacin [Susceptibility] | LOINC | TRUE |  | 1.000 | 76,070 |
| 3040370 | OLANZapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3027159 | OXcarbazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3019779 | Phenytoin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 4,720 |
| 3013742 | Prealbumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,829,810 |
| 3018851 | Theophylline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3005715 | Vancomycin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,198,530 |
| 3009172 | Alanine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 36,790 |
| 3007424 | Albumin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 1.000 | 251,470 |
| 3036152 | Amikacin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 28,680 |
| 3035510 | Gentamicin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 148,440 |
| 3014345 | clomiPRAMINE [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3008575 | Glycine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 30,640 |
| 3004254 | Isoleucine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 30,650 |
| 3006889 | Leucine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 30,650 |
| 40763013 | Perphenazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3022813 | Phenylalanine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 584,740 |
| 3004955 | Tyrosine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 155,310 |
| 3007430 | Valine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 30,650 |
| 3045519 | Venlafaxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 37021200 | Orexin-A [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.992 | 0 |
| 3009264 | Phenytoin Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.969 | 0 |
| 43055127 | Homocyst(e)ine [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | umol/L | 0.968 | 0 |
| 3008960 | Albumin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.963 | 25,290 |
| 3035003 | Isoleucine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.944 | 0 |
| 3020765 | clomiPRAMINE+Norclomipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.944 | 0 |
| 3016728 | Homocystine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.939 | 37,650 |
| 3004124 | Glycine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.938 | 2,830 |
| 43055432 | Albumin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.937 | 49,490 |
| 3027163 | Valine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.937 | 0 |
| 3037481 | Tyrosine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.937 | 0 |
| 3010935 | Vancomycin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.936 | 0 |
| 3021494 | OLANZapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.935 | 7,660 |
| 3022466 | Insulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.935 | 44,990 |
| 3009079 | Perphenazine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.934 | 0 |
| 3010934 | Leucine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.933 | 0 |
| 36303754 | OXcarbazepine [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.933 | 0 |
| 3020071 | Venlafaxine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.933 | 1,100 |
| 3013751 | cloZAPine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.933 | 44,920 |
| 3052891 | Venlafaxine+O-desmethylvenlafaxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.933 | 0 |
| 3006407 | Chromogranin A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.932 | 65,850 |
| 3002960 | cloZAPine+Norclozapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.932 | 0 |
| 3003499 | Tyrosine [Units/volume] in Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 1002121 | Insulin [Units/volume] mean in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.930 | 0 |
| 3022616 | Phenytoin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.930 | 1,442,670 |
| 3007321 | Phenylalanine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.928 | 0 |
| 3041198 | Albumin [Mass/volume] in Peritoneal dialysis fluid | LOINC | TRUE | g/L | 0.927 | 0 |
| 3034523 | Norclomipramine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.927 | 2,090 |
| 3036148 | OXcarbazepine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 18,580 |
| 3017249 | clomiPRAMINE [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.926 | 2,700 |
| 3011873 | Insulin [Units/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | 10*-3.[iU]/L | 0.925 | 1,500 |
| 3011335 | Digoxin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.925 | 2,379,080 |
| 40758717 | OXcarbazepine + 10-Hydroxycarbazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.924 | 0 |
| 36660736 | Isoleucine [Moles/volume] in Serum or Plasma --post therapeutic diet | LOINC | TRUE | umol/L | 0.923 | 0 |
| 3037123 | Amikacin [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.923 | 249,460 |
| 3018920 | Vancomycin [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.923 | 3,716,970 |
| 3053140 | Gentamicin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.923 | 1,030 |
| 40762271 | Insulin [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | pmol/L | 0.922 | 0 |
| 3011985 | Renin [Units/volume] in Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.922 | 12,690 |
| 3037585 | Homocysteine [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.921 | 101,550 |
| 3016072 | Theophylline [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.921 | 396,380 |
| 3012563 | Digitoxin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.921 | 0 |
| 3012984 | Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.921 | 35,440 |
| 3010473 | Theophylline [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.921 | 0 |
| 37021550 | Renin [Units/volume] in Plasma --upright | LOINC | TRUE | 10*-3.[iU]/L | 0.921 | 0 |
| 3016254 | Gentamicin [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.920 | 156,370 |
| 3000140 | Tyrosine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.920 | 0 |
| 43534073 | Isoleucine+Leucine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.920 | 0 |
| 3009104 | Interleukin 6 [Units/volume] in Serum or Plasma | LOINC | TRUE |  | 0.920 | 57,430 |
| 40760977 | Perphenazine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.920 | 0 |
| 40759747 | Amikacin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.920 | 0 |
| 43055067 | Phenylpyruvate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.919 | 0 |
| 3017925 | Prealbumin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.918 | 57,440 |
| 3025348 | Alanine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.917 | 0 |
| 40763392 | Venlafaxine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.916 | 0 |
| 3044974 | Prealbumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | mg/L | 0.916 | 6,780 |
| 37172388 | Albumin mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.916 | 0 |
| 37019676 | Renin [Units/volume] in Plasma --supine | LOINC | TRUE | [iU]/L | 0.915 | 0 |
| 3005886 | Vancomycin Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.913 | 0 |
| 40763352 | clomiPRAMINE [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.912 | 0 |
| 36660461 | Valine [Moles/volume] in Serum or Plasma --post therapeutic diet | LOINC | TRUE | umol/L | 0.912 | 0 |
| 40763353 | cloZAPine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.912 | 0 |
| 40763381 | OXcarbazepine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.912 | 0 |
| 3005893 | Phenytoin Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.910 | 224,660 |
| 46237024 | Prealbumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.910 | 0 |
| 37173623 | Albumin mass concentration in urine | SNOMED | TRUE |  | 0.909 | 0 |
| 3005218 | Tyrosine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.908 | 0 |
| 40763377 | Norclomipramine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.908 | 0 |
| 3035727 | Normephenytoin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.907 | 0 |
| 42529211 | Digoxin [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.907 | 0 |
| 1616674 | Phenytoin [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.907 | 0 |
| 3021073 | Phenylalanine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.907 | 31,240 |
| 3050449 | Albumin [Mass/time] in Urine collected for unspecified duration | LOINC | TRUE |  | 0.907 | 108,160 |
| 3025656 | Prealbumin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.906 | 5,070 |
| 3020123 | Porphyrins [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.906 | 0 |
| 3015504 | Ceruloplasmin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.906 | 0 |
| 3009928 | Theophylline [Moles/volume] in Serum or Plasma --peak | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3006215 | Isoleucine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.905 | 0 |
| 3030802 | Norclozapine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3002342 | Phenylalanine [Units/volume] in Serum or Plasma | LOINC | TRUE |  | 0.905 | 0 |
| 3011461 | Vancomycin [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.904 | 138,710 |
| 36660145 | Leucine [Moles/volume] in Serum or Plasma --post therapeutic diet | LOINC | TRUE | umol/L | 0.904 | 0 |
| 3022165 | Nortrimipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.903 | 0 |
| 3009917 | Gentamicin [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.903 | 117,040 |
| 649467 | Insulin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.901 | 0 |
| 1616334 | Vancomycin [Mass/volume] in Serum or Plasma --2 hours post dose | LOINC | TRUE | mg/L | 0.901 | 0 |
| 40763014 | Perphenazine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.901 | 0 |
| 21494226 | Gentamicin free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.901 | 0 |
| 3011216 | Leucine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.901 | 0 |
| 3037525 | Digoxin Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.901 | 0 |
| 40763000 | Norclomipramine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.901 | 0 |
| 3005071 | Albumin/Protein.total in Body fluid by Electrophoresis | LOINC | TRUE | % | 0.901 | 6,330 |
| 3020789 | clomiPRAMINE [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.900 | 0 |
| 40768057 | Phenytoin [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | umol/L | 0.900 | 110,400 |
| 646777 | Interleukin 6 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3008977 | Amikacin [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.899 | 12,650 |
| 3045127 | Homocystine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.899 | 0 |
| 3010028 | Valine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.898 | 0 |
| 40757478 | Albumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.898 | 613,550 |
| 3010771 | Insulin Free [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.898 | 28,100 |
| 21494227 | Amikacin free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.898 | 0 |
| 647719 | Tyrosine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.898 | 0 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.898 | 0 |
| 3016523 | Insulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.897 | 5,170 |
| 40759603 | Insulin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.897 | 8,570 |
| 40763380 | OLANZapine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.897 | 0 |
| 3018097 | Albumin [Mass/time] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/(24.h) | 0.896 | 20,000 |
| 647466 | Prealbumin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.896 | 0 |
| 3033291 | Interleukin 6 [Mass/volume] in Body fluid | LOINC | TRUE | ng/L | 0.896 | 0 |
| 3020043 | Norcitalopram [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3019381 | Alanine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 0 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.893 | 0 |
| 3035373 | Porphyrins [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.892 | 5,610 |
| 3016915 | Albumin [Mass/volume] in Peritoneal fluid --2 hours post peritoneal dialysis | LOINC | TRUE | g/L | 0.892 | 0 |
| 3010926 | Albumin/Protein.total in Urine by Electrophoresis | LOINC | TRUE | % | 0.891 | 279,700 |
| 40763007 | OXcarbazepine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.891 | 0 |
| 40763037 | Venlafaxine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.891 | 0 |
| 1616571 | Phenytoin [Moles/volume] in Serum or Plasma --peak | LOINC | TRUE | umol/L | 0.890 | 0 |
| 3008335 | Albumin [Mass/volume] in Peritoneal fluid --4 hours post peritoneal dialysis | LOINC | TRUE | g/L | 0.890 | 0 |
| 44816840 | Perphenazine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.889 | 0 |
| 3024694 | Glycine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.889 | 0 |
| 3002000 | Albumin [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.889 | 20,960 |
| 3004204 | Tyrosine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.889 | 0 |
| 3011670 | Insulin [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | ug/L | 0.889 | 5,460 |
| 3042122 | Albumin [Mass/volume] in Pericardial fluid | LOINC | TRUE | g/L | 0.888 | 0 |
| 646542 | Albumin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 3045510 | Insulin.bound [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.888 | 0 |
| 3029389 | cloZAPine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.888 | 0 |
| 3045688 | Homocysteine cysteine disulfide [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.885 | 1,680 |
| 3026559 | Phenylalanine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.885 | 0 |
| 40765581 | Venlafaxine+O-desmethylvenlafaxine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.884 | 0 |
| 3014626 | cloZAPine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.883 | 1,050 |
| 1260115 | Albumin [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | g/L | 0.882 | 0 |
| 3023921 | Ofloxacin [Susceptibility] | LOINC | TRUE |  | 0.882 | 66,940 |
| 3009237 | Chromogranin A [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.882 | 7,790 |
| 21490950 | Glycylproline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.882 | 0 |
| 3000310 | cloZAPine+Norclozapine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.881 | 9,400 |
| 3002218 | Nitrofurazone [Susceptibility] | LOINC | TRUE | mm | 0.881 | 0 |
| 3028101 | Alanine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.881 | 1,990 |
| 3002590 | Prealbumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.880 | 8,740 |
| 3036958 | Tyrosine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.880 | 0 |
| 3028036 | Leucine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.880 | 0 |
| 3033268 | Albumin [Mass/time] in Urine collected for unspecified duration --supine | LOINC | TRUE |  | 0.880 | 0 |
| 3026926 | Nortriptyline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.880 | 0 |
| 3004093 | Isoleucine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.879 | 0 |
| 3011946 | Mephenytoin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.879 | 0 |
| 3005574 | Amikacin [Mass/volume] in Serum or Plasma --trough post extended interval dosing | LOINC | TRUE | mg/L | 0.879 | 0 |
| 3002331 | Protein [Mass/volume] in Peritoneal fluid | LOINC | TRUE | g/L | 0.878 | 101,760 |
| 37208766 | Gentamicin mass concentration in serum | SNOMED | TRUE |  | 0.878 | 0 |
| 645421 | cloZAPine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.878 | 0 |
| 3050108 | Insulin [Units/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | 10*-3.[iU]/L | 0.878 | 0 |
| 3034621 | Interleukin 12 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.877 | 3,110 |
| 36305571 | Albumin goal [Mass/volume] Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 21494336 | Glycyl-4-hydroxyproline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.877 | 0 |
| 3048480 | O-desmethylvenlafaxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.877 | 0 |
| 3019258 | Amikacin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.877 | 0 |
| 646618 | Phenylalanine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.876 | 0 |
| 3002459 | Albumin/Globulin [Mass Ratio] in Peritoneal fluid | LOINC | TRUE | 1 | 0.876 | 0 |
| 44816953 | Phenylacetate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.876 | 0 |
| 3034473 | Isoleucine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.876 | 0 |
| 43055493 | OXcarbazepine [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.876 | 0 |
| 40763957 | Albumin [Mass/volume] in Urine from Fetus | LOINC | TRUE | mg/L | 0.876 | 0 |
| 37151702 | Chromogranin A molar concentration in serum | SNOMED | TRUE |  | 0.875 | 0 |
| 3037501 | Nitrofurantoin [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.875 | 173,500 |
| 648056 | Phenytoin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.875 | 0 |
| 3026177 | Porphyrins [Presence] in Body fluid | LOINC | TRUE |  | 0.875 | 0 |
| 3006872 | clomiPRAMINE+Norclomipramine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.874 | 10,180 |
| 645478 | OLANZapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.874 | 0 |
| 3043759 | Theophylline [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.874 | 0 |
| 3016596 | Glycine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.874 | 5,560 |
| 3052820 | Kanamycin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.874 | 0 |
| 3052507 | Netilmicin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.874 | 0 |
| 40758998 | Homocysteine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.874 | 8,990 |
| 44816849 | clomiPRAMINE [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.874 | 0 |
| 3029321 | OLANZapine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.873 | 0 |
| 3019650 | Leucine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.873 | 0 |
| 3007201 | Alanine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.873 | 0 |
| 40762469 | Amikacin [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.873 | 0 |
| 3044155 | Interleukin 6 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.873 | 0 |
| 3044296 | Interleukin 1 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.872 | 0 |
| 3003570 | Valine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.872 | 0 |
| 3013142 | Albumin/Protein.total in 24 hour Urine by Electrophoresis | LOINC | TRUE | % | 0.872 | 136,680 |
| 3045699 | Interleukin 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.871 | 4,550 |
| 3006770 | Pefloxacin [Susceptibility] | LOINC | TRUE |  | 0.871 | 0 |
| 3015406 | Norfloxacin [Susceptibility] by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.871 | 162,790 |
| 3039257 | Vancomycin [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.871 | 3,100 |
| 648565 | Perphenazine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.871 | 0 |
| 1092280 | Pregabalin [Presence] in Urine | LOINC | TRUE |  | 0.870 | 0 |
| 40762949 | clomiPRAMINE [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.870 | 0 |
| 3035509 | Tobramycin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.870 | 94,320 |
| 3052941 | Insulin [Units/volume] in Serum or Plasma --pre-meal | LOINC | TRUE | 10*-3.[iU]/L | 0.870 | 0 |
| 1616361 | Interleukin 16 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.870 | 0 |
| 645212 | Chromogranin A [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.870 | 0 |
| 649462 | Venlafaxine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.869 | 0 |
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.869 | 1,860,420 |
| 3026429 | Gentamicin [Mass/volume] in Serum or Plasma --trough post extended interval dosing | LOINC | TRUE | mg/L | 0.869 | 0 |
| 40763015 | Perphenazine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.869 | 0 |
| 3012844 | Porphyrins [Presence] in Urine | LOINC | TRUE |  | 0.869 | 1,130 |
| 37151752 | Vancomycin mass concentration in serum | SNOMED | TRUE |  | 0.868 | 0 |
| 3017213 | Isoleucine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.868 | 0 |
| 3006901 | Phenylalanine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.868 | 0 |
| 647726 | Homocysteine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.867 | 0 |
| 40762472 | Vancomycin [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.867 | 0 |
| 3002733 | Renin [Enzymatic activity/volume] in Plasma --baseline | LOINC | TRUE | ng/mL/h | 0.867 | 7,830 |
| 3004196 | Glycine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.867 | 0 |
| 3021066 | Homocystine [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 18,380 |
| 44816874 | Phenytoin Free [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.867 | 0 |
| 646836 | clomiPRAMINE [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.867 | 0 |
| 3037310 | Renin [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.866 | 36,120 |
| 3049149 | Renin [Mass/volume] in Plasma --upright | LOINC | TRUE | ng/L | 0.866 | 0 |
| 44786740 | Norolanzapine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.866 | 0 |
| 3020932 | Tyrosine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.866 | 0 |
| 3002952 | Albumin/Globulin [Mass Ratio] in Pleural fluid | LOINC | TRUE | 1 | 0.866 | 0 |
| 3022077 | Beta globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.866 | 417,520 |
| 37173645 | Tyrosine molar concentration in serum | SNOMED | TRUE |  | 0.865 | 0 |
| 1617536 | Interleukin 22 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.865 | 0 |
| 3017622 | Homocysteine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.865 | 1,160 |
| 3020208 | cloZAPine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 1,790 |
| 3036995 | clomiPRAMINE [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | mg/L | 0.865 | 0 |
| 3042611 | fluPHENAZine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.865 | 0 |
| 3041578 | Trifluoperazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.865 | 0 |
| 3001620 | Renin [Enzymatic activity/volume] in Plasma --supine | LOINC | TRUE | ng/mL/h | 0.865 | 2,660 |
| 3046859 | Protein.monoclonal/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.864 | 83,190 |
| 3005577 | Microalbumin [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.864 | 448,440 |
| 3026328 | Valine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.864 | 0 |
| 21494222 | Theophylline free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.864 | 0 |
| 3045483 | Thioguanine [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.864 | 0 |
| 3008512 | Albumin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.864 | 111,620 |
| 3025262 | Renin [Mass/volume] in Plasma --supine | LOINC | TRUE | ng/L | 0.864 | 0 |
| 648951 | Digoxin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.863 | 0 |
| 3030511 | Albumin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.863 | 0 |
| 40763219 | Perphenazine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.863 | 0 |
| 3006168 | Albumin/Protein.total in Synovial fluid by Electrophoresis | LOINC | TRUE | % | 0.863 | 0 |
| 3019660 | Alloisoleucine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.863 | 5,430 |
| 3021481 | Nitrofurantoin [Susceptibility] by Serum bactericidal titer | LOINC | TRUE | 1 | 0.862 | 0 |
| 3024848 | Renin [Enzymatic activity/volume] in Plasma --upright | LOINC | TRUE | ng/mL/h | 0.862 | 5,450 |
| 3015063 | Valine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.862 | 0 |
| 37172763 | Chromogranin A molar concentration in plasma | SNOMED | TRUE |  | 0.862 | 0 |
| 3016906 | Vancomycin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.862 | 0 |
| 3023143 | Ciprofloxacin [Susceptibility] | LOINC | TRUE |  | 0.862 | 1,740,340 |
| 3030326 | Porphyrins [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.861 | 1,360 |
| 3025313 | Albumin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.861 | 529,700 |
| 3040509 | Prealbumin [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.861 | 0 |
| 40763001 | Norclomipramine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.861 | 0 |
| 3002551 | Phenytoin Free/Phenytoin.total in Serum or Plasma | LOINC | TRUE | % | 0.861 | 8,800 |
| 3033990 | Norclomipramine [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | ug/L | 0.861 | 0 |
| 3036919 | Norfloxacin [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.860 | 0 |
| 3039522 | Prealbumin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.860 | 0 |
| 3044175 | Glycerol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.859 | 0 |
| 21491067 | Suberylglycine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.859 | 0 |
| 40763956 | Albumin [Mass/volume] in Serum or Plasma from Fetus | LOINC | TRUE | g/L | 0.859 | 5,520 |
| 3020959 | Nitrofurantoin [Susceptibility] by Gradient strip | LOINC | TRUE |  | 0.859 | 0 |
| 21491068 | Vanilloylglycine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.859 | 0 |
| 3007288 | Digitoxin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.858 | 5,150 |
| 3006009 | Leucine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.858 | 0 |
| 3001293 | Alanine [Moles/volume] in Vitreous fluid | LOINC | TRUE | umol/L | 0.857 | 0 |
| 37173155 | Orexin mass concentration in CSF | SNOMED | TRUE |  | 0.857 | 0 |
| 3052614 | Alanine [Moles/volume] in DBS | LOINC | TRUE | umol/L | 0.857 | 0 |
| 3048519 | Insulin [Units/volume] in Serum or Plasma --post meal | LOINC | TRUE | 10*-3.[iU]/L | 0.857 | 0 |
| 646159 | Norclozapine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.856 | 0 |
| 37169868 | Alanine molar concentration in serum | SNOMED | TRUE |  | 0.856 | 0 |
| 3029720 | Insulin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.856 | 3,840 |
| 37172204 | Valine molar concentration in serum | SNOMED | TRUE |  | 0.856 | 0 |
| 3016480 | Norfloxacin [Susceptibility] by Serum bactericidal titer | LOINC | TRUE | 1 | 0.856 | 0 |
| 37170738 | Phenytoin, free molar concentration in plasma | SNOMED | TRUE |  | 0.856 | 0 |
| 40758658 | Clopenthixol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.855 | 0 |
| 3002997 | Globulin [Mass/volume] in Peritoneal fluid | LOINC | TRUE | g/L | 0.855 | 0 |
| 21491298 | L-leucyl-L-proline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.854 | 0 |
| 3025380 | Albumin [Mass/volume] in Synovial fluid | LOINC | TRUE | g/L | 0.853 | 1,219,680 |
| 3022032 | Phenylalanine [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.853 | 0 |
| 37159800 | Leucine molar concentration in serum | SNOMED | TRUE |  | 0.852 | 0 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.851 | 17,170,840 |
| 40763038 | Venlafaxine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.851 | 0 |
| 1259476 | Pregabalin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.851 | 0 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.851 | 1,355,120 |
| 37160125 | Alanine molar concentration in plasma | SNOMED | TRUE |  | 0.850 | 0 |
| 40763008 | OXcarbazepine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.850 | 0 |
| 3965241 | Ceruloplasmin [Mass/volume] in 24 hour Urine | LOINC | TRUE | g/L | 0.850 | 0 |
| 3014487 | Leucine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.850 | 19,690 |
| 37473900 | Chromogranin A mass concentration in serum | SNOMED | FALSE |  | 0.849 | 0 |
| 3052988 | Porphyrins [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.849 | 1,210 |
| 3008862 | Alanine [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.849 | 0 |
| 3008309 | Venlafaxine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.849 | 0 |
| 3016443 | Nalidixate [Susceptibility] | LOINC | TRUE |  | 0.849 | 58,180 |
| 37173534 | Isoleucine molar concentration in serum | SNOMED | TRUE |  | 0.849 | 0 |
| 648453 | Theophylline [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.848 | 0 |
| 3007808 | Renin [Enzymatic activity/volume] in Plasma | LOINC | TRUE | ng/mL/h | 0.848 | 267,720 |
| 3000930 | Valine [Moles/volume] in Vitreous fluid | LOINC | TRUE | umol/L | 0.847 | 0 |
| 3001624 | Enoxacin [Susceptibility] | LOINC | TRUE |  | 0.847 | 0 |
| 43055128 | Homocyst(e)ine [Moles/volume] in Serum or Plasma --6 hours post dose methionine | LOINC | TRUE | umol/L | 0.846 | 0 |
| 37168949 | Valine molar concentration in plasma | SNOMED | TRUE |  | 0.846 | 0 |
| 43055507 | Theophylline [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.845 | 0 |
| 3017019 | Digoxin Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.843 | 11,620 |
| 3012731 | Oxazepam [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.843 | 0 |
| 3004789 | Transferrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.842 | 7,008,090 |
| 3048469 | 10-Hydroxycarbazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.842 | 0 |
| 3039555 | Phenytoin.bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.841 | 0 |
| 3019095 | Fleroxacin [Susceptibility] | LOINC | TRUE |  | 0.840 | 0 |
| 3051957 | Ceruloplasmin [Mass/volume] in DBS | LOINC | TRUE | ng/L | 0.840 | 0 |
| 40762332 | Chromogranin A [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.840 | 0 |
| 40763164 | OLANZapine [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.840 | 0 |
| 42529210 | Digoxin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.840 | 11,150 |
| 3003434 | Protein [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 0.838 | 140,500 |
| 3029791 | Prealbumin [Mass/volume] in Cord blood | LOINC | TRUE | mg/L | 0.838 | 0 |
| 3027126 | Copper [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.838 | 302,810 |
| 40763006 | OLANZapine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.836 | 0 |
| 3012867 | Porphyrins [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.835 | 0 |
| 3041066 | Chromogranin A [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.835 | 0 |
| 3040880 | Ceruloplasmin actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.835 | 0 |
| 3009072 | Theophylline [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.833 | 23,770 |
| 3036913 | Nitrofurantoin [Susceptibility] by Minimum lethal concentration (MLC) | LOINC | TRUE |  | 0.832 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.831 | 16,730,830 |
| 3000187 | Globulin [Mass/volume] in Pleural fluid | LOINC | TRUE | g/L | 0.828 | 0 |
| 3033954 | Theophylline [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | mg/L | 0.828 | 0 |
| 37170240 | Thioguanine mass concentration in plasma | SNOMED | TRUE |  | 0.826 | 0 |
| 37163397 | Chromogranin B molar concentration in serum | SNOMED | TRUE |  | 0.826 | 0 |
| 40761953 | Homocyst(e)ine [Moles/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | umol/L | 0.825 | 0 |
| 3023942 | Albumin [Mass/volume] in Amniotic fluid | LOINC | TRUE | g/L | 0.823 | 0 |
| 46257491 | Pregabalin | CPT4 | TRUE |  | 0.822 | 4,050,120 |
| 3038047 | Nitrofurantoin [Susceptibility] by Disk diffusion (KB) | LOINC | TRUE |  | 0.821 | 24,960 |
| 3035602 | Porphyrins [Presence] in Stool | LOINC | TRUE |  | 0.820 | 0 |
| 648917 | Porphyrins [Measurement] in Urine | LOINC | FALSE |  | 0.813 | 0 |
| 40479187 | Measurement of albumin in pleural fluid specimen | SNOMED | TRUE |  | 0.813 | 0 |
| 37208602 | Digoxin mass concentration in serum | SNOMED | TRUE |  | 0.812 | 0 |
| 37170413 | Prealbumin molar concentration in serum | SNOMED | TRUE |  | 0.810 | 0 |
| 3019055 | Sulfamethoxazole [Susceptibility] | LOINC | TRUE |  | 0.810 | 0 |
| 44804921 | Thioguanine measurement | SNOMED | TRUE |  | 0.805 | 0 |
| 3034476 | Nitroxoline [Susceptibility] | LOINC | TRUE |  | 0.803 | 0 |
| 37172658 | Organism susceptibility to nitrofurantoin | SNOMED | TRUE |  | 0.801 | 0 |
| 40761826 | Porphyrin fractions panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.797 | 0 |
| 645718 | Pregabalin [Presence] in Saliva (oral fluid) | LOINC | FALSE |  | 0.792 | 0 |
| 3037140 | Angiotensin II [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.785 | 0 |
| 37020221 | Pregabalin [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.777 | 16,400 |
| 3047151 | Cortisol [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ug/L | 0.770 | 0 |
| 40766851 | Pregabalin [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.764 | 10,420 |
| 37173165 | 6-Thioguanine nucleotide mass concentration in plasma | SNOMED | TRUE |  | 0.761 | 0 |
| 44789246 | Pregabalin level | SNOMED | TRUE |  | 0.760 | 0 |
| 37172964 | 6-TGN (thioguanine nucleotide) molar concentration in red blood cells | SNOMED | TRUE |  | 0.760 | 0 |
| 3033038 | Melatonin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.757 | 0 |
| 3042810 | Amyloid beta 42 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.750 | 0 |
| 3033166 | Substance P [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.746 | 0 |
| 3027043 | Ornithine [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.744 | 0 |
| 40758334 | Vasoactive intestinal peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.738 | 0 |
| 3043838 | 6-Thioguanine [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.737 | 1,970 |
| 3038019 | azaTHIOprine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.737 | 0 |
| 42868555 | Amyloid beta 40 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.736 | 0 |
| 44809312 | 6-thioguanine nucleotide level | SNOMED | TRUE |  | 0.729 | 0 |
| 3013202 | Thallium [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.722 | 0 |
| 37173434 | 6-Methylmercaptopurine/6-thioguanine molar concentration ratio in red blood cells | SNOMED | TRUE |  | 0.714 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4432 | -nitrofurantoiini |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Nitrofurantoin [Susceptibility] |
| 4433 | -norfloksasiini |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Norfloxacin [Susceptibility] |
| 4434 | albumiini | % | % | 178 | 170 | 2% | name+unit+values | 0 | [13, 17, 19, 22, 26, 30, 42, 58, 63.8] |  |  |  |  |  |  |  | Albumin/Protein.total in Serum or Plasma by Electrophoresis |
| 4435 | albumiini | g/l | g/l | 9082 | 4675 | 86% | name+unit+values | 0 | [30, 33, 35, 36, 37, 38, 39.4, 41, 43] | AF[34,45] AM[34,45] | N[4335];A[1625];L[1817];H[20] |  |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma |
| 4436 | albumiini | mg/l | mg/l | 539 | 203 | 5% | name+unit+values | 0 | [3, 6, 9, 13, 23, 38, 58, 110, 413] | AF[0,] AM[0,] | N[40];A[7] |  |  |  |  |  | Albumin [Mass/volume] in Urine |
| 4437 | albumiini |  |  | 757 | 374 | 7% | name | 100 |  | AF[39,46] AM[39,46] | N[27];A[139] | BELOW 2% |  |  |  |  | Albumin [Mass/volume] in Serum or Plasma |
| 4438 | as-alb | g/l | g/l | 1254 | 910 | 74% | name+unit+values | 1.2 | [4, 5.8, 7.2, 9.5, 13, 16, 18, 21, 23.8] |  | N[105] |  | As-Albumiini |  | Ascitic fluid |  | Albumin [Mass/volume] in Peritoneal fluid |
| 4439 | as-alb |  |  | 414 | 359 | 24% | name | 90.34 |  |  | N[48] | BELOW 66% | As-Albumiini |  | Ascitic fluid |  | Albumin [Mass/volume] in Peritoneal fluid |
| 4440 | b-tioguaniini | pmol/02ml | pmol/02ml | 189 | 116 | 81% | name+unit+values | 0 | [92, 118, 133, 151, 194, 213, 245, 295, 358] |  |  |  |  |  | Blood |  | Thioguanine [Moles/volume] in Blood |
| 4441 | du-alb | mg | mg/24h | 1272 | 650 | 70% | name+unit+values | 0 | [7, 10, 17, 35, 59, 108, 185, 416, 1311] | AF[0,29] AM[0,29] | N[62];A[686];H[43];HH[18] |  | dU-Albumiini |  | 24-hour urine |  | Albumin [Mass/time] in 24 hour Urine |
| 4442 | du-alb |  | mg/24h | 493 | 363 | 27% | name+unit+values | 84.18 | [9, 17, 44, 87, 133, 248, 369, 652, 1303] | AF[,30] AM[0,30] | N[40];A[45];H[16] | BELOW 52% | dU-Albumiini |  | 24-hour urine |  | Albumin [Mass/time] in 24 hour Urine |
| 4443 | fp-hcyst | umol/l | umol/l | 105 | 101 | 83% | name+unit+values | 0 | [6.3, 7.2, 8.4, 9.6, 10, 11, 12, 14, 20] | AF[5,15] AM[5,15] | N[10];A[20] |  |  | Homokysteiini | Fasting plasma |  | Homocysteine [Moles/volume] in Serum or Plasma --fasting |
| 4444 | fp-insu | mu/l | mu/l | 1965 | 1261 | 93% | name+unit+values | 0.46 | [4, 5, 7, 9, 12, 14.4, 19, 24, 36] | AF[2.6,25] AM[3,25] | N[247];A[362];H[11] |  | fP-Insuliini |  | Fasting plasma |  | Insulin [Units/volume] in Serum or Plasma --fasting |
| 4445 | fp-insu |  |  | 157 | 118 | 7% | name+values | 37.58 | [7, 8, 12, 14, 17, 20, 23, 27, 34] | AF[2.6,25] AM[2.6,25] | A[35] | BELOW 15% | fP-Insuliini |  | Fasting plasma |  | Insulin [Units/volume] in Serum or Plasma --fasting |
| 4446 | fp-kromograniinia | nmol/l | nmol/l | 142 | 65 | 100% | name+unit+values | 0.7 | [0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.4, 2.8, 5.1] |  | A[36] |  |  |  | Fasting plasma |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 4447 | fp-renin | mu/l | mu/l | 188 | 161 | 51% | name+unit+values | 2.13 | [6.8, 9.3, 13, 17, 22, 30, 48, 79, 180] | AF[5.3,50] AM[5.3,50] | A[53] |  | fP-Reniini |  | Fasting plasma |  | Renin [Units/volume] in Plasma --fasting |
| 4448 | fp-renin |  |  | 179 | 150 | 49% | name+values | 24.02 | [8, 13.4, 19, 22, 32, 48, 75, 100, 170] | AF[5.3,50] AM[5.3,50] | A[25];L[9];H[46] | BELOW 23% | fP-Reniini |  | Fasting plasma |  | Renin [Units/volume] in Plasma --fasting |
| 4449 | fs-cga | nmol/l | nmol/l | 6435 | 1973 | 95% | name+unit+values | 0.22 | [0.7, 0.9, 1.2, 1.4, 1.9, 2.5, 3.4, 5.3, 12.9] | AF[,2.1] AM[,2.1] | N[169];A[2483];H[159] |  | fS-Kromograniini A |  | Fasting serum |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 4450 | fs-cga |  |  | 333 | 235 | 5% | name+values | 32.13 | [1, 1, 1, 1.2, 2, 2.1, 3.2, 4.7, 10.5] | AF[,2.1] AM[,2.1] | A[89] | BELOW 4% | fS-Kromograniini A |  | Fasting serum |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 4451 | fs-kromograniinia | nmol/l | nmol/l | 325 | 161 | 96% | name+unit+values | 0 | [0.9, 1.1, 1.3, 1.5, 1.8, 2.1, 3.1, 5, 9.1] |  | A[127] |  |  |  | Fasting serum |  | Chromogranin A [Moles/volume] in Serum or Plasma --fasting |
| 4452 | kromograniinia | nmol/l | nmol/l | 302 | 132 | 96% | name+unit+values | 0 | [0.7, 0.9, 1.1, 1.4, 1.6, 2.1, 2.9, 5.3, 12.1] |  | A[120] |  |  |  |  |  | Chromogranin A [Moles/volume] in Serum or Plasma |
| 4453 | li-oreksa | ng/l | ng/l | 124 | 119 | 88% | name+unit+values | 1.61 | [70, 138, 233, 257, 290, 320, 342, 377, 441] |  | N[10];A[24] |  | Li-Oreksiini A |  | Cerebrospinal fluid |  | Orexin A [Mass/volume] in Cerebral spinal fluid |
| 4454 | p-albumiini | g/l | g/l | 12207 | 5745 | 99% | name+unit+values | 0.01 | [27, 32, 34, 35, 37, 38, 39, 40, 41] | AF[36,45] AM[34,45] | N[781];A[4452];L[27] |  |  |  | Plasma |  | Albumin [Mass/volume] in Serum or Plasma |
| 4455 | p-albumiini |  |  | 114 | 100 | 1% | name | 92.98 |  | AF[34,45] AM[34,45] |  |  |  |  | Plasma |  | Albumin [Mass/volume] in Serum or Plasma |
| 4456 | p-digoks | nmol/l | nmol/l | 889 | 307 | 82% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.3, 1.7] | AF[1,2.6] AM[1,2.6] | N[147];A[570] |  | P -Digoksiini |  | Plasma |  | Digoxin [Moles/volume] in Serum or Plasma |
| 4457 | p-digoks |  |  | 197 | 110 | 18% | name+values | 36.04 | [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.1, 1.3, 1.9] |  | N[36];A[137] | BELOW 22% | P -Digoksiini |  | Plasma |  | Digoxin [Moles/volume] in Serum or Plasma |
| 4458 | p-hcyst | umol/l | umol/l | 4597 | 3282 | 96% | name+unit+values | 0.02 | [6.6, 7.8, 8.9, 10, 11, 12, 14, 17, 22] | AF[0,15] AM[0,15] MF[0,15] MM[0,15] | N[1575];A[675];L[11];H[634] |  | P -Homokysteiini |  | Plasma |  | Homocysteine [Moles/volume] in Serum or Plasma |
| 4459 | p-hcyst |  |  | 202 | 185 | 4% | name+values | 32.18 | [7, 8, 9.7, 11.7, 14, 16, 18, 19.8, 26] |  | N[17];A[52];H[22] |  | P -Homokysteiini |  | Plasma |  | Homocysteine [Moles/volume] in Serum or Plasma |
| 4460 | p-il6 | ng/l | ng/l | 652 | 467 | 65% | name+unit+values | 0.31 | [3.1, 4.9, 7.9, 13, 19.8, 28.6, 48.6, 84.5, 197] |  | N[31];A[131];H[69] |  | P -Interleukiini 6 |  | Plasma |  | Interleukin 6 [Mass/volume] in Serum or Plasma |
| 4461 | p-il6 |  |  | 354 | 322 | 35% | name+values | 67.51 | [6.83, 9.64, 13.6, 18.8, 22.9, 28.9, 38, 51, 70.9] |  | N[32] | BELOW 63% | P -Interleukiini 6 |  | Plasma |  | Interleukin 6 [Mass/volume] in Serum or Plasma |
| 4462 | p-porf-o |  |  | 298 | 271 | 100% | name | 100 |  |  | N[36] | POS 5%, NEG 90% |  | Porfyriinit (kval) | Plasma | Qualitative test (also semi-quantitative) | Porphyrins [Presence] in Serum or Plasma |
| 4463 | p-prealb | g/l | g/l | 20603 | 11517 | 97% | name+unit+values | 0.22 | [0.09, 0.13, 0.16, 0.18, 0.2, 0.22, 0.24, 0.26, 0.3] | AF[0.23,0.37] AM[0.24,0.42] MF[0.18,0.39] | N[1057];A[8832];L[3182];LL[44];H[30] |  | P -Prealbumiini |  | Plasma |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4464 | p-prealb | mg/l | mg/l | 181 | 157 | 1% | name+unit+values | 0 | [76, 127, 170, 186, 200, 220, 231, 252, 284] | AF[170,350] AM[200,390] | A[29];L[34] |  | P -Prealbumiini |  | Plasma |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4465 | p-prealb |  |  | 456 | 381 | 2% | name | 100 |  | AF[0.23,0.37] AM[0.24,0.42] | A[86];L[25] | BELOW 27% | P -Prealbumiini |  | Plasma |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4466 | pf-alb | g/l | g/l | 449 | 392 | 89% | name+unit+values | 0.89 | [8.1, 10.6, 12.8, 14.8, 17.6, 20.1, 22.3, 24.1, 27] |  |  |  | Pf-Albumiini |  | Pleural fluid |  | Albumin [Mass/volume] in Pleural fluid |
| 4467 | prealbumiini | g/l | g/l | 160 | 130 | 100% | name+unit+values | 0 | [0.12, 0.15, 0.18, 0.19, 0.21, 0.23, 0.25, 0.26, 0.3] | AF[0.18,0.39] | N[101] |  |  |  |  |  | Prealbumin [Mass/volume] in Serum or Plasma |
| 4468 | pregabaliini |  |  | 127 | 72 | 100% | name | 100 |  |  |  | NEG 84% |  |  |  |  | Pregabalin [Presence] |
| 4469 | provtagnin |  |  | 476 | 225 | 100% | name | 100 |  |  | N[476] |  |  |  |  |  |  |
| 4470 | s-alaniini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.279, 0.309, 0.331, 0.345, 0.365, 0.387, 0.412, 0.454, 0.496] | AF[0.2,0.58] AM[0.2,0.58] | N[261] |  |  |  | Serum |  | Alanine [Moles/volume] in Serum or Plasma |
| 4471 | s-alb | g/l | g/l | 27699 | 19421 | 99% | name+unit+values | 0 | [34, 37, 38, 39, 40, 41, 42, 43, 45] | AF[36,45] AM[36,45] MF[36,48] | N[9358];A[1899];L[1954];H[597] |  | S -Albumiini |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 4472 | s-alb |  |  | 185 | 169 | 1% | name | 100 |  |  | N[7];A[19] |  | S -Albumiini |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 4473 | s-albind | g/l | g/l | 815 | 754 | 84% | name+unit+values | 0.12 | [34.4, 37.6, 39.4, 40.8, 42.1, 43.1, 44.1, 45.2, 47.1] |  | A[186] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 4474 | s-albind |  |  | 156 | 141 | 16% | name+values | 25.64 | [33.3, 36.6, 39, 39.9, 41, 42, 42.9, 43.4, 46] | AF[34.8,46.1] AM[36.1,47.5] | A[23] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 4475 | s-ami | mg/l | mg/l | 323 | 87 | 50% | name+unit+values | 0 | [1.3, 1.5, 1.7, 2.3, 2.9, 3.7, 5.6, 8, 14.8] |  | N[50] |  | S -Amikasiini |  | Serum |  | Amikacin [Mass/volume] in Serum or Plasma |
| 4476 | s-ami |  |  | 326 | 56 | 50% | name | 100 |  |  | N[49] |  | S -Amikasiini |  | Serum |  | Amikacin [Mass/volume] in Serum or Plasma |
| 4477 | s-digoksiini | nmol/l | nmol/l | 818 | 383 | 81% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.1, 1.4] | AF[0.6,1.1] AM[0.6,1.1] | N[249];A[228];L[36];H[32] |  |  |  | Serum |  | Digoxin [Moles/volume] in Serum or Plasma |
| 4478 | s-digoksiini |  |  | 186 | 148 | 19% | name+values | 37.1 | [0.5, 0.6, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.3] | AF[0.6,1.1] AM[0.6,1.1] | N[82];A[65];L[31] | BELOW 30% |  |  | Serum |  | Digoxin [Moles/volume] in Serum or Plasma |
| 4479 | s-fenyt | umol/l | umol/l | 1456 | 452 | 82% | name+unit+values | 0.07 | [16, 26, 34, 39, 45, 50, 57, 65, 78] | AF[40,80] AM[40,80] | N[104];A[589];L[108];H[26] |  | S -Fenytoiini |  | Serum |  | Phenytoin [Moles/volume] in Serum or Plasma |
| 4480 | s-fenyt |  |  | 325 | 129 | 18% | name | 70.77 |  | AF[40,80] | A[161];L[23] | BELOW 27% | S -Fenytoiini |  | Serum |  | Phenytoin [Moles/volume] in Serum or Plasma |
| 4481 | s-fenytv | umol/l | umol/l | 245 | 109 | 63% | name+unit+values | 0 | [3.1, 3.6, 4.2, 4.7, 5.2, 5.9, 6.9, 8.1, 9.4] |  | N[40];A[33] |  | S -Fenytoiini, vapaa |  | Serum |  | Phenytoin.free [Moles/volume] in Serum or Plasma |
| 4482 | s-fenytv |  |  | 141 | 61 | 37% | name | 79.43 |  |  | N[38];A[33] | BELOW 78% | S -Fenytoiini, vapaa |  | Serum |  | Phenytoin.free [Moles/volume] in Serum or Plasma |
| 4483 | s-fenyylialaniini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.054, 0.059, 0.062, 0.065, 0.068, 0.07, 0.074, 0.078, 0.088] | AF[0.04,0.09] AM[0.04,0.09] | N[237];H[30] |  |  |  | Serum |  | Phenylalanine [Moles/volume] in Serum or Plasma |
| 4484 | s-gen | mg/l | mg/l | 380 | 97 | 51% | name+unit+values | 0.79 | [0.5, 0.6, 0.7, 0.9, 1, 1.1, 1.5, 1.9, 3.6] |  | N[45];A[52] |  | S -Gentamysiini |  | Serum |  | Gentamicin [Mass/volume] in Serum or Plasma |
| 4485 | s-gen |  |  | 368 | 100 | 49% | name | 86.96 |  |  | N[62];A[54] | BELOW 76% | S -Gentamysiini |  | Serum |  | Gentamicin [Mass/volume] in Serum or Plasma |
| 4486 | s-glysiini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.217, 0.235, 0.252, 0.269, 0.285, 0.31, 0.329, 0.358, 0.413] | AF[0.12,0.32] AM[0.12,0.32] | N[178];H[89] |  |  |  | Serum |  | Glycine [Moles/volume] in Serum or Plasma |
| 4487 | s-insu | mu/l | mu/l | 8592 | 2370 | 97% | name+unit+values | 0 | [4, 7, 10.1, 14.2, 20.6, 31, 52, 79, 131] | AF[2,20] AM[2,20] MF[2,20] MM[2,20] | N[977];A[1418];L[112];H[471] |  | S -Insuliini |  | Serum |  | Insulin [Units/volume] in Serum or Plasma |
| 4488 | s-insu |  |  | 240 | 176 | 3% | name+values | 53.75 | [3.6, 4.9, 7.1, 10.7, 14.5, 17.7, 26, 33.9, 44.8] | AF[2,20] AM[2,20] MF[2,20] MM[2,20] | A[45];L[20];H[21] | BELOW 15% | S -Insuliini |  | Serum |  | Insulin [Units/volume] in Serum or Plasma |
| 4489 | s-isoleusiini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.039, 0.045, 0.048, 0.051, 0.055, 0.059, 0.064, 0.07, 0.081] | AF[0.03,0.1] AM[0.03,0.1] | N[249];L[8];H[10] |  |  |  | Serum |  | Isoleucine [Moles/volume] in Serum or Plasma |
| 4490 | s-kerulo | g/l | g/l | 1618 | 1533 | 37% | name+unit+values | 0.31 | [0.2, 0.23, 0.24, 0.26, 0.27, 0.29, 0.3, 0.32, 0.35] | AF[0.16,0.45] AM[0.22,0.48] | N[239];A[418] |  | S -Keruloplasmiini |  | Serum |  | Ceruloplasmin [Mass/volume] in Serum or Plasma |
| 4491 | s-kerulo | mg/l | mg/l | 2336 | 2202 | 54% | name+unit+values | 0.17 | [205, 235, 253, 272, 292, 310, 329, 354, 392] | AF[200,600] AM[200,600] MF[200,600] MM[200,600] | N[862];A[100];L[38];H[9] |  | S -Keruloplasmiini |  | Serum |  | Ceruloplasmin [Mass/volume] in Serum or Plasma |
| 4492 | s-kerulo |  |  | 383 | 350 | 9% | name+values | 15.4 | [0.21, 0.23, 0.24, 0.26, 0.28, 0.31, 0.37, 216, 267] | AF[0.27,0.61] AM[0.22,0.48] | A[132] |  | S -Keruloplasmiini |  | Serum |  | Ceruloplasmin [Mass/volume] in Serum or Plasma |
| 4493 | s-klopi | nmol/l | nmol/l | 168 | 66 | 68% | name+unit+values | 0 | [115, 172, 248, 308, 343, 374, 430, 553, 766] |  | N[44] |  | S -Klomipramiini |  | Serum |  | Clomipramine [Moles/volume] in Serum or Plasma |
| 4494 | s-klotsapiini | nmol/l | nmol/l | 2618 | 476 | 85% | name+unit+values | 0 | [643, 919, 1160, 1366, 1555, 1771, 2020, 2340, 2890] | AF[1100,1800] AM[1100,1800] | N[198];A[1093];L[109];H[166] |  |  |  | Serum |  | Clozapine [Moles/volume] in Serum or Plasma |
| 4495 | s-klotsapiini | umol/l | umol/l | 267 | 120 | 9% | name+unit+values | 0 | [0.8, 1.1, 1.3, 1.4, 1.6, 1.7, 2, 2.3, 3] |  | A[149] |  |  |  | Serum |  | Clozapine [Moles/volume] in Serum or Plasma |
| 4496 | s-klotsapiini |  |  | 189 | 122 | 6% | name | 100 |  | AF[1100,1800] AM[1100,1800] | A[25] | BELOW 15% |  |  | Serum |  | Clozapine [Moles/volume] in Serum or Plasma |
| 4497 | s-leusiini | mmol/l | mmol/l | 266 | 244 | 100% | name+unit+values | 0 | [0.095, 0.104, 0.109, 0.114, 0.12, 0.128, 0.136, 0.145, 0.167] | AF[0.07,0.18] AM[0.07,0.18] | N[255] |  |  |  | Serum |  | Leucine [Moles/volume] in Serum or Plasma |
| 4498 | s-norklom | nmol/l | nmol/l | 147 | 56 | 86% | name+unit | 0 |  |  | N[44] |  | S -Norklomipramiini |  | Serum |  | Norclomipramine [Moles/volume] in Serum or Plasma |
| 4499 | s-norklotsapiini | nmol/l | nmol/l | 351 | 59 | 100% | name+unit | 0 |  |  |  |  |  |  | Serum |  | Norclozapine [Moles/volume] in Serum or Plasma |
| 4500 | s-okarba | umol/l | umol/l | 190 | 98 | 52% | name+unit+values | 8.95 | [0.4, 0.4, 0.8, 0.8, 0.8, 1, 1.2, 2, 2] |  | N[11] |  | S -Okskarbatsepiini |  | Serum |  | Oxcarbazepine [Moles/volume] in Serum or Plasma |
| 4501 | s-okarba |  |  | 174 | 101 | 48% | name | 91.38 |  |  |  | BELOW 91% | S -Okskarbatsepiini |  | Serum |  | Oxcarbazepine [Moles/volume] in Serum or Plasma |
| 4502 | s-olantsapiini | nmol/l | nmol/l | 107 | 65 | 93% | name+unit+values | 0 | [62, 89, 106, 124, 143, 167, 181, 210, 242] | AF[65,260] AM[65,260] | N[19];A[14] |  |  |  | Serum |  | Olanzapine [Moles/volume] in Serum or Plasma |
| 4503 | s-perfen | nmol/l | nmol/l | 321 | 161 | 77% | name+unit+values | 0.31 | [0.5, 0.8, 1.1, 1.5, 2, 2.6, 3.6, 4.9, 6.9] | AF[1.5,6] AM[1.5,6] | N[68];A[91];L[60];H[9] |  | S -Perfenatsiini |  | Serum |  | Perphenazine [Moles/volume] in Serum or Plasma |
| 4504 | s-teofy | umol/l | umol/l | 621 | 346 | 77% | name+unit+values | 0 | [20, 28, 34, 40, 45, 52, 58, 69, 84] | AF[25,100] AM[25,100] | N[96];A[200];L[30];H[6] |  | S -Teofylliini |  | Serum |  | Theophylline [Moles/volume] in Serum or Plasma |
| 4505 | s-teofy |  |  | 179 | 136 | 22% | name+values | 26.82 | [12, 22, 32, 39, 43, 48, 52, 67, 87] | AF[50,100] AM[55,110] | A[96];L[28] | BELOW 21% | S -Teofylliini |  | Serum |  | Theophylline [Moles/volume] in Serum or Plasma |
| 4506 | s-tyrosiini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.051, 0.055, 0.059, 0.062, 0.067, 0.069, 0.073, 0.077, 0.084] | AF[0.04,0.1] AM[0.04,0.1] |  |  |  |  | Serum |  | Tyrosine [Moles/volume] in Serum or Plasma |
| 4507 | s-valiini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.189, 0.204, 0.214, 0.224, 0.233, 0.245, 0.254, 0.278, 0.31] | AF[0.13,0.31] AM[0.13,0.31] | N[245];H[22] |  |  |  | Serum |  | Valine [Moles/volume] in Serum or Plasma |
| 4508 | s-vankomysiini | mg/l | mg/l | 441 | 93 | 93% | name+unit+values | 0 | [8.6, 10.5, 11.8, 13.1, 14.4, 15.6, 17.4, 19.5, 22] | AF[10,20] AM[10,20] | N[28];H[20] |  |  |  | Serum |  | Vancomycin [Mass/volume] in Serum or Plasma |
| 4509 | s-venlaf | nmol/l | nmol/l | 430 | 270 | 66% | name+unit+values | 0.93 | [94, 144, 204.8, 264, 340.6, 426, 610, 859, 1230] |  | N[211] |  | S -Venlafaksiini |  | Serum |  | Venlafaxine [Moles/volume] in Serum or Plasma |
| 4510 | s-venlaf |  |  | 206 | 106 | 32% | name | 80.1 |  |  | N[9] | BELOW 6% | S -Venlafaksiini |  | Serum |  | Venlafaxine [Moles/volume] in Serum or Plasma |

