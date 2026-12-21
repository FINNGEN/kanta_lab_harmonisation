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
Here is group 150.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3018387 | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 8,510 |
| 3008417 | Mycoplasma pneumoniae IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 9,970 |
| 3021082 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 20,860 |
| 3002823 | Mycoplasma pneumoniae IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3016955 | Mycoplasma pneumoniae IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.979 | 0 |
| 3004915 | Chlamydophila pneumoniae IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.977 | 0 |
| 3031478 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.977 | 170,410 |
| 3006237 | Chlamydophila pneumoniae IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.975 | 0 |
| 3025830 | Chlamydophila pneumoniae IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.975 | 1,440 |
| 3008436 | Chlamydophila pneumoniae IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.974 | 5,540 |
| 3019540 | Chlamydophila pneumoniae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.972 | 70,450 |
| 3035919 | Mycoplasma pneumoniae IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3046684 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.968 | 6,540 |
| 3035929 | Mycoplasma pneumoniae Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 0 |
| 3024605 | Mycoplasma pneumoniae IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.959 | 77,760 |
| 3024072 | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 78,480 |
| 3019407 | Mycoplasma pneumoniae IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 0 |
| 3010521 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.951 | 102,470 |
| 3007522 | Mycoplasma pneumoniae Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 0 |
| 3035420 | Mycoplasma pneumoniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 5,340 |
| 3016357 | Mycoplasma pneumoniae IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 0 |
| 646649 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.947 | 0 |
| 3017913 | Chlamydophila pneumoniae IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.944 | 42,170 |
| 1988265 | Chlamydophila pneumoniae IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 36306047 | Chlamydophila pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 40761802 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.939 | 0 |
| 40761876 | Mycoplasma pneumoniae IgM Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.939 | 0 |
| 3040234 | Chlamydophila pneumoniae IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 37020101 | Chlamydophila pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 37020392 | Chlamydophila pneumoniae DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 16,990 |
| 3012741 | Chlamydophila pneumoniae IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.937 | 3,540 |
| 3007936 | Chlamydophila pneumoniae IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 0 |
| 3028849 | Mycoplasma pneumoniae Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.934 | 0 |
| 3013085 | Chlamydophila pneumoniae Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.934 | 0 |
| 3037677 | Mycoplasma pneumoniae IgM Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.932 | 0 |
| 3033391 | Mycoplasma pneumoniae IgG Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.932 | 0 |
| 649481 | Mycoplasma pneumoniae IgM Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.932 | 0 |
| 3016661 | Chlamydophila pneumoniae Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.931 | 0 |
| 3038769 | Chlamydophila pneumoniae IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 37019511 | Chlamydophila pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.927 | 180,020 |
| 3022052 | Chlamydophila pneumoniae IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 647751 | Mycoplasma pneumoniae IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.925 | 0 |
| 3045068 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.923 | 4,630 |
| 36304484 | Chlamydophila pneumoniae DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 3002482 | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 170,740 |
| 3026395 | Mycoplasma pneumoniae Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.918 | 18,210 |
| 3003471 | Chlamydophila pneumoniae IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.918 | 22,820 |
| 3017558 | Chlamydophila pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 1,100 |
| 648979 | Mycoplasma pneumoniae Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.914 | 0 |
| 3010092 | Mycoplasma pneumoniae IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.914 | 13,300 |
| 3026220 | Chlamydophila pneumoniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.913 | 0 |
| 40758297 | Mycoplasma sp Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.912 | 0 |
| 3035653 | Mycoplasma pneumoniae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.911 | 9,960 |
| 3013437 | Mycoplasma pneumoniae IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 0 |
| 36303621 | Chlamydophila pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.910 | 314,180 |
| 3012621 | Mycoplasma pneumoniae IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.909 | 5,990 |
| 647204 | Mycoplasma pneumoniae IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.908 | 0 |
| 3034878 | Chlamydia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 14,480 |
| 646282 | Mycoplasma pneumoniae IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 3003620 | Chlamydia sp IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.905 | 0 |
| 3026360 | Chlamydophila pneumoniae IgA Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.905 | 0 |
| 3004688 | Chlamydia sp IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 0 |
| 647126 | Mycoplasma pneumoniae Ab [Measurement] in Serum | LOINC | FALSE |  | 0.903 | 0 |
| 3027545 | Mycoplasma pneumoniae Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.903 | 0 |
| 3004575 | Chlamydophila pneumoniae IgA Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.901 | 12,320 |
| 3002303 | Chlamydophila pneumoniae IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.900 | 25,840 |
| 3036198 | Mycoplasma pneumoniae IgM Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.895 | 0 |
| 3026580 | Chlamydophila psittaci IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.895 | 0 |
| 3021705 | Mycoplasma pneumoniae Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.893 | 0 |
| 1175715 | Chlamydophila pneumoniae IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.892 | 0 |
| 3047061 | Chlamydophila pneumoniae Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.890 | 0 |
| 3006466 | Chlamydia sp IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.890 | 0 |
| 3017839 | Chlamydia sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.889 | 13,580 |
| 3042722 | Chlamydophila pneumoniae IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.887 | 0 |
| 37173593 | Mycoplasma pneumoniae IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.886 | 0 |
| 3009705 | Mycoplasma pneumoniae IgG Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.881 | 0 |
| 3045607 | Chlamydophila pneumoniae IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.880 | 0 |
| 1988651 | Chlamydophila pneumoniae Ab panel - Serum | LOINC | TRUE |  | 0.879 | 0 |
| 646775 | Chlamydophila pneumoniae IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.877 | 0 |
| 37020636 | Mycoplasma pneumoniae Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.873 | 0 |
| 4201039 | Chlamydia pneumoniae IgM level | SNOMED | TRUE |  | 0.872 | 0 |
| 3024618 | Chlamydophila psittaci [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.871 | 0 |
| 3044802 | Chlamydophila pneumoniae IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 0 |
| 37173330 | Chlamydophila pneumoniae IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.868 | 0 |
| 3009486 | Mycoplasma pneumoniae Ab [Titer] in Cerebral spinal fluid by Complement fixation | LOINC | TRUE | 1 | 0.865 | 0 |
| 647448 | Chlamydophila pneumoniae Ab [Measurement] in Serum | LOINC | FALSE |  | 0.860 | 0 |
| 3028120 | Chlamydia trachomatis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.850 | 9,630 |
| 1175686 | Chlamydophila pneumoniae IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.848 | 0 |
| 3004089 | Chlamydia sp identified in Bronchial specimen by Organism specific culture | LOINC | TRUE |  | 0.823 | 0 |
| 3045833 | Chlamydia trachomatis [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.823 | 0 |
| 3046090 | Chlamydia trachomatis [Presence] in Nasopharynx by Organism specific culture | LOINC | TRUE |  | 0.821 | 0 |
| 4046246 | Chlamydia pneumoniae culture | SNOMED | TRUE |  | 0.818 | 43,710 |
| 3005177 | Chlamydophila pneumoniae Ag [Presence] in Specimen | LOINC | TRUE |  | 0.818 | 0 |
| 3027284 | Chlamydia sp identified in Sputum by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6794 | -chlamydiapneumoniae,keuhkoklamydia(twar)nukle |  |  | 104 | 83 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 6795 | -chpnvi |  |  | 222 | 213 | 100% | name+values | 1.8 | [5, 6, 7, 8, 9, 10, 13, 16, 21] | AF[,21] AM[,21] | A[20] |  | -Chlamydia pneumoniae, viljely |  |  |  | Chlamydia pneumoniae [Presence] in Specimen by Organism specific culture |
| 6796 | chlamydiapneumoniae,nukleiin |  |  | 139 | 127 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 6797 | li-mypnab |  |  | 663 | 594 | 100% | name | 100 |  |  | N[16] |  | Li-Mycoplasma pneumoniae, vasta-aineet |  | Cerebrospinal fluid |  | Mycoplasma pneumoniae Ab in Cerebral spinal fluid |
| 6798 | li-mypnabg |  |  | 1340 | 1208 | 98% | name | 100 |  |  | N[29] | NEG 21%, BELOW 76% | Li-Mycoplasma pneumoniae, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Cerebral spinal fluid |
| 6799 | li-mypnabm |  |  | 1363 | 1230 | 100% | name | 100 |  |  | N[28] | NEG 98% | Li-Mycoplasma pneumoniae, IgM-vasta-aineet |  | Cerebrospinal fluid |  | Mycoplasma pneumoniae IgM Ab [Presence] in Cerebral spinal fluid |
| 6800 | s-chlamydiapneumoniae,igmvasta-aineet |  |  | 153 | 149 | 93% | name | 88.24 |  |  | N[35] | NEG 76% |  |  | Serum |  | Chlamydia pneumoniae IgM Ab in Serum |
| 6801 | s-chlamydiapneumoniae,vasta-aineet |  |  | 118 | 115 | 100% | name | 100 |  |  | N[15] |  |  |  | Serum |  | Chlamydia pneumoniae Ab in Serum |
| 6802 | s-chpnab |  |  | 8967 | 7412 | 100% | name | 100 |  |  | N[1212];A[37] | NEG <1% | S -Chlamydia pneumoniae, vasta-aineet |  | Serum |  | Chlamydia pneumoniae Ab in Serum |
| 6803 | s-chpnaba | eiu | eiu | 340 | 298 | 8% | name+unit+values | 0 | [9, 11, 12, 14, 18, 22, 33, 42, 54] |  | N[15];A[19];H[182] |  | S -Chlamydia pneumoniae, IgA-vasta-aineet |  | Serum |  | Chlamydia pneumoniae IgA Ab [Units/volume] in Serum |
| 6804 | s-chpnaba | u/ml | u/ml | 1789 | 1562 | 40% | name+unit+values | 0 | [0.1, 5.9, 7.8, 10.1, 13, 16.3, 20.3, 29.2, 45] | AF[,18] AM[,18] | N[368];A[80];H[589] |  | S -Chlamydia pneumoniae, IgA-vasta-aineet |  | Serum |  | Chlamydia pneumoniae IgA Ab [Units/volume] in Serum |
| 6805 | s-chpnaba |  |  | 2375 | 2210 | 53% | name+values | 71.79 | [2.2, 2.6, 3.1, 3.5, 4, 4.7, 5.4, 6.4, 8.4] |  | N[344];A[6];H[60] | POS 2%, NEG 11%, ABOVE <1%, BELOW 55% | S -Chlamydia pneumoniae, IgA-vasta-aineet |  | Serum |  | Chlamydia pneumoniae IgA Ab [Units/volume] in Serum |
| 6806 | s-chpnabg | bu/ml | bu/ml | 470 | 412 | 5% | name+unit+values | 0 | [1, 3, 5, 8, 11, 23, 32, 50, 77] | AF[0,10] AM[0,10] | N[86];A[186] |  | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  | Chlamydia pneumoniae IgG Ab [Units/volume] in Serum |
| 6807 | s-chpnabg | eiu | eiu | 2033 | 1866 | 23% | name+unit+values | 0 | [44, 51, 59, 70, 81, 95, 112, 140, 182] |  | N[286];A[26];H[222] |  | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  | Chlamydia pneumoniae IgG Ab [Units/volume] in Serum |
| 6808 | s-chpnabg | titre | titre | 435 | 387 | 5% | name+unit+values | 0 | [32, 32, 64, 64, 64, 128, 128, 128, 256] |  | N[24] |  | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  | Chlamydia pneumoniae IgG Ab [Titer] in Serum |
| 6809 | s-chpnabg | u/ml | u/ml | 2940 | 2590 | 33% | name+unit+values | 0 | [6.4, 9.7, 12.9, 18.2, 32, 48, 64, 88, 160.9] | AF[,18] AM[,18] | N[213];A[99];H[1524] |  | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  | Chlamydia pneumoniae IgG Ab [Units/volume] in Serum |
| 6810 | s-chpnabg |  |  | 2860 | 2698 | 33% | name | 100 |  | AF[0,10] | N[388];A[31];H[20] | NEG 11%, ABOVE 8%, BELOW 77% | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  | Chlamydia pneumoniae IgG Ab [Units/volume] in Serum |
| 6811 | s-chpnabm | index | index | 953 | 845 | 11% | name+unit+values | 0 | [0.05, 0.06, 0.08, 0.09, 0.11, 0.13, 0.16, 0.2, 0.28] | AF[,0.9] AM[,0.9] MM[,0.9] | N[543];H[9] |  | S -Chlamydia pneumoniae, IgM-vasta-aineet |  | Serum |  | Chlamydia pneumoniae IgM Ab [Units/volume] in Serum |
| 6812 | s-chpnabm |  |  | 7775 | 6997 | 89% | name+values | 82.59 | [0.1, 0.14, 0.2, 0.29, 0.64, 2.9, 3.9, 5.2, 7.5] | AF[,0.9] AM[,0.9] | N[954];A[23];H[95] | POS <1%, NEG 62%, BELOW 18% | S -Chlamydia pneumoniae, IgM-vasta-aineet |  | Serum |  | Chlamydia pneumoniae IgM Ab [Units/volume] in Serum |
| 6813 | s-mycoplasmapneumoniae,iggvasta-aineet | eiu | eiu | 330 | 284 | 70% | name+unit+values | 0 | [40, 57, 69, 86, 99, 116, 141, 168, 221] | AF[0,45] AM[0,45] | N[60];A[188] |  |  |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 6814 | s-mycoplasmapneumoniae,iggvasta-aineet |  |  | 135 | 131 | 29% | name | 90.37 |  |  | N[8];A[6] | NEG 7%, ABOVE 10%, BELOW 50% |  |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 6815 | s-mycoplasmapneumoniae,igmvasta-aineet |  |  | 405 | 364 | 80% | name | 100 |  | AF[0,1.04] AM[0,1.04] | N[92];A[19] | POS 6%, NEG 67%, BELOW 15% |  |  | Serum |  | Mycoplasma pneumoniae IgM Ab in Serum |
| 6816 | s-mycoplasmapneumoniae,vasta-aineet |  |  | 405 | 371 | 100% | name | 100 |  |  | N[112] |  |  |  | Serum |  | Mycoplasma pneumoniae Ab in Serum |
| 6817 | s-mycoplasmapneumoniae,vasta-aineet,lausunto |  |  | 146 | 118 | 100% | name | 100 |  |  | N[122] |  |  |  | Serum |  | Mycoplasma pneumoniae Ab [Interpretation] in Serum |
| 6818 | s-mykoplasmapneumoniae,igmvasta-aineet |  |  | 113 | 109 | 93% | name | 80.53 |  |  | N[36] | NEG 77% |  |  | Serum |  | Mycoplasma pneumoniae IgM Ab in Serum |
| 6819 | s-mypnab |  |  | 20250 | 15326 | 100% | name | 99.94 |  |  | N[3020];A[33] | POS <1%, NEG <1% | S -Mycoplasma pneumoniae, vasta-aineet |  | Serum |  | Mycoplasma pneumoniae Ab in Serum |
| 6820 | s-mypnabg | au/ml | au/ml | 2413 | 2230 | 14% | name+unit+values | 0 | [0.5, 1, 1.6, 2.3, 3.1, 4.6, 6.7, 11, 21] | AF[,10] AM[,10] MF[,10] | N[687];A[36];H[466] |  | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 6821 | s-mypnabg | eiu | eiu | 9833 | 8233 | 55% | name+unit+values | 0 | [51, 65, 78, 94, 111, 133, 160, 198, 257] | AF[0,45] AM[0,45] MM[,45] | N[1170];A[1580];H[717] |  | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 6822 | s-mypnabg | ru/ml | ru/ml | 384 | 342 | 2% | name+unit+values | 0 | [20, 23, 26, 30, 35, 40, 51, 60, 80] |  | A[26];H[352] |  | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 6823 | s-mypnabg |  |  | 5173 | 4756 | 29% | name | 100 |  | AF[0,10] AM[0,10] MF[,10] | N[685];A[43] | POS <1%, NEG 6%, ABOVE 10%, BELOW 80% | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 6824 | s-mypnabm | index | index | 3773 | 3450 | 21% | name+unit+values | 0 | [1.2, 1.8, 2.3, 2.8, 3.4, 4.2, 5.2, 6.9, 9.7] | AF[,10] AM[,10] MF[,10] MM[,10] | N[1221];A[39];H[262] |  | S -Mycoplasma pneumoniae, IgM-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgM Ab [Units/volume] in Serum |
| 6825 | s-mypnabm | s/co | s/co | 1177 | 1031 | 7% | name+unit+values | 0 | [0.1, 0.1, 0.2, 0.2, 0.3, 0.3, 0.5, 0.6, 1.1] | AF[0,1.1] AM[0,1.1] MM[,1.1] | N[635];A[51];H[49] |  | S -Mycoplasma pneumoniae, IgM-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgM Ab [Units/volume] in Serum |
| 6826 | s-mypnabm |  |  | 13088 | 11118 | 72% | name | 100 |  | AF[0,1.04] AM[0,1.04] | N[1995];A[212];H[6] | POS 3%, NEG 88%, ABOVE <1%, BELOW 5% | S -Mycoplasma pneumoniae, IgM-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgM Ab [Presence] in Serum |

