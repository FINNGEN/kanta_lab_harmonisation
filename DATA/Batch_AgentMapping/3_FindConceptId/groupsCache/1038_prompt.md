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
Here is group 1038.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 880,220 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3027475 | Erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 1.000 | 91,870 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 2,559,630 |
| 3029187 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 2,860,760 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 79,800 |
| 3020876 | Protein [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 1.000 | 1,339,360 |
| 3020630 | Protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 233,663,530 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 73,560,830 |
| 3042602 | Urea [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3039815 | Urea [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3043203 | Urea [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3040209 | Creatinine [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 43534100 | Urea [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 3029435 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.961 | 1,930 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.960 | 0 |
| 648637 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.957 | 0 |
| 3020287 | Protein C actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.956 | 80,090 |
| 42529224 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.955 | 5,650 |
| 3042592 | Urea [Moles/volume] in 24 hour Dialysis fluid | LOINC | TRUE | mmol/L | 0.950 | 0 |
| 3018968 | Creatinine [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.949 | 0 |
| 3022243 | Creatinine [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.947 | 30,180 |
| 42870364 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ng/L | 0.944 | 4,964,660 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.943 | 1,410 |
| 1469712 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ng/L | 0.941 | 0 |
| 3011705 | Protein [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.941 | 1,065,270 |
| 3966666 | Urea [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.941 | 0 |
| 3001582 | Protein/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.939 | 6,359,740 |
| 3033812 | Protein [Mass/time] in 12 hour Urine | LOINC | TRUE | g/(24.h) | 0.937 | 0 |
| 3053158 | Urea [Moles/volume] in Dialysis fluid --overnight | LOINC | TRUE | mmol/L | 0.937 | 0 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.935 | 3,715,660 |
| 649308 | Natriuretic peptide.B prohormone N-Terminal [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.935 | 0 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.933 | 0 |
| 42529225 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.932 | 0 |
| 40762085 | Protein [Mass/time] in 18 hour Urine | LOINC | TRUE | g/(24.h) | 0.931 | 0 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 1,509,540 |
| 3000596 | Propylene glycol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.929 | 0 |
| 3040816 | Protein [Mass/time] in 1 hour Urine | LOINC | TRUE | g/(24.h) | 0.929 | 0 |
| 3012986 | Erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.927 | 21,630 |
| 3034104 | Urea nitrogen [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.923 | 133,530 |
| 3037384 | Protein C actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.922 | 29,520 |
| 42529228 | Prolactin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*-3.[iU]/L | 0.922 | 0 |
| 3010409 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.920 | 14,509,840 |
| 43534077 | Urea [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.920 | 1,086,630 |
| 3040661 | Urea [Moles/volume] in Peritoneal dialysis fluid | LOINC | TRUE | mmol/L | 0.919 | 0 |
| 645788 | Propylene glycol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.919 | 0 |
| 3022164 | Urea nitrogen [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.918 | 35,780 |
| 3023078 | Propylene glycol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.918 | 3,180 |
| 3028250 | Protein [Mass/time] in 6 hour Urine | LOINC | TRUE | g/(24.h) | 0.916 | 151,250 |
| 1469767 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Body fluid by Immunoassay | LOINC | TRUE | ng/L | 0.916 | 0 |
| 1616911 | Urea [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | mmol/L | 0.916 | 0 |
| 3002022 | Protein C Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.913 | 40,750 |
| 46236724 | Urea [Molar ratio] in Serum or Plasma --post dialysis/pre dialysis | LOINC | TRUE | 1 | 0.912 | 0 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 43534101 | Urea [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 0 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.908 | 6,710 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.906 | 0 |
| 3006601 | Urea nitrogen [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.906 | 10,400 |
| 3044688 | Urea [Moles/volume] in Dialysis fluid --4 hour specimen | LOINC | TRUE | mmol/L | 0.906 | 0 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.906 | 827,210 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3044105 | Urea [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | mmol/L | 0.905 | 0 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.904 | 19,218,720 |
| 3015637 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 3002864 | Erythrocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.900 | 4,886,040 |
| 44816844 | Macroprolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.899 | 0 |
| 645730 | Urea [Measurement] in Dialysis fluid | LOINC | FALSE |  | 0.898 | 0 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.898 | 221,540 |
| 646827 | Protein/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.895 | 0 |
| 40771458 | Erythrocytes in 24 hour Urine sediment by Light microscopy | LOINC | TRUE |  | 0.895 | 0 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.893 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 1,900 |
| 3027219 | Urea nitrogen [Mass/volume] in Venous blood | LOINC | TRUE | mg/L | 0.893 | 4,791,570 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.893 | 17,660 |
| 3036669 | Protein S actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.890 | 118,250 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.889 | 10,082,680 |
| 3027225 | Protein nitrogen [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.889 | 0 |
| 3039271 | Protein [Mass/time] in 12 hour Urine --resting | LOINC | TRUE | g/(24.h) | 0.889 | 0 |
| 3037791 | Protein/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.887 | 161,310 |
| 3031569 | Natriuretic peptide B [Mass/volume] in Blood | LOINC | TRUE | ng/L | 0.887 | 11,995,540 |
| 3005897 | Protein [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.886 | 129,934,090 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 1469680 | Protein [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.885 | 0 |
| 3011960 | Natriuretic peptide B [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.885 | 6,007,880 |
| 3017250 | Creatinine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.884 | 35,760,710 |
| 3040443 | Protein [Mass/time] in 12 hour Urine --upright | LOINC | TRUE | g/(24.h) | 0.884 | 0 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.883 | 21,201,480 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.883 | 38,093,470 |
| 37171137 | Protein mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.883 | 0 |
| 3022976 | Prolactin [Units/volume] in Serum or Plasma by 3rd IS | LOINC | TRUE |  | 0.882 | 0 |
| 46235781 | Urea [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.882 | 0 |
| 646651 | Prolactin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 3040510 | Creatinine [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.879 | 0 |
| 40762891 | Erythrocytes in 3 hour Urine sediment by Light microscopy | LOINC | TRUE | /min | 0.879 | 0 |
| 3038830 | Creatinine [Moles/volume] in Urine --baseline | LOINC | TRUE | mmol/L | 0.878 | 0 |
| 3007399 | Protein C Ag [Mass/volume] in Platelet poor plasma | LOINC | TRUE |  | 0.878 | 1,930 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.876 | 211,150 |
| 37173249 | Protein/creatinine mass concentration ratio in urine | SNOMED | TRUE |  | 0.875 | 0 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.875 | 9,380 |
| 3015481 | Prolactin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.874 | 97,750 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 0.873 | 362,010,460 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.873 | 0 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.870 | 0 |
| 3008392 | Creatinine/Protein [Mass Ratio] in Urine | LOINC | TRUE |  | 0.869 | 64,610 |
| 3045462 | Protein/Creatinine [Ratio] in Urine | LOINC | TRUE | kg/mol | 0.868 | 225,930 |
| 40762632 | Urea nitrogen [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.865 | 57,380 |
| 3012898 | Urea [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.863 | 5,310 |
| 3002869 | Propylene glycol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.862 | 0 |
| 3024641 | Urea nitrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.861 | 1,499,880 |
| 3019599 | Protein S actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.859 | 19,870 |
| 3047130 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --3rd tube | LOINC | TRUE | 10*6/L | 0.859 | 0 |
| 3014594 | Urea [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.858 | 0 |
| 1092445 | Erythrocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.857 | 0 |
| 3010144 | Erythrocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.857 | 24,580 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.857 | 3,715,640 |
| 3010910 | Erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.856 | 11,519,080 |
| 3045262 | Creatinine and Glomerular filtration rate.predicted panel - Serum, Plasma or Blood | LOINC | TRUE |  | 0.856 | 7,499,640 |
| 3043031 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --4th tube | LOINC | TRUE | 10*6/L | 0.855 | 0 |
| 1091063 | Prothrombin time (PT) factor substitution in Platelet poor plasma by Coagulation assay --immediately after 1:1 addition of normal plasma/control | LOINC | TRUE | 1 | 0.854 | 0 |
| 46235775 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --1st tube | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 40763732 | Protein/Creatinine [Mass Ratio] in 12 hour Urine | LOINC | TRUE | /10*3 | 0.852 | 26,180 |
| 40765174 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 3046467 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --2nd tube | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 3000955 | Protein/Creatinine [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.849 | 110,860 |
| 3009810 | Urea [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.849 | 0 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.848 | 535,060 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.848 | 3,683,640 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.847 | 39,235,080 |
| 3027984 | Protein [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.845 | 26,960 |
| 3007196 | Creatinine [Moles/volume] in Dialysis fluid | LOINC | TRUE | umol/L | 0.845 | 0 |
| 3037201 | Protein S Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.845 | 48,140 |
| 3001036 | Coagulation factor VII+Coagulation factor X actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.843 | 0 |
| 40762241 | Calcium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.843 | 0 |
| 40759093 | Phosphate [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.843 | 0 |
| 40771454 | Erythrocytes [#/volume] by Light microscopy in Urine sediment collected for unspecified duration | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 3048591 | Protein fractions 3 panel - Serum or Plasma | LOINC | TRUE |  | 0.842 | 0 |
| 37208676 | Protein mass concentration in serum | SNOMED | TRUE |  | 0.842 | 0 |
| 3003296 | Protein C cofactor [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.841 | 0 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.839 | 76,920 |
| 1616777 | Creatinine [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | umol/L | 0.839 | 0 |
| 3035956 | Protein Fractions [Interpretation] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.839 | 915,250 |
| 3020665 | Protein C [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 28,310 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.836 | 596,910 |
| 3051266 | Erythrocytes.non-dysmorphic [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.835 | 0 |
| 3045558 | Creatinine [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | umol/L | 0.835 | 0 |
| 3005029 | Protein [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.834 | 485,620 |
| 3020629 | Protein S Free Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.832 | 41,160 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.832 | 246,772,240 |
| 43055236 | Creatinine [Mass/volume] in Serum or Plasma --pre contrast | LOINC | TRUE | mg/L | 0.832 | 15,420 |
| 37208597 | Creatinine substance concentration in urine | SNOMED | TRUE |  | 0.831 | 0 |
| 3039552 | Creatinine [Moles/volume] in Serum or Plasma --1 hour pre XXX challenge | LOINC | TRUE | umol/L | 0.830 | 0 |
| 3038404 | Protein/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | kg/mol | 0.830 | 15,480 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.829 | 7,810 |
| 645777 | Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.829 | 0 |
| 3002348 | Coagulation factor XII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.828 | 6,310 |
| 3029872 | Protein [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.828 | 1,383,240 |
| 3007081 | Creatinine [Interpretation] in Urine | LOINC | TRUE |  | 0.827 | 3,260 |
| 37208675 | Protein mass concentration in plasma | SNOMED | TRUE |  | 0.825 | 0 |
| 1616736 | Protein/Creatinine Qualitative in Urine by Test strip | LOINC | TRUE |  | 0.824 | 0 |
| 40761545 | Erythrocytes.dysmorphic [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.823 | 151,950 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.821 | 3,340 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.821 | 58,160 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.821 | 655,680 |
| 3030814 | Protein [Interpretation] in Urine | LOINC | TRUE |  | 0.821 | 7,230 |
| 1092102 | Creatine, guanidinoacetate and creatinine panel - Serum or Plasma | LOINC | TRUE |  | 0.820 | 0 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.820 | 18,259,490 |
| 3039709 | Prothrombin time (PT) PIVKA insensitive actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.818 | 0 |
| 40766109 | Erythrocyte clumps [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.818 | 450,550 |
| 3042131 | Prothrombin time (PT) PIVKA sensitive actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.818 | 0 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.817 | 0 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.815 | 14,530 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.815 | 8,740 |
| 40771455 | Erythrocytes by Light microscopy in Urine sediment collected for unspecified duration | LOINC | TRUE |  | 0.814 | 1,060 |
| 3020783 | Coagulation factor X Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.814 | 0 |
| 3013176 | aPTT normal/actual in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.813 | 1,148,610 |
| 3038315 | Erythrocytes.dysmorphic/Erythrocytes in Urine sediment by Light microscopy | LOINC | TRUE | % | 0.811 | 94,110 |
| 647761 | Protein [Measurement] in Urine | LOINC | FALSE |  | 0.811 | 0 |
| 1091125 | Protein.monoclonal [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.811 | 0 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.809 | 130,388,900 |
| 36304157 | Cystatin C and Glomerular filtration rate by Cystatin C-based formula panel - Serum or Plasma | LOINC | TRUE |  | 0.808 | 21,760 |
| 3034172 | Ethylene glycol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.807 | 0 |
| 4150621 | Creatinine measurement, urine | SNOMED | TRUE |  | 0.807 | 1,294,990 |
| 21492524 | Creatine and guanidinoacetate panel - Serum or Plasma | LOINC | TRUE |  | 0.804 | 0 |
| 40760461 | Creatinine [Mass/volume] in 2 hour Urine | LOINC | TRUE | mg/L | 0.801 | 0 |
| 3048263 | Protein Fractions [Interpretation] in Serum or Plasma by Electrophoresis Narrative | LOINC | TRUE |  | 0.799 | 122,040 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.799 | 136,230 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.797 | 754,820 |
| 3044547 | Creatinine [Mass/volume] in Urine --baseline | LOINC | TRUE | mg/L | 0.797 | 0 |
| 3001349 | Creatinine [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.796 | 1,017,600 |
| 3027362 | Creatinine [Mass/time] in 2 hour Urine | LOINC | TRUE | g/(24.h) | 0.795 | 1,150 |
| 3046859 | Protein.monoclonal/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.792 | 83,190 |
| 1002338 | Creatinine [Mass/time] in 5 hour Urine | LOINC | TRUE | g/(24.h) | 0.790 | 0 |
| 40758424 | Protein electrophoresis and Immunoglobulins panel - Serum | LOINC | TRUE |  | 0.790 | 0 |
| 36203579 | Proteus sp DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.789 | 10,140 |
| 3038222 | Protein Fractions [Interpretation] in Serum or Plasma by Immunofixation | LOINC | TRUE |  | 0.788 | 300,300 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.785 | 0 |
| 3007424 | Albumin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.784 | 251,470 |
| 37394350 | Urine protein test | SNOMED | TRUE |  | 0.783 | 0 |
| 3017756 | Protein [Units/volume] in Urine | LOINC | TRUE | 10*3.[arb'U]/L | 0.783 | 999,130 |
| 1001521 | Proteus sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.783 | 0 |
| 37208677 | Protein mass concentration in urine | SNOMED | TRUE |  | 0.781 | 0 |
| 3044927 | Protein electrophoresis panel - Urine | LOINC | TRUE |  | 0.781 | 10,820 |
| 36032050 | Renal clearance and Renal plasma flow panel - Urine and Serum or Plasma | LOINC | TRUE |  | 0.777 | 0 |
| 3052366 | Protein Fractions [Interpretation] in Body fluid by Electrophoresis | LOINC | TRUE |  | 0.772 | 0 |
| 3009521 | Propylene glycol [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.771 | 0 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.770 | 15,200 |
| 4064934 | Urine screening for protein | SNOMED | TRUE |  | 0.764 | 0 |
| 36304718 | Metabolic panel.dialysis patient - Serum or Plasma | LOINC | TRUE |  | 0.757 | 0 |
| 4006031 | Propylene glycol measurement | SNOMED | TRUE |  | 0.756 | 0 |
| 36305118 | Proteus sp atpD gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.755 | 12,070 |
| 3020475 | Ethylene glycol [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.753 | 13,640 |
| 3027318 | Ethylene glycol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.749 | 0 |
| 1175526 | Iothalamate clearance panel - Urine and Serum or Plasma | LOINC | TRUE |  | 0.749 | 0 |
| 4154500 | Urine dipstick for protein | SNOMED | TRUE |  | 0.744 | 1,420 |
| 3045225 | Diethylene glycol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.740 | 0 |
| 3030988 | Plasmodium sp Ag [Presence] in Blood | LOINC | TRUE |  | 0.724 | 0 |
| 1469965 | Proteus sp DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.722 | 0 |
| 1989040 | Proteus sp DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.715 | 0 |
| 3016322 | Trypanosoma sp Ag [Presence] in Blood | LOINC | TRUE |  | 0.702 | 0 |
| 1002265 | Proteus mirabilis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.698 | 0 |
| 3015400 | Pullularia sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.697 | 0 |
| 36660172 | Proteus sp DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.693 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1696 | b-krea-pt | umol/l | umol/l | 568 | 460 | 82% | name+unit+values | 0 | [60, 69, 76, 84, 91, 98, 112, 129, 167] | AF[50,90] AM[60,100] | N[275];A[270] |  |  |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 1697 | b-krea-pt |  |  | 124 | 102 | 18% | name+values | 0.81 | [60, 69, 73, 80, 85, 92, 104, 121, 155] | AF[50,90] | N[78];A[46] |  |  |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 1698 | b-kreases | umol/l | umol/l | 446 | 142 | 97% | name+unit+values | 0 | [54, 64, 71, 78, 90, 101, 117, 139, 198] |  | A[241] |  |  |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 1699 | b-ntprobnp | ng/l | ng/l | 898 | 449 | 67% | name+unit+values | 0 | [116, 197, 288, 454, 651, 980, 1592, 2401, 4419] | AF[,125] AM[,125] | A[798] |  |  |  | Blood |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood |
| 1700 | b-ntprobnp |  |  | 434 | 258 | 33% | name+values | 30.18 | [127, 184, 281, 410, 592, 865, 1467, 2558, 4192] | AF[,125] | A[314] | ABOVE 9%, BELOW 21% |  |  | Blood |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood |
| 1701 | b-proteussp. |  |  | 373 | 313 | 100% | name | 100 |  |  | N[7] |  |  |  | Blood |  | Proteus sp [Presence] in Blood |
| 1702 | di-urea | mmol/l | mmol/l | 443 | 62 | 100% | name+unit+values | 0 | [8.7, 11.5, 13, 14.5, 16, 17, 18, 19.5, 22.4] |  |  |  | Di-Urea |  | Dialysis fluid |  | Urea [Moles/volume] in Dialysis fluid |
| 1703 | du-prot. | mg | mg/24h | 1702 | 1075 | 83% | name+unit+values | 0 | [130, 172, 216, 289, 419, 600, 954, 1630, 3350] | AF[0,150] AM[0,150] | N[199];A[111];H[1366] |  |  |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 1704 | du-prot. |  |  | 339 | 241 | 17% | name | 100 |  |  | N[216] |  |  |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 1705 | fp-ureaed | mmol/l | mmol/l | 161 | 11 | 100% | name+unit | 0 |  |  |  |  |  |  | Fasting plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 1706 | fp-ureajd | mmol/l | mmol/l | 153 | 8 | 100% | name+unit | 0 |  |  |  |  |  |  | Fasting plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 1707 | li-eryt-1 |  |  | 221 | 207 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 1708 | li-eryt-3 | e6/l | e6/l | 240 | 224 | 96% | name+unit+values | 0 | [0, 0, 0, 1, 1, 3, 8, 24, 131] |  | A[148] |  |  |  | Cerebrospinal fluid |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 1709 | p-krea+gfr |  |  | 164 | 143 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Creatinine and Glomerular filtration rate panel - Serum or Plasma |
| 1710 | p-krea-pa | umol/l | umol/l | 349 | 263 | 100% | name+unit+values | 0 | [47, 54, 62, 67, 75, 85, 93, 112, 152] | AF[60,100] AM[60,100] | L[84];H[95] |  |  |  | Plasma | Long-term / prolonged | Creatinine [Moles/volume] in Serum or Plasma |
| 1711 | p-kreaed | umol/l | umol/l | 227 | 11 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis |
| 1712 | p-kreahoi | umol/l | umol/l | 282 | 229 | 100% | name+unit+values | 0 | [51, 60, 68, 73, 82, 93, 102, 121, 170] |  | A[125] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 1713 | p-kreajd | umol/l | umol/l | 153 | 8 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma --post dialysis |
| 1714 | p-kreap | umol/l | umol/l | 344 | 109 | 100% | name+unit+values | 0 | [49, 58, 64, 72, 78, 84, 98, 112, 151] | AF[50,90] AM[60,100] | N[193];L[46];H[105] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 1715 | p-kreapik | umol/l | umol/l | 311 | 238 | 100% | name+unit+values | 0 | [56, 64, 71, 75, 80, 90, 95, 108, 128] |  | A[91] |  |  |  | Plasma |  | Creatinine [Moles/volume] in Serum or Plasma |
| 1716 | p-ntprobnp | ng/l | ng/l | 1429 | 409 | 88% | name+unit+values | 0 | [162, 293, 451, 669, 946, 1310, 1878, 2747, 5293] | AF[0,300] AM[0,300] | N[295];A[1134] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 1717 | p-ntprobnp |  |  | 204 | 104 | 12% | name | 100 |  | AF[0,300] | N[85];A[119] | BELOW 40% |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 1718 | p-prbnpvt | ng/l | ng/l | 110 | 94 | 66% | name+unit+values | 0 | [89, 156, 240, 391, 557, 1343, 2173, 2986, 5537] | AF[,125] AM[,125] | A[83] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 1719 | p-probnp(k | ng/l | ng/l | 199 | 145 | 96% | name+unit+values | 0 | [48, 110, 184, 299, 434, 592, 818, 1650, 2800] | AF[,285] AM[,486] | A[105] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 1720 | p-probnp(pika) | ng/l | ng/l | 103 | 61 | 87% | name+unit+values | 0 | [143, 302, 503, 748, 1080, 1523, 2349, 2912, 4372] | AF[0,352] AM[0,229] | N[18];H[85] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 1721 | p-probnpvt | ng/l | ng/l | 198 | 87 | 85% | name+unit+values | 0 | [110, 201, 320, 458, 733, 1106, 1750, 2468, 3728] | AF[0,125] AM[0,] | N[22];A[176] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 1722 | p-prop | % | % | 139 | 135 | 93% | name+unit+values | 0 | [85, 93, 98, 103, 111, 118, 125, 138, 151] |  | A[6] |  |  |  | Plasma |  | Coagulation tissue factor induced actual/normal in Platelet poor plasma |
| 1723 | p-protc | % | % | 163 | 161 | 68% | name+unit+values | 0 | [88, 96, 104, 109, 114, 124, 128, 136, 153] | AF[73,126] AM[73,126] | A[30];H[23] |  |  |  | Plasma |  | Protein C actual/normal in Platelet poor plasma |
| 1724 | p-urea-dj | mmol/l | mmol/l | 7790 | 711 | 97% | name+unit+values | 0.01 | [2.8, 3.4, 3.8, 4.3, 4.8, 5.3, 5.8, 6.6, 8.2] |  | N[1932] |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 1725 | p-urea-dj |  |  | 245 | 143 | 3% | name | 66.53 |  |  | N[57] | BELOW 38% |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 1726 | p-ureaed | mmol/l | mmol/l | 233 | 35 | 90% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 1727 | p-ureajd | mmol/l | mmol/l | 213 | 34 | 89% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 1728 | p-vprobnp | ng/l | ng/l | 109 | 46 | 100% | name+unit | 0 |  |  | A[96] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 1729 | s-prltot | mu/l | mu/l | 252 | 228 | 93% | name+unit+values | 0 | [208, 263, 326, 385, 436, 512, 642, 795, 1273] | AF[102,496] AM[86,324] | A[123] |  |  |  | Serum |  | Prolactin [Units/volume] in Serum or Plasma |
| 1730 | s-propgly |  |  | 376 | 248 | 100% | name | 100 |  |  | N[151] |  |  |  | Serum |  | Propylene glycol in Serum or Plasma |
| 1731 | s-prot+fr |  |  | 239 | 178 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Protein and Protein fractions panel - Serum or Plasma by Electrophoresis |
| 1732 | s-protks | g/l | g/l | 215 | 158 | 100% | name+unit+values | 0 | [57, 61, 64, 65, 67, 68, 70, 72.7, 75.6] |  | A[53] |  |  |  | Serum |  | Protein [Mass/volume] in Serum or Plasma |
| 1733 | u-eryt,tk |  |  | 127 | 117 | 100% | name+values | 37.01 | [0, 0, 1, 1, 2, 3, 3, 4, 4] | AF[,0] AM[,0] |  | POS 36%, NEG 11% |  |  | Urine |  | Erythrocytes [Presence] in Urine by Test strip |
| 1734 | u-eryt-fk |  |  | 123 | 111 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Erythrocytes in Urine sediment by Microscopy |
| 1735 | u-eryt-pi |  |  | 421 | 272 | 100% | name+values | 66.98 | [1, 1, 2, 2, 2, 2, 3, 3, 3] |  |  | POS 38%, NEG 48% |  |  | Urine |  | Erythrocytes [Presence] in Urine by Test strip |
| 1736 | u-eryt-pika |  |  | 247 | 185 | 100% | name | 74.49 |  |  |  | POS 32%, NEG 51% |  |  | Urine |  | Erythrocytes [Presence] in Urine by Test strip |
| 1737 | u-eryt. |  |  | 320 | 290 | 97% | name+values | 1.25 | [2.6, 3.8, 4.4, 5.7, 7.3, 10.2, 13.2, 22.4, 76.8] |  |  |  |  |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 1738 | u-kreahu |  |  | 197 | 131 | 91% | name | 100 |  |  | N[15] |  |  |  | Urine |  | Creatinine in Urine |
| 1739 | u-kreahuu | mmol/l | mmol/l | 213 | 84 | 88% | name+unit+values | 0 | [2, 3, 4.2, 7.2, 8.9, 10.7, 13.5, 16, 19.8] | AF[2,] | N[47];A[21] |  |  |  | Urine |  | Creatinine [Moles/volume] in Urine |
| 1740 | u-prot,tk |  |  | 128 | 118 | 100% | name+values | 39.84 | [0, 0, 0, 1, 1, 1, 1, 1, 2] | AF[,0] AM[,0] |  | POS 34%, NEG 12% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 1741 | u-prot,u-gluk |  |  | 134 | 23 | 100% | name | 100 |  |  |  | NEG 90% |  |  | Urine |  | Protein and Glucose [Presence] in Urine by Test strip |
| 1742 | u-prot-0 |  |  | 182 | 130 | 100% | name | 71.98 |  |  | N[167] | POS 10% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 1743 | u-prot-de |  |  | 155 | 152 | 100% | name+values | 0 | [1101, 1185, 1256, 1322, 1375, 1443, 1551, 1652, 1812] |  |  |  |  |  | Urine |  | Protein in Urine |
| 1744 | u-prot-pi |  |  | 420 | 272 | 100% | name+values | 75.71 | [1, 1, 1, 1, 2, 2, 2, 2, 3] |  |  | POS 29%, NEG 64% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 1745 | u-prot-pika |  |  | 247 | 185 | 100% | name | 77.33 |  |  |  | POS 28%, NEG 60% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 1746 | u-protkre | mg/mmol | mg/mmol | 121 | 20 | 100% | name+unit | 0 |  |  |  |  |  |  | Urine |  | Protein/Creatinine [Mass/moles] in Urine |
| 1747 | vb-urea-vt |  |  | 172 | 142 | 100% | name+values | 0 | [3.7, 4.4, 5.3, 5.9, 6.7, 7.4, 8.8, 9.8, 13.9] |  |  |  |  |  | Venous blood |  | Urea [Moles/volume] in Venous blood |

