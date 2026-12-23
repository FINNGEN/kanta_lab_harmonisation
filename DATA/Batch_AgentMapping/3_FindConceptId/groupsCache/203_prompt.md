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
Here is group 203.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3024784 | Borrelia burgdorferi Ab [Interpretation] in Serum | LOINC | TRUE |  | 1.000 | 16,930 |
| 3020518 | Borrelia burgdorferi IgG Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 163,120 |
| 3021623 | Borrelia burgdorferi IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 315,360 |
| 3016888 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 1.000 | 5,430 |
| 3008230 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 5,430 |
| 40760849 | Centromere Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3029075 | Extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 1.000 | 0 |
| 40759836 | Histone Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3011325 | HIV 1+2 Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 6,461,530 |
| 3043889 | HLA Ab in Serum | LOINC | TRUE | % | 1.000 | 35,540 |
| 3004616 | Nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 7,356,980 |
| 40759849 | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3019050 | Tissue transglutaminase IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 1.000 | 942,420 |
| 3023420 | DNA double strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.981 | 1,651,460 |
| 3046870 | Tissue transglutaminase IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.976 | 388,190 |
| 3034979 | HIV 1+2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.975 | 0 |
| 3044883 | Borrelia burgdorferi IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.974 | 362,220 |
| 3013859 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.973 | 68,920 |
| 3001463 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 6,430 |
| 3004072 | Borrelia burgdorferi Ab [Presence] in Serum | LOINC | TRUE |  | 0.965 | 2,297,670 |
| 40760109 | Toxoplasma gondii IgG Ab avidity [Ratio] in Serum by Immunoassay | LOINC | TRUE | % | 0.965 | 0 |
| 3025090 | Borrelia burgdorferi Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 2,360 |
| 3000423 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.964 | 63,960 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.963 | 117,310 |
| 3046538 | Tissue transglutaminase IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.963 | 125,340 |
| 3023452 | Smith extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.962 | 0 |
| 3035695 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.962 | 250,920 |
| 3001775 | Smith extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.962 | 1,116,270 |
| 3013906 | HIV 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.958 | 676,320 |
| 3014825 | Centromere Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 96,340 |
| 3000458 | DNA double strand Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.951 | 71,410 |
| 3042733 | HLA Ab [Presence] in Serum | LOINC | TRUE |  | 0.948 | 12,760 |
| 3041972 | Borrelia burgdorferi 49736 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3039868 | Borrelia burgdorferi 49736 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 40759657 | Tissue transglutaminase IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.947 | 31,580 |
| 3045020 | Borrelia burgdorferi IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 3016080 | Myeloperoxidase Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 10,370 |
| 3003379 | Centromere Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.946 | 30,750 |
| 3000636 | Histone Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 20,000 |
| 3026758 | Borrelia burgdorferi IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.945 | 0 |
| 3036688 | Tissue transglutaminase IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 20,170 |
| 3021180 | Histone Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.943 | 2,920 |
| 3003974 | HIV 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.942 | 133,950 |
| 647872 | Neutrophil cytoplasmic Ab.perinuclear.IgG [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.941 | 0 |
| 40761859 | Histone Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.940 | 0 |
| 36031725 | Borrelia burgdorferi IgM Ab [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3050002 | Nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.939 | 242,680 |
| 3041375 | Cytomegalovirus IgG Ab avidity [Ratio] in Serum or Plasma by Immunoassay | LOINC | TRUE | % | 0.939 | 3,850 |
| 3037131 | Borrelia burgdorferi IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3029483 | DNA double strand Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.938 | 72,970 |
| 3012718 | DNA double strand Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 106,310 |
| 21494568 | Epstein Barr virus capsid IgG Ab avidity [Ratio] in Serum by Immunoassay | LOINC | TRUE | % | 0.937 | 0 |
| 3001219 | Smith extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.937 | 3,270 |
| 3018517 | Mitochondria Ab [Presence] in Serum | LOINC | TRUE |  | 0.937 | 190,160 |
| 3037859 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.936 | 555,580 |
| 3005265 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.936 | 0 |
| 42529198 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.934 | 79,990 |
| 646971 | Smith extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.934 | 0 |
| 3003645 | Borrelia burgdorferi Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 249,450 |
| 3041414 | Tissue transglutaminase Ab [Presence] in Serum | LOINC | TRUE |  | 0.932 | 9,020 |
| 647325 | Tissue transglutaminase IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.931 | 0 |
| 3003284 | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.931 | 193,180 |
| 3035962 | HIV 1+2 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.931 | 1,444,800 |
| 3000535 | Borrelia burgdorferi IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.931 | 547,830 |
| 3011327 | Borrelia burgdorferi IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.931 | 44,690 |
| 3029103 | Nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.930 | 1,077,500 |
| 3032287 | HIV 1+2 Ab [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 69,100 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.928 | 109,190 |
| 3041690 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.928 | 14,460 |
| 3039288 | Borrelia burgdorferi IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.928 | 4,940 |
| 3032077 | Neutrophil cytoplasmic Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.928 | 21,080 |
| 1091714 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.928 | 0 |
| 3032587 | Borrelia burgdorferi Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 646007 | Neutrophil cytoplasmic Ab.perinuclear.IgA [Presence] in Serum by Immunofluorescence | LOINC | FALSE |  | 0.924 | 0 |
| 40762648 | HLA IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.924 | 0 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.924 | 0 |
| 3021103 | Borrelia burgdorferi IgM Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3053246 | HIV 1+O+2 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.921 | 1,447,250 |
| 647180 | Proteinase 3 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.920 | 0 |
| 21491428 | Borrelia burgdorferi IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.920 | 0 |
| 3044946 | DNA double strand Ab [Titer] in Serum by Immunofluorescence (IF) Crithidia luciliae | LOINC | TRUE | 1 | 0.919 | 18,580 |
| 645653 | Toxoplasma gondii IgG Ab avidity [Measurement] in Serum | LOINC | FALSE |  | 0.918 | 0 |
| 3039234 | HIV 1+2 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.917 | 0 |
| 3025932 | Borrelia burgdorferi Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.917 | 0 |
| 649568 | Cytomegalovirus IgG Ab avidity [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.916 | 0 |
| 40759850 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.916 | 8,580 |
| 40760887 | Myeloperoxidase Ab and Proteinase 3 panel - Serum | LOINC | TRUE |  | 0.914 | 8,110 |
| 40766042 | Proteinase 3 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.913 | 9,080 |
| 3036588 | Neutrophil cytoplasmic Ab.perinuclear [Presence] in Serum | LOINC | TRUE |  | 0.913 | 15,340 |
| 3051553 | Smith extractable nuclear B Ab [Presence] in Serum | LOINC | TRUE |  | 0.913 | 0 |
| 3017071 | Smith extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.912 | 7,790 |
| 3965808 | Borrelia burgdorferi Ab [Interpretation] in Serum by IA.MTTT | LOINC | TRUE |  | 0.912 | 0 |
| 40758040 | DNA double strand Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.911 | 0 |
| 3033106 | HIV 1 p24 Ab [Presence] in Serum | LOINC | TRUE |  | 0.911 | 0 |
| 3007916 | DNA double strand Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.911 | 99,720 |
| 3051565 | Smith extractable nuclear D Ab [Presence] in Serum | LOINC | TRUE |  | 0.910 | 0 |
| 3003055 | Smith extractable nuclear Ab [Presence] in Serum by Counterimmunoelectrophoresis (CIE) | LOINC | TRUE |  | 0.909 | 0 |
| 3034770 | Mitochondria Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.909 | 85,270 |
| 44790027 | Cytomegalovirus IgG (immunoglobulin G) avidity test | SNOMED | TRUE |  | 0.909 | 0 |
| 3030590 | Histone IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.908 | 0 |
| 646093 | Mitochondria Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 42528737 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.907 | 0 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.907 | 10,660 |
| 3002035 | Myeloperoxidase Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.907 | 14,060 |
| 40759853 | Centromere protein B Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.907 | 0 |
| 3016921 | Smith extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.906 | 559,850 |
| 3041421 | Tissue transglutaminase IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.906 | 20,350 |
| 36303881 | Smith extractable nuclear D Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.905 | 0 |
| 3031774 | Centromere IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.904 | 1,860 |
| 647093 | Tissue transglutaminase IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.904 | 0 |
| 3032250 | DNA double strand Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 59,620 |
| 3028967 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.903 | 188,700 |
| 40760525 | Mitochondria Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.903 | 0 |
| 3029285 | HLA Ab [Type] in Serum | LOINC | TRUE |  | 0.903 | 9,140 |
| 1175673 | Myeloperoxidase Ab.IgG and Proteinase 3 Ab.IgG Panel - Serum | LOINC | TRUE |  | 0.902 | 0 |
| 21492711 | Cytomegalovirus IgG Ab avidity [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.902 | 0 |
| 3004655 | Varicella zoster virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.901 | 131,930 |
| 3009445 | Proteinase 3 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 103,140 |
| 3047184 | DNA double strand IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 114,160 |
| 3031798 | Histone IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.901 | 0 |
| 646918 | Borrelia burgdorferi Ab [Measurement] in Serum | LOINC | FALSE |  | 0.900 | 0 |
| 40765968 | DNA double strand IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.900 | 0 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.900 | 27,120 |
| 37208987 | Myeloperoxidase antibody presence in serum | SNOMED | TRUE |  | 0.900 | 0 |
| 3030555 | Tissue transglutaminase IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.900 | 72,570 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.900 | 8,090 |
| 3052599 | HLA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.900 | 26,800 |
| 42868438 | Epstein Barr virus capsid IgG Ab avidity [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.900 | 0 |
| 3037522 | Nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.899 | 280,910 |
| 40766272 | Smith extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.899 | 0 |
| 649009 | Nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.899 | 0 |
| 3016193 | Neutrophil cytoplasmic Ab.classic [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.898 | 54,260 |
| 46236307 | HLA-A IgG Ab [Identifier] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.896 | 0 |
| 3966029 | Borrelia burgdorferi Ab [Interpretation] in Serum Qualitative by IA.MTTT | LOINC | TRUE |  | 0.896 | 0 |
| 36305433 | Neutrophil cytoplasmic Ab panel - Serum by Immunofluorescence | LOINC | TRUE |  | 0.896 | 0 |
| 3031463 | HLA Ab [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.896 | 30,600 |
| 3014734 | DNA double strand Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 3022930 | Smith extractable nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.895 | 1,090 |
| 36304547 | Proteinase 3 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.894 | 0 |
| 645823 | DNA double strand Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3005277 | Mitochondria Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.894 | 94,480 |
| 645131 | SCL-70 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 3017683 | Nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.894 | 2,700 |
| 3021877 | Borrelia burgdorferi Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 138,650 |
| 40759812 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.893 | 0 |
| 3010350 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.893 | 29,030 |
| 646428 | Myeloperoxidase Ab [Measurement] in Serum | LOINC | FALSE |  | 0.892 | 0 |
| 3040147 | Neutrophil cytoplasmic Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.891 | 13,500 |
| 40765955 | DNA double strand Ab [Titer] in Pleural fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.890 | 0 |
| 36305515 | Myeloperoxidase Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.890 | 0 |
| 42868446 | Proteinase 3 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.889 | 0 |
| 3014148 | Varicella zoster virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.889 | 82,680 |
| 40766043 | Proteinase 3 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.888 | 4,680 |
| 46236308 | HLA-B IgG Ab [Identifier] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.888 | 0 |
| 40762162 | Nuclear Ab [Presence] in Serum by Hep2 substrate | LOINC | TRUE |  | 0.887 | 76,260 |
| 3034740 | Histone H2a+H2b Ab [Presence] in Serum | LOINC | TRUE |  | 0.886 | 0 |
| 3033171 | Tissue transglutaminase IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.886 | 51,640 |
| 40759269 | Smith extractable nuclear Ab and Ribonucleoprotein extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 0.885 | 0 |
| 37175303 | Tissue transglutaminase enzyme activity in serum | SNOMED | TRUE |  | 0.884 | 0 |
| 21493993 | DNA double strand Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.883 | 0 |
| 3011745 | Borrelia burgdorferi Ab [Presence] in Serum by Hemagglutination | LOINC | TRUE |  | 0.883 | 0 |
| 1176189 | Extractable nuclear antigen Ab.IgG panel - Serum | LOINC | TRUE |  | 0.883 | 0 |
| 3009475 | Histone H2a+H2b Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.882 | 1,180 |
| 3011617 | Mitochondria Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 11,440 |
| 3033099 | Centromere Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.882 | 3,300 |
| 3011265 | Neutrophil cytoplasmic Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.882 | 0 |
| 646194 | Tissue transglutaminase IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.882 | 0 |
| 40761567 | DNA double strand IgG Ab [Titer] in Serum by Immunofluorescence (IF) Crithidia luciliae | LOINC | TRUE | 1 | 0.881 | 15,370 |
| 40765959 | DNA double strand IgG Ab [Titer] in Body fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.881 | 0 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.881 | 0 |
| 3003398 | Neutrophil Cytoplasmic Ab atypical [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.880 | 31,030 |
| 21493991 | Centromere protein A Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.880 | 0 |
| 3042715 | Varicella zoster virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.880 | 32,350 |
| 3035516 | HLA Ab [Presence] | LOINC | TRUE |  | 0.880 | 3,710 |
| 3051935 | DNA double strand Ab [Units/volume] in Serum by Farr method | LOINC | TRUE | 10*3.[iU]/L | 0.880 | 20,430 |
| 43055286 | HLA-A+B+C (class I) IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.879 | 276,990 |
| 3002426 | DNA double strand Ab [Presence] in Serum by Immunofluorescence (IF) Crithidia luciliae | LOINC | TRUE |  | 0.878 | 75,070 |
| 46236312 | HLA-DR IgG Ab [Identifier] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.878 | 0 |
| 40766252 | Centromere Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.878 | 0 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 8,190 |
| 3043453 | Neutrophil cytoplasmic Ab.perinuclear [Titer] in Serum | LOINC | TRUE | 1 | 0.878 | 18,110 |
| 3027961 | Borrelia burgdorferi IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.877 | 0 |
| 40766070 | SCL-70 extractable nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.877 | 0 |
| 40766112 | DNA double strand IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.877 | 3,160 |
| 3043496 | Extractable nuclear Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.877 | 0 |
| 3013293 | Extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.877 | 76,040 |
| 40765952 | DNA double strand Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.877 | 0 |
| 646600 | SCL-70 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.877 | 0 |
| 46236309 | HLA-C IgG Ab [Identifier] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.876 | 0 |
| 40766268 | SCL-70 extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.876 | 0 |
| 3052912 | Proteinase 3 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 13,420 |
| 646049 | Varicella zoster virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.875 | 0 |
| 3003220 | Varicella zoster virus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.874 | 12,650 |
| 3015818 | Centromere Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.874 | 40,400 |
| 42529048 | Centromere protein B IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.872 | 2,660 |
| 3022386 | Varicella zoster virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.872 | 528,850 |
| 40760110 | Toxoplasma gondii IgG Ab avidity [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.871 | 1,790 |
| 3052257 | Borrelia burgdorferi IgG and IgM [Interpretation] in Serum by Immunoassay | LOINC | TRUE |  | 0.871 | 18,030 |
| 4307464 | Serum tissue transglutaminase level | SNOMED | TRUE |  | 0.871 | 0 |
| 42529053 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.871 | 0 |
| 3023150 | Myeloperoxidase Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.870 | 97,590 |
| 3003717 | DNA single strand Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 33,100 |
| 1091466 | Neutrophil cytoplasmic Ab.perinuclear.atypical [Presence] in Serum | LOINC | TRUE |  | 0.869 | 0 |
| 3005135 | Extractable nuclear Ab identified in Serum | LOINC | TRUE |  | 0.869 | 2,440 |
| 3037058 | DNA double strand Ab [Mass/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | mg/L | 0.869 | 0 |
| 3045238 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 1,540 |
| 40766110 | DNA double strand IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 6,650 |
| 3038463 | Food Allergen Mix 74 (Herring+Cod+Plaice+Mackerel) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 0 |
| 3037820 | Gliadin IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.867 | 78,960 |
| 43055285 | HLA-DP+DQ+DR (class II) IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.866 | 277,130 |
| 646451 | Extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.866 | 0 |
| 3013023 | Jo-1 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 100,380 |
| 3011339 | Nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 7,730 |
| 3049683 | HLA Ab panel - Serum | LOINC | TRUE |  | 0.865 | 18,220 |
| 3051669 | Proteinase 3 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.864 | 243,660 |
| 645786 | HLA-A and B and C (class I) Ab.IgG present [Identifier] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.864 | 0 |
| 648009 | HLA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.862 | 0 |
| 21494260 | Myeloperoxidase IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.860 | 0 |
| 40758059 | Tissue transglutaminase Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.860 | 0 |
| 3044037 | Mitochondria M9 Ab [Presence] in Serum | LOINC | TRUE |  | 0.860 | 0 |
| 3048757 | HLA-A+B+C (class I) Ab in Serum | LOINC | TRUE | % | 0.859 | 50,170 |
| 3044036 | Mitochondria M4 Ab [Presence] in Serum | LOINC | TRUE |  | 0.858 | 0 |
| 40766122 | Extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.858 | 47,090 |
| 3037456 | Varicella zoster virus IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.857 | 8,190 |
| 3039650 | Borrelia burgdorferi IgA and IgG and IgM [Interpretation] in Serum by Immunoassay | LOINC | TRUE |  | 0.857 | 0 |
| 3026652 | Mitochondria Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.857 | 93,950 |
| 3013960 | Nuclear Ab [Presence] in Synovial fluid | LOINC | TRUE |  | 0.857 | 0 |
| 46236310 | HLA-DP IgG Ab [Identifier] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.857 | 0 |
| 46284247 | Serum toxoplasma IgG avidity test | SNOMED | TRUE |  | 0.856 | 0 |
| 3020955 | Proteinase 3 [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.856 | 10,500 |
| 44805228 | Proteinase 3 IgG antibody measurement | SNOMED | TRUE |  | 0.856 | 0 |
| 3041080 | DNA double strand Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.856 | 0 |
| 3019014 | Varicella zoster virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.855 | 69,560 |
| 3046821 | Varicella zoster virus Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.855 | 5,970 |
| 3022575 | Varicella zoster virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.855 | 47,230 |
| 3018576 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.854 | 14,630 |
| 3016156 | Mitochondria M2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.854 | 190,200 |
| 3012466 | DNA double strand Ab [Presence] in Serum by Farr method | LOINC | TRUE |  | 0.854 | 2,910 |
| 648568 | Histone Ab [Measurement] in Serum | LOINC | FALSE |  | 0.853 | 0 |
| 3039361 | Rubella virus IgG Ab avidity [Ratio] in Serum by Immunoassay | LOINC | TRUE | % | 0.852 | 4,730 |
| 3006250 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.851 | 0 |
| 40765995 | Histone Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.850 | 0 |
| 3004817 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 3030225 | Food Allergen Mix 26 (Peanut+Cow milk+Egg white+Mustard) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 21494146 | Myeloperoxidase IgG Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.850 | 0 |
| 42868413 | Food Allergen Mix fx73 (Beef+Chicken+Pork) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.848 | 42,560 |
| 43055142 | Myeloperoxidase IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.848 | 4,510 |
| 46236311 | HLA-DQ IgG Ab [Identifier] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.847 | 0 |
| 3039399 | Myeloperoxidase Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.847 | 8,460 |
| 21493397 | A IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.847 | 0 |
| 3049859 | H2a-H2b DNA IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.847 | 0 |
| 40761566 | DNA double strand IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.845 | 8,510 |
| 3040470 | HLA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.840 | 0 |
| 44816894 | Food Allergen Mix 7A (Peanut+Cow milk+Egg white+Soybean+Wheat+Rice) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.840 | 0 |
| 3021587 | Nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 471,230 |
| 40765953 | DNA double strand Ab [Presence] in Pleural fluid by Immunofluorescence | LOINC | TRUE |  | 0.839 | 0 |
| 43533736 | Food Allergen Mix 18 (Peanut+Soybean+Peas) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 3007241 | Epstein Barr virus early IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.839 | 1,890 |
| 3030714 | Food Allergen Mix 27 (Hazelnut+Codfish+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 1617137 | HLA-A and B and C (class I) and HLA-DP and DQ and DR (class II) Ab [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.838 | 0 |
| 3014505 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.838 | 1,220 |
| 1259794 | Measles virus IgG Ab avidity [Ratio] in Serum by Immunoassay | LOINC | TRUE |  | 0.836 | 0 |
| 3040662 | Nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.835 | 3,200 |
| 646734 | Epstein Barr virus early IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.835 | 0 |
| 1616853 | HLA-A and B and C (class I) IgG donor specific [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.832 | 0 |
| 3002971 | Nuclear Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.831 | 1,058,290 |
| 3048411 | HLA-DP+DQ+DR (class II) Ab in Serum | LOINC | TRUE | % | 0.831 | 50,150 |
| 3018358 | Nuclear Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.822 | 0 |
| 3006627 | Epstein Barr virus early IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.822 | 178,240 |
| 3011198 | Toxoplasma gondii IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.822 | 0 |
| 3020766 | Epstein Barr virus early IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.821 | 0 |
| 4201774 | Parvovirus B19 IgG level | SNOMED | TRUE |  | 0.820 | 6,740 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.818 | 0 |
| 37173653 | Puumala virus IgG antibody in serum immunoassay qualitative result | SNOMED | TRUE |  | 0.815 | 0 |
| 3051665 | Epstein Barr virus early IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.815 | 0 |
| 3002861 | Epstein Barr virus early IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.815 | 47,160 |
| 3053307 | Epstein Barr virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.812 | 13,700 |
| 3012828 | Epstein Barr virus early IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.812 | 0 |
| 3013758 | Toxoplasma gondii IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.811 | 4,450 |
| 3029892 | Epstein Barr virus early diffuse IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.811 | 25,210 |
| 3009550 | Parvovirus B19 IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.811 | 0 |
| 3006410 | Parvovirus B19 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.811 | 2,410 |
| 3040735 | Parvovirus B19 IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.810 | 0 |
| 3020628 | Cytotoxic percent reactive Ab [Presence] in Serum | LOINC | TRUE |  | 0.809 | 102,760 |
| 37172273 | Parvovirus B19 IgG antibody in serum qualitative result | SNOMED | TRUE |  | 0.808 | 0 |
| 3021338 | Toxoplasma gondii IgG Ab [Ratio] in Serum --1st specimen/2nd specimen | LOINC | TRUE |  | 0.807 | 0 |
| 3014661 | Parvovirus B19 IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.806 | 0 |
| 649057 | Parvovirus B19 IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.803 | 0 |
| 648643 | Jo-1 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.803 | 0 |
| 3008321 | Parvovirus B19 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.802 | 5,800 |
| 3001307 | Neutrophil Ab [Presence] in Serum | LOINC | TRUE |  | 0.801 | 7,470 |
| 3006120 | Parvovirus B19 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.801 | 9,390 |
| 40761831 | Parvovirus B19 IgG and IgM [Interpretation] in Serum | LOINC | TRUE |  | 0.800 | 0 |
| 3017916 | Jo-1 extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.799 | 27,120 |
| 3046902 | Cytomegalovirus IgG Ab [Ratio] in Serum or Plasma --1st specimen/2nd specimen | LOINC | TRUE |  | 0.797 | 0 |
| 649469 | Hantavirus puumala IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.792 | 0 |
| 37208998 | Cytomegalovirus antibody presence in serum | SNOMED | TRUE |  | 0.781 | 0 |
| 645971 | Hantavirus puumala IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.780 | 0 |
| 4007479 | Measurement of Puumala virus antibody | SNOMED | TRUE |  | 0.780 | 0 |
| 3018291 | Platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.779 | 12,370 |
| 3007982 | Cytomegalovirus IgM Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.779 | 1,990 |
| 645609 | Neutrophil cytoplasmic Ab [Measurement] in Serum | LOINC | FALSE |  | 0.777 | 0 |
| 3012447 | Hantavirus puumala IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.777 | 0 |
| 3009628 | Neutrophil cytoplasmic Ab [Presence] in Serum | LOINC | TRUE |  | 0.774 | 121,560 |
| 3010463 | Neutrophil cytoplasmic Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.773 | 0 |
| 3026712 | Neutrophil cytoplasmic Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.772 | 28,420 |
| 3016012 | Hantavirus puumala IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.769 | 0 |
| 3039759 | Lactoferrin Ab [Presence] in Serum | LOINC | TRUE |  | 0.769 | 0 |
| 3025003 | Hantavirus puumala IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.765 | 0 |
| 3021990 | Hantavirus puumala IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.765 | 0 |
| 42868545 | Hantavirus puumala IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.763 | 0 |
| 3007471 | Hantavirus puumala IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.762 | 0 |
| 3039495 | Lysozyme Ab [Presence] in Serum | LOINC | TRUE |  | 0.760 | 0 |
| 3001455 | Platelet IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.759 | 1,450 |
| 3031171 | Neutrophil associated Ab [Presence] in Blood | LOINC | TRUE |  | 0.757 | 0 |
| 3001334 | Neutrophil cytoplasmic Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.752 | 123,400 |
| 46236305 | HLA class I and II IgG panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.743 | 0 |
| 3037225 | Intercellular substance Ab [Presence] in Serum | LOINC | TRUE |  | 0.734 | 13,030 |
| 3011358 | Neutrophil Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.729 | 0 |
| 3005932 | Smooth muscle Ab [Presence] in Serum | LOINC | TRUE |  | 0.729 | 190,210 |
| 3046961 | Epidermis Ab [Presence] in Serum | LOINC | TRUE |  | 0.728 | 0 |
| 3004861 | Intercellular substance Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.727 | 1,130 |
| 46236303 | HLA-A and B and C (class I) IgG panel [Identifier] - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.725 | 0 |
| 645974 | Neutrophil Ab [Measurement] in Serum | LOINC | FALSE |  | 0.724 | 0 |
| 3014613 | Neutrophil associated Ab [Identifier] in Serum | LOINC | TRUE |  | 0.722 | 0 |
| 3007670 | Neutrophil Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.720 | 0 |
| 3021171 | Epidermis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.716 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8962 | borrelia,iggvasta-aineet,seerumista |  |  | 337 | 292 | 100% | name | 100 |  |  | A[34] | NEG 86% |  |  |  |  | Borrelia burgdorferi IgG Ab [Presence] in Serum |
| 8963 | borrelia,igmvasta-aineet,seerumista |  |  | 337 | 292 | 100% | name | 100 |  |  | A[23] | NEG 83% |  |  |  |  | Borrelia burgdorferi IgM Ab [Presence] in Serum |
| 8964 | borrelia,vasta-aineet,seerumista |  |  | 345 | 303 | 100% | name | 100 |  |  |  |  |  |  |  |  | Borrelia burgdorferi Ab in Serum |
| 8965 | dna,natiivi,vasta-aineet,seerumista |  |  | 280 | 205 | 86% | name | 100 |  |  |  | BELOW 40% |  |  |  |  | DNA double stranded Ab [Units/volume] in Serum |
| 8966 | dna,vasta-aineet(natiivi),if-menetelmä,seerumista |  |  | 136 | 124 | 93% | name | 100 |  |  |  | BELOW 35% |  |  |  |  | DNA double stranded Ab [Titer] in Serum by Immunofluorescence |
| 8967 | dna,vasta-aineet,immunofluor |  |  | 206 | 160 | 100% | name | 100 |  |  |  |  |  |  |  |  | DNA double stranded Ab in Serum by Immunofluorescence |
| 8968 | dna,vasta-aineet,immunofluoresenssi |  |  | 174 | 146 | 100% | name | 100 |  |  |  |  |  |  |  |  | DNA double stranded Ab in Serum by Immunofluorescence |
| 8969 | dna,vasta-aineet,natiivi | kiu/l | kiu/l | 182 | 142 | 95% | name+unit+values | 0 | [0.8, 1, 1.4, 1.8, 2.4, 3.9, 5.8, 11, 28] | AF[0,10] AM[0,10] | N[143];A[39] |  |  |  |  |  | DNA double stranded Ab [Units/volume] in Serum |
| 8970 | ena,vasta-aineet,spesifit |  |  | 112 | 93 | 100% | name | 100 |  |  | N[6] |  |  |  |  |  | Extractable nuclear Ab panel - Serum |
| 8971 | keliakia,vasta-ainetutkimus,seerumista |  |  | 289 | 264 | 100% | name | 100 |  | AF[,7] | N[23] | BELOW 3% |  |  |  |  | Tissue transglutaminase IgA Ab [Units/volume] in Serum |
| 8972 | kudos,vasta-aineet,seerumista |  |  | 120 | 93 | 100% | name | 100 |  |  |  |  |  |  |  |  | Tissue Ab in Serum |
| 8973 | leukosyytit,vasta-aineet,seerumista |  |  | 116 | 31 | 100% | name | 100 |  |  |  |  |  |  |  |  | Leukocyte Ab in Serum |
| 8974 | leukosyyttivasta-aineet,elinsiirtoaodottava |  |  | 117 | 45 | 100% | name | 100 |  |  | N[44] |  |  |  |  |  | HLA Ab in Serum |
| 8975 | mitokondria,vasta-aineet,seerumista |  |  | 126 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mitochondria Ab in Serum |
| 8976 | myeloperoksidaasi,vasta-aineet,seerumista |  |  | 248 | 205 | 79% | name | 100 |  |  |  |  |  |  |  |  | Myeloperoxidase Ab in Serum |
| 8977 | proteinaasi3,vasta-aineet,seerumista |  |  | 260 | 216 | 100% | name | 100 |  |  |  |  |  |  |  |  | Proteinase 3 Ab in Serum |
| 8978 | ruokaryhmä,igevasta-aineet,seerumista | u/ml | u/ml | 105 | 101 | 39% | name+unit+values | 0 | [0.11, 0.12, 0.15, 0.17, 0.22, 0.26, 0.33, 0.4, 0.69] |  | A[27] |  |  |  |  |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 8979 | ruokaryhmä,igevasta-aineet,seerumista |  |  | 164 | 159 | 61% | name | 100 |  |  |  | BELOW 100% |  |  |  |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 8980 | s-ana-ty |  |  | 8293 | 6160 | 100% | name | 100 |  | AF[0,7] | N[733];A[819] | POS 17%, NEG 62%, BELOW <1% | S -Tuma, vasta-aineet, tyypitys |  | Serum | Typing | Nuclear Ab [Presence] in Serum |
| 8981 | s-borrelia,vasta-aineet,lausunto |  |  | 164 | 139 | 100% | name | 100 |  |  | N[134] |  |  |  | Serum |  | Borrelia burgdorferi Ab [Interpretation] in Serum |
| 8982 | s-borrelia,vasta-aineetiggvarmistustutkimus | au/ml | au/ml | 274 | 218 | 35% | name+unit+values | 0 | [9, 14, 20, 27, 46, 65, 94, 117, 176] | AF[,10] AM[,10] | A[200];H[40] |  |  |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 8983 | s-borrelia,vasta-aineetiggvarmistustutkimus |  |  | 507 | 433 | 65% | name | 95.66 |  |  | N[322];A[82];H[17] | ABOVE 18%, BELOW 77% |  |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum |
| 8984 | s-borrelia,vasta-aineetigmvarmistustutkimus | au/ml | au/ml | 558 | 453 | 67% | name+unit+values | 0 | [4, 7, 8, 11, 14, 19, 25, 30, 52] | AF[,18] AM[,18] | N[305];A[150];H[86] |  |  |  | Serum |  | Borrelia burgdorferi IgM Ab [Units/volume] in Serum |
| 8985 | s-borrelia,vasta-aineetigmvarmistustutkimus |  |  | 279 | 246 | 33% | name+values | 75.99 | [4, 6, 10, 15, 23, 29, 32, 56, 102] | AF[,18] AM[,18] | N[187];A[51];H[30] | ABOVE 16%, BELOW 59% |  |  | Serum |  | Borrelia burgdorferi IgM Ab [Units/volume] in Serum |
| 8986 | s-c-anca-vasta-aineet,immunofluoresenssi |  |  | 1114 | 1030 | 98% | name | 100 |  |  | N[265] | NEG 4% |  |  | Serum |  | Neutrophil cytoplasmic Ab.cytoplasmic in Serum by Immunofluorescence |
| 8987 | s-cmvavi | index | index | 120 | 111 | 2% | name+unit+values | 0 | [0.07, 0.34, 0.483, 0.55, 0.594, 0.625, 0.66, 0.69, 0.73] |  |  |  | S -Cytomegalovirus, vasta-aineet, aviditeetti |  | Serum |  | Cytomegalovirus IgG Ab avidity [Ratio] in Serum |
| 8988 | s-cmvavi |  |  | 5319 | 4058 | 98% | name+values | 85.34 | [0.584, 3, 65, 79.9, 84, 87, 89, 91, 94] |  | N[2713] | ABOVE <1%, BELOW <1% | S -Cytomegalovirus, vasta-aineet, aviditeetti |  | Serum |  | Cytomegalovirus IgG Ab avidity [Ratio] in Serum |
| 8989 | s-cytomegalovirus,vasta-aineet,aviditeetti |  |  | 142 | 121 | 100% | name | 94.37 |  |  |  |  |  |  | Serum |  | Cytomegalovirus IgG Ab avidity in Serum |
| 8990 | s-dna,vasta-aineet(natiivi) |  |  | 405 | 278 | 91% | name | 100 |  |  | N[21] | BELOW 8% |  |  | Serum |  | DNA double stranded Ab in Serum |
| 8991 | s-ebvavi | % | % | 233 | 210 | 6% | name+unit+values | 0 | [8, 12, 20, 31, 42, 56, 65, 75, 83] |  | N[71] |  | S -Epstein-Barrin virus, vasta-aineet, aviditeetti |  | Serum |  | Epstein Barr virus IgG Ab avidity [Ratio] in Serum |
| 8992 | s-ebvavi |  |  | 3882 | 3185 | 94% | name | 100 |  |  | N[2391] |  | S -Epstein-Barrin virus, vasta-aineet, aviditeetti |  | Serum |  | Epstein Barr virus IgG Ab avidity in Serum |
| 8993 | s-hi-virus,vasta-aineet,päivystystutkimus |  |  | 220 | 214 | 100% | name | 100 |  |  | N[51] |  |  |  | Serum |  | HIV 1+2 Ab [Presence] in Serum |
| 8994 | s-histoni,vasta-aineet,immunoblotting-tekniikka |  |  | 244 | 224 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Histone Ab [Presence] in Serum by Immunoblot |
| 8995 | s-jo1,vasta-aineet,immunoblotting-tekniikka |  |  | 244 | 224 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Jo-1 Ab [Presence] in Serum by Immunoblot |
| 8996 | s-keliakia,vasta-ainetutkimus |  |  | 1276 | 1239 | 100% | name | 100 |  |  | N[19] |  |  |  | Serum |  | Tissue transglutaminase Ab in Serum |
| 8997 | s-keliakia,vasta-ainetutkimus,seerumista |  |  | 278 | 258 | 100% | name | 100 |  |  | N[116] |  |  |  | Serum |  | Tissue transglutaminase Ab in Serum |
| 8998 | s-leuabco |  |  | 126 | 94 | 100% | name | 100 |  |  |  |  | S-Leukosyyttivasta-aineet, sytotoksiset, seulonta |  | Serum |  | Leukocyte cytotoxic Ab [Presence] in Serum |
| 8999 | s-leuabi |  |  | 4273 | 1204 | 100% | name | 100 |  |  | N[1247] |  | S -Leukosyyttivasta-aineet, luokka I, IgG, tunnistus |  | Serum |  | HLA class I IgG Ab [Identifier] in Serum |
| 9000 | s-leuabii |  |  | 3193 | 827 | 100% | name | 100 |  |  | N[911] |  | S -Leukosyyttivasta-aineet, luokka II, IgG, tunnistus |  | Serum |  | HLA class II IgG Ab [Identifier] in Serum |
| 9001 | s-leuabpr | form | form | 378 | 96 | 4% | name+unit | 100 |  |  |  |  | S- Leukosyyttivasta-aineet, paneelireaktiiviset, IgG |  | Serum |  | HLA panel reactive IgG Ab in Serum |
| 9002 | s-leuabpr |  |  | 9130 | 2095 | 96% | name | 100 |  |  | N[2635] |  | S- Leukosyyttivasta-aineet, paneelireaktiiviset, IgG |  | Serum |  | HLA panel reactive IgG Ab in Serum |
| 9003 | s-leukabo |  |  | 7949 | 1831 | 100% | name | 100 |  |  | N[2143];A[434] |  | S -Leukosyyttivasta-aineet, IgG, seulonta |  | Serum |  | HLA IgG Ab [Presence] in Serum |
| 9004 | s-leukosyyttivasta-aineet,elinsiirtoaodottava |  |  | 344 | 90 | 100% | name | 100 |  |  | N[91] |  |  |  | Serum |  | HLA Ab in Serum |
| 9005 | s-leukosyyttivasta-aineet,paneelireaktiiviset,igg |  |  | 140 | 42 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | HLA panel reactive IgG Ab in Serum |
| 9006 | s-p-anca-vasta-aineet,immunofluoresenssi |  |  | 1137 | 1038 | 99% | name | 100 |  |  | N[271] | NEG 5% |  |  | Serum |  | Neutrophil cytoplasmic Ab.perinuclear in Serum by Immunofluorescence |
| 9007 | s-parvavi |  |  | 638 | 500 | 98% | name | 95.77 |  |  | N[278] |  | S -Parvovirus, vasta-aineet, aviditeetti |  | Serum |  | Parvovirus B19 IgG Ab avidity in Serum |
| 9008 | s-puumavi |  |  | 1922 | 1745 | 100% | name | 99.17 |  |  | N[703] |  | S -Puumala-virus, vasta-aineet, aviditeetti |  | Serum |  | Puumala virus IgG Ab avidity in Serum |
| 9009 | s-sentromeeri,vasta-aineet,immunoblotting-tekni |  |  | 244 | 224 | 100% | name | 100 |  |  |  | POS 4%, NEG 96% |  |  | Serum |  | Centromere Ab [Presence] in Serum by Immunoblot |
| 9010 | s-sm(smith),vasta-aineet,immunoblotting-teknii |  |  | 244 | 224 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot |
| 9011 | s-toxoavi |  |  | 2879 | 2448 | 98% | name+values | 96.98 | [0.4, 0.46, 0.53, 0.56, 0.64, 7, 51, 76, 84] |  | N[1385] |  | S -Toxoplasma, vasta-aineet, aviditeetti |  | Serum |  | Toxoplasma gondii IgG Ab avidity [Ratio] in Serum |
| 9012 | s-tuma,vasta-aineet,analyysi |  |  | 204 | 195 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Nuclear Ab in Serum |
| 9013 | s-varizella-zostervirus,vasta-aineet,lausunto |  |  | 103 | 102 | 100% | name | 100 |  |  | N[87];A[16] |  |  |  | Serum |  | Varicella zoster virus Ab [Interpretation] in Serum |
| 9014 | s-vaskuliittivasta-aineet,pakettitutkimus |  |  | 113 | 104 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Neutrophil cytoplasmic and Myeloperoxidase and Proteinase 3 Ab panel - Serum |
| 9015 | skleroderma70,vasta-aineet,seerumista |  |  | 230 | 219 | 97% | name | 100 |  |  |  | BELOW 20% |  |  |  |  | Scl-70 extractable nuclear Ab in Serum |
| 9016 | sm,vasta-aineet,seerumista |  |  | 275 | 253 | 94% | name | 100 |  |  |  |  |  |  |  |  | Smith extractable nuclear Ab in Serum |
| 9017 | tuma,vasta-aineet,seerumista |  |  | 154 | 138 | 81% | name | 100 |  |  |  | NEG 45%, BELOW 21% |  |  |  |  | Nuclear Ab in Serum |
| 9018 | tuma,vasta-aineet,tyypitys,seerumista |  |  | 272 | 223 | 100% | name | 100 |  |  | A[30] | POS 15%, NEG 67% |  |  |  |  | Nuclear Ab [Presence] in Serum |

