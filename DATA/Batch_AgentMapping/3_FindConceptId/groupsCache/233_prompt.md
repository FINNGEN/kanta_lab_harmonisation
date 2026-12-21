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
Here is group 233.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006363 | Amphetamines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 633,900 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 1.000 | 10,283,980 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 1.000 | 622,250 |
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 2,402,890 |
| 3003017 | Amphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.974 | 159,220 |
| 1091996 | Metanephrine, Normetanephrine and Total metanephrines panel - 24 hour Urine | LOINC | TRUE |  | 0.966 | 0 |
| 3965633 | Metanephrine, Normetanephrine, 3-Methoxytyramine panel - 24 hour Urine | LOINC | TRUE |  | 0.963 | 0 |
| 37021550 | Renin [Units/volume] in Plasma --upright | LOINC | TRUE | 10*-3.[iU]/L | 0.956 | 0 |
| 3039093 | Metanephrine and Normetanephrine panel - Urine | LOINC | TRUE |  | 0.950 | 0 |
| 36303464 | Metanephrine, Normetanephrine and Creatinine panel - 24 hour Urine | LOINC | TRUE |  | 0.944 | 0 |
| 21491199 | Metanephrine, Normetanephrine, 3-Methoxytyramine and Creatinine panel - 24 hour Urine | LOINC | TRUE |  | 0.940 | 0 |
| 3013314 | Amphetamines [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.933 | 0 |
| 3009340 | Metanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.930 | 11,300 |
| 3012602 | Metanephrines [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.930 | 13,150 |
| 3004398 | Amphetamines [Identifier] in Urine by Confirmatory method | LOINC | TRUE |  | 0.925 | 0 |
| 3034222 | Amphetamines [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.924 | 0 |
| 37019676 | Renin [Units/volume] in Plasma --supine | LOINC | TRUE | [iU]/L | 0.920 | 0 |
| 3033848 | Amphetamines [Presence] in Meconium by Confirmatory method | LOINC | TRUE |  | 0.914 | 0 |
| 3032593 | Metanephrine and Normetanephrine panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.913 | 1,610 |
| 3037491 | Amphetamines [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.912 | 8,260 |
| 3012579 | Amphetamines [Presence] in Unknown substance by Confirmatory method | LOINC | TRUE |  | 0.911 | 0 |
| 40768810 | Amphetamine [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.909 | 0 |
| 3014028 | Methamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.908 | 155,360 |
| 3026179 | Normetanephrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.908 | 14,960 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.907 | 102,780 |
| 3049149 | Renin [Mass/volume] in Plasma --upright | LOINC | TRUE | ng/L | 0.906 | 0 |
| 3024848 | Renin [Enzymatic activity/volume] in Plasma --upright | LOINC | TRUE | ng/mL/h | 0.905 | 5,450 |
| 40758362 | Genetic analysis master panel | LOINC | TRUE |  | 0.904 | 0 |
| 1091321 | Hemoglobin [Mass/volume] in Venous blood by calculation | LOINC | TRUE | g/L | 0.903 | 0 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 836,870 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.902 | 4,651,140 |
| 1002216 | Hemoglobin [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3015737 | Metanephrines [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.898 | 40,600 |
| 40760882 | Metanephrine.free and Normetanephrine.free panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.897 | 2,600 |
| 3032155 | Metanephrine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.896 | 4,520 |
| 21490721 | Hemoglobin [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 46236071 | Metanephrine.free and Normetanephrine.free and 3-Methoxytyramine.free panel - Serum or Plasma | LOINC | TRUE |  | 0.895 | 1,380 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.894 | 7,220 |
| 3011985 | Renin [Units/volume] in Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.894 | 12,690 |
| 40762125 | Lactate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.893 | 489,350 |
| 3015200 | Metanephrine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.891 | 58,940 |
| 43055504 | Metanephrine, Normetanephrine, 3-Methoxytyramine and Creatinine panel - Urine | LOINC | TRUE |  | 0.890 | 0 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.890 | 28,332,170 |
| 3006239 | Hemoglobin [Mass/volume] in Arterial blood by Oximetry | LOINC | TRUE | g/L | 0.890 | 934,310 |
| 40770912 | Metanephrine, Normetanephrine and Creatinine panel - Urine | LOINC | TRUE |  | 0.889 | 0 |
| 46235392 | Hemoglobin [Mass/volume] in Venous blood by Oximetry | LOINC | TRUE | g/L | 0.889 | 97,550 |
| 3042027 | Normetanephrine Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.883 | 21,900 |
| 3046750 | Metanephrine and Normetanephrine [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.882 | 12,440 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.881 | 156,950 |
| 3001620 | Renin [Enzymatic activity/volume] in Plasma --supine | LOINC | TRUE | ng/mL/h | 0.880 | 2,660 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.880 | 404,041,080 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 0.877 | 197,850 |
| 40759053 | Lactate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 645703 | Hemoglobin [Measurement] in Arterial blood | LOINC | FALSE |  | 0.871 | 0 |
| 3025262 | Renin [Mass/volume] in Plasma --supine | LOINC | TRUE | ng/L | 0.870 | 0 |
| 649284 | Hemoglobin [Measurement] in Venous blood | LOINC | FALSE |  | 0.868 | 0 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.868 | 144,830 |
| 3002733 | Renin [Enzymatic activity/volume] in Plasma --baseline | LOINC | TRUE | ng/mL/h | 0.859 | 7,830 |
| 3038762 | Genetic disease DNA analysis panel | LOINC | TRUE |  | 0.852 | 0 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3026820 | Hemoglobin [Mass/volume] in Venous cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.850 | 545,330 |
| 40760095 | Renin [Mass/volume] in Plasma --upright+1 hour post XXX challenge | LOINC | TRUE | ug/L | 0.847 | 0 |
| 3019965 | Metanephrine [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.841 | 67,930 |
| 40760094 | Renin [Mass/volume] in Plasma --upright+30 minutes post XXX challenge | LOINC | TRUE | ug/L | 0.841 | 0 |
| 3006636 | Metanephrines [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.834 | 57,830 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.831 | 0 |
| 3039049 | Pharmacogenetic DNA analysis panel | LOINC | TRUE |  | 0.830 | 1,650 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.830 | 0 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.824 | 207,270 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.822 | 0 |
| 3029461 | Hemoglobin [Mass/volume] in Arterial cord blood by calculation | LOINC | TRUE | g/L | 0.818 | 5,240 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.818 | 18,540 |
| 1616954 | Amphetamines panel - Urine by Confirmatory method | LOINC | TRUE |  | 0.816 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.815 | 1,655,540 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.809 | 0 |
| 3040246 | Genetic analysis report | LOINC | TRUE |  | 0.808 | 273,750 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.795 | 0 |
| 4076931 | Amphetamine in urine | SNOMED | TRUE |  | 0.786 | 0 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.786 | 0 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.785 | 634,720 |
| 40758336 | Genetic analysis discrete result panel | LOINC | TRUE |  | 0.784 | 0 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 44814130 | Amphetamine screening test | SNOMED | TRUE |  | 0.779 | 0 |
| 46234777 | Amphetamine+Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.778 | 0 |
| 648476 | Amphetamine+Methamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.778 | 0 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.776 | 2,080,280 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.774 | 0 |
| 40771543 | Amphetamines panel - Meconium by Confirmatory method | LOINC | TRUE |  | 0.773 | 0 |
| 3041440 | Amphetamine+Methamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.773 | 13,700 |
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 0.770 | 0 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.769 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.766 | 48,240 |
| 40484161 | Measurement of blood gases in venous cord blood | SNOMED | TRUE |  | 0.763 | 37,530 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.762 | 5,934,010 |
| 648501 | Amphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.759 | 0 |
| 3040705 | Amphetamine+Methamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 40765089 | Chromosome analysis panel - Blood by G-banded | LOINC | TRUE |  | 0.758 | 9,650 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.757 | 2,300,850 |
| 648527 | Amphetamines [Measurement] in Urine | LOINC | FALSE |  | 0.755 | 0 |
| 21495008 | Discrete genetic variant panel | LOINC | TRUE |  | 0.754 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.752 | 0 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.750 | 3,770 |
| 40765130 | Chromosome analysis master panel | LOINC | TRUE |  | 0.749 | 4,300 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.746 | 9,018,420 |
| 4038339 | Gene mutation analysis | SNOMED | TRUE |  | 0.745 | 154,250 |
| 21492686 | Pharmacogenomic analysis basic associated observations panel - Blood or Tissue | LOINC | TRUE |  | 0.739 | 0 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.734 | 1,095,870 |
| 3040247 | DNA marker assessed panel | LOINC | TRUE |  | 0.731 | 0 |
| 3039428 | DNA marker analysis test coverage panel | LOINC | TRUE |  | 0.730 | 0 |
| 3965023 | Alpha globin gene deletion panel - Blood | LOINC | TRUE |  | 0.726 | 0 |
| 46236023 | DNA analysis discrete sequence variation basic associated observations panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.725 | 0 |
| 3049172 | Sequence variation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.722 | 0 |
| 4293316 | Calculus = cystine | SNOMED | TRUE |  | 0.615 | 0 |
| 4056109 | Calculus = calcium oxalate | SNOMED | TRUE |  | 0.599 | 0 |
| 4135431 | Calculus appearance | SNOMED | TRUE |  | 0.594 | 0 |
| 4057147 | Calculus = carbaptite | SNOMED | TRUE |  | 0.592 | 0 |
| 4043924 | Calculus = uric acid | SNOMED | TRUE |  | 0.568 | 0 |
| 4084391 | Calculus size | SNOMED | TRUE |  | 0.564 | 0 |
| 4057733 | Calculus = cholesterol | SNOMED | TRUE |  | 0.554 | 0 |
| 3050464 | Calculus analysis [Interpretation] in Stone Narrative | LOINC | TRUE |  | 0.554 | 84,380 |
| 3011692 | Calculus analysis [Interpretation] in Stone | LOINC | TRUE |  | 0.552 | 48,600 |
| 4271853 | Calculus analysis | SNOMED | TRUE |  | 0.551 | 43,720 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10152 | ab-arteriaverikaasuanalyysi |  |  | 138 | 114 | 100% | name | 100 |  |  | N[23] |  |  |  | Arterial blood |  | Blood gas panel - Arterial blood |
| 10153 | ab-kokonaishemoglobiini,verikaasuanalysaattorista | g/l | g/l | 4918 | 2178 | 100% | name+unit+values | 0 | [90, 98, 105, 113, 119, 125, 131, 138, 148] | AF[117,155] AM[134,167] | N[1163];A[2110];L[818];H[61] |  |  |  | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 10154 | b-geenipaneelitutkimusverestä |  |  | 136 | 125 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Genetic analysis panel - Blood |
| 10155 | du-metnor |  |  | 1475 | 1306 | 100% | name | 100 |  |  | N[120] |  | dU-Metanefriini ja normetanefriini |  | 24-hour urine |  | Metanephrine and Normetanephrine panel - 24 hour Urine |
| 10156 | fp-renin-p | mu/l | mu/l | 848 | 648 | 75% | name+unit+values | 0 | [5.6, 9.6, 14, 19.8, 28, 39, 59.4, 100, 218.4] | AF[4.4,46.1] | A[308] |  | fP-Reniini, pysty |  | Fasting plasma | Upright (standing) | Renin [Units/volume] in Plasma --upright --fasting |
| 10157 | fp-renin-p |  |  | 277 | 232 | 25% | name+values | 23.1 | [3.3, 6.7, 10.3, 16, 22.2, 30, 45.5, 96, 183.1] | AF[4.4,46.1] AM[4.4,46.1] | A[131] | BELOW 16% | fP-Reniini, pysty |  | Fasting plasma | Upright (standing) | Renin [Units/volume] in Plasma --upright --fasting |
| 10158 | geenipaneeli,veri |  |  | 287 | 249 | 100% | name | 100 |  |  |  |  |  |  |  |  | Genetic analysis panel - Blood |
| 10159 | genetiikanyleispyyntö |  |  | 164 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  | Genetic analysis panel |
| 10160 | laktaatti,verikaasuanalysaattorilla,verestä | mmol/l | mmol/l | 149 | 80 | 100% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1, 1.1, 1.3, 1.4, 1.8, 2.4] |  | A[27] |  |  |  |  |  | Lactate [Moles/volume] in Blood |
| 10161 | metanefriinijanormetanefriini,seerumi |  |  | 198 | 176 | 100% | name | 100 |  |  |  |  |  |  |  |  | Metanephrine and Normetanephrine panel - Serum |
| 10162 | s-metanefriinijanormetanefriini |  |  | 140 | 127 | 100% | name | 100 |  |  | N[9] |  |  |  | Serum |  | Metanephrine and Normetanephrine panel - Serum |
| 10163 | s-metnor | nmol/l | nmol/l | 999 | 772 | 13% | name+unit | 100 |  |  |  |  | S -Metanefriini ja normetanefriini |  | Serum |  | Metanephrine+Normetanephrine [Moles/volume] in Serum or Plasma |
| 10164 | s-metnor |  |  | 6622 | 5036 | 87% | name | 100 |  |  | N[124] |  | S -Metanefriini ja normetanefriini |  | Serum |  | Metanephrine and Normetanephrine panel - Serum |
| 10165 | u-amfetamiini,enantiomeerit |  |  | 400 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Amphetamine enantiomers panel - Urine |
| 10166 | u-amfetamiinijametamfetamiini,enantiomeerienerittely |  |  | 190 | 15 | 100% | name | 100 |  |  |  | NEG 6% |  |  | Urine |  | Amphetamine and Methamphetamine enantiomers panel - Urine |
| 10167 | u-amfetct |  |  | 598 | 269 | 100% | name | 100 |  |  | N[59];A[30] | POS 14%, NEG 14% | U -Amfetamiini ja sen johdannaiset, varmistus |  | Urine |  | Amphetamines [Presence] in Urine by Confirmatory method |
| 10168 | u-kivi |  |  | 1999 | 1739 | 97% | name | 100 |  |  | N[280];A[6] |  | U -Kivianalyysi |  | Urine |  | Calculi [Identifier] in Calculus |
| 10169 | u-kivianalyysi |  |  | 116 | 89 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Calculi [Identifier] in Calculus |
| 10170 | vb-kokonaishemoglobiini,verikaasuanalysaattorista | g/l | g/l | 18294 | 6575 | 100% | name+unit+values | 0 | [95, 106, 115, 122, 129, 135, 141, 148, 157] | AF[117,155] AM[134,167] MF[117,155] MM[134,167] | N[5323];A[6483];L[2207];H[439] |  |  |  | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |
| 10171 | vieritestilaite(epoc)verikaasuanalyysilaskimonäytteestä |  |  | 162 | 131 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas panel - Venous blood |

