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
Here is group 91.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3019920 | Amitriptyline [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3026926 | Nortriptyline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3011335 | Digoxin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,379,080 |
| 3027456 | Digoxin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3035510 | Gentamicin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 148,440 |
| 3035509 | Tobramycin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 94,320 |
| 3008575 | Glycine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 30,640 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,050,440 |
| 3033923 | Metanephrine [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 1.000 | 0 |
| 3000213 | Normetanephrine [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 1.000 | 5,830 |
| 3009340 | Metanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 11,300 |
| 3026179 | Normetanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 14,960 |
| 3035947 | Staphylolysin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3004955 | Tyrosine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 155,310 |
| 3005715 | Vancomycin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,198,530 |
| 3045519 | Venlafaxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 37021200 | Orexin-A [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.992 | 0 |
| 3012403 | Metanephrines [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.979 | 0 |
| 3012602 | Metanephrines [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.979 | 13,150 |
| 3021236 | Streptolysin O Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.978 | 227,730 |
| 43055127 | Homocyst(e)ine [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | umol/L | 0.968 | 0 |
| 3009588 | Normetanephrine [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.966 | 0 |
| 3026576 | Metanephrine [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.963 | 0 |
| 1988934 | Metanephrine Free [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.960 | 0 |
| 3042027 | Normetanephrine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.953 | 21,900 |
| 3032155 | Metanephrine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.947 | 4,520 |
| 3019965 | Metanephrine [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.945 | 67,930 |
| 42869546 | Metanephrines [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.944 | 0 |
| 3022165 | Nortrimipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.943 | 0 |
| 3035015 | Normetanephrine [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.941 | 78,140 |
| 3013965 | Amitriptyline+Nortriptyline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.940 | 0 |
| 3016728 | Homocystine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.939 | 37,650 |
| 3004124 | Glycine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.938 | 2,830 |
| 3007061 | Streptolysin O Ab [Units/volume] in Serum by Latex agglutination | LOINC | TRUE | 10*3.[iU]/L | 0.938 | 5,000 |
| 3037481 | Tyrosine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.937 | 0 |
| 3010935 | Vancomycin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.936 | 0 |
| 3015200 | Metanephrine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.936 | 58,940 |
| 3007857 | Nortriptyline [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.935 | 63,310 |
| 3006638 | Tobramycin [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.933 | 42,180 |
| 3020071 | Venlafaxine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.933 | 1,100 |
| 3052891 | Venlafaxine+O-desmethylvenlafaxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.933 | 0 |
| 3017597 | Amitriptyline [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.932 | 40,440 |
| 3029979 | Tobramycin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.932 | 3,310 |
| 3015128 | Streptolysin O Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.931 | 7,480 |
| 3003499 | Tyrosine [Units/volume] in Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 3016851 | Normetanephrine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.927 | 71,820 |
| 3006636 | Metanephrines [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.926 | 57,830 |
| 3007288 | Digitoxin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.925 | 5,150 |
| 3046268 | Streptolysin O Ab [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.924 | 106,530 |
| 46236184 | Clostridium perfringens [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.923 | 0 |
| 3015737 | Metanephrines [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.923 | 40,600 |
| 3018920 | Vancomycin [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.923 | 3,716,970 |
| 3053140 | Gentamicin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.923 | 1,030 |
| 3011985 | Renin [Units/volume] in Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.922 | 12,690 |
| 3045191 | Normetanephrine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.922 | 0 |
| 3037585 | Homocysteine [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.921 | 101,550 |
| 3012563 | Digitoxin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.921 | 0 |
| 37021550 | Renin [Units/volume] in Plasma --upright | LOINC | TRUE | 10*-3.[iU]/L | 0.921 | 0 |
| 3048833 | Staphylolysin Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.921 | 0 |
| 3016254 | Gentamicin [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.920 | 156,370 |
| 3000140 | Tyrosine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.920 | 0 |
| 3003700 | Normetanephrine [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.920 | 36,310 |
| 3044327 | Metanephrine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.919 | 0 |
| 40763392 | Venlafaxine [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.916 | 0 |
| 3013748 | Metanephrine [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.915 | 7,970 |
| 37019676 | Renin [Units/volume] in Plasma --supine | LOINC | TRUE | [iU]/L | 0.915 | 0 |
| 21494221 | Tobramycin free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 0 |
| 3005886 | Vancomycin Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.913 | 0 |
| 40763379 | Nortriptyline [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.910 | 0 |
| 3004090 | Tobramycin [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.910 | 25,660 |
| 3005218 | Tyrosine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.908 | 0 |
| 42529211 | Digoxin [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.907 | 0 |
| 3046603 | Metanephrine Free [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.907 | 0 |
| 3020123 | Porphyrins [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.906 | 0 |
| 40763338 | Amitriptyline [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.906 | 0 |
| 42529210 | Digoxin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.905 | 11,150 |
| 647790 | Streptolysin O Ab [Measurement] in Serum | LOINC | FALSE |  | 0.905 | 0 |
| 3011461 | Vancomycin [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.904 | 138,710 |
| 3009917 | Gentamicin [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.903 | 117,040 |
| 3021531 | Metanephrines [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.903 | 0 |
| 3028050 | Streptolysin O Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.902 | 164,160 |
| 1616334 | Vancomycin [Mass/volume] in Serum or Plasma --2 hours post dose | LOINC | TRUE | mg/L | 0.901 | 0 |
| 21494226 | Gentamicin free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.901 | 0 |
| 3037525 | Digoxin Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.901 | 0 |
| 3005831 | Streptolysin O Ab [Units/volume] in Synovial fluid | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 0 |
| 3045127 | Homocystine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.899 | 0 |
| 647719 | Tyrosine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.898 | 0 |
| 3044151 | Nortriptyline [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3017019 | Digoxin Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.893 | 11,620 |
| 3035373 | Porphyrins [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.892 | 5,610 |
| 40763037 | Venlafaxine [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.891 | 0 |
| 648951 | Digoxin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.890 | 0 |
| 3024694 | Glycine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.889 | 0 |
| 3030699 | Amitriptyline [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.889 | 0 |
| 3004204 | Tyrosine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.889 | 0 |
| 36303984 | Clostridium botulinum [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.888 | 0 |
| 3051055 | Staphylolysin Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.887 | 0 |
| 40762471 | Tobramycin [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.886 | 0 |
| 3045688 | Homocysteine cysteine disulfide [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.885 | 1,680 |
| 3052796 | Metanephrine Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.885 | 80,110 |
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.884 | 60,350 |
| 3003099 | Streptolysin O Ab [Units/volume] in Serum --1st specimen | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 0 |
| 40765581 | Venlafaxine+O-desmethylvenlafaxine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.884 | 0 |
| 3010661 | Tobramycin [Mass/volume] in Serum or Plasma --trough post extended interval dosing | LOINC | TRUE | mg/L | 0.883 | 0 |
| 44816815 | Nortriptyline [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.882 | 0 |
| 3008225 | Digoxin [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.882 | 0 |
| 21490950 | Glycylproline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.882 | 0 |
| 37208602 | Digoxin mass concentration in serum | SNOMED | TRUE |  | 0.882 | 0 |
| 40760574 | Normetanephrine Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.881 | 34,470 |
| 3036958 | Tyrosine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.880 | 0 |
| 37208857 | Tobramycin mass concentration in serum | SNOMED | TRUE |  | 0.880 | 0 |
| 3017821 | Norclomipramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.880 | 0 |
| 37208766 | Gentamicin mass concentration in serum | SNOMED | TRUE |  | 0.878 | 0 |
| 3013664 | Amitriptyline [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | ug/L | 0.878 | 0 |
| 21494336 | Glycyl-4-hydroxyproline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.877 | 0 |
| 3048480 | O-desmethylvenlafaxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.877 | 0 |
| 3036152 | Amikacin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.876 | 28,680 |
| 3026177 | Porphyrins [Presence] in Body fluid | LOINC | TRUE |  | 0.875 | 0 |
| 3003701 | Tobramycin [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.875 | 0 |
| 3016596 | Glycine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.874 | 5,560 |
| 3052820 | Kanamycin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.874 | 0 |
| 40758998 | Homocysteine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.874 | 8,990 |
| 3015881 | Streptolysin O Ab [Units/volume] in Serum --2nd specimen | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 3008915 | Nortrimipramine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.873 | 0 |
| 3004739 | Amitriptyline+Nortriptyline [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.871 | 32,020 |
| 3039257 | Vancomycin [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.871 | 3,100 |
| 649462 | Venlafaxine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.869 | 0 |
| 3026429 | Gentamicin [Mass/volume] in Serum or Plasma --trough post extended interval dosing | LOINC | TRUE | mg/L | 0.869 | 0 |
| 3012844 | Porphyrins [Presence] in Urine | LOINC | TRUE |  | 0.869 | 1,130 |
| 37151752 | Vancomycin mass concentration in serum | SNOMED | TRUE |  | 0.868 | 0 |
| 647513 | Nortriptyline [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.868 | 0 |
| 647726 | Homocysteine [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.867 | 0 |
| 40762472 | Vancomycin [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.867 | 0 |
| 3002733 | Renin [Enzymatic activity/volume] in Plasma --baseline | LOINC | TRUE | ng/mL/h | 0.867 | 7,830 |
| 3004196 | Glycine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.867 | 0 |
| 3021066 | Homocystine [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 18,380 |
| 3037310 | Renin [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.866 | 36,120 |
| 3049149 | Renin [Mass/volume] in Plasma --upright | LOINC | TRUE | ng/L | 0.866 | 0 |
| 37208601 | Digoxin mass concentration in plasma | SNOMED | TRUE |  | 0.866 | 0 |
| 3020932 | Tyrosine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.866 | 0 |
| 37173645 | Tyrosine molar concentration in serum | SNOMED | TRUE |  | 0.865 | 0 |
| 3017622 | Homocysteine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.865 | 1,160 |
| 3001620 | Renin [Enzymatic activity/volume] in Plasma --supine | LOINC | TRUE | ng/mL/h | 0.865 | 2,660 |
| 3025262 | Renin [Mass/volume] in Plasma --supine | LOINC | TRUE | ng/L | 0.864 | 0 |
| 3024848 | Renin [Enzymatic activity/volume] in Plasma --upright | LOINC | TRUE | ng/mL/h | 0.862 | 5,450 |
| 646244 | Amitriptyline [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.862 | 0 |
| 46236032 | Amitriptyline+Nortriptyline [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.862 | 0 |
| 3016906 | Vancomycin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.862 | 0 |
| 3030326 | Porphyrins [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.861 | 1,360 |
| 3044175 | Glycerol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.859 | 0 |
| 21491067 | Suberylglycine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.859 | 0 |
| 21491068 | Vanilloylglycine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.859 | 0 |
| 37173155 | Orexin mass concentration in CSF | SNOMED | TRUE |  | 0.857 | 0 |
| 3018337 | Streptolysin O Ab [Presence] in Serum | LOINC | TRUE |  | 0.853 | 4,380 |
| 3017550 | Digoxin>12 hours post dose [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.852 | 3,690 |
| 40763038 | Venlafaxine [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.851 | 0 |
| 3052988 | Porphyrins [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.849 | 1,210 |
| 3008309 | Venlafaxine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.849 | 0 |
| 3007808 | Renin [Enzymatic activity/volume] in Plasma | LOINC | TRUE | ng/mL/h | 0.848 | 267,720 |
| 43055128 | Homocyst(e)ine [Moles/volume] in Serum or Plasma --6 hours post dose methionine | LOINC | TRUE | umol/L | 0.846 | 0 |
| 1761492 | Campylobacter sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.844 | 0 |
| 3012867 | Porphyrins [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.835 | 0 |
| 3037275 | Staphylococcus aureus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.834 | 0 |
| 3006284 | Serpulina hyodysenteria [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.831 | 0 |
| 36304847 | Helicobacter pylori [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.826 | 0 |
| 3042033 | Yersinia sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.826 | 0 |
| 40761953 | Homocyst(e)ine [Moles/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | umol/L | 0.825 | 0 |
| 3035602 | Porphyrins [Presence] in Stool | LOINC | TRUE |  | 0.820 | 0 |
| 3010991 | Clostridioides difficile [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.818 | 0 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.818 | 29,610 |
| 3049189 | Streptococcus sp exoenzyme Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.815 | 0 |
| 648917 | Porphyrins [Measurement] in Urine | LOINC | FALSE |  | 0.813 | 0 |
| 3027190 | Salmonella enteritidis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.812 | 0 |
| 1091758 | Aeromonas sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.809 | 0 |
| 3008019 | Hyaluronidase Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.799 | 0 |
| 1260070 | Yersinia enterocolitica biotype [Presence] in Stool | LOINC | TRUE |  | 0.798 | 0 |
| 40761826 | Porphyrin fractions panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.797 | 0 |
| 3040917 | Yersinia enterocolitica Ab [Presence] in Serum | LOINC | TRUE |  | 0.793 | 0 |
| 3013495 | Streptokinase Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.788 | 0 |
| 1259933 | Yersinia enterocolitica O:9 Ab [Presence] in Stool | LOINC | TRUE |  | 0.786 | 0 |
| 1260126 | Yersinia enterocolitica O:5 Ab [Presence] in Stool | LOINC | TRUE |  | 0.785 | 0 |
| 3037140 | Angiotensin II [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.785 | 0 |
| 1091817 | Yersinia enterocolitica DNA [Presence] in Specimen | LOINC | TRUE |  | 0.780 | 0 |
| 3041603 | Yersinia enterocolitica IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.780 | 0 |
| 3039012 | Yersinia enterocolitica O:5 Ab [Presence] in Serum | LOINC | TRUE |  | 0.777 | 0 |
| 4097887 | Digoxin blood measurement | SNOMED | TRUE |  | 0.776 | 5,520 |
| 1259875 | Yersinia pseudotuberculosis 1 Ab [Presence] in Stool | LOINC | TRUE |  | 0.773 | 0 |
| 3038842 | Yersinia enterocolitica O:9 Ab [Presence] in Serum | LOINC | TRUE |  | 0.773 | 0 |
| 4104254 | Digoxin measurement | SNOMED | TRUE |  | 0.770 | 500,430 |
| 3047151 | Cortisol [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ug/L | 0.770 | 0 |
| 3033038 | Melatonin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.757 | 0 |
| 3042810 | Amyloid beta 42 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.750 | 0 |
| 3033166 | Substance P [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.746 | 0 |
| 3027043 | Ornithine [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.744 | 0 |
| 4275194 | Digoxin level - finding | SNOMED | TRUE |  | 0.742 | 0 |
| 40758334 | Vasoactive intestinal peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.738 | 0 |
| 42868555 | Amyloid beta 40 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.736 | 0 |
| 3016332 | Digitoxin [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.718 | 0 |
| 4250652 | Digitoxin measurement | SNOMED | TRUE |  | 0.712 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4133 | b-digoks |  |  | 670 | 339 | 100% | name | 100 |  |  | N[21] | POS 84% | B -Digoksiini |  | Blood |  | Digoxin [Presence] in Blood |
| 4134 | du-metnef | umol | umol | 933 | 844 | 50% | name+unit+values | 0.43 | [0.3, 0.4, 0.4, 0.5, 0.6, 0.6, 0.7, 0.8, 1] | AF[0.1,1.4] AM[0.1,1.4] | N[120];A[28] |  | dU-Metanefriini |  | 24-hour urine |  | Metanephrine [Moles/time] in 24 hour Urine |
| 4135 | du-metnef | umol/24h | umol/24h | 463 | 427 | 25% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.58, 0.6, 0.7, 0.8, 0.9, 1.2] |  | N[25] |  | dU-Metanefriini |  | 24-hour urine |  | Metanephrine [Moles/time] in 24 hour Urine |
| 4136 | du-metnef |  |  | 486 | 445 | 26% | name+values | 30.86 | [0.3, 0.3, 0.4, 0.42, 0.5, 0.6, 0.6, 0.7, 0.9] | AF[0,1.4] AM[0,1.7] | N[30] | BELOW 5% | dU-Metanefriini |  | 24-hour urine |  | Metanephrine [Moles/time] in 24 hour Urine |
| 4137 | du-normet | umol | umol | 948 | 841 | 50% | name+unit+values | 0.21 | [0.9, 1.1, 1.3, 1.5, 1.7, 1.9, 2.2, 2.6, 3.3] | AF[0.5,4.2] AM[0.5,4.2] | N[102];A[55] |  | dU-Normetanefriini |  | 24-hour urine |  | Normetanephrine [Moles/time] in 24 hour Urine |
| 4138 | du-normet | umol/24h | umol/24h | 466 | 427 | 24% | name+unit+values | 0 | [0.9, 1.1, 1.2, 1.4, 1.5, 1.7, 2, 2.3, 2.8] |  | N[24];A[57] |  | dU-Normetanefriini |  | 24-hour urine |  | Normetanephrine [Moles/time] in 24 hour Urine |
| 4139 | du-normet |  |  | 470 | 433 | 25% | name+values | 25.96 | [0.8, 1, 1.2, 1.3, 1.5, 1.7, 1.8, 2.1, 2.6] | AF[0,4] AM[0,4] | N[26];A[10] |  | dU-Normetanefriini |  | 24-hour urine |  | Normetanephrine [Moles/time] in 24 hour Urine |
| 4140 | f-perfrvi |  |  | 206 | 152 | 100% | name | 100 |  |  | A[18] |  |  |  | Feces |  | Clostridium perfringens [Presence] in Stool by Organism specific culture |
| 4141 | fp-hcyst | umol/l | umol/l | 105 | 101 | 83% | name+unit+values | 0 | [6.3, 7.2, 8.4, 9.6, 10, 11, 12, 14, 20] | AF[5,15] AM[5,15] | N[10];A[20] |  |  | Homokysteiini | Fasting plasma |  | Homocysteine [Moles/volume] in Serum or Plasma --fasting |
| 4142 | fp-renin | mu/l | mu/l | 188 | 161 | 51% | name+unit+values | 2.13 | [6.8, 9.3, 13, 17, 22, 30, 48, 79, 180] | AF[5.3,50] AM[5.3,50] | A[53] |  | fP-Reniini |  | Fasting plasma |  | Renin [Units/volume] in Plasma --fasting |
| 4143 | fp-renin |  |  | 179 | 150 | 49% | name+values | 24.02 | [8, 13.4, 19, 22, 32, 48, 75, 100, 170] | AF[5.3,50] AM[5.3,50] | A[25];L[9];H[46] | BELOW 23% | fP-Reniini |  | Fasting plasma |  | Renin [Units/volume] in Plasma --fasting |
| 4144 | li-oreksa | ng/l | ng/l | 124 | 119 | 88% | name+unit+values | 1.61 | [70, 138, 233, 257, 290, 320, 342, 377, 441] |  | N[10];A[24] |  | Li-Oreksiini A |  | Cerebrospinal fluid |  | Orexin A [Mass/volume] in Cerebral spinal fluid |
| 4145 | metanefriini | nmol/l | nmol/l | 295 | 261 | 71% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[0,0.5] AM[0,0.5] | N[234] |  |  |  |  |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 4146 | metanefriini |  |  | 119 | 105 | 29% | name | 100 |  |  | N[48] |  |  |  |  |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 4147 | p-digoks | nmol/l | nmol/l | 889 | 307 | 82% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.3, 1.7] | AF[1,2.6] AM[1,2.6] | N[147];A[570] |  | P -Digoksiini |  | Plasma |  | Digoxin [Moles/volume] in Serum or Plasma |
| 4148 | p-digoks |  |  | 197 | 110 | 18% | name+values | 36.04 | [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.1, 1.3, 1.9] |  | N[36];A[137] | BELOW 22% | P -Digoksiini |  | Plasma |  | Digoxin [Moles/volume] in Serum or Plasma |
| 4149 | p-hcyst | umol/l | umol/l | 4597 | 3282 | 96% | name+unit+values | 0.02 | [6.6, 7.8, 8.9, 10, 11, 12, 14, 17, 22] | AF[0,15] AM[0,15] MF[0,15] MM[0,15] | N[1575];A[675];L[11];H[634] |  | P -Homokysteiini |  | Plasma |  | Homocysteine [Moles/volume] in Serum or Plasma |
| 4150 | p-hcyst |  |  | 202 | 185 | 4% | name+values | 32.18 | [7, 8, 9.7, 11.7, 14, 16, 18, 19.8, 26] |  | N[17];A[52];H[22] |  | P -Homokysteiini |  | Plasma |  | Homocysteine [Moles/volume] in Serum or Plasma |
| 4151 | p-porf-o |  |  | 298 | 271 | 100% | name | 100 |  |  | N[36] | POS 5%, NEG 90% |  | Porfyriinit (kval) | Plasma | Qualitative test (also semi-quantitative) | Porphyrins [Presence] in Serum or Plasma |
| 4152 | s-amitrip | nmol/l | nmol/l | 133 | 95 | 60% | name+unit+values | 0 | [47, 65, 76, 108, 133, 173, 220, 292, 497] |  | N[21] |  | S -Amitriptyliini |  | Serum |  | Amitriptyline [Moles/volume] in Serum or Plasma |
| 4153 | s-ast | iu/ml | iu/ml | 2545 | 2308 | 45% | name+unit+values | 0 | [53, 67.2, 79, 94, 113, 141, 179, 244, 415] | AF[,200] AM[,300] | N[576];A[239];H[252];HH[11] |  | S -Antistreptolysiini |  | Serum |  | Streptolysin O Ab [Units/volume] in Serum |
| 4154 | s-ast | u/ml | u/ml | 438 | 394 | 8% | name+unit+values | 3.88 | [31, 41, 53, 71, 94, 136, 200, 409, 904] | AF[0,199] AM[0,199] | N[40];A[76];H[50] |  | S -Antistreptolysiini |  | Serum |  | Streptolysin O Ab [Units/volume] in Serum |
| 4155 | s-ast |  |  | 2725 | 2536 | 48% | name+values | 94.09 | [62, 73, 91, 106, 143, 200, 237, 400, 721] | AF[,300] AM[,300] MF[,200] MM[,300] | N[645];A[29];H[19] | BELOW 91% | S -Antistreptolysiini |  | Serum |  | Streptolysin O Ab [Units/volume] in Serum |
| 4156 | s-asta | iu/ml | iu/ml | 256 | 227 | 10% | name+unit+values | 16.41 | [2, 2, 2, 2, 3, 4, 4, 6, 8] | AF[,2] AM[,2] | N[18];A[94];H[24] |  | S -Antistafylolysiini |  | Serum |  | Staphylolysin Ab [Units/volume] in Serum |
| 4157 | s-asta |  |  | 2348 | 2117 | 90% | name | 99.36 |  | AF[,2] AM[,2] | N[642];A[18];H[11] | POS <1%, NEG 11%, ABOVE <1%, BELOW 83% | S -Antistafylolysiini |  | Serum |  | Staphylolysin Ab [Units/volume] in Serum |
| 4158 | s-digoks | nmol/l | nmol/l | 24082 | 7304 | 87% | name+unit+values | 0.11 | [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.4] | AF[0.6,1.1] AM[0.6,1.1] | N[3214];A[6328];L[2435];H[1379];HH[27] |  | S -Digoksiini |  | Serum |  | Digoxin [Moles/volume] in Serum or Plasma |
| 4159 | s-digoks | ug/l | ug/l | 652 | 284 | 2% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.1, 1.3] | AF[0.7,1.8] AM[0.8,2] | A[358] |  | S -Digoksiini |  | Serum |  | Digoxin [Mass/volume] in Serum or Plasma |
| 4160 | s-digoks |  |  | 2846 | 2025 | 10% | name | 100 |  | AF[0.6,1.1] AM[0.6,1.1] | N[24];A[1571];L[755] | BELOW 82% | S -Digoksiini |  | Serum |  | Digoxin [Moles/volume] in Serum or Plasma |
| 4161 | s-digoksiini | nmol/l | nmol/l | 818 | 383 | 81% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.1, 1.4] | AF[0.6,1.1] AM[0.6,1.1] | N[249];A[228];L[36];H[32] |  |  |  | Serum |  | Digoxin [Moles/volume] in Serum or Plasma |
| 4162 | s-digoksiini |  |  | 186 | 148 | 19% | name+values | 37.1 | [0.5, 0.6, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.3] | AF[0.6,1.1] AM[0.6,1.1] | N[82];A[65];L[31] | BELOW 30% |  |  | Serum |  | Digoxin [Moles/volume] in Serum or Plasma |
| 4163 | s-gen | mg/l | mg/l | 380 | 97 | 51% | name+unit+values | 0.79 | [0.5, 0.6, 0.7, 0.9, 1, 1.1, 1.5, 1.9, 3.6] |  | N[45];A[52] |  | S -Gentamysiini |  | Serum |  | Gentamicin [Mass/volume] in Serum or Plasma |
| 4164 | s-gen |  |  | 368 | 100 | 49% | name | 86.96 |  |  | N[62];A[54] | BELOW 76% | S -Gentamysiini |  | Serum |  | Gentamicin [Mass/volume] in Serum or Plasma |
| 4165 | s-glysiini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.217, 0.235, 0.252, 0.269, 0.285, 0.31, 0.329, 0.358, 0.413] | AF[0.12,0.32] AM[0.12,0.32] | N[178];H[89] |  |  |  | Serum |  | Glycine [Moles/volume] in Serum or Plasma |
| 4166 | s-metanefriini | nmol/l | nmol/l | 469 | 402 | 79% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[,0.5] | N[239];A[11] |  |  |  | Serum |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 4167 | s-metanefriini |  |  | 126 | 117 | 21% | name | 100 |  |  | N[77] | BELOW 90% |  |  | Serum |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 4168 | s-metnef | nmol/l | nmol/l | 5838 | 4565 | 77% | name+unit+values | 2.31 | [0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[0,0.5] AM[0,0.5] MF[,0.5] MM[,0.5] | N[1245];A[89];H[40] |  |  | Metanefriini | Serum |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 4169 | s-metnef |  |  | 1727 | 1372 | 23% | name+values | 87.61 | [0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[0,0.5] AM[0,0.5] | N[367] | BELOW 86% |  | Metanefriini | Serum |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 4170 | s-metnefriini | nmol/l | nmol/l | 185 | 157 | 73% | name+unit+values | 0 | [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.3] | AF[,0.5] AM[,0.5] | N[124] |  |  |  | Serum |  | Metanephrine [Moles/volume] in Serum or Plasma |
| 4171 | s-normet | nmol/l | nmol/l | 8836 | 6658 | 96% | name+unit+values | 0.06 | [0.3, 0.4, 0.4, 0.5, 0.6, 0.6, 0.7, 0.9, 1.1] | AF[0,0.9] AM[0,0.9] MF[,0.9] MM[,0.9] | N[1994];A[1120];H[433] |  | S -Normetanefriini |  | Serum |  | Normetanephrine [Moles/volume] in Serum or Plasma |
| 4172 | s-normet |  |  | 321 | 298 | 4% | name+values | 19.94 | [0.3, 0.4, 0.5, 0.5, 0.6, 0.7, 0.8, 1, 1.2] | AF[0,0.9] AM[0,0.9] | N[33];A[45];H[20] | BELOW 4% | S -Normetanefriini |  | Serum |  | Normetanephrine [Moles/volume] in Serum or Plasma |
| 4173 | s-normetanefriini | nmol/l | nmol/l | 275 | 251 | 100% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.5, 0.6, 0.6, 0.7, 0.8, 1] | AF[,0.9] AM[,0.9] | N[50];A[37] |  |  |  | Serum |  | Normetanephrine [Moles/volume] in Serum or Plasma |
| 4174 | s-nortrip | nmol/l | nmol/l | 176 | 115 | 68% | name+unit+values | 0.57 | [49, 72, 91, 114, 143, 171, 213, 338, 444] | AF[270,650] | A[75];L[38] |  | S -Nortriptyliini |  | Serum |  | Nortriptyline [Moles/volume] in Serum or Plasma |
| 4175 | s-tob | mg/l | mg/l | 845 | 330 | 60% | name+unit+values | 1.18 | [0.3, 0.5, 0.6, 0.8, 1, 1.3, 1.5, 1.9, 2.9] |  | N[141];A[75] |  | S -Tobramysiini |  | Serum |  | Tobramycin [Mass/volume] in Serum or Plasma |
| 4176 | s-tob |  |  | 571 | 251 | 40% | name | 82.14 |  |  | N[86] | BELOW 78% | S -Tobramysiini |  | Serum |  | Tobramycin [Mass/volume] in Serum or Plasma |
| 4177 | s-tyrosiini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.051, 0.055, 0.059, 0.062, 0.067, 0.069, 0.073, 0.077, 0.084] | AF[0.04,0.1] AM[0.04,0.1] |  |  |  |  | Serum |  | Tyrosine [Moles/volume] in Serum or Plasma |
| 4178 | s-van | mg/l | mg/l | 39013 | 6289 | 96% | name+unit+values | 0.08 | [7, 8.7, 10, 11.2, 12.5, 13.8, 15, 17, 20] | AF[5,18] AM[5,18] | N[6438];A[3033];L[105];LL[86];H[264] |  | S -Vankomysiini |  | Serum |  | Vancomycin [Mass/volume] in Serum or Plasma |
| 4179 | s-van |  |  | 1816 | 944 | 4% | name | 100 |  | AF[5,18] AM[5,18] | N[143];A[220];L[12] | BELOW 45% | S -Vankomysiini |  | Serum |  | Vancomycin [Mass/volume] in Serum or Plasma |
| 4180 | s-vankomysiini | mg/l | mg/l | 441 | 93 | 93% | name+unit+values | 0 | [8.6, 10.5, 11.8, 13.1, 14.4, 15.6, 17.4, 19.5, 22] | AF[10,20] AM[10,20] | N[28];H[20] |  |  |  | Serum |  | Vancomycin [Mass/volume] in Serum or Plasma |
| 4181 | s-venlaf | nmol/l | nmol/l | 430 | 270 | 66% | name+unit+values | 0.93 | [94, 144, 204.8, 264, 340.6, 426, 610, 859, 1230] |  | N[211] |  | S -Venlafaksiini |  | Serum |  | Venlafaxine [Moles/volume] in Serum or Plasma |
| 4182 | s-venlaf |  |  | 206 | 106 | 32% | name | 80.1 |  |  | N[9] | BELOW 6% | S -Venlafaksiini |  | Serum |  | Venlafaxine [Moles/volume] in Serum or Plasma |
| 4183 | ts-digoks |  |  | 670 | 339 | 100% | name | 100 |  |  | N[21] | POS 26% | Ts-Digoksiini |  | Tissue |  | Digoxin in Tissue |
| 4184 | yersinia |  |  | 1278 | 1026 | 100% | name | 100 |  |  | N[391];A[7] | NEG 99% |  |  |  |  | Yersinia [Presence] |

