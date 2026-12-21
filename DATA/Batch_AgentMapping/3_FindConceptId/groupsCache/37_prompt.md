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
Here is group 37.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3046519 | Ej Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 39,120 |
| 3046209 | OJ Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 13,910 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 255,264,390 |
| 3017362 | Filaria Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3033533 | Heterophile Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 1,320,340 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 263,055,230 |
| 3028432 | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 0 |
| 3021082 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 20,860 |
| 3030635 | PL-7 Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 14,560 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 3019832 | Treponema pallidum Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 2,043,280 |
| 3028299 | Trichinella spiralis Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3026493 | Urate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,228,620 |
| 3046684 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.968 | 6,540 |
| 3013924 | Clostridium tetani IgG Ab [Units/volume] in Serum | LOINC | TRUE |  | 0.966 | 0 |
| 3045439 | Clostridium tetani toxoid Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.962 | 22,900 |
| 3031881 | Trichinella spiralis Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 0 |
| 3018786 | Clostridium tetani toxoid IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.960 | 9,740 |
| 3040489 | Toxocara sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 0 |
| 3008230 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 5,430 |
| 40761804 | Gliadin peptide IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 214,350 |
| 1988317 | Clostridium tetani toxoid IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.953 | 0 |
| 3016888 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.952 | 5,430 |
| 3027238 | Thyroperoxidase Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.952 | 2,028,510 |
| 3035243 | Filaria Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 0 |
| 3010521 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.951 | 102,470 |
| 3035420 | Mycoplasma pneumoniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 5,340 |
| 3016357 | Mycoplasma pneumoniae IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 0 |
| 3011330 | Toxocara canis Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 3023534 | Trichinella spiralis IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 3023158 | Filaria IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 3039183 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 39,120 |
| 3007414 | Filaria Ab [Units/volume] in Serum by Hemagglutination | LOINC | TRUE | 10*3.[arb'U]/L | 0.944 | 0 |
| 3011520 | Treponema pallidum Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.940 | 261,010 |
| 40761802 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.939 | 0 |
| 3039869 | Mycoplasma pneumoniae Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 0 |
| 40761803 | Gliadin peptide IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 250,340 |
| 3004786 | Treponema pallidum Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.939 | 82,360 |
| 3044883 | Borrelia burgdorferi IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.938 | 362,220 |
| 3043467 | Toxocara sp Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 6,350 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 3020946 | Heterophile Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.935 | 253,680 |
| 3022109 | Rabies virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.935 | 0 |
| 40766189 | Gliadin peptide IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 32,790 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 3011981 | Treponema pallidum IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.932 | 1,142,110 |
| 40759863 | PL-7 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.931 | 8,540 |
| 3034959 | Clostridium tetani toxoid Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.931 | 4,640 |
| 3030731 | Filaria IgG1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 3026802 | Heterophile Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.929 | 21,450 |
| 3019600 | Filaria IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.929 | 0 |
| 40761864 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 0 |
| 3043126 | Trichinella sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 42528824 | Thyrotropin receptor Ab [Presence] in Serum | LOINC | TRUE |  | 0.926 | 0 |
| 3024623 | Toxocara canis IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 0 |
| 3024286 | Treponema pallidum Ab [Presence] in Serum by Immobilization | LOINC | TRUE |  | 0.925 | 0 |
| 3041972 | Borrelia burgdorferi 49736 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 0 |
| 3025090 | Borrelia burgdorferi Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 2,360 |
| 3040010 | Toxocara canis IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.924 | 0 |
| 3001770 | Rabies virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.924 | 0 |
| 3017559 | Toxocara canis Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3045068 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.923 | 4,630 |
| 3039868 | Borrelia burgdorferi 49736 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 0 |
| 3020022 | Filaria IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 0 |
| 3035695 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.922 | 250,920 |
| 3018517 | Mitochondria Ab [Presence] in Serum | LOINC | TRUE |  | 0.921 | 190,160 |
| 3037556 | Urate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.921 | 38,093,470 |
| 3028061 | Treponema pallidum Ab [Presence] in Serum by Hemagglutination | LOINC | TRUE |  | 0.920 | 170,480 |
| 3003966 | Gliadin IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.920 | 72,770 |
| 3029699 | Filaria IgG2 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 0 |
| 3016587 | Treponema sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.919 | 23,850 |
| 3030520 | Filaria IgG3 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 0 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.917 | 153,493,630 |
| 3021408 | Trichinella spiralis IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.917 | 0 |
| 3965091 | Gliadin peptide IgA+IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.917 | 0 |
| 3046383 | Heterophile Ab [Presence] in Control Serum | LOINC | TRUE |  | 0.917 | 0 |
| 1761598 | Borrelia burgdorferi.VlsE1+pepC10 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.916 | 1,500 |
| 648858 | Trichinella spiralis Ab [Measurement] in Serum | LOINC | FALSE |  | 0.916 | 0 |
| 3002814 | Trichinella spiralis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.916 | 0 |
| 3013461 | Toxocara canis IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.916 | 0 |
| 3045020 | Borrelia burgdorferi IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 0 |
| 3001463 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 6,430 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.915 | 137,788,160 |
| 3004772 | Treponema pallidum Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.915 | 518,360 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 1,283,810 |
| 40766183 | Gliadin peptide IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.914 | 39,580 |
| 3017558 | Chlamydophila pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.913 | 1,100 |
| 3018441 | Toxocara canis IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.913 | 0 |
| 40760151 | Treponema pallidum Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.912 | 0 |
| 42870556 | OJ Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.912 | 8,530 |
| 645270 | Filaria Ab [Measurement] in Serum | LOINC | FALSE |  | 0.912 | 0 |
| 3041955 | Toxocara canis Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.912 | 0 |
| 3035973 | Thyroperoxidase IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.911 | 17,990 |
| 40759598 | Thyroperoxidase Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.911 | 99,600 |
| 3013437 | Mycoplasma pneumoniae IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 0 |
| 42870530 | Heterophile Ab [Presence] in Blood by Immunoassay | LOINC | TRUE |  | 0.910 | 0 |
| 36660727 | Heterophile Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.909 | 0 |
| 42529529 | Ej Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.908 | 0 |
| 3010055 | Treponema pallidum Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.908 | 0 |
| 3017726 | Gliadin Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.907 | 8,710 |
| 3030939 | PL-12 Ab [Presence] in Serum | LOINC | TRUE |  | 0.907 | 14,500 |
| 3026395 | Mycoplasma pneumoniae Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.906 | 18,210 |
| 3046303 | Trichinella sp IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.905 | 0 |
| 37020636 | Mycoplasma pneumoniae Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.905 | 0 |
| 36031415 | Gliadin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.905 | 0 |
| 3009486 | Mycoplasma pneumoniae Ab [Titer] in Cerebral spinal fluid by Complement fixation | LOINC | TRUE | 1 | 0.904 | 0 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.903 | 158,057,640 |
| 3036480 | Mycoplasma pneumoniae Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.902 | 0 |
| 3037820 | Gliadin IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.902 | 78,960 |
| 3033090 | Heterophile Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.902 | 0 |
| 3010967 | Trichinella sp IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.902 | 0 |
| 646518 | Clostridium tetani toxoid Ab [Measurement] in Serum | LOINC | FALSE |  | 0.901 | 0 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 2,504,440 |
| 3017531 | Toxocara canis IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.900 | 0 |
| 3044630 | ABO and Rh group panel - Blood | LOINC | TRUE |  | 0.900 | 519,720 |
| 3001660 | Gliadin IgM Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.899 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 3027545 | Mycoplasma pneumoniae Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.898 | 0 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 3005730 | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE | 1 | 0.897 | 0 |
| 648182 | Rabies virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.896 | 0 |
| 3015352 | Thyroperoxidase Ab [Units/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 97,480 |
| 648694 | Thyrotropin receptor Ab [Measurement] in Serum | LOINC | FALSE |  | 0.895 | 0 |
| 40760525 | Mitochondria Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.894 | 0 |
| 3032307 | Rabies virus Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 0 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 1,335,220 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 3010004 | Heterophile Ab [Presence] in Serum by Sheep Cell Agglutination | LOINC | TRUE |  | 0.890 | 9,490 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,990,990 |
| 3028873 | Trichinella sp IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.890 | 0 |
| 42868500 | Enterovirus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.888 | 0 |
| 3041139 | Rabies virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.888 | 0 |
| 3034770 | Mitochondria Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.887 | 85,270 |
| 3032917 | Immature eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3031141 | Monocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 1,329,820 |
| 3028566 | Urate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.886 | 0 |
| 648030 | Heterophile Ab [Measurement] in Serum | LOINC | FALSE |  | 0.886 | 0 |
| 645442 | OJ Ab [Measurement] in Serum | LOINC | FALSE |  | 0.885 | 0 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 3031781 | Immature monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 646093 | Mitochondria Ab [Measurement] in Serum | LOINC | FALSE |  | 0.882 | 0 |
| 3027379 | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation --2nd specimen | LOINC | TRUE | 1 | 0.882 | 0 |
| 3034702 | Rabies virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.882 | 0 |
| 3048570 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum --1st specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.882 | 0 |
| 44787042 | Monocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 42529566 | Thyroperoxidase IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 2,990 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3025760 | Thyroperoxidase IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.879 | 0 |
| 40763587 | Mycoplasma pneumoniae Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.878 | 0 |
| 3049540 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum --2nd specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 0 |
| 42529058 | PL-7 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.877 | 0 |
| 3032069 | Thyrotropin Ab [Presence] in Serum | LOINC | TRUE |  | 0.877 | 7,340 |
| 3005277 | Mitochondria Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.877 | 94,480 |
| 3021778 | Mycoplasma pneumoniae IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.876 | 1,950 |
| 647596 | PL-7 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.875 | 0 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3027874 | Urate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.874 | 27,490 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 44787047 | Eosinophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.871 | 0 |
| 3043429 | Thyroperoxidase Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.871 | 73,150 |
| 647936 | Urate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.870 | 0 |
| 3017044 | Thyrotropin receptor Ab [Units/volume] in Serum | LOINC | TRUE | [iU]/L | 0.869 | 268,030 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 40761127 | Rabies virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.868 | 0 |
| 40766093 | Thyroperoxidase Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.868 | 95,280 |
| 648215 | Thyroperoxidase Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.867 | 0 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3026260 | Monocytes Abnormal [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.865 | 7,850 |
| 3008797 | Heterophile Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.864 | 2,020 |
| 3013968 | Basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.862 | 0 |
| 3011617 | Mitochondria Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.862 | 11,440 |
| 649313 | Ej Ab [Measurement] in Serum | LOINC | FALSE |  | 0.860 | 0 |
| 3033086 | Enterovirus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.859 | 0 |
| 40759864 | PL-12 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.859 | 8,540 |
| 3008520 | Urate [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.858 | 1,860 |
| 3031805 | Promonocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.858 | 66,730 |
| 1617492 | Rabies virus Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.857 | 0 |
| 3048888 | OJ Ab [Presence] in Serum by Radioimmunoprecipitation assay (RIPA) | LOINC | TRUE |  | 0.856 | 1,690 |
| 3044036 | Mitochondria M4 Ab [Presence] in Serum | LOINC | TRUE |  | 0.856 | 0 |
| 3005413 | Rabies virus Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.855 | 0 |
| 1091206 | PL-7 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.U/L | 0.855 | 0 |
| 37173372 | Rabies virus antibody in serum qualitative result | SNOMED | TRUE |  | 0.854 | 0 |
| 3965145 | Mitochondria M2-3E Ab [Presence] in Serum | LOINC | TRUE |  | 0.854 | 0 |
| 37172360 | Enterovirus IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.853 | 0 |
| 3044037 | Mitochondria M9 Ab [Presence] in Serum | LOINC | TRUE |  | 0.850 | 0 |
| 3001981 | E Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.849 | 6,100 |
| 42868498 | Enterovirus IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.849 | 0 |
| 3016156 | Mitochondria M2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.848 | 190,200 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.847 | 25,700 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.846 | 252,239,060 |
| 1091390 | OJ Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.846 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.845 | 0 |
| 646767 | Enterovirus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.841 | 0 |
| 3003810 | PM-SCL extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.838 | 2,040 |
| 3049001 | Basement membrane zone Ab [Presence] in Serum | LOINC | TRUE |  | 0.837 | 0 |
| 40768021 | He Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 3052971 | Ej Ab [Presence] in Serum by Radioimmunoprecipitation assay (RIPA) | LOINC | TRUE |  | 0.837 | 2,160 |
| 3032072 | Eosinophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.836 | 1,110 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 3012713 | Urate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.833 | 0 |
| 3025123 | LW Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.832 | 0 |
| 44807525 | Enterovirus IgG antibody/total antibody measurement | SNOMED | TRUE |  | 0.832 | 0 |
| 3037225 | Intercellular substance Ab [Presence] in Serum | LOINC | TRUE |  | 0.830 | 13,030 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.830 | 8,090 |
| 40757291 | Ki Ab [Presence] in Serum | LOINC | TRUE |  | 0.829 | 0 |
| 40760528 | Thyrotropin receptor Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [iU]/L | 0.829 | 42,380 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.829 | 109,190 |
| 3042301 | Urate [Moles/volume] in Synovial fluid | LOINC | TRUE | umol/L | 0.828 | 0 |
| 21491327 | Allopurinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 0 |
| 3046961 | Epidermis Ab [Presence] in Serum | LOINC | TRUE |  | 0.825 | 0 |
| 43055558 | PM-SCL-75 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.823 | 0 |
| 4198582 | Enterovirus IgM level | SNOMED | TRUE |  | 0.822 | 0 |
| 3044649 | Blood type and Indirect antibody screen panel - Blood | LOINC | TRUE |  | 0.819 | 591,100 |
| 3016608 | B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 1091391 | Ej Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.819 | 0 |
| 3022634 | Basement membrane IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.818 | 0 |
| 3009924 | Helminth IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.814 | 0 |
| 1988087 | Thyrotropin blocking Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.814 | 0 |
| 3016597 | I Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 3028091 | Thyrotropin blocking Ab [Units/volume] in Serum | LOINC | TRUE | % | 0.812 | 0 |
| 3966040 | Es^a Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 3000452 | Basement membrane IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.811 | 0 |
| 40766097 | Thyrotropin receptor Ab [Units/volume] in Body fluid | LOINC | TRUE | [iU]/L | 0.810 | 0 |
| 3004818 | Ascaris sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.810 | 0 |
| 3041679 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.809 | 0 |
| 3001270 | Basement membrane Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.809 | 0 |
| 3007647 | Enterovirus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.809 | 0 |
| 40759840 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.808 | 0 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.807 | 0 |
| 3003351 | S Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.802 | 2,280 |
| 3043485 | Basement membrane IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.801 | 0 |
| 3041973 | Echovirus IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.801 | 0 |
| 21491243 | Platelet aggregation thrombin receptor activating peptide-6 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.800 | 0 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.798 | 27,120 |
| 1001763 | ABO and Rh group panel - Cord blood | LOINC | TRUE |  | 0.797 | 0 |
| 3006499 | Thyrotropin binding inhibitory immunoglobulins [Presence] in Serum | LOINC | TRUE |  | 0.796 | 1,090 |
| 3016762 | Intercellular substance Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.795 | 0 |
| 648010 | Basement membrane Ab [Measurement] in Serum | LOINC | FALSE |  | 0.794 | 0 |
| 3006486 | P Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.793 | 0 |
| 1001606 | ABO and Rh group post transfusion reaction panel - Blood | LOINC | TRUE |  | 0.793 | 0 |
| 3017897 | Schistosoma sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.792 | 0 |
| 3039998 | Platelet aggregation arachidonate induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.790 | 28,290 |
| 3010350 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.789 | 29,030 |
| 3005824 | Mi sup(a) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.788 | 0 |
| 1002448 | ABO and Rh group panel - Blood from Blood product unit | LOINC | TRUE |  | 0.787 | 0 |
| 3015350 | Toxocara sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.787 | 0 |
| 3033229 | Signal Recognition Particle (SRP) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.787 | 14,980 |
| 1002387 | ABO and Rh group during infancy panel - Blood | LOINC | TRUE |  | 0.786 | 0 |
| 42529588 | OJ Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.786 | 1,560 |
| 40761166 | Jr sup(a) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.785 | 0 |
| 3965285 | Dr^a Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.783 | 0 |
| 3042234 | Platelet aggregation ADP induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.781 | 6,530 |
| 3012905 | Yt sup(b) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.777 | 0 |
| 40761162 | Go sup(a) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.777 | 0 |
| 646665 | PM-SCL extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.777 | 0 |
| 21491241 | Platelet aggregation collagen induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.777 | 0 |
| 40761177 | Yk sup(a) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.775 | 0 |
| 21491244 | Platelet aggregation adenosine diphosphate+prostaglandin E1 induced [Units/volume] in Blood | LOINC | TRUE | 10*3.[arb'U]/L | 0.770 | 0 |
| 1001526 | Blood group antigens panel - Red Blood Cells | LOINC | TRUE |  | 0.768 | 0 |
| 40759140 | Platelet aggregation thrombin induced ATP secretion in Blood --1 U/mL | LOINC | TRUE |  | 0.767 | 0 |
| 3021204 | Schistosoma mansoni Ab [Presence] in Serum | LOINC | TRUE |  | 0.764 | 0 |
| 3966679 | Jo sup(a) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.764 | 0 |
| 3013403 | Strongyloides stercoralis IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.762 | 1,170 |
| 3042918 | Ascaris sp IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.760 | 0 |
| 3050758 | Platelet aggregation arachidonate induced [Units/volume] in Platelet rich plasma | LOINC | TRUE | [arb'U] | 0.759 | 32,370 |
| 42529265 | OJ IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.758 | 0 |
| 3022802 | Platelet aggregation thrombin induced [Units threshold] in Platelet rich plasma | LOINC | TRUE |  | 0.758 | 0 |
| 3007189 | Brugia malayi Ab [Presence] in Serum | LOINC | TRUE |  | 0.757 | 0 |
| 3017423 | Schistosoma sp Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.756 | 0 |
| 3017800 | H Ab [Presence] in Serum | LOINC | TRUE |  | 0.755 | 0 |
| 1002100 | ABO and Rh group post hematopoietic stem cell transplant panel - Blood | LOINC | TRUE |  | 0.753 | 0 |
| 3048603 | Platelet aggregation ADP induced [Units/volume] in Platelet rich plasma | LOINC | TRUE | [arb'U] | 0.749 | 33,770 |
| 40759141 | Platelet aggregation thrombin induced ATP secretion in Blood --5 U/mL | LOINC | TRUE |  | 0.747 | 0 |
| 1001651 | Rh antigens and K Ag panel - Blood | LOINC | TRUE |  | 0.744 | 0 |
| 4098070 | Blood group antibody screening | SNOMED | TRUE |  | 0.743 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1711 | -ej-ab |  |  | 819 | 714 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  | Antibodies | EJ Ab [Presence] in Serum |
| 1712 | -oj-ab |  |  | 819 | 714 | 100% | name | 100 |  |  |  |  |  |  |  | Antibodies | OJ Ab [Presence] in Serum |
| 1713 | b-eosabs | e9/l | e9/l | 1670 | 403 | 95% | name+unit+values | 0 | [0, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.3, 0.4] | AF[0,0.5] | A[71] |  |  |  | Blood |  | Eosinophils [#/volume] in Blood |
| 1714 | b-ly/abs | e9/l | e9/l | 2103 | 642 | 100% | name+unit+values | 0 | [1.01, 1.24, 1.47, 1.65, 1.83, 2.01, 2.2, 2.5, 2.99] |  |  |  |  |  | Blood |  | Lymphocytes [#/volume] in Blood |
| 1715 | b-mo/abs | e9/l | e9/l | 2103 | 642 | 100% | name+unit+values | 0 | [0.37, 0.43, 0.49, 0.53, 0.58, 0.64, 0.69, 0.77, 0.91] |  |  |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 1716 | b-trap | auc | auc | 392 | 103 | 100% | name+unit+values | 0 | [29, 40, 50, 59, 68, 79, 95, 107, 126] |  | N[141];A[8];L[196];H[27] |  |  |  | Blood |  | Platelet aggregation.TRAP induced [Units] in Blood |
| 1717 | b-vr+vrab |  |  | 11938 | 11015 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | ABO and Rh group and Antibody screen panel - Blood |
| 1718 | ej-ab |  |  | 1434 | 1287 | 100% | name | 100 |  |  | N[26] | NEG 91% |  |  |  | Antibodies | EJ Ab [Presence] in Serum |
| 1719 | oj-ab |  |  | 1433 | 1286 | 100% | name | 100 |  |  | N[26] | NEG 91% |  |  |  | Antibodies | OJ Ab [Presence] in Serum |
| 1720 | p-urarasb | umol/l | umol/l | 373 | 125 | 44% | name+unit+values | 0 | [31, 40, 54, 68, 91, 113, 148, 205, 293] |  | N[47];A[130];L[133] |  |  |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 1721 | p-urarasb |  |  | 474 | 125 | 56% | name | 100 |  |  | A[261];L[187] | BELOW 98% |  |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 1722 | s-clteabg | iu/ml | iu/ml | 128 | 122 | 74% | name+unit+values | 0 | [0.2, 0.4, 0.7, 1.1, 1.4, 2, 2.4, 3.9, 5.3] |  | A[6] |  |  |  | Serum |  | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum |
| 1723 | s-ejab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] |  |  |  | Serum | Qualitative test (also semi-quantitative) | EJ Ab [Presence] in Serum |
| 1724 | s-enteabg |  |  | 132 | 120 | 86% | name | 100 |  |  | N[34] | NEG 53%, BELOW 36% |  |  | Serum |  | Enterovirus IgG Ab in Serum |
| 1725 | s-filaab. | od | od | 150 | 138 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0.36] |  | N[44] |  |  |  | Serum |  | Filaria Ab [Units/volume] in Serum |
| 1726 | s-glpepabg | au | au | 181 | 176 | 42% | name+unit+values | 0 | [2, 2, 5, 8, 10, 12, 16, 20, 38] |  |  |  |  |  | Serum |  | Gliadin peptide.deamidated IgG Ab [Units/volume] in Serum |
| 1727 | s-glpepabg |  |  | 243 | 227 | 56% | name | 96.3 |  |  | A[9] | BELOW 96% |  |  | Serum |  | Gliadin peptide.deamidated IgG Ab [Units/volume] in Serum |
| 1728 | s-ihoab |  |  | 2634 | 2087 | 100% | name | 100 |  |  | N[461] |  |  |  | Serum |  | Skin basement membrane and intercellular substance Ab [Presence] in Serum |
| 1729 | s-matoab |  |  | 308 | 273 | 100% | name | 100 |  |  | N[53] |  |  |  | Serum |  | Helminth Ab [Presence] in Serum |
| 1730 | s-mito-ab |  |  | 385 | 355 | 98% | name | 100 |  | AF[,40] AM[,40] | A[12] | NEG 69%, BELOW 28% |  |  | Serum | Antibodies | Mitochondrial Ab in Serum |
| 1731 | s-monabo |  |  | 173 | 161 | 100% | name | 100 |  |  | A[17] | NEG 87% |  |  | Serum |  | Heterophile Ab [Presence] in Serum |
| 1732 | s-mpnabcf |  |  | 110 | 95 | 89% | name | 100 |  |  |  |  |  |  | Serum |  | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation |
| 1733 | s-mypabm-o |  |  | 1355 | 1272 | 100% | name | 100 |  |  |  | POS 4%, NEG 96% |  |  | Serum | Qualitative test (also semi-quantitative) | Mycoplasma pneumoniae IgM Ab [Presence] in Serum |
| 1734 | s-ojab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] |  |  |  | Serum | Qualitative test (also semi-quantitative) | OJ Ab [Presence] in Serum |
| 1735 | s-pl7ab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | POS 3%, NEG 96% |  |  | Serum | Qualitative test (also semi-quantitative) | PL-7 Ab [Presence] in Serum |
| 1736 | s-pm75abo |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | POS 2%, NEG 97% |  |  | Serum |  | PM/Scl-75 Ab [Presence] in Serum |
| 1737 | s-raab |  |  | 142 | 119 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Rabies virus Ab in Serum |
| 1738 | s-srpab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | POS <1%, NEG 99% |  |  | Serum | Qualitative test (also semi-quantitative) | SRP Ab [Presence] in Serum |
| 1739 | s-tocaab. | od | od | 150 | 138 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[45] |  |  |  | Serum |  | Toxocara Ab [Units/volume] in Serum |
| 1740 | s-tpo-ab |  |  | 213 | 201 | 71% | name | 82.63 |  | AF[,25] AM[,25] | A[41] | ABOVE 5%, BELOW 72% |  |  | Serum | Antibodies | Thyroid peroxidase Ab [Units/volume] in Serum |
| 1741 | s-trspab. | od | od | 150 | 138 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[46] |  |  |  | Serum |  | Trichinella spiralis Ab [Units/volume] in Serum |
| 1742 | s-tsh-abr | mu/l | mu/l | 2402 | 947 | 88% | name+unit+values | 0 | [0.52, 0.75, 0.97, 1.22, 1.5, 1.83, 2.29, 3.13, 4.95] |  | N[115] |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1743 | s-tsh-abr |  |  | 316 | 224 | 12% | name | 91.46 |  |  | N[39] |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 1744 | s-tyrab |  |  | 253 | 235 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Thyrotropin receptor Ab in Serum |
| 1745 | s-viseabg |  |  | 817 | 646 | 95% | name+values | 73.19 | [13, 18, 25, 35, 43, 57, 83, 124, 175] | AF[,10] AM[,10] | N[80];A[147];H[92] | ABOVE 4%, BELOW 24% |  |  | Serum |  | Borrelia burgdorferi VlsE IgG Ab [Units/volume] in Serum |
| 1746 | s-viseabm | au/ml | au/ml | 128 | 107 | 14% | name+unit+values | 0 | [7, 7, 8, 11, 12, 14, 15, 17, 23] |  | A[15] |  |  |  | Serum |  | Borrelia burgdorferi VlsE IgM Ab [Units/volume] in Serum |
| 1747 | s-viseabm |  |  | 765 | 601 | 86% | name+values | 63.66 | [8, 13, 17, 22, 25, 30, 34, 45, 73] | AF[,18] AM[,18] | N[88];A[154];H[76] | ABOVE 5%, BELOW 10% |  |  | Serum |  | Borrelia burgdorferi VlsE IgM Ab [Units/volume] in Serum |
| 1748 | s-vlseabg | au/ml | au/ml | 1332 | 980 | 23% | name+unit+values | 0 | [8, 12, 17, 25, 36, 55, 80, 117, 173] | AF[,10] AM[,10] MF[,10] MM[,10] | N[66];A[549];H[559] |  |  |  | Serum |  | Borrelia burgdorferi VlsE IgG Ab [Units/volume] in Serum |
| 1749 | s-vlseabg |  |  | 4486 | 3833 | 77% | name+values | 95.32 | [8, 12, 16, 22, 34, 47, 64, 79, 156] | AF[,10] AM[,10] MF[,10] MM[,10] | N[2410];A[141];H[260] | ABOVE 5%, BELOW 36% |  |  | Serum |  | Borrelia burgdorferi VlsE IgG Ab [Units/volume] in Serum |
| 1750 | s-vlseabm | au/ml | au/ml | 2311 | 1766 | 40% | name+unit+values | 0 | [7, 9, 12, 15, 18, 22, 29, 41, 66] | AF[,18] AM[,18] MF[,18] MM[,18] | N[410];A[634];H[502] |  |  |  | Serum |  | Borrelia burgdorferi VlsE IgM Ab [Units/volume] in Serum |
| 1751 | s-vlseabm |  |  | 3502 | 3068 | 60% | name+values | 89.41 | [7, 9, 12, 16, 19, 24, 32, 38, 76] | AF[,18] AM[,18] MF[,18] MM[,18] | N[2116];A[103];H[259] | ABOVE 5%, BELOW 15% |  |  | Serum |  | Borrelia burgdorferi VlsE IgM Ab [Units/volume] in Serum |
| 1752 | trpaab. |  |  | 527 | 524 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Treponema pallidum Ab [Presence] in Serum |

