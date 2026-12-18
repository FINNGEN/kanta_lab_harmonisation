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
Here is group 1076.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3007315 | Brazil Nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 73,550 |
| 3023430 | Cat dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 487,440 |
| 3014133 | Dog dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 483,290 |
| 3012932 | Hazelnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 174,410 |
| 3010726 | Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 38,510 |
| 3008401 | Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 184,260 |
| 3027300 | Silver Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 214,120 |
| 3003888 | Timothy IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 340,140 |
| 3015665 | Acarus siro IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 55,050 |
| 3016031 | Almond IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 199,410 |
| 3003531 | Amoxicillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 2,900 |
| 3018688 | Ampicillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 6,920 |
| 3026029 | Penicillin V IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 74,360 |
| 3037297 | Penicillin G IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 99,370 |
| 3033893 | Apple IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 68,200 |
| 3014829 | Banana IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 36,780 |
| 3007700 | Barley IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 63,750 |
| 3035457 | Cefaclor IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 4,550 |
| 3009234 | Ganglioside GM1 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3035680 | Ganglioside GM1 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3028520 | Gluten IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 31,460 |
| 3019406 | Latex IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 42,290 |
| 3018001 | Oat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 64,180 |
| 3003843 | Paprika IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 5,430 |
| 3025365 | Pea IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 27,550 |
| 3007542 | Rye IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 142,600 |
| 3036312 | Salmon IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 127,730 |
| 3021226 | Shrimp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 367,710 |
| 3017958 | Strawberry IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 52,050 |
| 3007518 | Tomato IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 78,570 |
| 3019775 | Ganglioside GM1b IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.992 | 0 |
| 3019710 | Ganglioside GM1 IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.991 | 4,890 |
| 3004547 | Ganglioside GM1b IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.987 | 0 |
| 3036565 | Ganglioside GM1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.980 | 0 |
| 3020299 | Ganglioside GM1 IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.976 | 0 |
| 3016848 | Dog dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3003557 | Cat dander IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 90,660 |
| 3000936 | Kiwifruit IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.968 | 29,570 |
| 3039077 | Ganglioside GM1 IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 2,960 |
| 3008272 | Almond Tree IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.964 | 0 |
| 3033827 | Mugwort IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 0 |
| 647241 | Brazil Nut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.963 | 0 |
| 3040200 | Ganglioside GM1 IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.962 | 2,890 |
| 3020655 | Honey bee IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.960 | 38,330 |
| 646662 | Acarus siro IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.960 | 0 |
| 3000655 | Barley IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 0 |
| 3036637 | Gluten IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.956 | 1,270 |
| 3028786 | Paprika IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.955 | 0 |
| 3035633 | Horse hair+Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 8,200 |
| 3010054 | Hazelnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.954 | 18,760 |
| 648276 | Silver Birch IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.954 | 0 |
| 3015554 | Penicillium notatum IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.953 | 4,620 |
| 646444 | Mugwort IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 3025355 | Hazelnut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 0 |
| 646222 | Tomato IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.951 | 0 |
| 3033475 | Ganglioside GD1b IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 0 |
| 3007065 | Rye IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 0 |
| 3009841 | Latex IgE Ab [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.951 | 0 |
| 3005585 | Ganglioside GD1a IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 0 |
| 3013004 | Penicillium sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 0 |
| 645361 | Hazelnut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.950 | 0 |
| 647118 | Paprika IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.949 | 0 |
| 3013227 | Oat IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 0 |
| 3025103 | Yellow Jacket IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.949 | 38,270 |
| 645764 | Timothy IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.949 | 0 |
| 649194 | Rye IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.949 | 0 |
| 40759832 | Dog dander+Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.948 | 0 |
| 645503 | Strawberry IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.947 | 0 |
| 3038120 | Barley Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.947 | 0 |
| 3034097 | Oat+Barley IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.946 | 0 |
| 3044896 | Ampicillin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 645873 | Shrimp IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.946 | 0 |
| 645507 | Oat IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.946 | 0 |
| 3042951 | Complement C1q Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 8,030 |
| 648163 | Barley IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.946 | 0 |
| 646640 | Almond IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.945 | 0 |
| 3035728 | Oat pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.944 | 10,160 |
| 3003432 | Oat smut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.944 | 0 |
| 3042731 | Campylobacter jejuni IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.943 | 0 |
| 42529011 | Campylobacter jejuni IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.943 | 0 |
| 649225 | Apple IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.943 | 0 |
| 648334 | Honey Bee venom IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.943 | 0 |
| 3006714 | Salmon roe IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.943 | 0 |
| 1989117 | Penicillium frequentans IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.943 | 0 |
| 3052284 | Barley smut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.942 | 0 |
| 645188 | Salmon IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.942 | 0 |
| 3001852 | Strawberry IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3011580 | Brazil Nut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 3015480 | Almond IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 40759577 | Horse dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.938 | 0 |
| 645438 | Pea IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.937 | 0 |
| 3003178 | Pea IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 0 |
| 40765896 | Penicillium brevicompactum IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.936 | 1,250 |
| 3002726 | Banana IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.936 | 0 |
| 44816697 | Penicillium sp IgG Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.935 | 0 |
| 40759476 | Penicillium notatum IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.935 | 0 |
| 3023813 | Salmon IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.934 | 0 |
| 3011863 | Tomato IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 1,340 |
| 3044297 | Cefaclor IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 0 |
| 40765809 | Dog dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.932 | 0 |
| 3040612 | Horse dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.931 | 0 |
| 3024082 | Ampicillin IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.930 | 0 |
| 40765808 | Cat dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.930 | 0 |
| 3022101 | Horse epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.930 | 8,380 |
| 3042333 | Brazil Nut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.930 | 0 |
| 3010835 | Shrimp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.929 | 0 |
| 3034683 | White Birch IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.928 | 33,280 |
| 3035624 | Silver Birch IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 42,560 |
| 3027065 | Silver Birch IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 3013797 | California Mugwort IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 0 |
| 40759331 | Cat dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.925 | 0 |
| 3028136 | Grey Alder IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.924 | 68,390 |
| 3012530 | Timothy IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 4,910 |
| 40759369 | Dog dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.923 | 0 |
| 36031415 | Gliadin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 0 |
| 3015103 | White Alder IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.920 | 0 |
| 3035514 | Cat dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.920 | 0 |
| 40765940 | Mugwort IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.920 | 0 |
| 3040902 | Mugwort IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 40763989 | Silver Birch IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 646040 | Brown shrimp IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.918 | 0 |
| 3013102 | Wild Oats IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 0 |
| 3004455 | Honey IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.917 | 2,550 |
| 647710 | Kiwi (Actinidia deliciosa) IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.916 | 0 |
| 40764000 | Paprika IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.916 | 0 |
| 647057 | Hazelnut Pollen IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.916 | 0 |
| 40764094 | Dog dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.915 | 0 |
| 40767663 | Brazil Nut recombinant (rBer e) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 5,860 |
| 3035562 | Horse serum proteins IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 0 |
| 646901 | Paprika IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.914 | 0 |
| 40765846 | Paprika IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.914 | 0 |
| 3039715 | Penicillium sp IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.914 | 0 |
| 647974 | Whiteleg shrimp IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.913 | 0 |
| 40759446 | Mugwort IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.913 | 0 |
| 3041451 | Hazelnut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.912 | 0 |
| 3012494 | Peanut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.912 | 541,180 |
| 3045304 | Campylobacter jejuni IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.911 | 0 |
| 40759319 | Brazil Nut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.911 | 0 |
| 3015575 | Latex IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.911 | 0 |
| 3040454 | Campylobacter sp IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.911 | 0 |
| 649234 | Barley IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.910 | 0 |
| 40765812 | Hazelnut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.910 | 0 |
| 3010065 | Yellow Jacket IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.910 | 0 |
| 3021262 | Cultivated Rye IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.910 | 5,410 |
| 40759466 | Paprika IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.910 | 0 |
| 3042351 | Yellow Jacket IgE Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.909 | 0 |
| 646349 | Brazil Nut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.909 | 0 |
| 40765813 | Brazil Nut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.909 | 0 |
| 3039124 | Barley IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.908 | 1,440 |
| 40760119 | Yellow Jacket IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 0 |
| 648846 | Oat IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.908 | 0 |
| 40768471 | Mugwort native (nArt v) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.908 | 0 |
| 3013598 | Hornet venom IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 0 |
| 40764073 | Rye IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.906 | 0 |
| 40764034 | Barley IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.906 | 0 |
| 648629 | Hazelnut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.905 | 0 |
| 645122 | Rye IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.905 | 0 |
| 3041042 | Almond IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.904 | 0 |
| 3015666 | Penicillium notatum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 1,920 |
| 3037650 | Campylobacter sp IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.904 | 0 |
| 40764027 | Strawberry IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.904 | 0 |
| 645345 | Shrimp (Penaeus monodon) IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.904 | 0 |
| 646626 | Honey bee IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.904 | 0 |
| 3023626 | Latex Bencard IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 0 |
| 3040762 | Tomato IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.903 | 0 |
| 21492476 | Cat dander native (nFel d) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 1,600 |
| 3012418 | Timothy IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.903 | 0 |
| 3002538 | Oyster IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 36,660 |
| 40764048 | Banana IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.902 | 0 |
| 3014124 | Kiwifruit IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.902 | 0 |
| 3005199 | Silver Birch recombinant (rBet v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 0 |
| 40759308 | Barley IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.902 | 0 |
| 3008815 | Elder IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.902 | 0 |
| 3014591 | Smooth Alder IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 1,400 |
| 3020378 | Complement C1q Ag [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.900 | 0 |
| 645745 | Strawberry IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.900 | 0 |
| 3042125 | Rye IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.900 | 1,560 |
| 647425 | Almond IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.899 | 0 |
| 40764057 | Timothy IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 1988587 | Horse hair+Horse dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.899 | 0 |
| 40763987 | Oat IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 3039263 | Salmon IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.899 | 0 |
| 649456 | Horse IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.898 | 0 |
| 3027231 | Wheat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 500,840 |
| 40765823 | Gluten IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.898 | 8,920 |
| 3000214 | Silver Birch recombinant (rBet v) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 2,700 |
| 40768453 | Hazelnut native (nCor a) 9 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 13,850 |
| 3011777 | Horse meat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 0 |
| 40761883 | Campylobacter jejuni IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.897 | 0 |
| 3027020 | Pear IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 15,300 |
| 3025646 | Apple Tree IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 0 |
| 40759404 | Hazelnut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.896 | 0 |
| 3016500 | Fruit IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.896 | 0 |
| 3028187 | Honey bee IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.896 | 0 |
| 40759814 | Cephalexin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 3039829 | Penicillin V IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.895 | 0 |
| 3008517 | Red Alder IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.895 | 0 |
| 3041465 | Campylobacter sp IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.894 | 0 |
| 3014947 | Horse Fly IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 1616603 | Bacampicillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 3030402 | Cephalosporin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 1,180 |
| 3003966 | Gliadin IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.894 | 72,770 |
| 37174184 | Paprika IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.894 | 0 |
| 3039559 | Strawberry IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.893 | 1,710 |
| 40764031 | Gluten IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.893 | 0 |
| 40766188 | Mugwort native (nArt v) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.892 | 0 |
| 647705 | Banana IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.892 | 0 |
| 42528750 | Silver Birch recombinant (rBet v) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.892 | 0 |
| 40764061 | Pea IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.892 | 0 |
| 40759564 | Rye IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.892 | 0 |
| 646063 | Pea IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.892 | 0 |
| 1988465 | Penicillin V IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.892 | 0 |
| 3030131 | Penicillin G IgG Ab [Mass/volume] in Serum | LOINC | TRUE |  | 0.892 | 0 |
| 1989008 | Silver Birch IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.891 | 0 |
| 1617577 | Oxacillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 0 |
| 3043654 | Campylobacter sp IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.891 | 0 |
| 40759514 | Strawberry IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.891 | 0 |
| 3023822 | Latex glove extract IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 0 |
| 3025966 | Peach IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 144,700 |
| 3036743 | Cow milk IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.890 | 2,760 |
| 3019999 | Cat serum albumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 1,620 |
| 40759389 | Gluten IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.889 | 7,250 |
| 3010301 | Wild rye grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 0 |
| 648138 | Tomato IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.889 | 0 |
| 36031250 | Straw dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 0 |
| 40763407 | Banana IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.889 | 2,760 |
| 3031955 | Amoxicillin IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.889 | 0 |
| 3035741 | Cefuroxime IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 0 |
| 3013101 | Penicillium notatum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.887 | 463,240 |
| 646629 | Shrimp IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.887 | 0 |
| 37171033 | Kiwi fruit specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.887 | 0 |
| 3046124 | Kiwifruit IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.886 | 0 |
| 3018469 | Dog Fennel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 38,270 |
| 21493175 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.886 | 0 |
| 3019411 | Honey bee IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 0 |
| 649237 | Dog IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.886 | 0 |
| 3008136 | Dog epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 97,180 |
| 40759355 | Cow milk IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.885 | 0 |
| 3001448 | Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 12,220 |
| 37170900 | Hazel pollen specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.884 | 0 |
| 3037820 | Gliadin IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.884 | 78,960 |
| 3023949 | Allscale IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.884 | 0 |
| 3001151 | Sole IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.883 | 2,350 |
| 3002074 | Black-eye pea IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.883 | 0 |
| 3024218 | Fig IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.883 | 0 |
| 1989144 | Penicillin V IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.882 | 0 |
| 3006750 | Campylobacter jejuni Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.882 | 0 |
| 3035118 | Cow hair+Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 8,100 |
| 3031836 | Ampicillin IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.882 | 0 |
| 3013765 | Hay IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.882 | 0 |
| 647468 | Salmon IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.881 | 0 |
| 40768474 | Shrimp native (nPen m) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 0 |
| 3007015 | Cashew nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 189,160 |
| 40763444 | Pea IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.881 | 1,480 |
| 3000279 | Paper IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 0 |
| 3043254 | Apple IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.881 | 0 |
| 3027908 | Berry IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.881 | 0 |
| 37170483 | Brazil nut specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.880 | 0 |
| 40763403 | Almond IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.880 | 2,340 |
| 1988575 | Penicillin G IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.879 | 0 |
| 40759307 | Banana IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.879 | 0 |
| 3001056 | Sweat Bee IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.879 | 0 |
| 40763455 | Salmon IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.879 | 1,220 |
| 1091901 | Aluminum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 0 |
| 40759866 | Azithromycin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 0 |
| 646558 | Almond milk IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.878 | 0 |
| 40759419 | Kiwifruit IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.878 | 0 |
| 3050765 | Latex IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.878 | 0 |
| 3008534 | Eel IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 0 |
| 37170500 | Cat dander specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.877 | 0 |
| 40761804 | Gliadin peptide IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.877 | 214,350 |
| 3023739 | Starfruit IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.877 | 0 |
| 40759815 | Cloxacillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.876 | 0 |
| 3011228 | Bumble Bee IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.876 | 2,740 |
| 37172206 | Campylobacter jejuni IgG antibody titre in serum | SNOMED | TRUE |  | 0.876 | 0 |
| 3009442 | Apple IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.876 | 0 |
| 3034909 | Tomato IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.875 | 5,850 |
| 40768482 | Shrimp native (nPen m) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.875 | 0 |
| 3028471 | Vanilla IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 6,330 |
| 3004274 | Wasp venom IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 0 |
| 40763458 | Shrimp IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.874 | 2,720 |
| 40759526 | Tomato IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.873 | 0 |
| 3023235 | Rice IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 64,040 |
| 1617385 | Cephalothin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 40759290 | Almond IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.872 | 234,300 |
| 40765895 | Paecilomyces sp IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.872 | 0 |
| 3011492 | Wormwood IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 26,820 |
| 3044591 | Timothy recombinant (rPhl p) 12 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 0 |
| 1617393 | Azlocillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.869 | 0 |
| 40759504 | Salmon IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.868 | 0 |
| 3040699 | Yellow Jacket IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.868 | 0 |
| 21493135 | Timothy IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.868 | 0 |
| 40759555 | Yellow Jacket IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.867 | 0 |
| 40761882 | Campylobacter jejuni IgM Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.867 | 0 |
| 37170747 | Salmon specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.867 | 0 |
| 1988231 | Amoxicillin IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.867 | 0 |
| 40765825 | Kiwifruit IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.867 | 0 |
| 42528769 | Chum salmon roe IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.866 | 0 |
| 645877 | Kiwi (Actinidia deliciosa) IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.866 | 0 |
| 37171180 | Banana specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.866 | 0 |
| 40759829 | Clarithromycin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.866 | 0 |
| 3024423 | Cow milk IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.866 | 0 |
| 3040405 | Yellow Jacket IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.866 | 0 |
| 3001389 | Timothy recombinant (rPhl p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.866 | 0 |
| 3017617 | Epidermal Allergen Mix 1 (Cat dander+Cow dander+Dog dander+Horse dander) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.865 | 0 |
| 37170547 | Paprika, sweet pepper specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.863 | 0 |
| 3007438 | Timothy recombinant (rPhl p) 11 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.863 | 0 |
| 3035897 | Timothy recombinant (rPhl p) 6 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.863 | 0 |
| 1988570 | Amoxicillin IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.862 | 0 |
| 3966696 | Acarus siro IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.861 | 0 |
| 3026868 | Penicillium brevicompactum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.860 | 0 |
| 3002140 | Complement C1q [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.860 | 31,520 |
| 3017065 | Campylobacter jejuni Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.859 | 0 |
| 40768484 | Kiwi native (nAct d) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.859 | 0 |
| 3044763 | Cow epithelium+Cow dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.858 | 0 |
| 3032127 | Clindamycin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.857 | 0 |
| 37170979 | Cefaclor specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.857 | 0 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.857 | 0 |
| 3037381 | Mango IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.856 | 29,240 |
| 37170866 | Tomato specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.856 | 0 |
| 3037515 | Green Pepper IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.855 | 7,700 |
| 3042321 | Cow dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.855 | 0 |
| 40760155 | Phadiatop inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 42870315 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 649322 | Yellow Jacket IgG4 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.854 | 0 |
| 40758043 | Gentamicin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.853 | 0 |
| 40765865 | Goat milk IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.851 | 0 |
| 3006420 | Alfalfa Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 3016608 | B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.850 | 0 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 8,190 |
| 42870314 | Inhalant Allergen Mix 6 (Alternaria tenuis+Mugwort+Silver birch+Cladosporium herbarum+Timothy grass) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 3015142 | Tuna IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 155,620 |
| 40759390 | Goat milk IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.849 | 0 |
| 3020999 | Complement C1q Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.848 | 13,080 |
| 3005562 | Chestnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.847 | 0 |
| 36304336 | Complement C1q.functional [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.847 | 0 |
| 3015305 | Plum Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.847 | 0 |
| 3004977 | Onion IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 20,470 |
| 3008676 | Campylobacter fetus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.843 | 0 |
| 40762151 | Cow whey IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.841 | 0 |
| 40759540 | Cow whey IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.840 | 0 |
| 42870312 | Inhalant Allergen Mix 8 (Mugwort+Common silver birch+Cat dander+C herbarum+Dermatophagoides pteronyssinus+Dog dander+Timothy grass+Rye) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 0 |
| 3001079 | Blood group antibody screen [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.838 | 2,520,530 |
| 3041700 | Complement C1q Ab [Presence] in Serum | LOINC | TRUE |  | 0.835 | 10,940 |
| 3022073 | Campylobacter jejuni Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.834 | 0 |
| 3017800 | H Ab [Presence] in Serum | LOINC | TRUE |  | 0.834 | 0 |
| 3000876 | Codfish IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.832 | 373,340 |
| 3016598 | A1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.831 | 0 |
| 3022870 | Complement C1q Ag [Units/volume] in Serum or Plasma by Raji cell assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.831 | 0 |
| 42528737 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.828 | 0 |
| 42868537 | Multiple inhalant allergen IgE Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.826 | 0 |
| 3043915 | Codfish IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.825 | 0 |
| 40764167 | XXX blood group Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.825 | 1,730 |
| 3025552 | Complement C1 esterase inhibitor free IgG Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.823 | 0 |
| 3003502 | A,B Ab [Presence] in Serum or Plasma from Donor | LOINC | TRUE |  | 0.821 | 0 |
| 3000860 | A,B Ab [Presence] in Serum or Plasma from Blood product unit | LOINC | TRUE |  | 0.821 | 0 |
| 3003294 | Goat milk IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.820 | 0 |
| 3965130 | Hr^B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.820 | 0 |
| 3028005 | Isocyanate IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.819 | 0 |
| 3026986 | P1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 2,420 |
| 1988614 | Sheep milk IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.818 | 0 |
| 3004817 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.818 | 0 |
| 40764029 | Codfish IgG Ab/IgE total in Serum | LOINC | TRUE | % | 0.817 | 0 |
| 3032256 | Immune complex.IgG [Units/volume] in Serum or Plasma by C1q binding assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.817 | 0 |
| 3038357 | Casein IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.814 | 12,210 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.814 | 0 |
| 3006448 | Complement C1 esterase inhibitor bound IgG Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.813 | 0 |
| 3013236 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab RAST class [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.803 | 2,140 |
| 3009176 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.802 | 0 |
| 3017242 | Casein IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.800 | 0 |
| 3017414 | Tyrophagus putrescentiae IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.799 | 0 |
| 44816894 | Food Allergen Mix 7A (Peanut+Cow milk+Egg white+Soybean+Wheat+Rice) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.799 | 0 |
| 3026824 | Chortoglyphus arcuatus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.798 | 0 |
| 3000510 | Lepidoglyphus destructor IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.797 | 67,640 |
| 3001488 | Cow milk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.796 | 280,480 |
| 3030225 | Food Allergen Mix 26 (Peanut+Cow milk+Egg white+Mustard) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.794 | 0 |
| 42528736 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab RAST class [Presence] in Serum by Multidisk | LOINC | TRUE |  | 0.791 | 0 |
| 3019966 | Sericin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.791 | 0 |
| 3012002 | Dermatophagoides microceras IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.789 | 0 |
| 3024119 | Wild Silk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.785 | 0 |
| 40764093 | Cow milk IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.779 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3428 | !pak.maitoigavasta-aineet | % | % | 131 | 130 | 89% | name+unit+values | 0 | [0.6, 0.8, 1.2, 1.9, 2.8, 3.9, 5.2, 9.1, 16.6] |  | N[94];A[37] |  |  |  |  |  | Cow milk IgA Ab [Ratio] in Serum |
| 3429 | !pak.maitoiggvasta-aineet | % | % | 145 | 144 | 100% | name+unit+values | 0 | [1, 1.6, 2.4, 3.2, 4.3, 5.9, 8.4, 13.2, 27.7] |  | N[130];A[15] |  |  |  |  |  | Cow milk IgG Ab [Ratio] in Serum |
| 3430 | koivue | u/ml | u/ml | 223 | 205 | 70% | name+unit+values | 0 | [0, 0.01, 0.09, 0.34, 0.76, 1.8, 5, 9.8, 31] | AF[0,0.35] AM[,0.35] | N[10];A[133] |  |  | Koivun siitepöly (t3), IgE-vasta-aineet |  |  | Silver birch IgE Ab [Units/volume] in Serum |
| 3431 | p-c1qabg |  |  | 207 | 194 | 68% | name | 95.65 |  |  | N[40] | BELOW 88% | P-Komplementti C1q, IgG-vasta-aineet |  | Plasma |  | Complement C1q IgG Ab [Units/volume] in Serum or Plasma |
| 3432 | pujoe | u/ml | u/ml | 225 | 207 | 64% | name+unit+values | 0 | [0, 0.01, 0.02, 0.06, 0.13, 0.28, 0.58, 0.99, 1.7] | AF[0,0.35] | N[16];A[84] |  |  | Pujon siitepöly (w6), IgE-vasta-aineet |  |  | Mugwort IgE Ab [Units/volume] in Serum |
| 3433 | pujoe |  |  | 125 | 118 | 36% | name | 84.8 |  | AF[0,0.35] AM[0,0.35] | N[25];A[11] | BELOW 65% |  | Pujon siitepöly (w6), IgE-vasta-aineet |  |  | Mugwort IgE Ab [Units/volume] in Serum |
| 3434 | s-amokse | u/ml | u/ml | 220 | 217 | 71% | name+unit+values | 2.73 | [0.01, 0.02, 0.03, 0.03, 0.04, 0.05, 0.06, 0.08, 0.15] |  | N[103] |  | S -Amoksisilliini (c6), IgE-vasta-aineet |  | Serum |  | Amoxicillin IgE Ab [Units/volume] in Serum |
| 3435 | s-ampise | u/ml | u/ml | 133 | 131 | 100% | name+unit+values | 0 | [0.02, 0.02, 0.03, 0.03, 0.03, 0.04, 0.05, 0.06, 0.09] |  | N[77] |  | S -Ampisilliini (c5), IgE-vasta-aineet |  | Serum |  | Ampicillin IgE Ab [Units/volume] in Serum |
| 3436 | s-ampmyre | u/ml | u/ml | 389 | 350 | 79% | name+unit+values | 2.06 | [0.01, 0.01, 0.03, 0.08, 0.28, 0.64, 1.4, 3.18, 9.11] | AF[,0.35] AM[,0.35] | N[84];A[109];H[65] |  | S -Ampiaisen myrkky (i3), IgE-vasta-aineet |  | Serum |  | Yellow jacket venom IgE Ab [Units/volume] in Serum |
| 3437 | s-ampmyre |  |  | 101 | 98 | 21% | name | 59.41 |  | AF[,0.35] | N[13];A[15];H[12] | ABOVE 7%, BELOW 39% | S -Ampiaisen myrkky (i3), IgE-vasta-aineet |  | Serum |  | Yellow jacket venom IgE Ab [Units/volume] in Serum |
| 3438 | s-asiroe | u/ml | u/ml | 105 | 104 | 55% | name+unit+values | 9.52 | [0, 0, 0, 0.01, 0.01, 0.03, 0.12, 0.2, 0.75] |  | N[10];A[15] |  | S -Acarus siro (d70), IgE-vasta-aineet |  | Serum |  | Acarus siro IgE Ab [Units/volume] in Serum |
| 3439 | s-banaane | u/ml | u/ml | 144 | 140 | 81% | name+unit+values | 4.17 | [0.02, 0.04, 0.05, 0.07, 0.1, 0.13, 0.28, 0.83, 1.94] | AF[,0.35] | N[52];A[24];H[15] |  | S -Banaani (f92), IgE-vasta-aineet |  | Serum |  | Banana IgE Ab [Units/volume] in Serum |
| 3440 | s-campaba | titre | titre | 498 | 470 | 29% | name+unit+values | 0 | [480, 570, 670, 790, 960, 1200, 1500, 2100, 3000] | AF[,2000] AM[,2000] | N[7];A[78];H[26] |  | S -Campylobacter, IgA-vasta-aineet |  | Serum |  | Campylobacter sp IgA Ab [Titer] in Serum |
| 3441 | s-campaba |  |  | 1146 | 1078 | 66% | name+values | 94.59 | [410, 500, 590, 670, 770, 900, 1100, 1300, 1900] | AF[0,2000] AM[,2000] | N[345];A[6] | NEG 11%, BELOW 79% | S -Campylobacter, IgA-vasta-aineet |  | Serum |  | Campylobacter sp IgA Ab [Titer] in Serum |
| 3442 | s-campabg | titre | titre | 428 | 397 | 24% | name+unit+values | 0 | [1200, 1400, 1700, 2100, 2700, 3400, 4600, 6600, 12000] | AF[,9000] AM[,9000] | N[8];A[50];H[21] |  | S -Campylobacter, IgG-vasta-aineet |  | Serum |  | Campylobacter sp IgG Ab [Titer] in Serum |
| 3443 | s-campabg | u/ml | u/ml | 139 | 134 | 8% | name+unit+values | 0 | [4, 5, 6, 7, 9, 16, 23, 32, 46] | AF[,20] AM[,20] | N[29];A[14] |  | S -Campylobacter, IgG-vasta-aineet |  | Serum |  | Campylobacter sp IgG Ab [Units/volume] in Serum |
| 3444 | s-campabg |  |  | 1205 | 1139 | 68% | name | 95.6 |  | AF[0,9000] AM[,9000] | N[339] | POS <1%, NEG 11%, BELOW 81% | S -Campylobacter, IgG-vasta-aineet |  | Serum |  | Campylobacter sp IgG Ab [Titer] in Serum |
| 3445 | s-eläi1er | u/ml | u/ml | 136 | 132 | 78% | name+unit+values | 0 | [0.01, 0.01, 0.02, 0.02, 0.04, 0.07, 0.15, 0.41, 1.66] | AF[,0.35] | N[63];A[16];H[12] |  | S -Eläinerittely (ex1), IgE-vasta-aineet |  | Serum |  | Cat dander+Cow dander+Dog dander+Horse dander IgE Ab [Units/volume] in Serum |
| 3446 | s-gangabg |  |  | 449 | 425 | 83% | name | 95.1 |  |  | N[107] | POS 1%, NEG 7%, BELOW 72% | S -Gangliosidi(Gm1), IgG-vasta-aineet |  | Serum |  | Ganglioside GM1 IgG Ab [Units/volume] in Serum |
| 3447 | s-gangabm |  |  | 485 | 455 | 88% | name | 95.46 |  |  | N[108] | NEG 8%, BELOW 71% | S -Gangliosidi(Gm1), IgM-vasta-aineet |  | Serum |  | Ganglioside GM1 IgM Ab [Units/volume] in Serum |
| 3448 | s-gluteee | u/ml | u/ml | 150 | 147 | 79% | name+unit+values | 0.67 | [0.01, 0.01, 0.02, 0.02, 0.03, 0.04, 0.06, 0.13, 0.37] |  | N[71];A[12] |  | S -Gluteeni (f79), IgE-vasta-aineet |  | Serum |  | Gluten IgE Ab [Units/volume] in Serum |
| 3449 | s-gpene | u/ml | u/ml | 206 | 202 | 68% | name+unit+values | 4.85 | [0, 0, 0, 0, 0, 0, 0.01, 0.02, 0.05] |  | N[94];A[6] |  | S -G Penisilliini (c1), IgE-vasta-aineet |  | Serum |  | Penicillin G IgE Ab [Units/volume] in Serum |
| 3450 | s-gpenige |  |  | 149 | 142 | 71% | name | 100 |  |  | N[28] |  | S -Penisilliini G, IgE-vasta-aineet |  | Serum |  | Penicillin G IgE Ab [Units/volume] in Serum |
| 3451 | s-haspähe | u/ml | u/ml | 789 | 751 | 82% | name+unit+values | 0.13 | [0, 0.01, 0.01, 0.06, 0.3, 1.21, 2.95, 7.16, 18] | AF[,0.35] | N[360];A[95];H[290] |  | S -Hasselpähkinä (f17), IgE-vasta-aineet |  | Serum |  | Hazelnut IgE Ab [Units/volume] in Serum |
| 3452 | s-haspähe |  |  | 179 | 175 | 18% | name | 74.3 |  | AF[,0.35] | N[32];A[38];H[16] | ABOVE 9%, BELOW 58% | S -Hasselpähkinä (f17), IgE-vasta-aineet |  | Serum |  | Hazelnut IgE Ab [Units/volume] in Serum |
| 3453 | s-hernee | u/ml | u/ml | 115 | 105 | 80% | name+unit+values | 2.61 | [0, 0.01, 0.01, 0.03, 0.07, 0.14, 0.37, 1.24, 5.03] |  | N[40];A[16];H[18] |  | S -Herne (f12), IgE-vasta-aineet |  | Serum |  | Pea IgE Ab [Units/volume] in Serum |
| 3454 | s-hevosenhilse(e3),ige-vasta-aineet | u/ml | u/ml | 108 | 108 | 70% | name+unit+values | 0 | [0, 0, 0.01, 0.02, 0.03, 0.05, 0.12, 0.28, 0.91] |  | N[13];A[19] |  |  |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 3455 | s-hevosenhilse(e3),igevasta-aineet | u/ml | u/ml | 156 | 151 | 58% | name+unit+values | 0 | [0.01, 0.01, 0.02, 0.04, 0.08, 0.27, 0.42, 1.14, 2.28] | AF[,0.35] | N[53];A[54] |  |  |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 3456 | s-hevosenhilse(e3),igevasta-aineet |  |  | 112 | 110 | 42% | name | 100 |  |  | N[25] | BELOW 89% |  |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 3457 | s-hevosenhilse,igevasta-aineet | u/ml | u/ml | 178 | 174 | 31% | name+unit+values | 0 | [0, 0.01, 0.01, 0.02, 0.04, 0.19, 0.76, 2.1, 4.55] | AF[0,0.35] | N[79];A[58];H[8] |  |  |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 3458 | s-hevosenhilse,igevasta-aineet |  |  | 401 | 388 | 69% | name | 100 |  | AF[0,0.35] AM[0,0.35] | N[242] | BELOW 60% |  |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 3459 | s-katkare | u/ml | u/ml | 188 | 182 | 72% | name+unit+values | 2.13 | [0.01, 0.02, 0.03, 0.06, 0.11, 0.18, 0.39, 0.93, 3.55] | AF[,0.35] | N[54];A[39];H[15] |  | S -Katkarapu (f24), IgE-vasta-aineet |  | Serum |  | Shrimp IgE Ab [Units/volume] in Serum |
| 3460 | s-kaurae | u/ml | u/ml | 166 | 166 | 50% | name+unit+values | 7.83 | [0.01, 0.02, 0.03, 0.03, 0.06, 0.11, 0.18, 0.3, 0.7] |  | N[40];A[12];H[12] |  | S -Kaurajauho (f7), IgE-vasta-aineet |  | Serum |  | Oat IgE Ab [Units/volume] in Serum |
| 3461 | s-kaurae |  |  | 169 | 160 | 50% | name | 94.67 |  |  | N[37] | BELOW 90% | S -Kaurajauho (f7), IgE-vasta-aineet |  | Serum |  | Oat IgE Ab [Units/volume] in Serum |
| 3462 | s-kefakle | u/ml | u/ml | 261 | 253 | 86% | name+unit+values | 0.38 | [0.01, 0.01, 0.01, 0.01, 0.02, 0.02, 0.03, 0.04, 0.07] |  | N[112];A[6] |  | S -Kefaklori (c7), IgE-vasta-aineet |  | Serum |  | Cefaclor IgE Ab [Units/volume] in Serum |
| 3463 | s-kiivie | u/ml | u/ml | 107 | 106 | 74% | name+unit+values | 1.87 | [0, 0, 0.01, 0.02, 0.04, 0.08, 0.18, 0.45, 1] |  | N[39];A[13];H[12] |  | S -Kiivi (f84), IgE-vasta-aineet |  | Serum |  | Kiwi fruit IgE Ab [Units/volume] in Serum |
| 3464 | s-kissanhilse(e1),ige-vasta-aineet | u/ml | u/ml | 241 | 239 | 83% | name+unit+values | 0 | [0, 0.01, 0.02, 0.03, 0.07, 0.33, 1.09, 1.98, 5.89] | AF[,0.35] AM[,0.35] | N[76];A[95] |  |  |  | Serum |  | Cat dander IgE Ab [Units/volume] in Serum |
| 3465 | s-kissanhilse,igevasta-aineet | u/ml | u/ml | 183 | 178 | 35% | name+unit+values | 0 | [0.01, 0.04, 0.36, 0.78, 1.1, 1.86, 2.69, 6.35, 11.1] | AF[0,0.35] AM[0,0.35] | N[23];A[114];H[16] |  |  |  | Serum |  | Cat dander IgE Ab [Units/volume] in Serum |
| 3466 | s-kissanhilse,igevasta-aineet |  |  | 345 | 334 | 65% | name | 100 |  | AF[0,0.35] AM[0,0.35] | N[188] | BELOW 52% |  |  | Serum |  | Cat dander IgE Ab [Units/volume] in Serum |
| 3467 | s-koiranhilse(e5),ige-vasta-aineet | u/ml | u/ml | 280 | 278 | 87% | name+unit+values | 0 | [0.01, 0.03, 0.04, 0.06, 0.11, 0.3, 0.62, 1.68, 4.34] | AF[,0.35] AM[,0.35] | N[80];A[103] |  |  |  | Serum |  | Dog dander IgE Ab [Units/volume] in Serum |
| 3468 | s-koiranhilse,igevasta-aineet | u/ml | u/ml | 232 | 224 | 41% | name+unit+values | 0 | [0.01, 0.03, 0.08, 0.19, 0.48, 0.82, 1.48, 3.14, 9.01] | AF[0,0.35] | N[79];A[116];H[10] |  |  |  | Serum |  | Dog dander IgE Ab [Units/volume] in Serum |
| 3469 | s-koiranhilse,igevasta-aineet |  |  | 328 | 318 | 59% | name | 100 |  | AF[0,0.35] AM[0,0.35] | N[174] | BELOW 50% |  |  | Serum |  | Dog dander IgE Ab [Units/volume] in Serum |
| 3470 | s-koivunsiitepöly(t3),igevasta-aineet | u/ml | u/ml | 181 | 174 | 88% | name+unit+values | 0 | [0.02, 0.05, 0.21, 0.56, 1.11, 2.61, 4.38, 9.01, 22.2] | AF[,0.35] AM[,0.35] | N[34];A[113] |  |  |  | Serum |  | Silver birch IgE Ab [Units/volume] in Serum |
| 3471 | s-koivunsiitepöly,igevasta-aineet | u/ml | u/ml | 377 | 368 | 53% | name+unit+values | 0 | [0.01, 0.03, 0.08, 0.56, 1.16, 2.2, 3.91, 9.21, 21.3] | AF[0,0.35] AM[0,0.35] | N[62];A[211];H[30] |  |  |  | Serum |  | Silver birch IgE Ab [Units/volume] in Serum |
| 3472 | s-koivunsiitepöly,igevasta-aineet |  |  | 339 | 327 | 47% | name | 100 |  | AF[0,0.35] AM[0,0.35] | N[157] | BELOW 43% |  |  | Serum |  | Silver birch IgE Ab [Units/volume] in Serum |
| 3473 | s-latekse | u/ml | u/ml | 254 | 250 | 57% | name+unit+values | 4.33 | [0, 0, 0, 0.01, 0.01, 0.02, 0.03, 0.04, 0.14] |  | N[95];A[7] |  | S -Lateksi (luonnonkumi, k82), IgE-vasta-aineet |  | Serum |  | Latex IgE Ab [Units/volume] in Serum |
| 3474 | s-latekse |  |  | 183 | 162 | 41% | name | 96.17 |  |  | N[22] | BELOW 93% | S -Lateksi (luonnonkumi, k82), IgE-vasta-aineet |  | Serum |  | Latex IgE Ab [Units/volume] in Serum |
| 3475 | s-leppäe | u/ml | u/ml | 204 | 202 | 54% | name+unit+values | 0.49 | [0, 0.01, 0.02, 0.09, 0.32, 1, 2.95, 6.22, 14.9] | AF[0,0.35] AM[,0.35] | N[24];A[46];H[55] |  | S -Lepän siitepöly (t2), IgE-vasta-aineet |  | Serum |  | Alder IgE Ab [Units/volume] in Serum |
| 3476 | s-leppäe |  |  | 176 | 176 | 46% | name | 87.5 |  |  | N[24];A[14];H[7] | ABOVE 4%, BELOW 75% | S -Lepän siitepöly (t2), IgE-vasta-aineet |  | Serum |  | Alder IgE Ab [Units/volume] in Serum |
| 3477 | s-lohie | u/ml | u/ml | 289 | 267 | 72% | name+unit+values | 3.11 | [0, 0, 0, 0, 0, 0.01, 0.05, 0.54, 3.99] | AF[,0.35] | N[82];A[36];H[23] |  | S -Lohi (f41), IgE-vasta-aineet |  | Serum |  | Salmon IgE Ab [Units/volume] in Serum |
| 3478 | s-lohie |  |  | 112 | 100 | 28% | name | 84.82 |  |  | N[16] | BELOW 78% | S -Lohi (f41), IgE-vasta-aineet |  | Serum |  | Salmon IgE Ab [Units/volume] in Serum |
| 3479 | s-mansike | u/ml | u/ml | 105 | 105 | 60% | name+unit+values | 1.9 | [0, 0, 0, 0, 0.01, 0.02, 0.02, 0.04, 0.15] | AF[,0.35] | N[40] |  | S -Mansikka (f44), IgE-vasta-aineet |  | Serum |  | Strawberry IgE Ab [Units/volume] in Serum |
| 3480 | s-mantele | u/ml | u/ml | 298 | 286 | 59% | name+unit+values | 1.68 | [0, 0.01, 0.03, 0.07, 0.11, 0.2, 0.33, 0.66, 1.85] | AF[,0.35] | N[104];A[54];H[25] |  | S -Manteli (f20), IgE-vasta-aineet |  | Serum |  | Almond IgE Ab [Units/volume] in Serum |
| 3481 | s-mantele |  |  | 206 | 196 | 41% | name | 75.24 |  | AF[,0.35] | N[42];A[17] | BELOW 70% | S -Manteli (f20), IgE-vasta-aineet |  | Serum |  | Almond IgE Ab [Units/volume] in Serum |
| 3482 | s-mehmyre | u/ml | u/ml | 317 | 300 | 77% | name+unit+values | 3.15 | [0, 0.01, 0.01, 0.02, 0.02, 0.03, 0.06, 0.19, 1.1] | AF[,0.35] | N[92];A[31];H[18] |  | S -Mehiläisen myrkky (i1), IgE-vasta-aineet |  | Serum |  | Honey bee venom IgE Ab [Units/volume] in Serum |
| 3483 | s-ohrae | u/ml | u/ml | 153 | 153 | 52% | name+unit+values | 7.19 | [0.01, 0.02, 0.02, 0.03, 0.05, 0.09, 0.14, 0.27, 0.72] |  | N[41];A[14];H[7] |  | S -Ohrajauho (f6), IgE-vasta-aineet |  | Serum |  | Barley IgE Ab [Units/volume] in Serum |
| 3484 | s-ohrae |  |  | 143 | 137 | 48% | name | 91.61 |  |  | N[34] | BELOW 87% | S -Ohrajauho (f6), IgE-vasta-aineet |  | Serum |  | Barley IgE Ab [Units/volume] in Serum |
| 3485 | s-omenae | u/ml | u/ml | 138 | 136 | 63% | name+unit+values | 2.17 | [0.01, 0.01, 0.02, 0.03, 0.09, 0.21, 0.51, 0.97, 1.92] | AF[,0.35] | N[33];A[25];H[16] |  | S -Omena (f49), IgE-vasta-aineet |  | Serum |  | Apple IgE Ab [Units/volume] in Serum |
| 3486 | s-paprike | u/ml | u/ml | 115 | 112 | 76% | name+unit+values | 1.74 | [0, 0, 0, 0.01, 0.01, 0.01, 0.01, 0.04, 0.15] |  | N[40] |  | S -Paprika (f218), IgE-vasta-aineet |  | Serum |  | Paprika IgE Ab [Units/volume] in Serum |
| 3487 | s-parpäh |  |  | 205 | 203 | 71% | name | 94.15 |  | AF[,0.35] | N[43] | BELOW 90% | S -Parapähkinä (f18), IgE-vasta-aineet |  | Serum |  | Brazil nut IgE Ab [Units/volume] in Serum |
| 3488 | s-pensppg | mg/l | mg/l | 121 | 118 | 64% | name+unit+values | 2.48 | [3.4, 6.3, 8.3, 10.4, 15.1, 17.7, 23.3, 37.4, 67.4] |  | N[9] |  | S -Penicillium spp. (Gm27), IgG-vasta-aineet |  | Serum |  | Penicillium sp IgG Ab [Mass/volume] in Serum |
| 3489 | s-pujonsiitepöly(w6),ige-vasta-aineet | u/ml | u/ml | 159 | 159 | 82% | name+unit+values | 0 | [0, 0.01, 0.02, 0.03, 0.05, 0.12, 0.23, 0.79, 1.7] |  | N[12];A[40] |  |  |  | Serum |  | Mugwort IgE Ab [Units/volume] in Serum |
| 3490 | s-pujonsiitepöly,igevasta-aineet | u/ml | u/ml | 231 | 228 | 35% | name+unit+values | 0 | [0, 0.01, 0.01, 0.03, 0.08, 0.25, 0.49, 0.78, 1.75] | AF[0,0.35] AM[,0.35] | N[102];A[74];H[7] |  |  |  | Serum |  | Mugwort IgE Ab [Units/volume] in Serum |
| 3491 | s-pujonsiitepöly,igevasta-aineet |  |  | 431 | 415 | 65% | name | 100 |  | AF[0,0.35] AM[0,0.35] | N[244] | BELOW 55% |  |  | Serum |  | Mugwort IgE Ab [Units/volume] in Serum |
| 3492 | s-pähpene | u/ml | u/ml | 102 | 102 | 70% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.16, 0.55, 1.1, 1.84, 6.17] | AF[,0.35] | A[26];H[19] |  | S -Pähkinäpensaan siitepöly (t4), IgE-vasta-aineet |  | Serum |  | Hazel pollen IgE Ab [Units/volume] in Serum |
| 3493 | s-pölyerittely(phadiatop),igevasta-aineet | u/ml | u/ml | 330 | 330 | 54% | name+unit+values | 0 | [0.14, 0.25, 0.54, 1.09, 1.7, 2.91, 5.14, 8.02, 19.2] | AF[,0.35] | N[80];H[250] |  |  |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 3494 | s-pölyerittely(phadiatop),igevasta-aineet |  |  | 282 | 280 | 46% | name | 100 |  |  | N[165] | NEG 20% |  |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 3495 | s-pölyerittely,ige-vasta-aineet | u/ml | u/ml | 205 | 201 | 91% | name+unit+values | 0 | [0.02, 0.03, 0.05, 0.07, 0.11, 0.22, 1.06, 3.2, 8.5] |  | N[61];A[72] |  |  |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 3496 | s-pölyerittely,igevasta-aineet | u/ml | u/ml | 789 | 773 | 76% | name+unit+values | 0 | [0.02, 0.03, 0.04, 0.07, 0.13, 0.3, 0.88, 2.66, 8.84] | AF[,0.35] | N[62];A[164] |  |  |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 3497 | s-pölyerittely,igevasta-aineet |  |  | 253 | 240 | 24% | name | 100 |  |  | N[22] | BELOW 84% |  |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 3498 | s-pölyry | u/ml | u/ml | 298 | 293 | 58% | name+unit+values | 0 | [0.04, 0.14, 0.24, 0.52, 1.1, 2.3, 4.54, 9.35, 17] | AF[0,0.34] AM[0,0.34] | N[40];A[78];H[115] |  | S- Pölyryhmä, IgE-vasta-aineet |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 3499 | s-pölyry |  |  | 219 | 212 | 42% | name | 100 |  | AF[0,0.34] | N[66] | BELOW 92% | S- Pölyryhmä, IgE-vasta-aineet |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 3500 | s-ruise | u/ml | u/ml | 166 | 164 | 48% | name+unit+values | 6.63 | [0.01, 0.01, 0.02, 0.03, 0.04, 0.1, 0.23, 0.34, 0.98] |  | N[44];A[16];H[11] |  | S -Ruisjauho (f5), IgE-vasta-aineet |  | Serum |  | Rye IgE Ab [Units/volume] in Serum |
| 3501 | s-ruise |  |  | 183 | 171 | 52% | name | 93.99 |  |  | N[41] | BELOW 88% | S -Ruisjauho (f5), IgE-vasta-aineet |  | Serum |  | Rye IgE Ab [Units/volume] in Serum |
| 3502 | s-ruok5ry | u/ml | u/ml | 131 | 130 | 43% | name+unit+values | 0 | [0.04, 0.1, 0.11, 0.13, 0.16, 0.21, 0.31, 0.39, 0.71] | AF[0,0.34] AM[,0.35] | N[40];A[14];H[15] |  | S -Ruoka-aineryhmä (fx5), IgE-vasta-aineet |  | Serum |  | Codfish+Cow milk+Egg white+Peanut+Soybean+Wheat IgE Ab [Units/volume] in Serum |
| 3503 | s-ruok5ry |  |  | 175 | 170 | 57% | name | 100 |  | AF[0,0.34] AM[0,0.34] | N[60] | BELOW 80% | S -Ruoka-aineryhmä (fx5), IgE-vasta-aineet |  | Serum |  | Codfish+Cow milk+Egg white+Peanut+Soybean+Wheat IgE Ab [Units/volume] in Serum |
| 3504 | s-timoteinsiitepöly(g6),igevasta-aineet | u/ml | u/ml | 188 | 186 | 84% | name+unit+values | 0 | [0.01, 0.03, 0.12, 0.32, 0.56, 1.13, 2.27, 4.09, 7.83] | AF[,0.35] AM[,0.35] | N[38];A[104] |  |  |  | Serum |  | Timothy IgE Ab [Units/volume] in Serum |
| 3505 | s-timoteinsiitepöly,igevasta-aineet | u/ml | u/ml | 300 | 292 | 48% | name+unit+values | 0 | [0.01, 0.03, 0.3, 0.65, 1.14, 2, 3.66, 5.98, 11.3] | AF[0,0.35] AM[0,0.35] | N[63];A[192];H[15] |  |  |  | Serum |  | Timothy IgE Ab [Units/volume] in Serum |
| 3506 | s-timoteinsiitepöly,igevasta-aineet |  |  | 323 | 310 | 52% | name | 100 |  | AF[0,0.35] AM[0,0.35] | N[143] | BELOW 40% |  |  | Serum |  | Timothy IgE Ab [Units/volume] in Serum |
| 3507 | s-tomaate | u/ml | u/ml | 177 | 175 | 63% | name+unit+values | 3.95 | [0, 0.01, 0.01, 0.02, 0.03, 0.04, 0.08, 0.15, 0.37] | AF[,0.35] AM[,0.35] | N[56];A[10];H[9] |  | S -Tomaatti (f25), IgE-vasta-aineet |  | Serum |  | Tomato IgE Ab [Units/volume] in Serum |
| 3508 | s-tomaate |  |  | 105 | 101 | 37% | name | 94.29 |  |  | N[16] | BELOW 87% | S -Tomaatti (f25), IgE-vasta-aineet |  | Serum |  | Tomato IgE Ab [Units/volume] in Serum |
| 3509 | s-vpene | u/ml | u/ml | 219 | 216 | 68% | name+unit+values | 2.74 | [0, 0.01, 0.01, 0.02, 0.02, 0.03, 0.05, 0.08, 0.18] |  | N[96];A[11] |  | S -V Penisilliini (c2), IgE-vasta-aineet |  | Serum |  | Penicillin V IgE Ab [Units/volume] in Serum |
| 3510 | s-vpene |  |  | 102 | 86 | 32% | name | 100 |  |  |  | BELOW 83% | S -V Penisilliini (c2), IgE-vasta-aineet |  | Serum |  | Penicillin V IgE Ab [Units/volume] in Serum |
| 3511 | s-vpenige |  |  | 152 | 146 | 66% | name | 100 |  |  | N[28] |  | S -Penisilliini V, IgE-vasta-aineet |  | Serum |  | Penicillin V IgE Ab [Units/volume] in Serum |
| 3512 | timotee | u/ml | u/ml | 250 | 224 | 71% | name+unit+values | 0 | [0, 0.04, 0.18, 0.39, 0.69, 1.56, 3.2, 5.31, 11.5] | AF[0,0.35] AM[,0.35] | N[8];A[154] |  |  | Timotein siitepöly (g6), IgE-vasta-aineet |  |  | Timothy IgE Ab [Units/volume] in Serum |
| 3513 | timotee |  |  | 102 | 100 | 29% | name | 75.49 |  | AF[0,0.35] AM[0,0.35] | N[25];A[23] | BELOW 49% |  | Timotein siitepöly (g6), IgE-vasta-aineet |  |  | Timothy IgE Ab [Units/volume] in Serum |
| 3514 | veriryhmävasta-aineet |  |  | 205 | 103 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood group Ab [Presence] in Serum or Plasma |

