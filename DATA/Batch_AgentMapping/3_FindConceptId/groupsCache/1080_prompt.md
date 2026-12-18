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
Here is group 1080.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3035544 | Cardiolipin IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 754,590 |
| 3037492 | Cardiolipin IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 759,510 |
| 3002446 | Reagin Ab [Presence] in Cerebral spinal fluid by VDRL | LOINC | TRUE |  | 1.000 | 18,090 |
| 3018658 | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.985 | 195,350 |
| 3014300 | Beta 2 glycoprotein 1 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.985 | 391,760 |
| 3008230 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.979 | 5,430 |
| 3019050 | Tissue transglutaminase IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.978 | 942,420 |
| 3016888 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.976 | 5,430 |
| 3046870 | Tissue transglutaminase IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.974 | 388,190 |
| 3044355 | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.972 | 31,050 |
| 3046171 | Beta 2 glycoprotein 1 IgM Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 30,940 |
| 3020518 | Borrelia burgdorferi IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.971 | 163,120 |
| 647325 | Tissue transglutaminase IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.970 | 0 |
| 3021623 | Borrelia burgdorferi IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.966 | 315,360 |
| 3039805 | Beta 2 glycoprotein 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 0 |
| 3039288 | Borrelia burgdorferi IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.962 | 4,940 |
| 3011327 | Borrelia burgdorferi IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.961 | 44,690 |
| 3044883 | Borrelia burgdorferi IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 1 | 0.958 | 362,220 |
| 3009194 | Reagin Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.955 | 40,240 |
| 3035695 | Borrelia burgdorferi IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.953 | 250,920 |
| 3003196 | Cardiolipin IgA Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | [APL'U] | 0.953 | 500,560 |
| 3013859 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.950 | 68,920 |
| 3046538 | Tissue transglutaminase IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.950 | 125,340 |
| 3001463 | Borrelia burgdorferi IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 6,430 |
| 21491428 | Borrelia burgdorferi IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.946 | 0 |
| 3015813 | Cardiolipin IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [MPL'U] | 0.945 | 326,350 |
| 40759657 | Tissue transglutaminase IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.944 | 31,580 |
| 40759658 | Beta 2 glycoprotein 1 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3009041 | Cardiolipin IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [GPL'U] | 0.939 | 327,920 |
| 3025090 | Borrelia burgdorferi Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 2,360 |
| 3003461 | Cardiolipin Ab [Units/volume] in Serum | LOINC | TRUE | [GPL'U] | 0.933 | 1,480 |
| 3045305 | Beta 2 glycoprotein 1 IgA Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 15,780 |
| 3036688 | Tissue transglutaminase IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.931 | 20,170 |
| 3004072 | Borrelia burgdorferi Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 2,297,670 |
| 3041972 | Borrelia burgdorferi 49736 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 0 |
| 3037131 | Borrelia burgdorferi IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.926 | 0 |
| 3045020 | Borrelia burgdorferi IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.926 | 0 |
| 3000194 | Beta 2 glycoprotein 1 IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.926 | 208,680 |
| 42529198 | Borrelia burgdorferi IgG+IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.924 | 79,990 |
| 3039489 | Borrelia burgdorferi G39/40 IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 36031725 | Borrelia burgdorferi IgM Ab [Presence] in Specimen | LOINC | TRUE |  | 0.923 | 0 |
| 3019428 | Reagin Ab [Presence] in Serum by VDRL | LOINC | TRUE |  | 0.922 | 673,000 |
| 3039868 | Borrelia burgdorferi 49736 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 0 |
| 3005265 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.920 | 0 |
| 3021103 | Borrelia burgdorferi IgM Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 0 |
| 3037859 | Borrelia burgdorferi IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.918 | 555,580 |
| 3006157 | Reagin Ab [Titer] in Cerebral spinal fluid by VDRL | LOINC | TRUE | 1 | 0.916 | 6,370 |
| 3026758 | Borrelia burgdorferi IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.915 | 0 |
| 3003645 | Borrelia burgdorferi Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 249,450 |
| 3009118 | Cardiolipin IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [APL'U] | 0.904 | 223,440 |
| 3014431 | Cardiolipin Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 10,040 |
| 3042891 | Cardiolipin IgM Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.898 | 5,140 |
| 3029634 | Reagin Ab [Titer] in Serum by VDRL | LOINC | TRUE | 1 | 0.895 | 97,140 |
| 647093 | Tissue transglutaminase IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.892 | 0 |
| 3046159 | Cardiolipin IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.890 | 4,430 |
| 646194 | Tissue transglutaminase IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.887 | 0 |
| 3044788 | Reagin Ab [Titer] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.886 | 0 |
| 648016 | Reagin Ab [Measurement] in Cerebral spinal fluid | LOINC | FALSE |  | 0.880 | 0 |
| 3014002 | Cardiolipin IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.879 | 1,970 |
| 37021290 | Reagin Ab [Titer] in Cerebral spinal fluid by RPR | LOINC | TRUE | 1 | 0.876 | 0 |
| 645568 | Cardiolipin IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.874 | 0 |
| 3019960 | Reagin Ab [Units/volume] in Cerebral spinal fluid by VDRL | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 10,720 |
| 645601 | Beta 2 glycoprotein 1 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.871 | 0 |
| 3021877 | Borrelia burgdorferi Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.864 | 138,650 |
| 3022122 | Reagin Ab [Presence] in Specimen by VDRL | LOINC | TRUE |  | 0.863 | 0 |
| 3025932 | Borrelia burgdorferi Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.859 | 0 |
| 3033171 | Tissue transglutaminase IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.859 | 51,640 |
| 37173298 | Beta-2 glycoprotein 1 IgM antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.857 | 0 |
| 3001356 | Reagin Ab [Units/volume] in Serum by VDRL | LOINC | TRUE | 10*3.[arb'U]/L | 0.855 | 20,300 |
| 3012982 | Reagin Ab [Presence] in Serum from Donor by VDRL | LOINC | TRUE |  | 0.855 | 18,450 |
| 3036639 | Reagin Ab [Presence] in Serum | LOINC | TRUE |  | 0.855 | 7,695,980 |
| 646918 | Borrelia burgdorferi Ab [Measurement] in Serum | LOINC | FALSE |  | 0.855 | 0 |
| 3021461 | Reagin Ab [Presence] in Serum by RPR | LOINC | TRUE |  | 0.854 | 4,287,930 |
| 3964800 | Borrelia burgdorferi Ab.IgG and IgM with reflex to immunoassay panel - Serum or Plasma | LOINC | TRUE |  | 0.854 | 0 |
| 3030555 | Tissue transglutaminase IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.847 | 72,570 |
| 3041421 | Tissue transglutaminase IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.843 | 20,350 |
| 3020673 | Reagin Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.838 | 0 |
| 3008934 | Reagin Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.833 | 278,960 |
| 3051967 | Reagin Ab [Titer] in Specimen by VDRL | LOINC | TRUE | 1 | 0.832 | 0 |
| 3038489 | Reagin Ab [Presence] in Cord blood by VDRL | LOINC | TRUE |  | 0.828 | 0 |
| 40761135 | Treponema pallidum IgG Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.810 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3623 | beeta-2-glykoproteiini,iggvasta-aineet,plasma | u/ml | u/ml | 133 | 118 | 40% | name+unit+values | 0 | [1, 1, 1, 2, 2, 2, 2, 3, 7] |  | A[12] |  |  |  |  |  | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum or Plasma |
| 3624 | beeta-2-glykoproteiini,iggvasta-aineet,plasma |  |  | 202 | 171 | 60% | name | 100 |  |  |  | BELOW 85% |  |  |  |  | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum or Plasma |
| 3625 | beeta-2-glykoproteiini,igmvasta-aineet,plasma |  |  | 203 | 179 | 79% | name | 100 |  |  |  | BELOW 91% |  |  |  |  | Beta 2 glycoprotein 1 IgM Ab [Units/volume] in Serum or Plasma |
| 3626 | kardiolipiini,iggvasta-aineet,plasma | gpl | gpl | 113 | 105 | 34% | name+unit+values | 0 | [1, 1, 1, 2, 2, 2, 3, 3, 8] |  | A[10] |  |  |  |  |  | Cardiolipin IgG Ab [Units/volume] in Serum or Plasma |
| 3627 | kardiolipiini,iggvasta-aineet,plasma |  |  | 155 | 130 | 46% | name | 100 |  |  |  | BELOW 87% |  |  |  |  | Cardiolipin IgG Ab [Units/volume] in Serum or Plasma |
| 3628 | kardiolipiini,igmvasta-aineet,plasma | mpl | mpl | 122 | 111 | 48% | name+unit+values | 0 | [1, 2, 2, 2, 2, 3, 4, 6, 8] |  | A[8] |  |  |  |  |  | Cardiolipin IgM Ab [Units/volume] in Serum or Plasma |
| 3629 | kardiolipiini,igmvasta-aineet,plasma |  |  | 105 | 95 | 41% | name | 100 |  |  |  | BELOW 83% |  |  |  |  | Cardiolipin IgM Ab [Units/volume] in Serum or Plasma |
| 3630 | kudostransglutaminaasi,iga-vasta-aineet,seerumista |  |  | 206 | 187 | 100% | name | 100 |  |  |  | BELOW 56% |  |  |  |  | Tissue transglutaminase IgA Ab [Units/volume] in Serum or Plasma |
| 3631 | kudostransglutaminaasi,igavasta-aineet,seerumista | u/ml | u/ml | 224 | 199 | 24% | name+unit+values | 0 | [1, 1.1, 1.2, 1.3, 1.5, 1.7, 2, 2.8, 6.8] |  | A[22] |  |  |  |  |  | Tissue transglutaminase IgA Ab [Units/volume] in Serum or Plasma |
| 3632 | kudostransglutaminaasi,igavasta-aineet,seerumista |  |  | 692 | 661 | 76% | name | 100 |  |  |  |  |  |  |  |  | Tissue transglutaminase IgA Ab [Units/volume] in Serum or Plasma |
| 3633 | kudostransglutaminaasi,igg-vasta-aineet |  |  | 199 | 181 | 100% | name | 100 |  |  |  | BELOW 29% |  |  |  |  | Tissue transglutaminase IgG Ab [Units/volume] in Serum or Plasma |
| 3634 | li-kardab |  |  | 208 | 197 | 100% | name | 100 |  |  | N[9] | NEG 67%, BELOW 25% | Li-Kardiolipiini, vasta-aineet (VDRL) |  | Cerebrospinal fluid |  | Reagin Ab [Presence] in Cerebral spinal fluid by VDRL |
| 3635 | p-b2gpabm | u/ml | u/ml | 444 | 373 | 31% | name+unit+values | 40.77 | [3, 3, 4, 4, 5, 6, 9, 13, 29] |  | N[18];A[81];H[7] |  | P -Beeta-2-glykoproteiini, IgM-vasta-aineet |  | Plasma |  | Beta 2 glycoprotein 1 IgM Ab [Units/volume] in Serum or Plasma |
| 3636 | p-b2gpabm |  |  | 1009 | 873 | 69% | name | 98.32 |  | AF[,7] AM[,7] | N[113] | BELOW 96% | P -Beeta-2-glykoproteiini, IgM-vasta-aineet |  | Plasma |  | Beta 2 glycoprotein 1 IgM Ab [Units/volume] in Serum or Plasma |
| 3637 | p-beeta-2-glykoproteiini,iggvasta-aine | u/ml | u/ml | 134 | 127 | 46% | name+unit+values | 0 | [1, 1, 1, 1, 2, 2, 2, 3, 6] |  | N[59] |  |  |  | Plasma |  | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum or Plasma |
| 3638 | p-beeta-2-glykoproteiini,iggvasta-aine |  |  | 156 | 136 | 54% | name | 100 |  |  | N[51] | BELOW 65% |  |  | Plasma |  | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum or Plasma |
| 3639 | p-kardiolipiini,iggvasta-aineet | u/ml | u/ml | 223 | 186 | 62% | name+unit+values | 0 | [1, 1, 2, 2, 2, 3, 4, 6, 21] |  | N[84];A[29] |  |  |  | Plasma |  | Cardiolipin IgG Ab [Units/volume] in Serum or Plasma |
| 3640 | p-kardiolipiini,iggvasta-aineet |  |  | 134 | 120 | 38% | name | 100 |  |  | N[51] | BELOW 52% |  |  | Plasma |  | Cardiolipin IgG Ab [Units/volume] in Serum or Plasma |
| 3641 | s-b2gpabg | u/ml | u/ml | 383 | 307 | 15% | name+unit+values | 17.23 | [1, 1, 1, 1, 2, 2, 4, 9, 26] |  | N[55];A[67] |  | S -Beeta-2-glykoproteiini, IgG-vasta-aineet |  | Serum |  | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum or Plasma |
| 3642 | s-b2gpabg |  |  | 2112 | 1894 | 83% | name | 97.16 |  | AF[0,7] AM[0,7] | N[21];A[13] | BELOW 85% | S -Beeta-2-glykoproteiini, IgG-vasta-aineet |  | Serum |  | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum or Plasma |
| 3643 | s-b2gpabm | u/ml | u/ml | 111 | 95 | 10% | name+unit | 57.66 |  |  | A[46] |  | S -Beeta-2-glykoproteiini, IgM-vasta-aineet |  | Serum |  | Beta 2 glycoprotein 1 IgM Ab [Units/volume] in Serum or Plasma |
| 3644 | s-b2gpabm |  |  | 1017 | 893 | 90% | name | 98.92 |  | AF[0,7] AM[0,7] | N[18];A[11] | BELOW 78% | S -Beeta-2-glykoproteiini, IgM-vasta-aineet |  | Serum |  | Beta 2 glycoprotein 1 IgM Ab [Units/volume] in Serum or Plasma |
| 3645 | s-borreliaburgdorferi,iggvasta-aineet |  |  | 400 | 381 | 84% | name | 100 |  |  | N[25];A[8] | NEG 30%, ABOVE 2%, BELOW 48% |  |  | Serum |  | Borrelia burgdorferi IgG Ab [Units/volume] in Serum or Plasma |
| 3646 | s-borreliaburgdorferi,igmvasta-aineet |  |  | 376 | 357 | 78% | name | 100 |  |  | N[25] | NEG 33%, BELOW 44% |  |  | Serum |  | Borrelia burgdorferi IgM Ab [Units/volume] in Serum or Plasma |
| 3647 | s-borreliaburgdorferi,vasta-aineet(lyme) |  |  | 179 | 166 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Borrelia burgdorferi Ab in Serum or Plasma |
| 3648 | s-borreliaburgdorferi,vasta-aineet,jatkotutkim |  |  | 189 | 179 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Borrelia burgdorferi Ab in Serum or Plasma |
| 3649 | s-borreliaburgdorferii,iggvasta-aineet |  |  | 253 | 237 | 100% | name | 100 |  |  | N[74] | NEG 79% |  |  | Serum |  | Borrelia burgdorferi IgG Ab [Presence] in Serum or Plasma |
| 3650 | s-borreliaburgdorferii,igmvasta-aineet |  |  | 253 | 237 | 100% | name | 100 |  |  | N[74] | NEG 77% |  |  | Serum |  | Borrelia burgdorferi IgM Ab [Presence] in Serum or Plasma |
| 3651 | s-borreliaburgdorferii,vasta-aineet |  |  | 470 | 434 | 100% | name | 100 |  |  | N[62] |  |  |  | Serum |  | Borrelia burgdorferi Ab in Serum or Plasma |
| 3652 | s-kardabg | gpl | gpl | 222 | 187 | 12% | name+unit+values | 29.28 | [6, 7, 8, 9, 11, 14, 18, 25, 40] |  | A[66] |  | S -Kardiolipiini, IgG-vasta-aineet |  | Serum |  | Cardiolipin IgG Ab [Units/volume] in Serum or Plasma |
| 3653 | s-kardabg |  |  | 1599 | 1429 | 84% | name+values | 95 | [1, 2, 2, 4, 7, 8, 9, 11, 25] | AF[0,10] AM[0,10] | N[12];A[16] | BELOW 79% | S -Kardiolipiini, IgG-vasta-aineet |  | Serum |  | Cardiolipin IgG Ab [Units/volume] in Serum or Plasma |
| 3654 | s-kardabm | mpl | mpl | 359 | 307 | 18% | name+unit+values | 18.11 | [10, 11, 12, 14, 15, 18, 23, 30, 52] | AF[,41] AM[,41] | A[129] |  | S -Kardiolipiini, IgM-vasta-aineet |  | Serum |  | Cardiolipin IgM Ab [Units/volume] in Serum or Plasma |
| 3655 | s-kardabm |  |  | 1671 | 1528 | 82% | name | 96.53 |  | AF[0,41] AM[0,41] | N[15];A[31] | BELOW 81% | S -Kardiolipiini, IgM-vasta-aineet |  | Serum |  | Cardiolipin IgM Ab [Units/volume] in Serum or Plasma |
| 3656 | s-kardiolipiini,vasta-aineet(vdrl) |  |  | 367 | 317 | 100% | name | 100 |  |  | N[10] |  |  |  | Serum |  | Reagin Ab in Serum by VDRL |
| 3657 | s-kudostransglutaminaasi,iga-vasta-aineet |  |  | 331 | 325 | 90% | name | 100 |  | AF[,7] AM[,7] |  | BELOW 95% |  |  | Serum |  | Tissue transglutaminase IgA Ab [Units/volume] in Serum or Plasma |
| 3658 | s-kudostransglutaminaasi,igavasta-aineet(keliakia) |  |  | 195 | 181 | 100% | name | 100 |  |  | N[24] | BELOW 95% |  |  | Serum |  | Tissue transglutaminase IgA Ab [Units/volume] in Serum or Plasma |
| 3659 | s-kudostransglutaminaasi,igavasta-aineet,keliakiatutkimus |  |  | 200 | 193 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Tissue transglutaminase IgA Ab [Units/volume] in Serum or Plasma |
| 3660 | s-kudostransglutaminaasi,iggva(keliakia) |  |  | 174 | 163 | 100% | name | 100 |  |  | N[24] |  |  |  | Serum |  | Tissue transglutaminase IgG Ab [Units/volume] in Serum or Plasma |
| 3661 | s-ttgaba | eliau/ml | eliau/ml | 2716 | 2583 | 2% | name+unit+values | 0 | [0.6, 0.6, 0.7, 0.7, 0.8, 0.9, 1.1, 1.3, 2.1] | AF[,7] AM[,7] | N[12];H[111] |  | S -Kudostransglutaminaasi, IgA-vasta-aineet |  | Serum |  | Tissue transglutaminase IgA Ab [Units/volume] in Serum or Plasma |
| 3662 | s-ttgaba | form | form | 159 | 155 | 0% | name+unit+values | 1.89 | [0.2, 0.3, 0.4, 0.5, 0.6, 0.6, 0.7, 1, 2.1] | AF[0,7] AM[0,7] | N[145] |  | S -Kudostransglutaminaasi, IgA-vasta-aineet |  | Serum |  | Tissue transglutaminase IgA Ab [Units/volume] in Serum or Plasma |
| 3663 | s-ttgaba | u/ml | u/ml | 49126 | 37683 | 32% | name+unit+values | 0.02 | [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.1, 1.9] | AF[0,7] AM[0,7] MF[0,7] MM[0,7] | N[13029];A[1734];H[917] |  | S -Kudostransglutaminaasi, IgA-vasta-aineet |  | Serum |  | Tissue transglutaminase IgA Ab [Units/volume] in Serum or Plasma |
| 3664 | s-ttgaba |  |  | 101695 | 79020 | 66% | name | 100 |  | AF[,7] AM[,7] MF[,7] MM[,7] | N[31607];A[325];H[97] | ABOVE <1%, BELOW 96% | S -Kudostransglutaminaasi, IgA-vasta-aineet |  | Serum |  | Tissue transglutaminase IgA Ab [Units/volume] in Serum or Plasma |
| 3665 | s-ttgabg | u/ml | u/ml | 332 | 282 | 1% | name+unit+values | 5.12 | [0.7, 0.8, 0.9, 1, 1.1, 1.3, 1.6, 11, 98] | AF[0,7] AM[,7] | N[65];A[39];H[33] |  | S -Kudostransglutaminaasi, IgG-vasta-aineet |  | Serum |  | Tissue transglutaminase IgG Ab [Units/volume] in Serum or Plasma |
| 3666 | s-ttgabg |  |  | 27615 | 24306 | 99% | name+values | 99.48 | [0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.6, 3.8] | AF[0,7] AM[0,7] MF[0,10] MM[0,10] | N[10899];A[14] | BELOW 10% | S -Kudostransglutaminaasi, IgG-vasta-aineet |  | Serum |  | Tissue transglutaminase IgG Ab [Units/volume] in Serum or Plasma |

