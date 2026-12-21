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
Here is group 137.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3046519 | Ej Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 39,120 |
| 3046209 | OJ Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 13,910 |
| 3022761 | Ku Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 30,750 |
| 3030939 | PL-12 Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 14,500 |
| 3030635 | PL-7 Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 14,560 |
| 646597 | MDA5 Ab [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.975 | 0 |
| 648729 | TIF1-gamma Ab [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.962 | 0 |
| 40768023 | Ku Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.958 | 2,160 |
| 648947 | NXP-2 Ab [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.953 | 0 |
| 648992 | SAE-1 Ab [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.953 | 0 |
| 648852 | MDA5 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.936 | 0 |
| 646529 | TIF1-gamma IgG Ab [Presence] in Serum by Immunoassay | LOINC | FALSE |  | 0.932 | 0 |
| 40759863 | PL-7 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.931 | 8,540 |
| 3013637 | Mi-2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.928 | 15,100 |
| 40759864 | PL-12 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.928 | 8,540 |
| 42529582 | MDA5 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.919 | 4,740 |
| 42528593 | TIF1-gamma Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.914 | 4,730 |
| 42870556 | OJ Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.912 | 8,530 |
| 646881 | TIF1-gamma Ab [Measurement] in Serum | LOINC | FALSE |  | 0.911 | 0 |
| 42529529 | Ej Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.908 | 0 |
| 3045238 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.908 | 1,540 |
| 1091126 | MDA5 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.U/L | 0.908 | 0 |
| 3013023 | Jo-1 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.907 | 100,380 |
| 42529123 | TIF1-gamma IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.895 | 0 |
| 42870555 | Ku Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.892 | 0 |
| 645442 | OJ Ab [Measurement] in Serum | LOINC | FALSE |  | 0.885 | 0 |
| 40759862 | Mi-2 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.884 | 0 |
| 1091380 | TIF1-gamma Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.883 | 0 |
| 42529125 | Mi-2 alpha IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.882 | 0 |
| 647991 | PL-12 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.880 | 0 |
| 42529058 | PL-7 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.877 | 0 |
| 647596 | PL-7 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.875 | 0 |
| 1091223 | PL-12 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.U/L | 0.874 | 0 |
| 42528691 | MDA5 IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.871 | 0 |
| 42529124 | Mi-2 beta IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.864 | 0 |
| 3003810 | PM-SCL extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.862 | 2,040 |
| 40757291 | Ki Ab [Presence] in Serum | LOINC | TRUE |  | 0.862 | 0 |
| 1260067 | MDA5 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.860 | 0 |
| 649313 | Ej Ab [Measurement] in Serum | LOINC | FALSE |  | 0.860 | 0 |
| 3048888 | OJ Ab [Presence] in Serum by Radioimmunoprecipitation assay (RIPA) | LOINC | TRUE |  | 0.856 | 1,690 |
| 1091206 | PL-7 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.U/L | 0.855 | 0 |
| 646972 | Ku Ab [Measurement] in Serum | LOINC | FALSE |  | 0.854 | 0 |
| 3018576 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.849 | 14,630 |
| 3001981 | E Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.849 | 6,100 |
| 36031500 | TIF1-gamma Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.847 | 2,710 |
| 1091390 | OJ Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.846 | 0 |
| 40759850 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.845 | 8,580 |
| 36306115 | MDA5 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.845 | 11,590 |
| 43055558 | PM-SCL-75 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.842 | 0 |
| 3017916 | Jo-1 extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.837 | 27,120 |
| 40768021 | He Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 3052971 | Ej Ab [Presence] in Serum by Radioimmunoprecipitation assay (RIPA) | LOINC | TRUE |  | 0.837 | 2,160 |
| 40766262 | Jo-1 extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.834 | 0 |
| 36305608 | TIF1-gamma Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.834 | 11,060 |
| 40759840 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.834 | 0 |
| 3006250 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.834 | 0 |
| 3025123 | LW Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.832 | 0 |
| 42529053 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.831 | 0 |
| 3041679 | PM-SCL extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.831 | 0 |
| 36303431 | Mi-2 beta Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.831 | 8,030 |
| 648643 | Jo-1 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.830 | 0 |
| 3005386 | K Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.830 | 2,180 |
| 1988885 | PL-12 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 1,560 |
| 3003351 | S Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.829 | 2,280 |
| 36304323 | Mi-2 alpha Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.829 | 8,030 |
| 647285 | Jo-1 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.828 | 0 |
| 3017651 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.827 | 8,090 |
| 3002134 | U Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.825 | 0 |
| 3014568 | SCL-70 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.823 | 109,190 |
| 40766001 | Ku Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.823 | 0 |
| 647101 | Mi-2 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.822 | 0 |
| 3016608 | B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 40768031 | Sc1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 1091391 | Ej Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.819 | 0 |
| 3016598 | A1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.818 | 0 |
| 4149306 | Jo-1 antibody detected | SNOMED | TRUE |  | 0.818 | 0 |
| 1091317 | Ku Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.817 | 0 |
| 3047171 | Jo-1 extractable nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.816 | 68,440 |
| 3014505 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.816 | 1,220 |
| 37474104 | Jo-1 antibody in serum semi-quantitative result | SNOMED | FALSE |  | 0.816 | 0 |
| 1092020 | Mi-2 Ab [Units/volume] in Serum Qualitative | LOINC | TRUE |  | 0.814 | 0 |
| 3016597 | I Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 3966040 | Es^a Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 42529059 | PM-SCL-100 IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.810 | 0 |
| 21494114 | PM-SCL-100 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.810 | 1,950 |
| 3025726 | SCL-70 extractable nuclear IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.809 | 0 |
| 3050937 | sp100 Ab [Presence] in Serum | LOINC | TRUE |  | 0.807 | 0 |
| 21494115 | PM-SCL-75 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.806 | 0 |
| 3039348 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.805 | 1,380 |
| 3005256 | PM-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.804 | 1,610 |
| 646665 | PM-SCL extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.803 | 0 |
| 40766008 | Mi-2 Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.800 | 0 |
| 3000049 | SCL-70 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.800 | 27,120 |
| 3002717 | M1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.799 | 0 |
| 40758467 | Sd sup(a) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.798 | 0 |
| 3006486 | P Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.793 | 0 |
| 44786981 | MICA*011 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.792 | 0 |
| 44786988 | MICA*002 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.791 | 0 |
| 3029569 | Fibrillarin Ab [Presence] in Serum | LOINC | TRUE |  | 0.791 | 7,990 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.790 | 0 |
| 3005824 | Mi sup(a) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.788 | 0 |
| 3033229 | Signal Recognition Particle (SRP) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.787 | 14,980 |
| 42529588 | OJ Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.786 | 1,560 |
| 3017800 | H Ab [Presence] in Serum | LOINC | TRUE |  | 0.786 | 0 |
| 40761166 | Jr sup(a) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.785 | 0 |
| 40766074 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.784 | 0 |
| 3965285 | Dr^a Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.783 | 0 |
| 3016819 | Reticulin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.777 | 2,490 |
| 3012905 | Yt sup(b) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.777 | 0 |
| 40766175 | Sjogrens syndrome-A extractable nuclear 52kD Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.777 | 0 |
| 40761162 | Go sup(a) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.777 | 0 |
| 40761177 | Yk sup(a) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.775 | 0 |
| 46284203 | Serum SSA 52 (Sjogren's syndrome A 52 kiloDalton) antibody (Ro) concentration measurement | SNOMED | TRUE |  | 0.775 | 0 |
| 3051588 | U1 small nuclear ribonucleoprotein A Ab [Presence] in Serum | LOINC | TRUE |  | 0.771 | 0 |
| 3040499 | Sjogrens syndrome-A extractable nuclear 60kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.771 | 9,190 |
| 42870557 | Ma1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.768 | 0 |
| 3012528 | Ribosomal Ab [Presence] in Serum | LOINC | TRUE |  | 0.767 | 190,160 |
| 3966679 | Jo sup(a) Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.764 | 0 |
| 37172237 | SSA52 (Sjögren's syndrome A 52 kiloDalton) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.761 | 0 |
| 3041131 | U1 small nuclear ribonucleoprotein 70kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.761 | 0 |
| 3010683 | Neuronal nuclear type 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.759 | 4,390 |
| 42529265 | OJ IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.758 | 0 |
| 3021215 | N Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.747 | 2,210 |
| 3965585 | Ge2 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.744 | 0 |
| 40762159 | sp100 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.743 | 0 |
| 3966341 | Kx Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.741 | 0 |
| 3004616 | Nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.741 | 7,356,980 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6273 | -jo-1,vasta-aineet |  |  | 125 | 90 | 100% | name | 100 |  |  |  |  |  |  |  |  | Jo-1 Ab in Serum |
| 6274 | ej-ab,vasta-aine |  |  | 227 | 213 | 100% | name | 100 |  |  |  |  |  |  |  |  | EJ Ab [Presence] in Serum |
| 6275 | jo-1,vasta-aine |  |  | 240 | 226 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Jo-1 Ab [Presence] in Serum |
| 6276 | ku72/86,vasta-aine |  |  | 241 | 227 | 100% | name | 100 |  |  |  | NEG 96% |  |  |  |  | Ku Ab [Presence] in Serum |
| 6277 | mda5,vasta-aine |  |  | 241 | 227 | 100% | name | 100 |  |  |  |  |  |  |  |  | MDA5 Ab [Presence] in Serum |
| 6278 | mi-2a,vasta-aine |  |  | 278 | 261 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mi-2 alpha Ab [Presence] in Serum |
| 6279 | mi-2b,vasta-aine |  |  | 241 | 227 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Mi-2 beta Ab [Presence] in Serum |
| 6280 | nxp2,vasta-aine |  |  | 241 | 227 | 100% | name | 100 |  |  |  |  |  |  |  |  | NXP2 Ab [Presence] in Serum |
| 6281 | oj-ab,vasta-aine |  |  | 240 | 226 | 100% | name | 100 |  |  |  |  |  |  |  |  | OJ Ab [Presence] in Serum |
| 6282 | pl-12,vasta-aine |  |  | 241 | 227 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Placenta |  | PL-12 Ab [Presence] in Serum |
| 6283 | pl-7,vasta-aine |  |  | 241 | 227 | 100% | name | 100 |  |  |  | NEG 96% |  |  | Placenta |  | PL-7 Ab [Presence] in Serum |
| 6284 | pm-sc1100,vasta-aine |  |  | 240 | 226 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | PM-Scl 100 Ab [Presence] in Serum |
| 6285 | pm-sc175,vasta-aine |  |  | 240 | 226 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | PM-Scl 75 Ab [Presence] in Serum |
| 6286 | ro52(ssa),vasta-aine |  |  | 240 | 226 | 100% | name | 100 |  |  |  | NEG 87% |  |  |  |  | SSA-52 (Ro52) Ab [Presence] in Serum |
| 6287 | sae1,vasta-aine |  |  | 241 | 227 | 100% | name | 100 |  |  |  |  |  |  |  |  | SAE1 Ab [Presence] in Serum |
| 6288 | srp,vasta-aine |  |  | 240 | 226 | 100% | name | 100 |  |  |  |  |  |  |  |  | SRP Ab [Presence] in Serum |
| 6289 | tif1y,vasta-aine |  |  | 241 | 227 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | TIF1 gamma Ab [Presence] in Serum |

