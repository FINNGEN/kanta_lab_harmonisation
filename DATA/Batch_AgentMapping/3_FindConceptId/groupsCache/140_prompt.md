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
Here is group 140.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3045706 | Amphiphysin Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 6,720 |
| 3041942 | Cyclic citrullinated peptide Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 26,660 |
| 3044180 | Desmoglein 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 1,840 |
| 3043546 | Desmoglein 3 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 1,080 |
| 3033533 | Heterophile Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 1,320,340 |
| 3037870 | Insulin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 64,040 |
| 3002446 | Reagin Ab [Presence] in Cerebral spinal fluid by VDRL | LOINC | TRUE |  | 1.000 | 18,090 |
| 3029634 | Reagin Ab [Titer] in Serum by VDRL | LOINC | TRUE | 1 | 1.000 | 97,140 |
| 3023420 | DNA double strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.981 | 1,651,460 |
| 3025547 | Thyroglobulin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.976 | 1,417,220 |
| 40759754 | Thyroglobulin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.975 | 7,580 |
| 40760524 | Desmoglein 3 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.968 | 0 |
| 3034717 | Cyclic citrullinated peptide Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 125,560 |
| 40760523 | Desmoglein 1 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 0 |
| 3030367 | Cyclic citrullinated peptide IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 470,630 |
| 3009194 | Reagin Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.955 | 40,240 |
| 3003461 | Cardiolipin Ab [Units/volume] in Serum | LOINC | TRUE | [GPL'U] | 0.952 | 1,480 |
| 3037492 | Cardiolipin IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 759,510 |
| 3035544 | Cardiolipin IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 754,590 |
| 36660144 | Desmoglein 3 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 3034080 | Insulin human Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 2,180 |
| 36659725 | Desmoglein 1 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 3051967 | Reagin Ab [Titer] in Specimen by VDRL | LOINC | TRUE | 1 | 0.945 | 0 |
| 40760859 | Amphiphysin Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.941 | 0 |
| 3006219 | Thyroglobulin IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 0 |
| 40759656 | Thyroglobulin Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 85,080 |
| 3021200 | Thyroglobulin Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.940 | 234,560 |
| 3029483 | DNA double strand Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.938 | 72,970 |
| 3021210 | Phospholipid Ab [Presence] in Serum | LOINC | TRUE |  | 0.936 | 0 |
| 3020946 | Heterophile Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.935 | 253,680 |
| 3015813 | Cardiolipin IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [MPL'U] | 0.935 | 326,350 |
| 3026501 | Reagin Ab [Titer] in Serum by RPR | LOINC | TRUE | 1 | 0.934 | 483,060 |
| 42528754 | Cyclic citrullinated peptide IgA Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.934 | 0 |
| 646373 | Desmoglein 3 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.933 | 0 |
| 42529565 | Thyroglobulin IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 2,700 |
| 36660500 | Cyclic citrullinated peptide IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 9,480 |
| 3008934 | Reagin Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.931 | 278,960 |
| 3026802 | Heterophile Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.929 | 21,450 |
| 3009041 | Cardiolipin IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [GPL'U] | 0.929 | 327,920 |
| 645440 | Desmoglein 1 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.927 | 0 |
| 40759666 | Insulin Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 2,480 |
| 43054961 | Amphiphysin IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.925 | 0 |
| 3013080 | Insulin Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.924 | 0 |
| 3019428 | Reagin Ab [Presence] in Serum by VDRL | LOINC | TRUE |  | 0.922 | 673,000 |
| 40760212 | Cyclic citrullinated peptide IgA+IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 552,920 |
| 3046383 | Heterophile Ab [Presence] in Control Serum | LOINC | TRUE |  | 0.917 | 0 |
| 3030080 | Amphiphysin Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.916 | 14,940 |
| 3006157 | Reagin Ab [Titer] in Cerebral spinal fluid by VDRL | LOINC | TRUE | 1 | 0.916 | 6,370 |
| 3007560 | Insulin receptor Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 0 |
| 646053 | Cyclic citrullinated peptide Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 646978 | Amphiphysin Ab [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 646590 | Titin Ab [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 648243 | Thyroglobulin Ab [Measurement] in Serum | LOINC | FALSE |  | 0.910 | 0 |
| 42870530 | Heterophile Ab [Presence] in Blood by Immunoassay | LOINC | TRUE |  | 0.910 | 0 |
| 3964684 | Recoverin Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.910 | 0 |
| 3003196 | Cardiolipin IgA Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | [APL'U] | 0.909 | 500,560 |
| 36660727 | Heterophile Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.909 | 0 |
| 40765951 | Desmoglein 3 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.908 | 0 |
| 3046942 | Desmoglein 1 and Desmoglein 3 Ab panel [Units/volume] - Serum | LOINC | TRUE |  | 0.907 | 0 |
| 3014431 | Cardiolipin Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.906 | 10,040 |
| 40758040 | DNA double strand Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.905 | 0 |
| 40759653 | Insulin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 0 |
| 3032250 | DNA double strand Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 59,620 |
| 3033090 | Heterophile Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.902 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 2,990 |
| 40765950 | Desmoglein 1 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.901 | 0 |
| 3047184 | DNA double strand IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 114,160 |
| 3009118 | Cardiolipin IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [APL'U] | 0.901 | 223,440 |
| 3042891 | Cardiolipin IgM Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.896 | 5,140 |
| 645880 | Insulin Ab [Measurement] in Serum | LOINC | FALSE |  | 0.896 | 0 |
| 3014734 | DNA double strand Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 3964771 | Titin Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.895 | 0 |
| 645823 | DNA double strand Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3046159 | Cardiolipin IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.892 | 4,430 |
| 3045735 | Amphiphysin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.891 | 2,720 |
| 3010004 | Heterophile Ab [Presence] in Serum by Sheep Cell Agglutination | LOINC | TRUE |  | 0.890 | 9,490 |
| 3050691 | Reagin Ab [Titer] in Specimen | LOINC | TRUE | 1 | 0.889 | 0 |
| 40763517 | Insulin Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.889 | 4,450 |
| 40766091 | Thyroglobulin Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 0 |
| 3044788 | Reagin Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.886 | 0 |
| 3033547 | Insulin bovine Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 0 |
| 648030 | Heterophile Ab [Measurement] in Serum | LOINC | FALSE |  | 0.886 | 0 |
| 3035973 | Thyroperoxidase IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.885 | 17,990 |
| 3014002 | Cardiolipin IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.884 | 1,970 |
| 3044169 | IgA Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.883 | 1,000 |
| 647462 | Phospholipid Ab [Measurement] in Serum | LOINC | FALSE |  | 0.883 | 0 |
| 3017177 | Insulin Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[arb'U]/L | 0.883 | 19,490 |
| 36659891 | Amphiphysin IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.882 | 0 |
| 648016 | Reagin Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.880 | 0 |
| 3051935 | DNA double strand Ab [Units/volume] in Serum by Farr method | LOINC | TRUE | 10*3.[iU]/L | 0.880 | 20,430 |
| 3001356 | Reagin Ab [Units/volume] in Serum by VDRL | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 20,300 |
| 3045975 | IgA [Presence] in Serum | LOINC | TRUE |  | 0.879 | 4,580 |
| 3020259 | Cardiolipin IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.879 | 2,080 |
| 42528594 | Titin Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.879 | 0 |
| 3041391 | Cyclic citrullinated peptide Ab [Presence] in Serum | LOINC | TRUE |  | 0.878 | 11,260 |
| 37021290 | Reagin Ab [Titer] in Cerebral spinal fluid by RPR | LOINC | TRUE | 1 | 0.876 | 0 |
| 647251 | Amphiphysin IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.874 | 0 |
| 3019960 | Reagin Ab [Units/volume] in Cerebral spinal fluid by VDRL | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 10,720 |
| 40765949 | Cyclic citrullinated peptide IgG Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 0 |
| 3046034 | DNA double strand IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 37,130 |
| 3003717 | DNA single strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 33,100 |
| 3037058 | DNA double strand Ab [Mass/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | mg/L | 0.869 | 0 |
| 3032948 | Heparin induced platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 189,970 |
| 3001322 | Phospholipid Ab [Units/volume] in Serum | LOINC | TRUE | [GPL'U] | 0.866 | 2,660 |
| 42529131 | Recoverin IgG Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.864 | 0 |
| 3008797 | Heterophile Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.864 | 2,020 |
| 3022122 | Reagin Ab [Presence] in Specimen by VDRL | LOINC | TRUE |  | 0.863 | 0 |
| 3045865 | IgA IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.861 | 0 |
| 3042976 | IgA IgM Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 3012982 | Reagin Ab [Presence] in Serum from Donor by VDRL | LOINC | TRUE |  | 0.855 | 18,450 |
| 3036639 | Reagin Ab [Presence] in Serum | LOINC | TRUE |  | 0.855 | 7,695,980 |
| 3021461 | Reagin Ab [Presence] in Serum by RPR | LOINC | TRUE |  | 0.854 | 4,287,930 |
| 36659873 | Amphiphysin IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.852 | 0 |
| 3032018 | Cyclic citrullinated peptide IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.852 | 37,360 |
| 37474121 | Recoverin antibody in serum semi-quantitative result | SNOMED | FALSE |  | 0.849 | 0 |
| 40766114 | Amphiphysin Ab [Presence] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE |  | 0.847 | 0 |
| 3021751 | Phospholipid IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.843 | 0 |
| 36306205 | Titin Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.842 | 0 |
| 36305167 | Recoverin Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.842 | 0 |
| 3020673 | Reagin Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.838 | 0 |
| 1761783 | Titin Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.838 | 0 |
| 3033231 | Phosphatidylcholine Ab [Presence] in Serum | LOINC | TRUE |  | 0.835 | 0 |
| 3025789 | Phospholipid IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.832 | 0 |
| 3022139 | Heterophile Ab [Presence] in Synovial fluid | LOINC | TRUE |  | 0.830 | 0 |
| 648241 | Reagin Ab [Measurement] in Serum | LOINC | FALSE |  | 0.829 | 0 |
| 3038489 | Reagin Ab [Presence] in Cord blood by VDRL | LOINC | TRUE |  | 0.828 | 0 |
| 3002548 | Platelet IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.827 | 1,150 |
| 3036872 | Reagin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.827 | 0 |
| 3022634 | Basement membrane IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.826 | 0 |
| 3012124 | IgA [Presence] in Serum by Immunoelectrophoresis | LOINC | TRUE |  | 0.822 | 1,690 |
| 3009831 | Phospholipid Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.821 | 0 |
| 3040391 | Heparin Ab [Presence] in Platelet poor plasma by Platelet aggregation | LOINC | TRUE |  | 0.820 | 52,500 |
| 3046251 | Low molecular weight heparin induced platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.819 | 4,820 |
| 46284871 | Measurement of desmoglein 1 antibody in serum specimen | SNOMED | TRUE |  | 0.816 | 1,050 |
| 3031692 | Intercellular substance IgA Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.813 | 0 |
| 40771553 | Enterocyte IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.812 | 0 |
| 37173280 | Desmoglein 1 antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.812 | 0 |
| 3020508 | IgA [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.812 | 8,060 |
| 40761135 | Treponema pallidum IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.810 | 0 |
| 40760871 | Heparin induced platelet Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.808 | 7,950 |
| 42529128 | Titin IgG Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.805 | 0 |
| 3003920 | Phosphatidylcholine IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.804 | 1,040 |
| 46284872 | Measurement of desmoglein 3 antibody in serum specimen | SNOMED | TRUE |  | 0.804 | 1,140 |
| 40769419 | Heparin neutralization [Presence] in Blood by Thromboelastography | LOINC | TRUE |  | 0.803 | 0 |
| 3965645 | Recoverin Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.803 | 0 |
| 3029452 | Phosphatidate Ab [Presence] in Serum | LOINC | TRUE |  | 0.801 | 0 |
| 43533842 | Heparin induced platelet IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.795 | 3,710 |
| 646776 | Phospholipid IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.795 | 0 |
| 3052047 | Heparin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.771 | 0 |
| 3966635 | Titin Ab [Presence] in Cerebral spinal fluid by Immunoblot | LOINC | TRUE |  | 0.770 | 0 |
| 3025608 | Heparin neutralization [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.766 | 1,220 |
| 3043870 | Heparin induced platelet Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.756 | 3,280 |
| 3017451 | Platelet associated Ab [Presence] in Blood | LOINC | TRUE |  | 0.739 | 3,980 |
| 1616984 | Titin Ab [Units/volume] in Cerebral spinal fluid by Line blot | LOINC | TRUE | [arb'U]/L | 0.738 | 0 |
| 37172533 | Phospholipid antibody arbitrary concentration in plasma | SNOMED | TRUE |  | 0.731 | 0 |
| 3000984 | Phospholipid [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.730 | 2,810 |
| 3023296 | Striated muscle Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.705 | 17,270 |
| 1617222 | Ryanodine receptor Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.697 | 0 |
| 36659753 | Striated muscle Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.697 | 0 |
| 3016819 | Reticulin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.673 | 2,490 |
| 42529111 | AMPAR2 IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.670 | 0 |
| 3002846 | Reticulin Ab [Presence] in Serum | LOINC | TRUE |  | 0.670 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6356 | b-heparab |  |  | 243 | 213 | 100% | name | 100 |  |  | N[91] | POS 37%, NEG 55% | B -Hepariinivasta-aineet (kval) |  | Blood |  | Heparin Ab [Presence] in Blood |
| 6357 | dna,natiivi,vasta-aineet | kiu/l | kiu/l | 167 | 86 | 82% | name+unit+values | 0 | [0.8, 1.1, 1.4, 1.9, 4.6, 8.7, 15, 34, 157] |  | A[62] | NEG 62% |  |  |  |  | DNA double stranded Ab [Units/volume] in Serum or Plasma |
| 6358 | fosfolipidi,vasta-aineet,plasma |  |  | 256 | 175 | 100% | name | 100 |  |  |  |  |  |  |  |  | Phospholipid Ab in Plasma |
| 6359 | fs-monab-o |  |  | 494 | 472 | 100% | name | 100 |  |  |  | NEG 88% |  | Mononukleoosi, vasta-aineet (kval) | Fasting serum | Qualitative test (also semi-quantitative) | Heterophile Ab [Presence] in Serum --fasting |
| 6360 | kardiolipiini,iggvasta-aineet,plasma | gpl | gpl | 113 | 105 | 34% | name+unit+values | 0 | [1, 1, 1, 2, 2, 2, 3, 3, 8] |  | A[10] |  |  |  |  |  | Cardiolipin Ab.IgG [Units/volume] in Plasma |
| 6361 | kardiolipiini,iggvasta-aineet,plasma |  |  | 155 | 130 | 46% | name | 100 |  |  |  | BELOW 87% |  |  |  |  | Cardiolipin Ab.IgG [Units/volume] in Plasma |
| 6362 | kardiolipiini,igmvasta-aineet,plasma | mpl | mpl | 122 | 111 | 48% | name+unit+values | 0 | [1, 2, 2, 2, 2, 3, 4, 6, 8] |  | A[8] |  |  |  |  |  | Cardiolipin Ab.IgM [Units/volume] in Plasma |
| 6363 | kardiolipiini,igmvasta-aineet,plasma |  |  | 105 | 95 | 41% | name | 100 |  |  |  | BELOW 83% |  |  |  |  | Cardiolipin Ab.IgM [Units/volume] in Plasma |
| 6364 | li-kardab |  |  | 208 | 197 | 100% | name | 100 |  |  | N[9] | NEG 67%, BELOW 25% | Li-Kardiolipiini, vasta-aineet (VDRL) |  | Cerebrospinal fluid |  | Reagin Ab [Presence] in Cerebral spinal fluid by VDRL |
| 6365 | p-fosfolipidi,vasta-aineet |  |  | 107 | 75 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Phospholipid Ab in Plasma |
| 6366 | p-kardabg | gpl | gpl | 1101 | 954 | 10% | name+unit+values | 6.99 | [1, 1, 2, 2, 2, 3, 5, 8, 12] |  | N[12];A[110] |  | P -Kardiolipiini, IgG-vasta-aineet |  | Plasma |  | Cardiolipin Ab.IgG [Units/volume] in Plasma |
| 6367 | p-kardabg | u/ml | u/ml | 4631 | 3607 | 42% | name+unit+values | 0 | [1, 1, 1, 2, 2, 3, 4, 6, 14] | AF[,10] AM[,10] MF[,10] MM[,10] | N[1919];A[258];H[297] |  | P -Kardiolipiini, IgG-vasta-aineet |  | Plasma |  | Cardiolipin Ab.IgG [Units/volume] in Plasma |
| 6368 | p-kardabg |  |  | 5411 | 4614 | 49% | name+values | 95.38 | [1, 1, 2, 2, 3, 5, 6, 9, 18] | AF[,10] AM[,10] MF[,10] MM[,10] | N[1712];A[62];H[48] | ABOVE 1%, BELOW 90% | P -Kardiolipiini, IgG-vasta-aineet |  | Plasma |  | Cardiolipin Ab.IgG [Units/volume] in Plasma |
| 6369 | p-kardabm | mpl | mpl | 1111 | 943 | 57% | name+unit+values | 5.04 | [1, 2, 2, 3, 3, 5, 7, 13, 20] |  | N[16];A[151] |  | P -Kardiolipiini, IgM-vasta-aineet |  | Plasma |  | Cardiolipin Ab.IgM [Units/volume] in Plasma |
| 6370 | p-kardabm |  |  | 796 | 722 | 41% | name+values | 90.58 | [1, 1, 2, 2, 2, 3, 4, 7, 26] | AF[,10] AM[,10] | N[93];A[13] | BELOW 87% | P -Kardiolipiini, IgM-vasta-aineet |  | Plasma |  | Cardiolipin Ab.IgM [Units/volume] in Plasma |
| 6371 | p-kardiolipiini,iggvasta-aineet | u/ml | u/ml | 223 | 186 | 62% | name+unit+values | 0 | [1, 1, 2, 2, 2, 3, 4, 6, 21] |  | N[84];A[29] |  |  |  | Plasma |  | Cardiolipin Ab.IgG [Units/volume] in Plasma |
| 6372 | p-kardiolipiini,iggvasta-aineet |  |  | 134 | 120 | 38% | name | 100 |  |  | N[51] | BELOW 52% |  |  | Plasma |  | Cardiolipin Ab.IgG [Units/volume] in Plasma |
| 6373 | p-monab-o |  |  | 137 | 132 | 100% | name | 100 |  |  | A[15] | NEG 87% |  | Mononukleoosi, vasta-aineet (kval) | Plasma | Qualitative test (also semi-quantitative) | Heterophile Ab [Presence] in Plasma |
| 6374 | p-plab |  |  | 1501 | 1185 | 100% | name | 100 |  |  | N[30];A[6] |  | P -Fosfolipidi, vasta-aineet |  | Plasma |  | Phospholipid Ab in Plasma |
| 6375 | s-amfiab |  |  | 199 | 187 | 100% | name | 100 |  |  |  | NEG 84%, BELOW 16% | S -Amfifysiini, vasta-aineet |  | Serum |  | Amphiphysin Ab [Presence] in Serum |
| 6376 | s-dna,natiivi,vasta-aineet | kiu/l | kiu/l | 555 | 399 | 50% | name+unit+values | 0 | [0.6, 0.8, 1.1, 1.3, 1.6, 2.1, 3.4, 7.2, 21] |  | A[91] |  |  |  | Serum |  | DNA double stranded Ab [Units/volume] in Serum |
| 6377 | s-dna,natiivi,vasta-aineet |  |  | 531 | 461 | 48% | name | 100 |  | AF[,10] AM[,10] | N[91] | BELOW 21% |  |  | Serum |  | DNA double stranded Ab [Units/volume] in Serum |
| 6378 | s-dnanab | iu/ml | iu/ml | 3586 | 1648 | 13% | name+unit+values | 0 | [1, 2, 3, 6, 11, 16, 22, 34, 62] | AF[,10] AM[,10] | N[139];A[1535];H[319] |  | S -DNA, natiivi, vasta-aineet |  | Serum |  | DNA double stranded Ab [Units/volume] in Serum |
| 6379 | s-dnanab | kiu/l | kiu/l | 1415 | 858 | 5% | name+unit+values | 0 | [0.7, 0.9, 1.1, 1.4, 1.8, 2.9, 4.7, 12, 31] | AF[0,10] AM[0,10] MF[0,10] | N[340];A[230];H[76] |  | S -DNA, natiivi, vasta-aineet |  | Serum |  | DNA double stranded Ab [Units/volume] in Serum |
| 6380 | s-dnanab | u/ml | u/ml | 2081 | 1456 | 8% | name+unit+values | 0 | [1, 1, 1, 1, 2, 2, 3, 7, 17] | AF[,10] AM[,10] | N[28];A[265];H[57] |  | S -DNA, natiivi, vasta-aineet |  | Serum |  | DNA double stranded Ab [Units/volume] in Serum |
| 6381 | s-dnanab |  |  | 19993 | 14426 | 74% | name+values | 97.56 | [1, 1.9, 3, 6, 13, 19, 29, 43, 63] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[4504];A[285];H[20] | NEG <1%, ABOVE <1%, BELOW 46% | S -DNA, natiivi, vasta-aineet |  | Serum |  | DNA double stranded Ab [Units/volume] in Serum |
| 6382 | s-dsg1ab | u/ml | u/ml | 121 | 54 | 8% | name+unit | 0.83 |  |  | A[69];H[46] |  | S -Desmogleiini 1, vasta-aineet |  | Serum |  | Desmoglein 1 Ab [Units/volume] in Serum |
| 6383 | s-dsg1ab |  |  | 1391 | 1055 | 91% | name | 100 |  | AF[,14] AM[,14] | N[322];A[42];H[18] | NEG 4%, ABOVE 3%, BELOW 88% | S -Desmogleiini 1, vasta-aineet |  | Serum |  | Desmoglein 1 Ab [Units/volume] in Serum |
| 6384 | s-dsg3ab | u/ml | u/ml | 225 | 103 | 15% | name+unit+values | 0.44 | [8, 10, 12, 14, 20, 29, 42, 70, 120] |  | A[167];H[50] |  | S -Desmogleiini 3, vasta-aineet |  | Serum |  | Desmoglein 3 Ab [Units/volume] in Serum |
| 6385 | s-dsg3ab |  |  | 1280 | 999 | 84% | name | 100 |  | AF[,7] AM[,7] | N[306];A[23];H[11] | NEG 5%, ABOVE 1%, BELOW 89% | S -Desmogleiini 3, vasta-aineet |  | Serum |  | Desmoglein 3 Ab [Units/volume] in Serum |
| 6386 | s-dsgab |  |  | 1548 | 1090 | 100% | name | 100 |  |  | N[202] |  | S -Desmogleiini, vasta-aineet |  | Serum |  | Desmoglein Ab in Serum |
| 6387 | s-igaab |  |  | 264 | 240 | 100% | name | 100 |  | AF[0,1] | N[14] |  | S -Immunoglobuliini A, vasta-aineet |  | Serum |  | IgA Ab in Serum |
| 6388 | s-insu-ab | u/ml | u/ml | 204 | 138 | 48% | name+unit+values | 2.94 | [0.1, 0.2, 0.3, 0.8, 2.2, 4, 7.6, 12.3, 23] |  | N[29];A[103];H[28] |  | S -Insuliini, vasta-aineet |  | Serum | Antibodies | Insulin Ab [Units/volume] in Serum |
| 6389 | s-insu-ab |  |  | 159 | 122 | 37% | name | 100 |  |  | N[98];A[8] | ABOVE 5%, BELOW 91% | S -Insuliini, vasta-aineet |  | Serum | Antibodies | Insulin Ab [Units/volume] in Serum |
| 6390 | s-kardab | titre | titre | 1806 | 298 | 10% | name+unit+values | 0 | [1, 1, 2, 2, 4, 4, 8, 16, 32] | AF[,1] AM[,1] | N[244];A[613];H[672] |  | S -Kardiolipiini, vasta-aineet |  | Serum |  | Reagin Ab [Titer] in Serum by VDRL |
| 6391 | s-kardab |  |  | 15518 | 7535 | 90% | name | 99.41 |  | AF[,1] AM[,1] MF[,1] MM[,1] | N[4266];A[23];H[17] | NEG 5%, ABOVE <1%, BELOW 52% | S -Kardiolipiini, vasta-aineet |  | Serum |  | Reagin Ab [Titer] in Serum by VDRL |
| 6392 | s-kardabg | gpl | gpl | 222 | 187 | 12% | name+unit+values | 29.28 | [6, 7, 8, 9, 11, 14, 18, 25, 40] |  | A[66] |  | S -Kardiolipiini, IgG-vasta-aineet |  | Serum |  | Cardiolipin Ab.IgG [Units/volume] in Serum |
| 6393 | s-kardabg |  |  | 1599 | 1429 | 84% | name+values | 95 | [1, 2, 2, 4, 7, 8, 9, 11, 25] | AF[0,10] AM[0,10] | N[12];A[16] | BELOW 79% | S -Kardiolipiini, IgG-vasta-aineet |  | Serum |  | Cardiolipin Ab.IgG [Units/volume] in Serum |
| 6394 | s-kardabm | mpl | mpl | 359 | 307 | 18% | name+unit+values | 18.11 | [10, 11, 12, 14, 15, 18, 23, 30, 52] | AF[,41] AM[,41] | A[129] |  | S -Kardiolipiini, IgM-vasta-aineet |  | Serum |  | Cardiolipin Ab.IgM [Units/volume] in Serum |
| 6395 | s-kardabm |  |  | 1671 | 1528 | 82% | name | 96.53 |  | AF[0,41] AM[0,41] | N[15];A[31] | BELOW 81% | S -Kardiolipiini, IgM-vasta-aineet |  | Serum |  | Cardiolipin Ab.IgM [Units/volume] in Serum |
| 6396 | s-kardiolipiini,vasta-aineet(vdrl) |  |  | 367 | 317 | 100% | name | 100 |  |  | N[10] |  |  |  | Serum |  | Reagin Ab in Serum by VDRL |
| 6397 | s-monab-o |  |  | 9042 | 8180 | 100% | name | 100 |  |  | N[941];A[227] | POS 9%, NEG 86% | S -Mononukleoosi, vasta-aineet (kval) |  | Serum | Qualitative test (also semi-quantitative) | Heterophile Ab [Presence] in Serum |
| 6398 | s-mononukleoosi,vasta-aineet(kval) |  |  | 171 | 166 | 100% | name | 100 |  |  |  | POS 4%, NEG 65% |  |  | Serum |  | Heterophile Ab [Presence] in Serum |
| 6399 | s-plab |  |  | 4209 | 3349 | 100% | name | 100 |  |  | N[963] |  | S -Fosfolipidi, vasta-aineet |  | Serum |  | Phospholipid Ab in Serum |
| 6400 | s-rekovab |  |  | 184 | 170 | 100% | name | 100 |  |  | N[7] |  | S -Rekoveriini, vasta-aineet |  | Serum |  | Recoverin Ab in Serum |
| 6401 | s-sitrulliinivasta-aineet |  |  | 115 | 103 | 100% | name | 100 |  | AF[,7] | N[28] | BELOW 91% |  |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 6402 | s-titiab |  |  | 209 | 196 | 100% | name | 100 |  |  | N[7] |  | S -Titiini, vasta-aineet |  | Serum |  | Titin Ab in Serum |
| 6403 | s-tyglab | iu/ml | iu/ml | 1921 | 628 | 17% | name+unit+values | 16.14 | [13, 14, 15, 16, 19, 25, 40, 76, 215] | AF[0,40] AM[0,40] | N[196];A[356];H[119] |  | S -Tyreoglobuliini, vasta-aineet |  | Serum |  | Thyroglobulin Ab [Units/volume] in Serum |
| 6404 | s-tyglab | u/ml | u/ml | 1098 | 538 | 10% | name+unit+values | 0 | [1.5, 2, 3, 5.5, 12.5, 22.1, 36, 78, 160] | AF[,4.5] AM[,4.5] | N[260];A[330];H[282] |  | S -Tyreoglobuliini, vasta-aineet |  | Serum |  | Thyroglobulin Ab [Units/volume] in Serum |
| 6405 | s-tyglab |  |  | 8015 | 2918 | 73% | name+values | 97.94 | [12, 13, 14, 16, 19, 37.7, 84, 150, 340] | AF[0,4.5] AM[0,4.5] MF[,4.5] | N[2821];A[52];H[44] | NEG 3%, ABOVE <1%, BELOW 92% | S -Tyreoglobuliini, vasta-aineet |  | Serum |  | Thyroglobulin Ab [Units/volume] in Serum |
| 6406 | s-tyreoglobuliini,vasta-aineet | iu/ml | iu/ml | 267 | 114 | 28% | name+unit+values | 0 | [12, 13, 13, 14, 17, 19, 26, 106, 196] | AF[0,40] | N[15];A[60] |  |  |  | Serum |  | Thyroglobulin Ab [Units/volume] in Serum |
| 6407 | s-tyreoglobuliini,vasta-aineet |  |  | 612 | 282 | 63% | name | 100 |  | AF[0,40] AM[,4.5] | N[81] | BELOW 70% |  |  | Serum |  | Thyroglobulin Ab [Units/volume] in Serum |

