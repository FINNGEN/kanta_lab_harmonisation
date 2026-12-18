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
Here is group 1081.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006093 | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,446,550 |
| 3008436 | Chlamydophila pneumoniae IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 5,540 |
| 3031478 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 170,410 |
| 3004915 | Chlamydophila pneumoniae IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3006237 | Chlamydophila pneumoniae IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3042194 | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 330,480 |
| 3020565 | Legionella pneumophila DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 214,260 |
| 3002482 | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 170,740 |
| 3018387 | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 8,510 |
| 706170 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 4,132,310 |
| 3014784 | Chlamydia trachomatis IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 40763480 | Human metapneumovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 7,830 |
| 40770421 | Human metapneumovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.988 | 0 |
| 3966625 | Legionella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.981 | 0 |
| 647029 | Human metapneumovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.974 | 0 |
| 646649 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.973 | 0 |
| 40770422 | Human metapneumovirus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 647393 | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.972 | 0 |
| 3035919 | Mycoplasma pneumoniae IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3008417 | Mycoplasma pneumoniae IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 9,970 |
| 1092096 | Chlamydia trachomatis L1 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.971 | 0 |
| 3017913 | Chlamydophila pneumoniae IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.968 | 42,170 |
| 3025830 | Chlamydophila pneumoniae IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.968 | 1,440 |
| 1469765 | Mycoplasma pneumoniae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.967 | 0 |
| 3024421 | Chlamydia trachomatis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.967 | 70,120 |
| 1988265 | Chlamydophila pneumoniae IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.965 | 0 |
| 3003962 | Chlamydia trachomatis B IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 0 |
| 649402 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.962 | 0 |
| 3043355 | Chlamydia trachomatis IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.961 | 0 |
| 37020392 | Chlamydophila pneumoniae DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 16,990 |
| 37019690 | Mycoplasma pneumoniae DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 16,980 |
| 3028009 | Chlamydia trachomatis IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.959 | 0 |
| 36304237 | Mycoplasma pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 37020808 | Human metapneumovirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 3038769 | Chlamydophila pneumoniae IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 0 |
| 1091948 | Chlamydia trachomatis L3 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 3012741 | Chlamydophila pneumoniae IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.958 | 3,540 |
| 37020101 | Chlamydophila pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 1469833 | Legionella pneumophila DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 3051893 | Chlamydia trachomatis L2 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.956 | 0 |
| 3013085 | Chlamydophila pneumoniae Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.956 | 0 |
| 3016661 | Chlamydophila pneumoniae Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 0 |
| 37019853 | Mycoplasma pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 89,710 |
| 3024072 | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 78,480 |
| 36306047 | Chlamydophila pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 1091752 | Human metapneumovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 3017965 | Chlamydia trachomatis IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 0 |
| 37020057 | Human metapneumovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 19,790 |
| 3027467 | Mycoplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 43,790 |
| 3019540 | Chlamydophila pneumoniae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.951 | 70,450 |
| 37020902 | Legionella pneumophila DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 1,350 |
| 36303340 | Legionella pneumophila DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 3006310 | Chlamydia trachomatis C IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3019407 | Mycoplasma pneumoniae IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 40770181 | Legionella micdadei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 3034878 | Chlamydia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 14,480 |
| 1091652 | Human metapneumovirus RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 3003620 | Chlamydia sp IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 3007522 | Mycoplasma pneumoniae Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 1761538 | Legionella spp [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3004275 | Chlamydia trachomatis DNA [Presence] in Conjunctival specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3008817 | Chlamydia trachomatis C IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.944 | 0 |
| 37019511 | Chlamydophila pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.943 | 180,020 |
| 1176113 | Human metapneumovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 37020896 | Mycoplasma pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.942 | 180,010 |
| 3003471 | Chlamydophila pneumoniae IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.942 | 22,820 |
| 723475 | SARS-CoV-2 (COVID-19) IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.942 | 137,630 |
| 36304484 | Chlamydophila pneumoniae DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.942 | 0 |
| 3026220 | Chlamydophila pneumoniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.940 | 0 |
| 36303621 | Chlamydophila pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.939 | 314,180 |
| 46236734 | Human metapneumovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.938 | 44,490 |
| 3017558 | Chlamydophila pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 1,100 |
| 36305584 | Mycoplasma pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.937 | 314,170 |
| 3035420 | Mycoplasma pneumoniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.936 | 5,340 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 16,821,960 |
| 3006565 | Chlamydia trachomatis D+K IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 0 |
| 3021082 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.935 | 20,860 |
| 3040234 | Chlamydophila pneumoniae IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 0 |
| 37019632 | Legionella pneumophila DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 7,490 |
| 3025390 | Chlamydia trachomatis Ab [Presence] in Serum | LOINC | TRUE |  | 0.934 | 1,300 |
| 3039848 | Human metapneumovirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.934 | 5,330 |
| 3031852 | SARS coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 109,410 |
| 3004220 | Chlamydia trachomatis Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 0 |
| 3024605 | Mycoplasma pneumoniae IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 77,760 |
| 3020200 | Chlamydia trachomatis DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.931 | 206,130 |
| 3049703 | Chlamydia trachomatis DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 2,700 |
| 1259858 | Legionella pneumophila DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 586526 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.926 | 134,970 |
| 36305704 | Legionella pneumophila DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 3036736 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 32,420 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.924 | 2,410 |
| 1091424 | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.924 | 0 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.922 | 3,649,880 |
| 1469597 | Chlamydophila pneumoniae DNA [Presence] in Sputum by NAA with non-probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 3002303 | Chlamydophila pneumoniae IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.920 | 25,840 |
| 3004575 | Chlamydophila pneumoniae IgA Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.919 | 12,320 |
| 645620 | Chlamydophila pneumoniae DNA [Presence] in Bronchoalveolar aspirate by NAA with non-probe detection | LOINC | FALSE |  | 0.918 | 0 |
| 706175 | SARS-CoV-2 (COVID-19) N gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 10,470 |
| 3026395 | Mycoplasma pneumoniae Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.918 | 18,210 |
| 706173 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 0 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.916 | 127,870 |
| 3031372 | SARS coronavirus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 0 |
| 723472 | SARS-related coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 648299 | SARS-CoV-2 (COVID-19) IgA Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.916 | 0 |
| 647742 | Chlamydophila pneumoniae IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 648293 | Chlamydophila pneumoniae IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.914 | 0 |
| 723474 | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.914 | 820,670 |
| 3010092 | Mycoplasma pneumoniae IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.914 | 13,300 |
| 1175715 | Chlamydophila pneumoniae IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.914 | 0 |
| 646775 | Chlamydophila pneumoniae IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.914 | 0 |
| 723473 | SARS-CoV-2 (COVID-19) IgA Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.912 | 28,850 |
| 3026303 | Chlamydia trachomatis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 0 |
| 3010521 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 102,470 |
| 3012621 | Mycoplasma pneumoniae IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.909 | 5,990 |
| 3047061 | Chlamydophila pneumoniae Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.909 | 0 |
| 37021263 | Human metapneumovirus Ag [Presence] in Upper respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.908 | 0 |
| 647204 | Mycoplasma pneumoniae IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.908 | 0 |
| 647448 | Chlamydophila pneumoniae Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 706180 | SARS-CoV-2 (COVID-19) IgM Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.906 | 0 |
| 3042722 | Chlamydophila pneumoniae IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.905 | 0 |
| 1988771 | Chlamydia trachomatis Ab panel - Serum | LOINC | TRUE |  | 0.905 | 0 |
| 646282 | Mycoplasma pneumoniae IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.903 | 0 |
| 3046684 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.903 | 6,540 |
| 647126 | Mycoplasma pneumoniae Ab [Measurement] in Serum | LOINC | FALSE |  | 0.903 | 0 |
| 3027545 | Mycoplasma pneumoniae Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.903 | 0 |
| 723479 | SARS-CoV-2 (COVID-19) IgG+IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.902 | 44,210 |
| 3051300 | Chlamydophila pneumoniae Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 0 |
| 3006626 | Chlamydia trachomatis I Ab [Presence] in Serum | LOINC | TRUE |  | 0.899 | 0 |
| 1988651 | Chlamydophila pneumoniae Ab panel - Serum | LOINC | TRUE |  | 0.899 | 0 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.899 | 52,460 |
| 37021514 | Human metapneumovirus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.898 | 0 |
| 3045607 | Chlamydophila pneumoniae IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.898 | 0 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.897 | 17,080 |
| 648744 | Chlamydia trachomatis Ab [Measurement] in Serum | LOINC | FALSE |  | 0.895 | 0 |
| 37173330 | Chlamydophila pneumoniae IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.895 | 0 |
| 3034613 | SARS coronavirus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.892 | 0 |
| 40761802 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.892 | 0 |
| 586515 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.889 | 132,670 |
| 706181 | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.889 | 39,930 |
| 3009061 | Chlamydia trachomatis C Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.889 | 0 |
| 37173602 | SARS-CoV-2 (severe acute respiratory syndrome coronavirus 2) IgA antibody in serum qualitative result | SNOMED | TRUE |  | 0.887 | 0 |
| 36661372 | SARS-CoV-2 (COVID-19) IgA Ab [Titer] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 1 | 0.887 | 0 |
| 37173593 | Mycoplasma pneumoniae IgM antibody in serum qualitative result | SNOMED | TRUE |  | 0.886 | 0 |
| 586521 | SARS-CoV-2 (COVID-19) IgA Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.886 | 0 |
| 1988202 | SARS-CoV-2 (COVID-19) S protein IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.885 | 0 |
| 3027722 | Chlamydia trachomatis L1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.884 | 0 |
| 3045068 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.884 | 4,630 |
| 3044802 | Chlamydophila pneumoniae IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.883 | 0 |
| 3017557 | Chlamydia trachomatis E Ab [Presence] in Serum | LOINC | TRUE |  | 0.882 | 0 |
| 3042908 | Chlamydia trachomatis Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.882 | 0 |
| 3046149 | Chlamydia trachomatis IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.882 | 3,860 |
| 645263 | SARS-CoV-2 (COVID-19) IgM Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.881 | 0 |
| 723459 | SARS-CoV-2 (COVID-19) IgA Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 49,310 |
| 36305650 | Human metapneumovirus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.877 | 0 |
| 37020636 | Mycoplasma pneumoniae Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.873 | 0 |
| 1175686 | Chlamydophila pneumoniae IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.871 | 0 |
| 3033147 | SARS coronavirus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.870 | 0 |
| 757686 | SARS-CoV-2 (COVID-19) IgA+IgM [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.869 | 0 |
| 3016357 | Mycoplasma pneumoniae IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.867 | 0 |
| 36661369 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.865 | 0 |
| 586522 | SARS-CoV-2 (COVID-19) Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.864 | 231,380 |
| 3035653 | Mycoplasma pneumoniae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.864 | 9,960 |
| 1092298 | SARS-CoV-2 (COVID-19) IgG Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.849 | 0 |
| 3024618 | Chlamydophila psittaci [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.848 | 0 |
| 36031197 | SARS-CoV-2 (COVID-19) Ab [Presence] in DBS by Immunoassay | LOINC | TRUE |  | 0.844 | 0 |
| 706177 | SARS-CoV-2 (COVID-19) IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.842 | 174,600 |
| 3004089 | Chlamydia sp identified in Bronchial specimen by Organism specific culture | LOINC | TRUE |  | 0.839 | 0 |
| 3013074 | Chlamydia sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.839 | 35,720 |
| 718786 | Measurement of Severe acute respiratory syndrome coronavirus 2 (SARS-CoV-2) IgA antibody | OMOP Extension | TRUE |  | 0.835 | 0 |
| 4046246 | Chlamydia pneumoniae culture | SNOMED | TRUE |  | 0.832 | 43,710 |
| 3012827 | Coronavirus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.826 | 0 |
| 3965594 | SARS-CoV-2 Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.825 | 0 |
| 706178 | SARS-CoV-2 (COVID-19) IgM Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.822 | 12,150 |
| 3027284 | Chlamydia sp identified in Sputum by Organism specific culture | LOINC | TRUE |  | 0.819 | 0 |
| 648157 | SARS-CoV-2 (COVID-19) IgG Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.813 | 0 |
| 3028120 | Chlamydia trachomatis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.812 | 9,630 |
| 3045617 | Chlamydia sp identified in Nasopharynx by Organism specific culture | LOINC | TRUE |  | 0.808 | 0 |
| 1619029 | SARS-CoV-2 (COVID-19) S protein RBD neutralizing antibody [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.807 | 0 |
| 3007489 | Respiratory Mycoplasma identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.802 | 0 |
| 723480 | SARS-CoV-2 (COVID-19) Ab [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.789 | 165,250 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3667 | -chlamydiapneumoniae,keuhkoklamydia(twar)nukle |  |  | 104 | 83 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3668 | -chpnvi |  |  | 222 | 213 | 100% | name+values | 1.8 | [5, 6, 7, 8, 9, 10, 13, 16, 21] | AF[,21] AM[,21] | A[20] |  | -Chlamydia pneumoniae, viljely |  |  |  | Chlamydophila pneumoniae in Specimen by Organism specific culture |
| 3669 | -covid-19-koronavirustauti,antigeeni |  |  | 404 | 317 | 100% | name | 100 |  |  | N[68];A[8] | POS 2%, NEG 86% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen |
| 3670 | -covid-19-koronavirustauti,antigeeni,vieritutkimus |  |  | 108 | 100 | 100% | name | 100 |  |  |  | NEG 94% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen by Rapid immunoassay |
| 3671 | -covid-19-koronavirustauti,nukleiinihappo(kval). |  |  | 135 | 120 | 100% | name | 100 |  |  | N[13];A[17] | NEG 86% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 3672 | -cv19nho-covid-19koronavirustauti,nukleiinihappo(kval) |  |  | 389 | 341 | 100% | name | 100 |  |  | N[389] |  |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 3673 | b-cv19ab-o |  |  | 325 | 321 | 100% | name | 100 |  |  |  |  |  |  | Blood | Qualitative test (also semi-quantitative) | SARS-CoV-2 (COVID-19) Ab [Presence] in Blood |
| 3674 | b-cv19abg |  |  | 231 | 227 | 100% | name | 100 |  |  |  | POS 7%, NEG 88% | B -COVID-19 -koronavirustauti, IgG-vasta-aineet |  | Blood |  | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Blood |
| 3675 | b-cv19abm |  |  | 232 | 228 | 100% | name | 100 |  |  |  | POS 7%, NEG 88% | B -COVID-19 -koronavirustauti, IgM-vasta-aineet |  | Blood |  | SARS-CoV-2 (COVID-19) IgM Ab [Presence] in Blood |
| 3676 | chlamydiapneumoniae,nukleiin |  |  | 139 | 127 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3677 | chlamydiatrachom.nho |  |  | 474 | 415 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection |
| 3678 | covid-19-koronavirustauti,antigeeni |  |  | 263 | 226 | 100% | name | 100 |  |  | A[6] | POS 2%, NEG 92% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen |
| 3679 | covid-19-koronavirustauti,nhovtm10,vieritutkimus |  |  | 401 | 382 | 100% | name | 100 |  |  | A[17] | NEG 88% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 3680 | covid-19-koronavirustauti,nuk |  |  | 367 | 322 | 100% | name | 100 |  |  |  | POS 9%, NEG 88% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 3681 | covid-19-koronavirustauti,poistettukäytöstä1.11.2023 |  |  | 378 | 256 | 100% | name | 100 |  |  | A[18] | NEG 92% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 3682 | humaanimetapneumovirus,antigeeni |  |  | 262 | 225 | 100% | name | 100 |  |  |  | NEG 94% |  |  |  |  | Human metapneumovirus Ag [Presence] in Specimen |
| 3683 | humaanimetapneumovirus,nukle |  |  | 139 | 127 | 100% | name | 100 |  |  |  | NEG 87% |  |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 3684 | humanmetapneumovirus,ag |  |  | 121 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human metapneumovirus Ag [Presence] in Specimen |
| 3685 | legionellapneumoniaenukleiin |  |  | 139 | 127 | 100% | name | 100 |  |  |  |  |  |  |  |  | Legionella pneumophila DNA [Presence] in Specimen by NAA with probe detection |
| 3686 | mycoplasmapneumoniae,nukleii |  |  | 172 | 153 | 100% | name | 100 |  |  |  | POS 3%, NEG 91% |  |  |  |  | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3687 | s-chlamydiapneumoniae,igmvasta-aineet |  |  | 153 | 149 | 93% | name | 88.24 |  |  | N[35] | NEG 76% |  |  | Serum |  | Chlamydophila pneumoniae IgM Ab in Serum |
| 3688 | s-chlamydiapneumoniae,vasta-aineet |  |  | 118 | 115 | 100% | name | 100 |  |  | N[15] |  |  |  | Serum |  | Chlamydophila pneumoniae Ab in Serum |
| 3689 | s-chpnaba | eiu | eiu | 340 | 298 | 8% | name+unit+values | 0 | [9, 11, 12, 14, 18, 22, 33, 42, 54] |  | N[15];A[19];H[182] |  | S -Chlamydia pneumoniae, IgA-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgA Ab [Units/volume] in Serum |
| 3690 | s-chpnaba | u/ml | u/ml | 1789 | 1562 | 40% | name+unit+values | 0 | [0.1, 5.9, 7.8, 10.1, 13, 16.3, 20.3, 29.2, 45] | AF[,18] AM[,18] | N[368];A[80];H[589] |  | S -Chlamydia pneumoniae, IgA-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgA Ab [Units/volume] in Serum |
| 3691 | s-chpnaba |  |  | 2375 | 2210 | 53% | name+values | 71.79 | [2.2, 2.6, 3.1, 3.5, 4, 4.7, 5.4, 6.4, 8.4] |  | N[344];A[6];H[60] | POS 2%, NEG 11%, ABOVE <1%, BELOW 55% | S -Chlamydia pneumoniae, IgA-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgA Ab [Units/volume] in Serum |
| 3692 | s-chpnabg | bu/ml | bu/ml | 470 | 412 | 5% | name+unit+values | 0 | [1, 3, 5, 8, 11, 23, 32, 50, 77] | AF[0,10] AM[0,10] | N[86];A[186] |  | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgG Ab [Units/volume] in Serum |
| 3693 | s-chpnabg | eiu | eiu | 2033 | 1866 | 23% | name+unit+values | 0 | [44, 51, 59, 70, 81, 95, 112, 140, 182] |  | N[286];A[26];H[222] |  | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgG Ab [Units/volume] in Serum |
| 3694 | s-chpnabg | titre | titre | 435 | 387 | 5% | name+unit+values | 0 | [32, 32, 64, 64, 64, 128, 128, 128, 256] |  | N[24] |  | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgG Ab [Titer] in Serum |
| 3695 | s-chpnabg | u/ml | u/ml | 2940 | 2590 | 33% | name+unit+values | 0 | [6.4, 9.7, 12.9, 18.2, 32, 48, 64, 88, 160.9] | AF[,18] AM[,18] | N[213];A[99];H[1524] |  | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgG Ab [Units/volume] in Serum |
| 3696 | s-chpnabg |  |  | 2860 | 2698 | 33% | name | 100 |  | AF[0,10] | N[388];A[31];H[20] | NEG 11%, ABOVE 8%, BELOW 77% | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgG Ab [Units/volume] in Serum |
| 3697 | s-chtrab |  |  | 373 | 326 | 100% | name | 100 |  |  | N[54] | BELOW 9% | S -Chlamydia trachomatis, vasta-aineet |  | Serum |  | Chlamydia trachomatis Ab in Serum |
| 3698 | s-chtraba |  |  | 211 | 207 | 82% | name | 88.15 |  |  | N[7] | BELOW 87% | S -Chlamydia trachomatis, IgA-vasta-aineet |  | Serum |  | Chlamydia trachomatis IgA Ab [Units/volume] in Serum |
| 3699 | s-covid-19-koronavirustauti,piikkiproteiinivasta-aineet | au/ml | au/ml | 106 | 86 | 91% | name+unit+values | 0 | [210, 720, 2897, 3722, 5074, 9114, 12220, 16780, 24820] | AF[,50] AM[,50] |  |  |  |  | Serum |  | SARS-CoV-2 (COVID-19) spike protein Ab [Units/volume] in Serum |
| 3700 | s-cv19aba |  |  | 270 | 241 | 100% | name | 100 |  |  | N[231] |  | S -COVID-19 -koronavirustauti, IgA-vasta-aineet |  | Serum |  | SARS-CoV-2 (COVID-19) IgA Ab in Serum |
| 3701 | s-cv19abm |  |  | 101 | 81 | 100% | name | 100 |  |  | N[20] | NEG 85% | S -COVID-19 -koronavirustauti, IgM- vasta-aineet |  | Serum |  | SARS-CoV-2 (COVID-19) IgM Ab [Presence] in Serum |
| 3702 | s-cv19sab | au/ml | au/ml | 149 | 140 | 55% | name+unit+values | 0 | [1.4, 3.8, 73.4, 707.5, 1518, 3628, 5527, 12910, 21130] |  | H[107] |  | S -COVID-19-koronavirustauti, piikkiproteiini, vasta-aineet |  | Serum |  | SARS-CoV-2 (COVID-19) spike protein Ab [Units/volume] in Serum |
| 3703 | s-cv19sab |  |  | 106 | 102 | 39% | name | 100 |  |  |  | ABOVE 86%, BELOW 8% | S -COVID-19-koronavirustauti, piikkiproteiini, vasta-aineet |  | Serum |  | SARS-CoV-2 (COVID-19) spike protein Ab [Units/volume] in Serum |
| 3704 | s-mycoplasmapneumoniae,iggvasta-aineet | eiu | eiu | 330 | 284 | 70% | name+unit+values | 0 | [40, 57, 69, 86, 99, 116, 141, 168, 221] | AF[0,45] AM[0,45] | N[60];A[188] |  |  |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 3705 | s-mycoplasmapneumoniae,iggvasta-aineet |  |  | 135 | 131 | 29% | name | 90.37 |  |  | N[8];A[6] | NEG 7%, ABOVE 10%, BELOW 50% |  |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 3706 | s-mycoplasmapneumoniae,igmvasta-aineet |  |  | 405 | 364 | 80% | name | 100 |  | AF[0,1.04] AM[0,1.04] | N[92];A[19] | POS 6%, NEG 67%, BELOW 15% |  |  | Serum |  | Mycoplasma pneumoniae IgM Ab in Serum |
| 3707 | s-mycoplasmapneumoniae,vasta-aineet |  |  | 405 | 371 | 100% | name | 100 |  |  | N[112] |  |  |  | Serum |  | Mycoplasma pneumoniae Ab in Serum |
| 3708 | s-mycoplasmapneumoniae,vasta-aineet,lausunto |  |  | 146 | 118 | 100% | name | 100 |  |  | N[122] |  |  |  | Serum |  | Mycoplasma pneumoniae Ab [Interpretation] in Serum |
| 3709 | s-mykoplasmapneumoniae,igmvasta-aineet |  |  | 113 | 109 | 93% | name | 80.53 |  |  | N[36] | NEG 77% |  |  | Serum |  | Mycoplasma pneumoniae IgM Ab in Serum |
| 3710 | s-mypnabg | au/ml | au/ml | 2413 | 2230 | 14% | name+unit+values | 0 | [0.5, 1, 1.6, 2.3, 3.1, 4.6, 6.7, 11, 21] | AF[,10] AM[,10] MF[,10] | N[687];A[36];H[466] |  | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 3711 | s-mypnabg | eiu | eiu | 9833 | 8233 | 55% | name+unit+values | 0 | [51, 65, 78, 94, 111, 133, 160, 198, 257] | AF[0,45] AM[0,45] MM[,45] | N[1170];A[1580];H[717] |  | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 3712 | s-mypnabg | ru/ml | ru/ml | 384 | 342 | 2% | name+unit+values | 0 | [20, 23, 26, 30, 35, 40, 51, 60, 80] |  | A[26];H[352] |  | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 3713 | s-mypnabg |  |  | 5173 | 4756 | 29% | name | 100 |  | AF[0,10] AM[0,10] MF[,10] | N[685];A[43] | POS <1%, NEG 6%, ABOVE 10%, BELOW 80% | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |

