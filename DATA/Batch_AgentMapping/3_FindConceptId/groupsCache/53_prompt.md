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
Here is group 53.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 3017937 | Magnesium [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 19,690 |
| 3012095 | Magnesium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 4,765,280 |
| 3017400 | Magnesium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 5,780 |
| 3025734 | Magnesium [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.951 | 1,830 |
| 3010973 | Magnesium [Moles/time] in 4 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.936 | 0 |
| 3013561 | Magnesium [Moles/time] in 2 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.935 | 0 |
| 3018601 | Magnesium [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.924 | 88,550 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.923 | 3,119,440 |
| 1091099 | Spermatozoa IgG Ab/Spermatozoa in Semen | LOINC | TRUE | % | 0.918 | 0 |
| 3001420 | Magnesium [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 79,472,720 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3019738 | Magnesium [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.912 | 198,810 |
| 44816594 | Magnesium [Moles/volume] in 12 hour Urine | LOINC | TRUE | mmol/L | 0.911 | 0 |
| 3021197 | Magnesium Ionized [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.908 | 249,540 |
| 1091215 | Spermatozoa IgA Ab/Spermatozoa in Semen | LOINC | TRUE | % | 0.906 | 0 |
| 3043988 | Spermatozoa IgG Ab [Presence] in Semen | LOINC | TRUE |  | 0.902 | 0 |
| 3043733 | Spermatozoa IgA Ab [Presence] in Semen | LOINC | TRUE |  | 0.897 | 0 |
| 40762154 | Adulterants [Interpretation] in Urine | LOINC | TRUE |  | 0.896 | 0 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 1091179 | Spermatozoa IgA+IgG Ab/Spermatozoa in Semen | LOINC | TRUE | % | 0.893 | 0 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 3007755 | Magnesium [Moles/time] in 24 hour Stool | LOINC | TRUE | mmol/(24.h) | 0.891 | 0 |
| 3006828 | Magnesium [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.887 | 11,350 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 3033836 | Magnesium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.882 | 312,000 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 40760482 | Magnesium [Mass/time] in 12 hour Urine | LOINC | TRUE | mg/(24.h) | 0.878 | 0 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 37169906 | Magnesium molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.877 | 0 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3043348 | Spermatozoa IgG Ab/Spermatozoa in Serum | LOINC | TRUE | % | 0.866 | 0 |
| 40768058 | Magnesium [Moles/volume] corrected for albumin in Serum or Plasma | LOINC | TRUE | mmol/L | 0.862 | 0 |
| 37169610 | Magnesium molar concentration in urine | SNOMED | TRUE |  | 0.862 | 0 |
| 3023566 | Spermatozoa Ab [Presence] in Semen | LOINC | TRUE |  | 0.858 | 0 |
| 646694 | Magnesium [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.853 | 0 |
| 3025665 | Magnesium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.852 | 7,170 |
| 3043877 | Spermatozoa IgA Ab/Spermatozoa in Serum | LOINC | TRUE | % | 0.851 | 0 |
| 3046283 | Spermatozoa IgM Ab [Presence] in Semen | LOINC | TRUE |  | 0.850 | 0 |
| 3042824 | Spermatozoa IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.849 | 0 |
| 1092456 | Spermatozoa Ab/Spermatozoa in Semen | LOINC | TRUE | % | 0.844 | 0 |
| 3042811 | Magnesium Ionized [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.844 | 2,808,100 |
| 3008034 | Magnesium [Moles/volume] in Stool | LOINC | TRUE | mmol/L | 0.843 | 0 |
| 3042796 | Spermatozoa IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.841 | 0 |
| 40761533 | Casts panel - Urine sediment | LOINC | TRUE |  | 0.841 | 0 |
| 40761534 | Crystals panel - Urine sediment | LOINC | TRUE |  | 0.838 | 24,290 |
| 40759058 | Magnesium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.836 | 0 |
| 40761809 | Adulterants panel - Urine | LOINC | TRUE |  | 0.830 | 0 |
| 3015711 | Magnesium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.828 | 18,910 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.825 | 0 |
| 3022666 | Physical findings of Vessels | LOINC | TRUE |  | 0.784 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.773 | 1,136,100 |
| 3966464 | Crystals panel - Urine | LOINC | TRUE |  | 0.767 | 0 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 0.765 | 282,360 |
| 40761536 | Microorganisms panel - Urine sediment | LOINC | TRUE |  | 0.756 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.750 | 225,450 |
| 3041668 | Urinalysis microscopic panel [#/area] - Urine sediment by Automated count | LOINC | TRUE |  | 0.740 | 69,690 |
| 3023154 | Physical findings of Cardiovascular system | LOINC | TRUE |  | 0.732 | 0 |
| 3004956 | Physical findings of Heart | LOINC | TRUE |  | 0.729 | 0 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.722 | 9,018,420 |
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 0.721 | 0 |
| 3013763 | Physical findings of Extremity | LOINC | TRUE |  | 0.720 | 0 |
| 3007432 | Physical findings of Extremities | LOINC | TRUE |  | 0.713 | 0 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 0.712 | 14,571,980 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 0.708 | 1,972,810 |
| 3006363 | Amphetamines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.699 | 633,900 |
| 3003017 | Amphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.698 | 159,220 |
| 3005279 | Oxymetholone [Presence] in Urine | LOINC | TRUE |  | 0.696 | 0 |
| 3022130 | Physical findings of Lower extremity | LOINC | TRUE |  | 0.696 | 0 |
| 36031458 | Eutylone [Presence] in Urine | LOINC | TRUE |  | 0.694 | 0 |
| 3019154 | Physical findings of Upper arm | LOINC | TRUE |  | 0.682 | 0 |
| 3006213 | Physical findings of Vessels Narrative | LOINC | TRUE |  | 0.680 | 0 |
| 3013135 | Physical findings of Skin | LOINC | TRUE |  | 0.676 | 0 |
| 3000334 | Physical findings of Axilla | LOINC | TRUE |  | 0.671 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2459 | -mar-iga |  |  | 128 | 113 | 100% | name | 100 |  |  |  | BELOW 9% |  |  |  |  | Spermatozoa Ab.IgA in Semen |
| 2460 | -mar-igg |  |  | 129 | 114 | 100% | name | 100 |  |  |  | BELOW 9% |  |  |  |  | Spermatozoa Ab.IgG in Semen |
| 2461 | -pakfin1 |  |  | 914 | 818 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2462 | -pakfinag3 |  |  | 245 | 234 | 100% | name | 100 |  |  |  | NEG 3% |  |  |  |  |  |
| 2463 | du-mg | mmol | mmol | 609 | 556 | 79% | name+unit+values | 0.33 | [2.1, 2.6, 3.1, 3.5, 4, 4.4, 5, 5.7, 7] | AF[1,12] AM[1,12] | N[197];A[20] |  | dU-Magnesium |  | 24-hour urine |  | Magnesium [Moles/time] in 24 hour Urine |
| 2464 | du-mg |  |  | 165 | 139 | 21% | name | 72.12 |  | AF[0.6,12] | N[7];A[8] | BELOW 13% | dU-Magnesium |  | 24-hour urine |  | Magnesium [Moles/time] in 24 hour Urine |
| 2465 | li-varlikv |  |  | 111 | 96 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |  |
| 2466 | p-magnesium | mmol/l | mmol/l | 3339 | 1668 | 95% | name+unit+values | 0 | [0.63, 0.7, 0.74, 0.77, 0.8, 0.82, 0.85, 0.88, 0.93] | AF[0.71,0.94] AM[0.71,0.94] | N[384];A[912];L[70];H[46] |  |  |  | Plasma |  | Magnesium [Moles/volume] in Serum or Plasma |
| 2467 | p-magnesium |  |  | 174 | 151 | 5% | name+values | 8.62 | [0.64, 0.72, 0.77, 0.8, 0.83, 0.85, 0.88, 0.9, 0.94] | AF[0.7,1] AM[0.7,1] | N[127];A[34] |  |  |  | Plasma |  | Magnesium [Moles/volume] in Serum or Plasma |
| 2468 | p-mg | mmol/l | mmol/l | 278449 | 73965 | 99% | name+unit+values | 0.03 | [0.64, 0.7, 0.74, 0.77, 0.8, 0.83, 0.86, 0.89, 0.94] | AF[0.71,0.94] AM[0.71,0.94] MF[0.7,1] MM[0.7,1] | N[56509];A[53948];L[21250];LL[231];H[8795];HH[36] |  | P -Magnesium |  | Plasma |  | Magnesium [Moles/volume] in Serum or Plasma |
| 2469 | p-mg |  |  | 2373 | 1508 | 1% | name | 100 |  | AF[0.71,0.94] AM[0.71,0.94] MF[0.71,0.94] MM[0.71,0.94] | N[24];A[442];L[12];LL[35] | BELOW 4% | P -Magnesium |  | Plasma |  | Magnesium [Moles/volume] in Serum or Plasma |
| 2470 | paketinosa |  |  | 236 | 163 | 88% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2471 | pt-taksim1 |  |  | 257 | 211 | 100% | name | 100 |  |  | N[172] |  |  |  | Patient |  |  |
| 2472 | pt-taksim3 |  |  | 112 | 69 | 100% | name | 100 |  |  | N[105] |  |  |  | Patient |  |  |
| 2473 | pt-valtim |  |  | 106 | 94 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Physical findings of Artery |
| 2474 | pt-vartig |  |  | 2815 | 2783 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2475 | s-mg | mmol/l | mmol/l | 7304 | 5834 | 100% | name+unit+values | 0 | [0.77, 0.8, 0.83, 0.85, 0.86, 0.88, 0.9, 0.92, 0.95] | AF[0.71,0.94] AM[0.71,0.94] MF[0.71,0.94] | N[3288];A[209];L[152];H[642] |  | S -Magnesium |  | Serum |  | Magnesium [Moles/volume] in Serum or Plasma |
| 2476 | u-baktvi/oma |  |  | 629 | 262 | 100% | name | 100 |  |  |  | POS 3%, NEG 43%, ABOVE 7%, BELOW 2% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 2477 | u-manip |  |  | 1799 | 447 | 100% | name | 100 |  |  | N[28] |  |  |  | Urine |  | Adulterants [Presence] in Urine |
| 2478 | u-mg | mmol/l | mmol/l | 138 | 110 | 84% | name+unit+values | 0.72 | [0.82, 1.31, 1.62, 2, 2.29, 2.97, 3.57, 4.3, 6.38] |  | N[19] |  | U -Magnesium |  | Urine |  | Magnesium [Moles/volume] in Urine |
| 2479 | u-partik |  |  | 14758 | 4858 | 100% | name | 100 |  |  | N[21] |  |  |  | Urine |  | Urinalysis sediment panel - Urine |
| 2480 | u-partikk |  |  | 5462 | 2206 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis sediment panel - Urine |

