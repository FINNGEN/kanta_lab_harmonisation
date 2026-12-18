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
Here is group 71.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3014599 | Egg white IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 414,710 |
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 487,440 |
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 483,290 |
| 3004915 | Chlamydophila pneumoniae IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3006237 | Chlamydophila pneumoniae IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3000876 | Codfish IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 373,340 |
| 3001488 | Cow milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 280,480 |
| 3012932 | Hazelnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 174,410 |
| 3010726 | Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 38,510 |
| 3008401 | Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 184,260 |
| 3021082 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 20,860 |
| 3002823 | Mycoplasma pneumoniae IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3018387 | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 8,510 |
| 3022350 | Ox-eye daisy IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 56,050 |
| 3012494 | Peanut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 541,180 |
| 3027300 | Silver Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 214,120 |
| 3015076 | Soybean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 493,640 |
| 3003888 | Timothy IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 340,140 |
| 3027231 | Wheat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 500,840 |
| 40761872 | Peanut recombinant (rAra h) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.988 | 43,280 |
| 40761873 | Peanut recombinant (rAra h) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.983 | 43,260 |
| 42528717 | Cashew nut recombinant (rAna o) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.981 | 9,050 |
| 40767662 | Cashew nut recombinant (rAna o) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.979 | 0 |
| 3016955 | Mycoplasma pneumoniae IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.979 | 0 |
| 40767665 | Peanut recombinant (rAra h) 9 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.978 | 43,100 |
| 40761871 | Peanut recombinant (rAra h) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.978 | 43,100 |
| 40766207 | Peanut recombinant (rAra h) 8 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.977 | 43,150 |
| 1175134 | Peanut recombinant (rAra h) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.973 | 29,220 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3035919 | Mycoplasma pneumoniae IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3008417 | Mycoplasma pneumoniae IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 9,970 |
| 3003557 | Cat dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 90,660 |
| 3046684 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.968 | 6,540 |
| 3025830 | Chlamydophila pneumoniae IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.968 | 1,440 |
| 1988265 | Chlamydophila pneumoniae IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.965 | 0 |
| 21494263 | English walnut recombinant (rJug r) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.964 | 10,960 |
| 3035929 | Mycoplasma pneumoniae Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 0 |
| 3020874 | Milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.963 | 229,430 |
| 3033827 | Mugwort IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 0 |
| 21494262 | English walnut recombinant (rJug r) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.961 | 10,950 |
| 3015137 | Wheat dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.960 | 0 |
| 40761846 | Wheat recombinant (rTri a) 19 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.959 | 2,960 |
| 3038769 | Chlamydophila pneumoniae IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 0 |
| 3016661 | Chlamydophila pneumoniae Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 0 |
| 3024072 | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 78,480 |
| 3035633 | Horse hair+Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 8,200 |
| 647346 | Codfish IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.955 | 0 |
| 3010054 | Hazelnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.954 | 18,760 |
| 3026097 | Wheat IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 2,330 |
| 648276 | Silver Birch IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.954 | 0 |
| 646444 | Mugwort IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 3025355 | Hazelnut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 0 |
| 3010521 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.951 | 102,470 |
| 645361 | Hazelnut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.950 | 0 |
| 3001679 | Cow milk boiled IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 2,370 |
| 40767666 | Wheat recombinant (rTri a) 14 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 0 |
| 3035420 | Mycoplasma pneumoniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 5,340 |
| 3016357 | Mycoplasma pneumoniae IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 0 |
| 645764 | Timothy IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.949 | 0 |
| 3016358 | Codfish IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3007579 | Soybean dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 40759832 | Dog dander+Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 3027716 | Peanut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 0 |
| 3019407 | Mycoplasma pneumoniae IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 648099 | Peanut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.945 | 0 |
| 648440 | Wheat IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.945 | 0 |
| 3007522 | Mycoplasma pneumoniae Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 3006118 | Egg white IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 2,500 |
| 649179 | Soybean IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.944 | 0 |
| 3026220 | Chlamydophila pneumoniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.940 | 0 |
| 3002329 | Wheat smut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.940 | 3,060 |
| 3018352 | Whole Egg IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.940 | 112,440 |
| 40761802 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.939 | 0 |
| 40761876 | Mycoplasma pneumoniae IgM Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 1 | 0.939 | 0 |
| 40759577 | Horse dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.938 | 0 |
| 3007936 | Chlamydophila pneumoniae IgG Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 0 |
| 3040234 | Chlamydophila pneumoniae IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 0 |
| 3028849 | Mycoplasma pneumoniae Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.934 | 0 |
| 3016377 | Wheat Bran IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.933 | 6,220 |
| 3037677 | Mycoplasma pneumoniae IgM Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.932 | 0 |
| 3033391 | Mycoplasma pneumoniae IgG Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.932 | 0 |
| 3024605 | Mycoplasma pneumoniae IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 77,760 |
| 649481 | Mycoplasma pneumoniae IgM Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.932 | 0 |
| 40765809 | Dog dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.932 | 0 |
| 3040612 | Horse dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.931 | 0 |
| 3025327 | Soybean IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 1,000 |
| 40765808 | Cat dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.930 | 0 |
| 3022101 | Horse epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.930 | 8,380 |
| 3015123 | Egg yolk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.928 | 46,600 |
| 3024423 | Cow milk IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 0 |
| 3034683 | White Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.928 | 33,280 |
| 3035624 | Silver Birch IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3022052 | Chlamydophila pneumoniae IgM Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 42,560 |
| 3027065 | Silver Birch IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3013797 | California Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 0 |
| 3027827 | Cultivated Wheat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 57,540 |
| 647751 | Mycoplasma pneumoniae IgG Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.925 | 0 |
| 40759331 | Cat dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.925 | 0 |
| 3020886 | Egg white IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 3012530 | Timothy IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 4,910 |
| 40759369 | Dog dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.923 | 0 |
| 647802 | Chicken egg white IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.923 | 0 |
| 3004394 | Goat milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.923 | 4,660 |
| 3045068 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.923 | 4,630 |
| 3010737 | Cow whey IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.922 | 9,680 |
| 3035514 | Cat dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.920 | 0 |
| 40765940 | Mugwort IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.920 | 0 |
| 3040902 | Mugwort IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 40763989 | Silver Birch IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 3013085 | Chlamydophila pneumoniae Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.918 | 0 |
| 3026395 | Mycoplasma pneumoniae Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.918 | 18,210 |
| 647057 | Hazelnut Pollen IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.916 | 0 |
| 40764094 | Dog dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.915 | 0 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 8,190 |
| 647742 | Chlamydophila pneumoniae IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 3008436 | Chlamydophila pneumoniae IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.915 | 5,540 |
| 3035562 | Horse serum proteins IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 0 |
| 648293 | Chlamydophila pneumoniae IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.914 | 0 |
| 648979 | Mycoplasma pneumoniae Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.914 | 0 |
| 1616383 | Peanut recombinant (rAra h) 2 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.914 | 0 |
| 1617381 | Peanut recombinant (rAra h) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.913 | 0 |
| 3017558 | Chlamydophila pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.913 | 1,100 |
| 40759446 | Mugwort IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.913 | 0 |
| 3001151 | Sole IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.913 | 2,350 |
| 3041451 | Hazelnut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.912 | 0 |
| 3025365 | Pea IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.912 | 27,550 |
| 40758297 | Mycoplasma sp Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.912 | 0 |
| 645137 | Codfish IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.912 | 0 |
| 3000998 | Ovalbumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.911 | 21,300 |
| 3000656 | Milk powder IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.910 | 0 |
| 3013437 | Mycoplasma pneumoniae IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 0 |
| 3012741 | Chlamydophila pneumoniae IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 3,540 |
| 40765812 | Hazelnut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.910 | 0 |
| 3012621 | Mycoplasma pneumoniae IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.909 | 5,990 |
| 647451 | Wheat IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.908 | 0 |
| 647204 | Mycoplasma pneumoniae IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.908 | 0 |
| 40768471 | Mugwort native (nArt v) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.908 | 0 |
| 3009578 | Black Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 0 |
| 3007015 | Cashew nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 189,160 |
| 3003633 | Ovomucoid IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 23,010 |
| 3039291 | Wheat IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.907 | 0 |
| 3043915 | Codfish IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.907 | 0 |
| 647448 | Chlamydophila pneumoniae Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 1616926 | Peanut recombinant (rAra h) 9 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.906 | 0 |
| 3013765 | Hay IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.906 | 0 |
| 3011897 | Casein IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.905 | 41,530 |
| 648629 | Hazelnut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.905 | 0 |
| 3007838 | Sheep milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.905 | 0 |
| 3026360 | Chlamydophila pneumoniae IgA Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.905 | 0 |
| 3024218 | Fig IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 3023949 | Allscale IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 1988191 | Cashew nut recombinant (rAna o) 3 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.904 | 0 |
| 645685 | Peanut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.904 | 0 |
| 1617349 | Peanut recombinant (rAra h) 8 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.904 | 0 |
| 40764093 | Cow milk IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.904 | 0 |
| 21492476 | Cat dander native (nFel d) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 1,600 |
| 3012418 | Timothy IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.903 | 0 |
| 647126 | Mycoplasma pneumoniae Ab [Measurement] in Serum | LOINC | FALSE |  | 0.903 | 0 |
| 3027545 | Mycoplasma pneumoniae Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.903 | 0 |
| 3005199 | Silver Birch recombinant (rBet v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 0 |
| 40766203 | Codfish recombinant (rGad c) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 0 |
| 3051300 | Chlamydophila pneumoniae Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 0 |
| 3019406 | Latex IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 42,290 |
| 3049220 | Codfish IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.901 | 4,730 |
| 646185 | Egg white IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.900 | 0 |
| 3015440 | Wheat Stem Rust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 0 |
| 40764057 | Timothy IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 1988587 | Horse hair+Horse dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.899 | 0 |
| 1988651 | Chlamydophila pneumoniae Ab panel - Serum | LOINC | TRUE |  | 0.899 | 0 |
| 40764032 | Soybean IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 649456 | Horse IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.898 | 0 |
| 3000214 | Silver Birch recombinant (rBet v) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 2,700 |
| 40768453 | Hazelnut native (nCor a) 9 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 13,850 |
| 3011777 | Horse meat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 0 |
| 40759349 | Codfish IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.897 | 0 |
| 40759404 | Hazelnut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.896 | 0 |
| 1988926 | English walnut recombinant (rJug r) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.896 | 0 |
| 3036198 | Mycoplasma pneumoniae IgM Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.895 | 0 |
| 40768460 | Soybean native (nGly m) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 3038010 | Daisy IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 3965713 | Cashew nut recombinant (rAna o) 3 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.895 | 0 |
| 3014947 | Horse Fly IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 1988765 | English walnut recombinant (rJug r) 3 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.894 | 0 |
| 40768458 | Peanut native (nAra h) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 7,710 |
| 40764029 | Codfish IgG Ab/IgE total in Serum | LOINC | TRUE | % | 0.893 | 0 |
| 40763980 | Peanut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.893 | 0 |
| 3021705 | Mycoplasma pneumoniae Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.893 | 0 |
| 40766188 | Mugwort native (nArt v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.892 | 0 |
| 42528750 | Silver Birch recombinant (rBet v) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.892 | 0 |
| 43533744 | Soybean native (nGly m) 5 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.892 | 0 |
| 1989008 | Silver Birch IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.891 | 0 |
| 3021889 | Green Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 14,090 |
| 40768459 | Peanut native (nAra h) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 0 |
| 3019999 | Cat serum albumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 1,620 |
| 3045607 | Chlamydophila pneumoniae IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.889 | 0 |
| 3035513 | Peanut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.888 | 7,240 |
| 40759472 | Peanut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.887 | 1,090 |
| 3005322 | IgE [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.887 | 6,386,470 |
| 3018411 | Mung Bean IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 0 |
| 3018469 | Dog Fennel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 38,270 |
| 3017913 | Chlamydophila pneumoniae IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.886 | 42,170 |
| 3013708 | Smelt IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 0 |
| 21493175 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.886 | 0 |
| 649237 | Dog IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.886 | 0 |
| 3008136 | Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 97,180 |
| 3010092 | Mycoplasma pneumoniae IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.885 | 13,300 |
| 3006451 | Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.885 | 384,870 |
| 3009705 | Mycoplasma pneumoniae IgG Ab [Titer] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE | 1 | 0.881 | 0 |
| 37172925 | rJug r 1 Walnut specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.879 | 0 |
| 37170500 | Cat dander specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.877 | 0 |
| 3026610 | Fish IgE Ab [Units/volume] in Serum | LOINC | TRUE |  | 0.875 | 6,420 |
| 3011841 | English Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.875 | 2,380 |
| 37020636 | Mycoplasma pneumoniae Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.873 | 0 |
| 647643 | Cashew nut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.873 | 0 |
| 1175686 | Chlamydophila pneumoniae IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.871 | 0 |
| 3044802 | Chlamydophila pneumoniae IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.871 | 0 |
| 40759462 | Ox-eye daisy IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.870 | 0 |
| 3029646 | Wheat native (nTri a) 19 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 0 |
| 3011492 | Wormwood IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 26,820 |
| 3044591 | Timothy recombinant (rPhl p) 12 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 0 |
| 3013836 | Dandelion IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 80,560 |
| 21493135 | Timothy IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.868 | 0 |
| 646775 | Chlamydophila pneumoniae IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.867 | 0 |
| 3001389 | Timothy recombinant (rPhl p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.866 | 0 |
| 3009486 | Mycoplasma pneumoniae Ab [Titer] in Cerebral spinal fluid by Complement fixation | LOINC | TRUE | 1 | 0.865 | 0 |
| 3024774 | Black Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.864 | 5,070 |
| 3007438 | Timothy recombinant (rPhl p) 11 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.863 | 0 |
| 3035897 | Timothy recombinant (rPhl p) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.863 | 0 |
| 646282 | Mycoplasma pneumoniae IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.862 | 0 |
| 3966303 | English walnut recombinant (rJug r) 1 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.862 | 0 |
| 40768454 | English Walnut native (nJug r) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.862 | 0 |
| 3000978 | Cashew nut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.862 | 0 |
| 42528757 | Wheat native (nTri a) 19+20+21 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.861 | 0 |
| 3966186 | Wheat recombinant (rTri a) 19 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.858 | 0 |
| 40769120 | Wheat native (nTri a) 18 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.857 | 0 |
| 40768462 | Wheat native (nTri a) aA/TI IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.857 | 0 |
| 40760155 | Phadiatop inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 42870315 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 42870314 | Inhalant Allergen Mix 6 (Alternaria tenuis+Mugwort+Silver birch+Cladosporium herbarum+Timothy grass) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 42528737 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.844 | 0 |
| 3965459 | Wheat recombinant (rTri a) 14 IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.844 | 0 |
| 3966153 | Ox-eye daisy IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.841 | 0 |
| 3002303 | Chlamydophila pneumoniae IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.841 | 25,840 |
| 3037761 | Dahlia IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 3035728 | Oat pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 10,160 |
| 42870312 | Inhalant Allergen Mix 8 (Mugwort+Common silver birch+Cat dander+C herbarum+Dermatophagoides pteronyssinus+Dog dander+Timothy grass+Rye) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 0 |
| 36031767 | Gerbera spp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.836 | 0 |
| 3018001 | Oat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.835 | 64,180 |
| 1175715 | Chlamydophila pneumoniae IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.835 | 0 |
| 3004817 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.832 | 0 |
| 3013102 | Wild Oats IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.831 | 0 |
| 42868537 | Multiple inhalant allergen IgE Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.826 | 0 |
| 3028005 | Isocyanate IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.819 | 0 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.814 | 0 |
| 44816894 | Food Allergen Mix 7A (Peanut+Cow milk+Egg white+Soybean+Wheat+Rice) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.812 | 0 |
| 3009176 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.807 | 0 |
| 3013236 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab RAST class [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.805 | 2,140 |
| 40764099 | Egg white IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.804 | 0 |
| 3027686 | Food Allergen Mix A (Peanut+Cow milk+Egg white+Soybean+Wheat) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.793 | 0 |
| 3030225 | Food Allergen Mix 26 (Peanut+Cow milk+Egg white+Mustard) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.792 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3334 | li-mypnab |  |  | 663 | 594 | 100% | name | 100 |  |  | N[16] |  | Li-Mycoplasma pneumoniae, vasta-aineet |  | Cerebrospinal fluid |  | Mycoplasma pneumoniae Ab in Cerebral spinal fluid |
| 3335 | li-mypnabg |  |  | 1340 | 1208 | 98% | name | 100 |  |  | N[29] | NEG 21%, BELOW 76% | Li-Mycoplasma pneumoniae, IgG-vasta-aineet |  | Cerebrospinal fluid |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Cerebral spinal fluid |
| 3336 | li-mypnabm |  |  | 1363 | 1230 | 100% | name | 100 |  |  | N[28] | NEG 98% | Li-Mycoplasma pneumoniae, IgM-vasta-aineet |  | Cerebrospinal fluid |  | Mycoplasma pneumoniae IgM Ab [Presence] in Cerebral spinal fluid |
| 3337 | s-allige | u/ml | u/ml | 1771 | 666 | 38% | name+unit+values | 0 | [0.12, 0.18, 0.31, 0.5, 0.83, 1.38, 2.4, 4.5, 12] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[33];A[12];H[1055] |  | S -Allergeeni, IgE-vasta-aineet |  | Serum |  | Allergen IgE Ab [Units/volume] in Serum |
| 3338 | s-allige |  |  | 2885 | 2256 | 62% | name | 100 |  | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[152] | NEG 2%, ABOVE <1%, BELOW 66% | S -Allergeeni, IgE-vasta-aineet |  | Serum |  | Allergen IgE Ab [Units/volume] in Serum |
| 3339 | s-chpnab |  |  | 8967 | 7412 | 100% | name | 100 |  |  | N[1212];A[37] | NEG <1% | S -Chlamydia pneumoniae, vasta-aineet |  | Serum |  | Chlamydophila pneumoniae Ab in Serum |
| 3340 | s-chpnaba | u/ml | u/ml | 1789 | 1562 | 40% | name+unit+values | 0 | [0.1, 5.9, 7.8, 10.1, 13, 16.3, 20.3, 29.2, 45] | AF[,18] AM[,18] | N[368];A[80];H[589] |  | S -Chlamydia pneumoniae, IgA-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgA Ab [Units/volume] in Serum |
| 3341 | s-chpnaba |  |  | 2375 | 2210 | 53% | name+values | 71.79 | [2.2, 2.6, 3.1, 3.5, 4, 4.7, 5.4, 6.4, 8.4] |  | N[344];A[6];H[60] | POS 2%, NEG 11%, ABOVE <1%, BELOW 55% | S -Chlamydia pneumoniae, IgA-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgA Ab [Units/volume] in Serum |
| 3342 | s-chpnabg | eiu | eiu | 2033 | 1866 | 23% | name+unit+values | 0 | [44, 51, 59, 70, 81, 95, 112, 140, 182] |  | N[286];A[26];H[222] |  | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgG Ab [Units/volume] in Serum |
| 3343 | s-chpnabg | u/ml | u/ml | 2940 | 2590 | 33% | name+unit+values | 0 | [6.4, 9.7, 12.9, 18.2, 32, 48, 64, 88, 160.9] | AF[,18] AM[,18] | N[213];A[99];H[1524] |  | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgG Ab [Units/volume] in Serum |
| 3344 | s-chpnabg |  |  | 2860 | 2698 | 33% | name | 100 |  | AF[0,10] | N[388];A[31];H[20] | NEG 11%, ABOVE 8%, BELOW 77% | S -Chlamydia pneumoniae, IgG-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgG Ab [Units/volume] in Serum |
| 3345 | s-chpnabm | index | index | 953 | 845 | 11% | name+unit+values | 0 | [0.05, 0.06, 0.08, 0.09, 0.11, 0.13, 0.16, 0.2, 0.28] | AF[,0.9] AM[,0.9] MM[,0.9] | N[543];H[9] |  | S -Chlamydia pneumoniae, IgM-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgM Ab [Ratio] in Serum |
| 3346 | s-chpnabm |  |  | 7775 | 6997 | 89% | name+values | 82.59 | [0.1, 0.14, 0.2, 0.29, 0.64, 2.9, 3.9, 5.2, 7.5] | AF[,0.9] AM[,0.9] | N[954];A[23];H[95] | POS <1%, NEG 62%, BELOW 18% | S -Chlamydia pneumoniae, IgM-vasta-aineet |  | Serum |  | Chlamydophila pneumoniae IgM Ab [Ratio] in Serum |
| 3347 | s-haspähe | u/ml | u/ml | 789 | 751 | 82% | name+unit+values | 0.13 | [0, 0.01, 0.01, 0.06, 0.3, 1.21, 2.95, 7.16, 18] | AF[,0.35] | N[360];A[95];H[290] |  | S -Hasselpähkinä (f17), IgE-vasta-aineet |  | Serum |  | Hazelnut IgE Ab [Units/volume] in Serum |
| 3348 | s-hevohie | u/ml | u/ml | 3754 | 3462 | 44% | name+unit+values | 2.85 | [0, 0.01, 0.02, 0.05, 0.12, 0.24, 0.54, 1.3, 4.32] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1641];A[409];H[806] |  | S -Hevosen hilse (e3), IgE-vasta-aineet |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 3349 | s-hevohie |  |  | 4753 | 4556 | 56% | name+values | 95.41 | [0, 0.1, 0.18, 0.36, 0.61, 0.95, 1.49, 3.04, 9.53] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1022];A[60];H[61] | NEG <1%, ABOVE <1%, BELOW 89% | S -Hevosen hilse (e3), IgE-vasta-aineet |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 3350 | s-kisshie | u/ml | u/ml | 4568 | 4215 | 51% | name+unit+values | 1.6 | [0, 0.02, 0.1, 0.24, 0.55, 1.19, 2.39, 5, 13.3] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1305];A[779];H[1534] |  | S -Kissan hilse (e1), IgE-vasta-aineet |  | Serum |  | Cat dander IgE Ab [Units/volume] in Serum |
| 3351 | s-kisshie |  |  | 4310 | 4149 | 48% | name+values | 91.9 | [0, 0.09, 0.24, 0.48, 0.87, 1.75, 3.72, 6.87, 16.9] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[869];A[147];H[89] | NEG 6%, ABOVE 1%, BELOW 78% | S -Kissan hilse (e1), IgE-vasta-aineet |  | Serum |  | Cat dander IgE Ab [Units/volume] in Serum |
| 3352 | s-koirhie | u/ml | u/ml | 4550 | 4202 | 52% | name+unit+values | 1.56 | [0.02, 0.06, 0.12, 0.21, 0.37, 0.75, 1.54, 3.45, 8.9] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1345];A[680];H[1452] |  | S- Koiran hilse (e5), IgE-vasta-aineet |  | Serum |  | Dog dander IgE Ab [Units/volume] in Serum |
| 3353 | s-koirhie |  |  | 4176 | 4026 | 48% | name+values | 91.38 | [0.02, 0.11, 0.21, 0.35, 0.57, 1.09, 1.95, 3.7, 8.42] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[791];A[143];H[75] | NEG 7%, ABOVE 1%, BELOW 77% | S- Koiran hilse (e5), IgE-vasta-aineet |  | Serum |  | Dog dander IgE Ab [Units/volume] in Serum |
| 3354 | s-koivue | u/ml | u/ml | 7385 | 6356 | 59% | name+unit+values | 0.01 | [0.01, 0.04, 0.15, 0.51, 1.35, 3.1, 6.79, 14.4, 33.8] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1423];A[1769];H[2840] |  | S -Koivun siitepöly (t3), IgE-vasta-aineet |  | Serum |  | Silver birch IgE Ab [Units/volume] in Serum |
| 3355 | s-koivue |  |  | 5118 | 4895 | 41% | name+values | 86.58 | [0.01, 0.1, 0.36, 0.97, 2.07, 4.17, 8.29, 16.2, 34.3] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[874];A[434];H[328] | NEG <1%, ABOVE 6%, BELOW 67% | S -Koivun siitepöly (t3), IgE-vasta-aineet |  | Serum |  | Silver birch IgE Ab [Units/volume] in Serum |
| 3356 | s-maapähe | u/ml | u/ml | 2112 | 1781 | 44% | name+unit+values | 0.76 | [0.01, 0.02, 0.04, 0.09, 0.17, 0.33, 0.62, 1.45, 4.6] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[682];A[349];H[435] |  | S -Maapähkinä (f13), IgE-vasta-aineet |  | Serum |  | Peanut IgE Ab [Units/volume] in Serum |
| 3357 | s-maapähe |  |  | 2673 | 2584 | 56% | name+values | 94.01 | [0.03, 0.09, 0.13, 0.22, 0.3, 0.48, 0.8, 1.59, 3.53] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[548];A[49];H[45] | NEG 10%, ABOVE <1%, BELOW 72% | S -Maapähkinä (f13), IgE-vasta-aineet |  | Serum |  | Peanut IgE Ab [Units/volume] in Serum |
| 3358 | s-maitoe | u/ml | u/ml | 1378 | 1163 | 35% | name+unit+values | 0.73 | [0.02, 0.08, 0.14, 0.24, 0.35, 0.49, 0.77, 1.37, 5.65] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[232];A[316];H[338] |  | S -Maito (f2), IgE-vasta-aineet |  | Serum |  | Cow milk IgE Ab [Units/volume] in Serum |
| 3359 | s-maitoe |  |  | 2515 | 2455 | 65% | name+values | 95.11 | [0.02, 0.06, 0.12, 0.21, 0.35, 0.49, 0.6, 0.93, 1.63] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[545];A[29];H[38] | NEG 11%, ABOVE <1%, BELOW 73% | S -Maito (f2), IgE-vasta-aineet |  | Serum |  | Cow milk IgE Ab [Units/volume] in Serum |
| 3360 | s-munavae | u/ml | u/ml | 1217 | 985 | 32% | name+unit+values | 0.49 | [0.04, 0.12, 0.19, 0.29, 0.39, 0.57, 0.95, 2.19, 12.5] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[206];A[281];H[328] |  | S -Munanvalkuainen (f1), IgE-vasta-aineet |  | Serum |  | Egg white IgE Ab [Units/volume] in Serum |
| 3361 | s-munavae |  |  | 2620 | 2551 | 68% | name+values | 96.34 | [0.09, 0.15, 0.25, 0.35, 0.42, 0.51, 0.7, 1.55, 3.14] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[510];A[28];H[26] | NEG 10%, BELOW 76% | S -Munanvalkuainen (f1), IgE-vasta-aineet |  | Serum |  | Egg white IgE Ab [Units/volume] in Serum |
| 3362 | s-mypnab |  |  | 20250 | 15326 | 100% | name | 99.94 |  |  | N[3020];A[33] | POS <1%, NEG <1% | S -Mycoplasma pneumoniae, vasta-aineet |  | Serum |  | Mycoplasma pneumoniae Ab in Serum |
| 3363 | s-mypnabg | au/ml | au/ml | 2413 | 2230 | 14% | name+unit+values | 0 | [0.5, 1, 1.6, 2.3, 3.1, 4.6, 6.7, 11, 21] | AF[,10] AM[,10] MF[,10] | N[687];A[36];H[466] |  | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 3364 | s-mypnabg | eiu | eiu | 9833 | 8233 | 55% | name+unit+values | 0 | [51, 65, 78, 94, 111, 133, 160, 198, 257] | AF[0,45] AM[0,45] MM[,45] | N[1170];A[1580];H[717] |  | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 3365 | s-mypnabg |  |  | 5173 | 4756 | 29% | name | 100 |  | AF[0,10] AM[0,10] MF[,10] | N[685];A[43] | POS <1%, NEG 6%, ABOVE 10%, BELOW 80% | S -Mycoplasma pneumoniae, IgG-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgG Ab [Units/volume] in Serum |
| 3366 | s-mypnabm | index | index | 3773 | 3450 | 21% | name+unit+values | 0 | [1.2, 1.8, 2.3, 2.8, 3.4, 4.2, 5.2, 6.9, 9.7] | AF[,10] AM[,10] MF[,10] MM[,10] | N[1221];A[39];H[262] |  | S -Mycoplasma pneumoniae, IgM-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgM Ab [Ratio] in Serum |
| 3367 | s-mypnabm | s/co | s/co | 1177 | 1031 | 7% | name+unit+values | 0 | [0.1, 0.1, 0.2, 0.2, 0.3, 0.3, 0.5, 0.6, 1.1] | AF[0,1.1] AM[0,1.1] MM[,1.1] | N[635];A[51];H[49] |  | S -Mycoplasma pneumoniae, IgM-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgM Ab [Ratio] in Serum |
| 3368 | s-mypnabm |  |  | 13088 | 11118 | 72% | name | 100 |  | AF[0,1.04] AM[0,1.04] | N[1995];A[212];H[6] | POS 3%, NEG 88%, ABOVE <1%, BELOW 5% | S -Mycoplasma pneumoniae, IgM-vasta-aineet |  | Serum |  | Mycoplasma pneumoniae IgM Ab [Presence] in Serum |
| 3369 | s-om5glie | u/ml | u/ml | 929 | 874 | 61% | name+unit+values | 6.03 | [0, 0, 0, 0, 0, 0.01, 0.01, 0.02, 0.11] |  | N[392];A[32];H[22] |  | S -Vehnä, rekombinantti (rTri a 19, Omega-5 Gliadin, f416), IgE vasta-aineet |  | Serum |  | Wheat recombinant (rTri a 19) omega-5 gliadin IgE Ab [Units/volume] in Serum |
| 3370 | s-om5glie |  |  | 599 | 562 | 39% | name+values | 64.61 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[150] | BELOW 52% | S -Vehnä, rekombinantti (rTri a 19, Omega-5 Gliadin, f416), IgE vasta-aineet |  | Serum |  | Wheat recombinant (rTri a 19) omega-5 gliadin IgE Ab [Units/volume] in Serum |
| 3371 | s-pujoe | u/ml | u/ml | 5346 | 4852 | 47% | name+unit+values | 0.02 | [0.01, 0.02, 0.03, 0.06, 0.12, 0.21, 0.37, 0.76, 1.91] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1925];A[582];H[1024] |  | S -Pujon siitepöly (w6), IgE-vasta-aineet |  | Serum |  | Mugwort IgE Ab [Units/volume] in Serum |
| 3372 | s-pujoe | ucor | ucor | 507 | 407 | 4% | name+unit+values | 0 | [2094, 2252, 2332, 2396, 2482, 2554, 2628, 2743, 2963] |  |  |  | S -Pujon siitepöly (w6), IgE-vasta-aineet |  | Serum |  | Mugwort IgE Ab [Units/volume] in Serum |
| 3373 | s-pujoe |  |  | 5505 | 5285 | 48% | name+values | 91.28 | [0, 0.02, 0.06, 0.13, 0.25, 0.39, 0.65, 1.1, 2.87] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1142];A[118];H[94] | NEG <1%, BELOW 79% | S -Pujon siitepöly (w6), IgE-vasta-aineet |  | Serum |  | Mugwort IgE Ab [Units/volume] in Serum |
| 3374 | s-päivke | ucarr | ucarr | 507 | 407 | 100% | name+unit+values | 0 | [310, 348, 365, 381, 405, 425, 453, 482, 537] |  |  |  | S -Päivänkakkaran siitepöly (w7), IgE-vasta-aineet |  | Serum |  | Ox-eye daisy IgE Ab [Units/volume] in Serum |
| 3375 | s-pölyer | u/ml | u/ml | 18126 | 16174 | 76% | name+unit+values | 1.56 | [0.03, 0.04, 0.06, 0.12, 0.29, 0.79, 2.21, 5.9, 15.9] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[4535];A[2581];H[4286] |  | S- Pölyerittely, IgE-vasta-aineet |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 3376 | s-pölyer |  |  | 5792 | 5432 | 24% | name | 100 |  | AF[0,0.35] AM[0,0.35] MF[0,0.35] MM[,0.35] | N[770];A[45];H[28] | NEG 8%, ABOVE 1%, BELOW 80% | S- Pölyerittely, IgE-vasta-aineet |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 3377 | s-pölyerittely,igevasta-aineet | u/ml | u/ml | 789 | 773 | 76% | name+unit+values | 0 | [0.02, 0.03, 0.04, 0.07, 0.13, 0.3, 0.88, 2.66, 8.84] | AF[,0.35] | N[62];A[164] |  |  |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 3378 | s-ranao3e | u/ml | u/ml | 549 | 495 | 81% | name+unit+values | 2.19 | [0, 0, 0, 0.01, 0.02, 0.05, 0.21, 1.21, 9.48] |  | N[91];A[74];H[72] |  | S -Cashewpähkinä, rekombinantti (rAna o 3, f443), IgE vasta-aineet |  | Serum |  | Cashew nut recombinant (rAna o 3) IgE Ab [Units/volume] in Serum |
| 3379 | s-rarah2e | u/ml | u/ml | 928 | 767 | 69% | name+unit+values | 2.37 | [0, 0, 0, 0.01, 0.02, 0.03, 0.16, 1.34, 16.9] |  | N[198];A[115];H[119] |  | S -Maapähkinä, rekombinantti (rAra h 2, f423), IgE vasta-aineet |  | Serum |  | Peanut recombinant (rAra h 2) IgE Ab [Units/volume] in Serum |
| 3380 | s-rjugr1e | u/ml | u/ml | 555 | 503 | 83% | name+unit+values | 2.7 | [0, 0, 0, 0.01, 0.01, 0.02, 0.08, 0.56, 8.26] |  | N[116];A[55];H[57] |  | S -Saksanpähkinä, rekombinantti (rJug r 1, f441), IgE vasta-aineet |  | Serum |  | Walnut recombinant (rJug r 1) IgE Ab [Units/volume] in Serum |
| 3381 | s-ruok5er | u/ml | u/ml | 1894 | 1826 | 41% | name+unit+values | 1.85 | [0.03, 0.06, 0.1, 0.12, 0.15, 0.19, 0.27, 0.39, 0.77] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[534];A[73];H[240] |  | S- Ruoka-aine-erittely (fx5), IgE-vasta-aineet |  | Serum |  | Egg white+Milk+Codfish+Wheat+Peanut+Soybean IgE Ab [Units/volume] in Serum |
| 3382 | s-ruok5er |  |  | 2703 | 2624 | 59% | name+values | 94.89 | [0.07, 0.11, 0.12, 0.16, 0.21, 0.32, 0.37, 0.5, 0.79] | AF[,0.35] AM[,0.35] MM[,0.35] | N[540];A[7];H[10] | NEG 1%, BELOW 70% | S- Ruoka-aine-erittely (fx5), IgE-vasta-aineet |  | Serum |  | Egg white+Milk+Codfish+Wheat+Peanut+Soybean IgE Ab [Units/volume] in Serum |
| 3383 | s-soijape | u/ml | u/ml | 596 | 555 | 20% | name+unit+values | 2.52 | [0.01, 0.04, 0.08, 0.12, 0.17, 0.26, 0.37, 0.65, 1.39] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[209];A[42];H[126] |  | S -Soijapapu (f14), IgE-vasta-aineet |  | Serum |  | Soybean IgE Ab [Units/volume] in Serum |
| 3384 | s-soijape |  |  | 2459 | 2386 | 80% | name | 98.33 |  | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[491] | NEG 11%, BELOW 83% | S -Soijapapu (f14), IgE-vasta-aineet |  | Serum |  | Soybean IgE Ab [Units/volume] in Serum |
| 3385 | s-timotee | u/ml | u/ml | 6591 | 5968 | 58% | name+unit+values | 0.03 | [0.01, 0.04, 0.16, 0.38, 0.73, 1.5, 3.02, 6.02, 15] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1257];A[1506];H[2442] |  | S -Timotein siitepöly (g6), IgE-vasta-aineet |  | Serum |  | Timothy IgE Ab [Units/volume] in Serum |
| 3386 | s-timotee |  |  | 4815 | 4624 | 42% | name+values | 86.79 | [0.02, 0.13, 0.38, 0.74, 1.15, 1.95, 3.47, 6.65, 16.5] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[896];A[286];H[233] | NEG <1%, ABOVE 1%, BELOW 71% | S -Timotein siitepöly (g6), IgE-vasta-aineet |  | Serum |  | Timothy IgE Ab [Units/volume] in Serum |
| 3387 | s-turskae | u/ml | u/ml | 773 | 693 | 23% | name+unit+values | 1.55 | [0, 0, 0, 0.01, 0.01, 0.02, 0.06, 0.18, 1.43] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[256];A[64];H[60] |  | S -Turska (f3), IgE-vasta-aineet |  | Serum |  | Codfish IgE Ab [Units/volume] in Serum |
| 3388 | s-turskae |  |  | 2632 | 2552 | 77% | name | 97.83 |  | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[661];A[10];H[8] | NEG 11%, BELOW 75% | S -Turska (f3), IgE-vasta-aineet |  | Serum |  | Codfish IgE Ab [Units/volume] in Serum |
| 3389 | s-vehnäe | u/ml | u/ml | 889 | 836 | 28% | name+unit+values | 2.47 | [0.02, 0.06, 0.11, 0.15, 0.21, 0.3, 0.48, 0.83, 1.8] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[249];A[97];H[191] |  | S -Vehnäjauho (f4), IgE-vasta-aineet |  | Serum |  | Wheat IgE Ab [Units/volume] in Serum |
| 3390 | s-vehnäe |  |  | 2324 | 2251 | 72% | name+values | 97.2 | [0.04, 0.11, 0.14, 0.18, 0.21, 0.32, 0.47, 0.73, 2.25] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[507];A[12];H[9] | NEG 12%, BELOW 81% | S -Vehnäjauho (f4), IgE-vasta-aineet |  | Serum |  | Wheat IgE Ab [Units/volume] in Serum |

