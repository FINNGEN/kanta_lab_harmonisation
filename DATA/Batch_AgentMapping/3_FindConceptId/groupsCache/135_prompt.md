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
Here is group 135.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3016650 | Hepatitis A virus Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 637,090 |
| 3006631 | Hepatitis A virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 505,620 |
| 3013327 | Hepatitis A virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 847,290 |
| 3006922 | Hepatitis E virus Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3003867 | Hepatitis E virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 3,790 |
| 3017979 | Hepatitis C virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 254,950 |
| 3002222 | Hepatitis E virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 5,580 |
| 3013527 | Hepatitis B virus core IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 3,411,940 |
| 3021879 | Hepatitis B virus core Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,588,590 |
| 3019284 | Hepatitis B virus surface Ag [Presence] in Serum | LOINC | TRUE |  | 1.000 | 13,563,770 |
| 3027974 | Hepatitis B virus e Ag [Presence] in Serum | LOINC | TRUE |  | 1.000 | 238,660 |
| 46234931 | Hepatitis B virus surface Ag [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 0 |
| 3017143 | Hepatitis C virus Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 11,539,260 |
| 43055007 | Hepatitis C virus Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 13,340 |
| 3004347 | Hepatitis D virus Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 7,440 |
| 46237023 | Hepatitis B virus core and surface Ab and surface Ag panel - Serum | LOINC | TRUE |  | 0.976 | 0 |
| 46234930 | Hepatitis B virus surface Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.973 | 15,810 |
| 36306041 | Hepatitis C virus IgG Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.972 | 0 |
| 3045115 | Hepatitis B virus core IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.971 | 146,190 |
| 3013945 | Hepatitis B virus e Ab [Presence] in Serum | LOINC | TRUE |  | 0.966 | 184,960 |
| 3025267 | Hepatitis B virus surface Ag [Presence] in Serum or Plasma by Neutralization test | LOINC | TRUE |  | 0.964 | 54,370 |
| 3030579 | Hepatitis D virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.962 | 0 |
| 3039319 | Hepatitis A virus IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.957 | 256,030 |
| 3040363 | Hepatitis A virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.955 | 35,720 |
| 3038726 | Hepatitis D virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.954 | 1,480 |
| 3029023 | Hepatitis E virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.954 | 1,850 |
| 3017797 | Hepatitis B virus surface Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 2,521,900 |
| 3042118 | Hepatitis B virus core IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.951 | 86,640 |
| 3038575 | Hepatitis B virus e Ag [Presence] in Specimen | LOINC | TRUE |  | 0.950 | 11,740 |
| 3035456 | Hepatitis A virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.948 | 1,345,810 |
| 3023378 | Hepatitis B virus e Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.947 | 249,570 |
| 3019510 | Hepatitis B virus surface Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.947 | 5,099,370 |
| 3013801 | Hepatitis C virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.947 | 5,576,950 |
| 40762029 | Hepatitis E virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.947 | 0 |
| 46234899 | Hepatitis B virus core Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.945 | 0 |
| 3032886 | Hepatitis D virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.939 | 0 |
| 3022560 | Hepatitis B virus core IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.939 | 1,650,260 |
| 3028867 | Hepatitis D virus Ag [Presence] in Serum | LOINC | TRUE |  | 0.939 | 1,720 |
| 1469755 | Hepatitis D virus Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.934 | 0 |
| 36304328 | Hepatitis E virus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.932 | 0 |
| 3043974 | Hepatitis B virus core IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.932 | 0 |
| 3041870 | Hepatitis C virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.932 | 332,110 |
| 3020316 | Hepatitis A virus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.931 | 1,533,400 |
| 3036282 | Hepatitis B virus core Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.929 | 2,115,360 |
| 46234929 | Hepatitis B virus e Ag [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.924 | 0 |
| 3031786 | Hepatitis D virus IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.923 | 0 |
| 3039949 | Hepatitis D virus Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.923 | 0 |
| 3018883 | Hepatitis C virus 100-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.921 | 0 |
| 3011724 | Hepatitis B virus e Ag [Presence] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE |  | 0.921 | 109,990 |
| 3038787 | Hepatitis B virus core IgM Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.919 | 9,990 |
| 3040941 | Hepatitis B virus e IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.919 | 0 |
| 3049865 | Hepatitis B virus surface IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.918 | 0 |
| 3004563 | Hepatitis B virus surface Ag [Presence] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE |  | 0.917 | 496,700 |
| 3014801 | Hepatitis C virus 22-3 Ab [Presence] in Serum | LOINC | TRUE |  | 0.915 | 0 |
| 3029434 | Hepatitis C virus IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.914 | 0 |
| 3022659 | Hepatitis C virus c33c Ab [Presence] in Serum | LOINC | TRUE |  | 0.914 | 0 |
| 646410 | Hepatitis B virus e Ag [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 37020905 | Hepatitis B virus core Ab and surface and little e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.912 | 0 |
| 3041520 | Hepatitis E virus Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.911 | 0 |
| 3042075 | Hepatitis A virus IgM Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.911 | 14,180 |
| 3042397 | Hepatitis B virus surface Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.910 | 24,450 |
| 3040257 | Hepatitis A virus Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.910 | 0 |
| 3006453 | Hepatitis B virus surface Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 1,970,780 |
| 21492332 | Hepatitis C virus core Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.909 | 0 |
| 646719 | Hepatitis D virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.909 | 0 |
| 40768325 | Hepatitis B virus surface Ag [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.908 | 36,640 |
| 3036806 | Hepatitis B virus e Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.907 | 201,370 |
| 3045824 | Hepatitis D virus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.906 | 0 |
| 36660125 | Hepatitis B virus surface Ag and Hepatitis B virus e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.906 | 0 |
| 646215 | Hepatitis A virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.905 | 0 |
| 1259865 | Hepatitis A virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.905 | 0 |
| 37208994 | Hepatitis B virus surface antigen presence in serum | SNOMED | TRUE |  | 0.904 | 0 |
| 36660550 | Hepatitis B virus surface Ag [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.904 | 0 |
| 3028755 | Hepatitis B virus e Ag [Titer] in Serum | LOINC | TRUE | 1 | 0.903 | 2,810 |
| 646648 | Hepatitis E virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.901 | 0 |
| 3002302 | Hepatitis C virus Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.900 | 261,620 |
| 648017 | Hepatitis A virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.900 | 0 |
| 3039218 | Hepatitis A virus Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.897 | 67,970 |
| 46234928 | Hepatitis B virus e Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.897 | 0 |
| 3003980 | Hepatitis C virus 5-1-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.897 | 0 |
| 36659788 | Hepatitis C virus Ab [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.894 | 29,280 |
| 3965717 | Hepatitis E virus IgM Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.894 | 0 |
| 649586 | Hepatitis B virus surface Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.893 | 0 |
| 21494565 | Hepatitis C virus core Ab+Ag [Presence] in Serum | LOINC | TRUE |  | 0.893 | 0 |
| 3966021 | Hepatitis E virus IgG Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.893 | 0 |
| 3044442 | Hepatitis C virus c100p+5-1-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.892 | 0 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.890 | 0 |
| 46235425 | Hepatitis B virus little e Ag and Ab panel - Serum | LOINC | TRUE |  | 0.887 | 0 |
| 3030174 | Hepatitis B virus surface Ag [Presence] in Blood from Donor by Neutralization test | LOINC | TRUE |  | 0.887 | 6,540 |
| 36660589 | Hepatitis B virus core Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.886 | 0 |
| 3038841 | Hepatitis B virus surface Ab [Presence] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE |  | 0.881 | 0 |
| 36660435 | Hepatitis E virus Ab [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.876 | 0 |
| 36660732 | Hepatitis B virus DNA panel - Serum or Plasma | LOINC | TRUE |  | 0.874 | 0 |
| 36660011 | Hepatitis B virus surface Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.873 | 0 |
| 3052822 | Hepatitis C virus Ab [Presence] in Serum from Donor by Immunoassay | LOINC | TRUE |  | 0.867 | 6,980 |
| 3050932 | Hepatitis A virus Ab panel - Serum | LOINC | TRUE |  | 0.851 | 6,280 |
| 36660489 | Hepatitis B virus core IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.848 | 0 |
| 3038141 | Acute hepatitis 2000 panel - Serum | LOINC | TRUE |  | 0.841 | 0 |
| 3052372 | Hepatitis B virus surface IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.840 | 0 |
| 36659717 | Hepatitis A virus IgM panel - Serum | LOINC | TRUE |  | 0.839 | 0 |
| 3021125 | Hepatitis C virus RNA [Presence] in Serum or Plasma by NAA with probe detection | LOINC | TRUE |  | 0.838 | 723,080 |
| 36660121 | Hepatitis D virus Ab panel - Serum | LOINC | TRUE |  | 0.827 | 0 |
| 3033735 | Hepatitis A and B and C 7a panel - Serum | LOINC | TRUE |  | 0.791 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6161 | hepatiittia-virus,kokonaisvasta-aineet |  |  | 151 | 150 | 100% | name | 100 |  |  | A[49] | POS 55%, NEG 45% |  |  |  |  | Hepatitis A virus Ab [Presence] in Serum or Plasma |
| 6162 | hepatiittib-virus,s-antigeeni |  |  | 992 | 664 | 100% | name | 100 |  |  | N[36] | NEG 6% |  |  |  |  | Hepatitis B virus surface Ag [Presence] in Serum or Plasma |
| 6163 | hepatiittibvirus,pinta-antigeeni,seerumista |  |  | 166 | 133 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatitis B virus surface Ag [Presence] in Serum |
| 6164 | hepatiittic-virus,antigeeni |  |  | 1059 | 918 | 100% | name | 100 |  |  |  | POS 3%, NEG 95% |  |  |  |  | Hepatitis C virus Ag [Presence] in Serum or Plasma |
| 6165 | hepatiitticvirus,vasta-aineet |  |  | 416 | 347 | 100% | name | 100 |  |  | N[32] | NEG 43% |  |  |  |  | Hepatitis C virus Ab [Presence] in Serum or Plasma |
| 6166 | hepatitisbvirus,s-antigeeni |  |  | 257 | 224 | 100% | name | 100 |  |  | N[80] | NEG 100% |  |  |  |  | Hepatitis B virus surface Ag [Presence] in Serum or Plasma |
| 6167 | s-akuutinhepatiittib-viruksentutkimuspaketti |  |  | 164 | 153 | 100% | name | 100 |  |  |  | NEG 52% |  |  | Serum |  | Hepatitis B acute panel - Serum |
| 6168 | s-havab |  |  | 9755 | 8800 | 100% | name | 100 |  |  | N[1694];A[377] | POS 11%, NEG 10% | S -Hepatiitti A -virus, vasta-aineet |  | Serum |  | Hepatitis A virus Ab [Presence] in Serum |
| 6169 | s-havabg |  |  | 4273 | 3976 | 100% | name | 100 |  |  | N[198];A[879] | POS 49%, NEG 46% | S -Hepatiitti A -virus, IgG-vasta-aineet |  | Serum |  | Hepatitis A virus IgG Ab [Presence] in Serum |
| 6170 | s-havabm |  |  | 9690 | 8775 | 100% | name | 100 |  |  | N[1827] | POS <1%, NEG 89% | S -Hepatiitti A -virus, IgM-vasta-aineet |  | Serum |  | Hepatitis A virus IgM Ab [Presence] in Serum |
| 6171 | s-hbeag |  |  | 523 | 325 | 100% | name | 100 |  |  | N[72];A[35] | POS 17%, NEG 78% | S -Hepatiitti B -virus, e-antigeeni |  | Serum |  | Hepatitis B virus e Ag [Presence] in Serum |
| 6172 | s-hbsag |  |  | 153750 | 86844 | 100% | name | 100 |  |  | N[26942];A[266] | POS <1%, NEG 96% | S -Hepatiitti B -virus, s-antigeeni |  | Serum |  | Hepatitis B virus surface Ag [Presence] in Serum |
| 6173 | s-hbsag-o |  |  | 1341 | 947 | 100% | name | 100 |  |  |  |  |  |  | Serum | Qualitative test (also semi-quantitative) | Hepatitis B virus surface Ag [Presence] in Serum |
| 6174 | s-hcvab |  |  | 106060 | 62407 | 100% | name | 100 |  |  | N[23477];A[1239] | POS 2%, NEG 91% | S -Hepatiitti C -virus, vasta-aineet |  | Serum |  | Hepatitis C virus Ab [Presence] in Serum |
| 6175 | s-hcvab-o |  |  | 1405 | 999 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Serum | Qualitative test (also semi-quantitative) | Hepatitis C virus Ab [Presence] in Serum |
| 6176 | s-hdvab |  |  | 156 | 151 | 100% | name | 100 |  |  | N[35] |  | S -Hepatiitti D -virus, vasta-aineet |  | Serum |  | Hepatitis D virus Ab [Presence] in Serum |
| 6177 | s-hepatiittia-virus,iggvasta-aineet |  |  | 107 | 96 | 100% | name | 100 |  |  | A[54] | POS 14%, NEG 41% |  |  | Serum |  | Hepatitis A virus IgG Ab [Presence] in Serum |
| 6178 | s-hepatiittia-virus,igmvasta-aineet |  |  | 248 | 240 | 100% | name | 100 |  |  | N[39] | NEG 81% |  |  | Serum |  | Hepatitis A virus IgM Ab [Presence] in Serum |
| 6179 | s-hepatiittia-virus,vasta-aineet |  |  | 312 | 302 | 100% | name | 100 |  |  | A[8] | POS 29%, NEG 28% |  |  | Serum |  | Hepatitis A virus Ab [Presence] in Serum |
| 6180 | s-hepatiittiavirus,kokonaisvasta-aineet |  |  | 194 | 190 | 100% | name | 100 |  |  | N[14];A[133] | POS 72%, NEG 28% |  |  | Serum |  | Hepatitis A virus Ab [Presence] in Serum |
| 6181 | s-hepatiittib-virus,igmvasta-aineetcore-antige |  |  | 165 | 146 | 100% | name | 100 |  |  |  | NEG 5% |  |  | Serum |  | Hepatitis B virus core IgM Ab [Presence] in Serum |
| 6182 | s-hepatiittib-virus,pinta-antigeeni |  |  | 1728 | 1200 | 100% | name | 100 |  |  | N[651] | NEG 98% |  |  | Serum |  | Hepatitis B virus surface Ag [Presence] in Serum |
| 6183 | s-hepatiittib-virus,s-antigeeni |  |  | 2903 | 2486 | 100% | name | 100 |  |  | N[298] | NEG 82% |  |  | Serum |  | Hepatitis B virus surface Ag [Presence] in Serum |
| 6184 | s-hepatiittib-virus,vasta-aineetcore-antigeeni |  |  | 105 | 81 | 100% | name | 100 |  |  |  | NEG 88% |  |  | Serum |  | Hepatitis B virus core Ab [Presence] in Serum |
| 6185 | s-hepatiittib-virus,vasta-aineetcore-antigeenia |  |  | 175 | 152 | 100% | name | 100 |  |  |  | NEG 94% |  |  | Serum |  | Hepatitis B virus core Ab [Presence] in Serum |
| 6186 | s-hepatiittib-virustutkimus |  |  | 201 | 180 | 100% | name | 100 |  |  | N[37] |  |  |  | Serum |  | Hepatitis B virus panel - Serum |
| 6187 | s-hepatiittib-virustutkimus,hbsab+hbcabjatarv.hbca |  |  | 475 | 466 | 100% | name | 100 |  |  | N[429] |  |  |  | Serum |  | Hepatitis B virus surface Ab and core Ab panel - Serum |
| 6188 | s-hepatiittib-virustutkimus,hbsag+hbcabjatarv.hbcabm |  |  | 268 | 153 | 100% | name | 100 |  |  | N[205] |  |  |  | Serum |  | Hepatitis B virus surface Ag and core Ab and core IgM Ab panel - Serum |
| 6189 | s-hepatiittib-virustutkimus,hbsag,hbcab,hbcab |  |  | 478 | 442 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Hepatitis B virus surface Ag and core Ab panel - Serum |
| 6190 | s-hepatiittibvirus,pinta-antigeeni |  |  | 272 | 251 | 100% | name | 100 |  |  | N[28] | NEG 97% |  |  | Serum |  | Hepatitis B virus surface Ag [Presence] in Serum |
| 6191 | s-hepatiittibvirus,s-antigeeni |  |  | 1638 | 1509 | 100% | name | 100 |  |  | N[253] |  |  |  | Serum |  | Hepatitis B virus surface Ag [Presence] in Serum |
| 6192 | s-hepatiittic-virus,iggvasta-aineet |  |  | 670 | 570 | 100% | name | 100 |  |  | N[135];A[14] | POS 3%, NEG 95% |  |  | Serum |  | Hepatitis C virus IgG Ab [Presence] in Serum |
| 6193 | s-hepatiittic-virus,vasta-aineet |  |  | 1696 | 1055 | 100% | name | 100 |  |  | N[848];A[24] | POS 1%, NEG 92% |  |  | Serum |  | Hepatitis C virus Ab [Presence] in Serum |
| 6194 | s-hepatiitticvirus,vasta-aineet |  |  | 101 | 81 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Hepatitis C virus Ab [Presence] in Serum |
| 6195 | s-hepatiittie-virus,igg-vasta-aineet |  |  | 465 | 433 | 100% | name | 100 |  |  | N[35];A[11] | POS 10%, NEG 88% |  |  | Serum |  | Hepatitis E virus IgG Ab [Presence] in Serum |
| 6196 | s-hepatiittie-virus,iggvasta-aineet |  |  | 120 | 119 | 100% | name | 100 |  |  | N[36];A[11] | POS 9%, NEG 91% |  |  | Serum |  | Hepatitis E virus IgG Ab [Presence] in Serum |
| 6197 | s-hepatiittie-virus,igm-vasta-aineet |  |  | 440 | 419 | 100% | name | 100 |  |  | N[35];A[7] | POS 3%, NEG 95% |  |  | Serum |  | Hepatitis E virus IgM Ab [Presence] in Serum |
| 6198 | s-hepatiittie-virus,igmvasta-aineet |  |  | 120 | 119 | 100% | name | 100 |  |  | N[37];A[6] | POS 5%, NEG 95% |  |  | Serum |  | Hepatitis E virus IgM Ab [Presence] in Serum |
| 6199 | s-hepatiittie-virus,vasta-aineet |  |  | 104 | 102 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Hepatitis E virus Ab [Presence] in Serum |
| 6200 | s-hepatitisavirus,igmvasta-aineet |  |  | 377 | 360 | 100% | name | 100 |  |  |  | NEG 60% |  |  | Serum |  | Hepatitis A virus IgM Ab [Presence] in Serum |
| 6201 | s-hepatitisavirus,vasta-aineet |  |  | 544 | 504 | 100% | name | 100 |  |  |  | POS 6%, NEG 6% |  |  | Serum |  | Hepatitis A virus Ab [Presence] in Serum |
| 6202 | s-hepatitisb-virus,s-antigeeni |  |  | 317 | 272 | 100% | name | 100 |  |  | N[19] |  |  |  | Serum |  | Hepatitis B virus surface Ag [Presence] in Serum |
| 6203 | s-hepatitisbvirus,igmvasta-aineet,ydinantige |  |  | 223 | 190 | 100% | name | 100 |  |  |  | NEG 9% |  |  | Serum |  | Hepatitis B virus core IgM Ab [Presence] in Serum |
| 6204 | s-hepatitisbvirus,pinta-antigeeni |  |  | 549 | 457 | 100% | name | 100 |  |  |  | NEG 95% |  |  | Serum |  | Hepatitis B virus surface Ag [Presence] in Serum |
| 6205 | s-hepatitisbvirus,s-antigeeni |  |  | 2954 | 2297 | 100% | name | 100 |  |  | N[109] | NEG 28% |  |  | Serum |  | Hepatitis B virus surface Ag [Presence] in Serum |
| 6206 | s-hepatitisc-virus,vasta-aineet |  |  | 185 | 135 | 100% | name | 100 |  |  | N[14] | NEG 66% |  |  | Serum |  | Hepatitis C virus Ab [Presence] in Serum |
| 6207 | s-hepatitiscvirus,vasta-aineet |  |  | 1484 | 1086 | 100% | name | 100 |  |  | N[50];A[28] | POS 2%, NEG 86% |  |  | Serum |  | Hepatitis C virus Ab [Presence] in Serum |
| 6208 | s-hevab |  |  | 4652 | 4222 | 100% | name | 100 |  |  | N[898];A[8] | NEG <1% | S -Hepatiitti E -virus, vasta-aineet |  | Serum |  | Hepatitis E virus Ab [Presence] in Serum |
| 6209 | tilaatämä,hepatiittib-virus,core-antigeenivasta-aineet,seerumista |  |  | 227 | 208 | 100% | name | 100 |  |  |  | NEG 83% |  |  |  |  | Hepatitis B virus core Ab [Presence] in Serum |
| 6210 | tilaatämähepatiittib-virus,pinta-antigeeni,osoitusseerumista |  |  | 730 | 555 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatitis B virus surface Ag [Presence] in Serum |
| 6211 | tilaatämähepatiittic-virus,vasta-aineet,osoitus |  |  | 739 | 559 | 100% | name | 100 |  |  | A[10] | NEG 73% |  |  |  |  | Hepatitis C virus Ab [Presence] in Serum or Plasma |
| 6212 | varmistustutkimushepatiittib-virus,pinta-antigeeni,seerumista |  |  | 379 | 326 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | Hepatitis B virus surface Ag [Presence] in Serum by Neutralization |
| 6213 | vt-hbsag |  |  | 627 | 593 | 100% | name | 100 |  |  |  |  |  | Hepatiitti B -virus, s-antigeeni; Hepatiitti B -viruksen s-antigeeni | Point-of-care test |  | Hepatitis B virus surface Ag [Presence] in Serum, Plasma or Blood by Rapid immunoassay |
| 6214 | vt-hcvab |  |  | 764 | 690 | 100% | name | 100 |  |  | N[108];A[14] | NEG 97% |  | Hepatiitti C -virus, vasta-aineet | Point-of-care test |  | Hepatitis C virus Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay |

