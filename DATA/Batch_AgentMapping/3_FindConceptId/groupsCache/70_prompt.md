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
Here is group 70.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006257 | Acetylcholine receptor Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 1.000 | 23,290 |
| 3011951 | Aspergillus fumigatus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 510,120 |
| 3018658 | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 195,350 |
| 3014300 | Beta 2 glycoprotein 1 IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 391,760 |
| 3038026 | Centromere Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 105,230 |
| 3039162 | Centromere protein B Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 1.000 | 340,150 |
| 3005136 | Cladosporium herbarum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 508,870 |
| 3041942 | Cyclic citrullinated peptide Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 26,660 |
| 3036048 | Francisella tularensis Ab [Titer] in Serum | LOINC | TRUE | 1 | 1.000 | 0 |
| 3032700 | Glomerular basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 12,880 |
| 3020148 | Glutamate decarboxylase 65 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 187,330 |
| 3013023 | Jo-1 extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 100,380 |
| 3015302 | Jo-1 extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 296,730 |
| 3009731 | Liver kidney microsomal Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 190,160 |
| 3023150 | Myeloperoxidase Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 97,590 |
| 3049804 | Myeloperoxidase IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 23,810 |
| 3009445 | Proteinase 3 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 103,140 |
| 3006999 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 1.000 | 548,880 |
| 3010645 | SCL-70 extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 372,910 |
| 3017044 | Thyrotropin receptor Ab [Units/volume] in Serum | LOINC | TRUE | [iU]/L | 1.000 | 268,030 |
| 3008722 | Yersinia sp IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3007604 | Yersinia sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 0 |
| 3039805 | Beta 2 glycoprotein 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.973 | 0 |
| 3045238 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.973 | 1,540 |
| 3044355 | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.972 | 31,050 |
| 3007057 | Yersinia sp IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 0 |
| 3046171 | Beta 2 glycoprotein 1 IgM Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 30,940 |
| 3027238 | Thyroperoxidase Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.971 | 2,028,510 |
| 3025245 | SCL-70 extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.970 | 175,860 |
| 3052912 | Proteinase 3 IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 13,420 |
| 3047171 | Jo-1 extractable nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 68,440 |
| 3036086 | Jo-1 extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.969 | 74,590 |
| 40760120 | Yersinia sp IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.968 | 0 |
| 3038792 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.967 | 12,900 |
| 3002708 | Liver kidney microsomal 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.967 | 7,800 |
| 3014389 | HTLV I+II Ab [Presence] in Serum | LOINC | TRUE |  | 0.966 | 25,420 |
| 3019805 | Aspergillus fumigatus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.966 | 6,010 |
| 40762485 | Glomerular basement membrane Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.965 | 7,280 |
| 40760528 | Thyrotropin receptor Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [iU]/L | 0.964 | 42,380 |
| 3034717 | Cyclic citrullinated peptide Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 125,560 |
| 40759848 | Cladosporium cladosporioides IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.964 | 0 |
| 3041734 | Yersinia sp IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.964 | 0 |
| 40759660 | Glutamate decarboxylase 65 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 62,960 |
| 3042514 | Cladosporium sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.963 | 63,620 |
| 3015433 | Francisella tularensis Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.962 | 3,230 |
| 40771478 | Acetylcholine receptor Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.961 | 0 |
| 3051669 | Proteinase 3 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.961 | 243,660 |
| 40761803 | Gliadin peptide IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.961 | 250,340 |
| 3003455 | Glomerular basement membrane IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 11,560 |
| 3006832 | Cladosporium herbarum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 5,000 |
| 3030367 | Cyclic citrullinated peptide IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.958 | 470,630 |
| 3003145 | Aspergillus sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.958 | 2,990 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 2,990 |
| 3018870 | Pancreatic islet cell Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.956 | 35,930 |
| 3052524 | SCL-70 extractable nuclear IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.956 | 69,650 |
| 3019084 | Cladosporium sphaerospermum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 13,560 |
| 3031544 | Aspergillus fumigatus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 0 |
| 3010454 | Acetylcholine receptor binding Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.954 | 70,260 |
| 646619 | Aspergillus fumigatus IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.953 | 0 |
| 40761804 | Gliadin peptide IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 214,350 |
| 40761552 | Glutamate decarboxylase 65 Ab [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.953 | 0 |
| 3049398 | Myeloperoxidase Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.953 | 249,390 |
| 647567 | Cladosporium herbarum IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 3001102 | Acetylcholine receptor Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 3,310 |
| 3018114 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | [arb'U] | 0.951 | 28,760 |
| 3026156 | Glutamate decarboxylase 65 Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.950 | 8,160 |
| 3018235 | Yersinia enterocolitica IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.950 | 0 |
| 3019969 | Yersinia enterocolitica IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 0 |
| 1616672 | Myeloperoxidase IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 0 |
| 3018576 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.948 | 14,630 |
| 3024869 | Neuronal Ab [Presence] in Serum | LOINC | TRUE |  | 0.948 | 0 |
| 40759658 | Beta 2 glycoprotein 1 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 0 |
| 649563 | Glutamate decarboxylase 65 Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.947 | 0 |
| 3022070 | Francisella tularensis Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.946 | 0 |
| 3013924 | Clostridium tetani IgG Ab [Units/volume] in Serum | LOINC | TRUE |  | 0.946 | 0 |
| 3049792 | Myeloperoxidase [Units/volume] in Serum | LOINC | TRUE | [iU]/L | 0.946 | 5,640 |
| 3040173 | Glomerular basement membrane Ab [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.946 | 1,260 |
| 40759879 | Liver kidney microsomal Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.946 | 0 |
| 3026236 | Yersinia sp Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.946 | 0 |
| 3042033 | Yersinia sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 0 |
| 40759850 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.946 | 8,580 |
| 3038057 | Cladosporium herbarum IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 3045439 | Clostridium tetani toxoid Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.945 | 22,900 |
| 3000194 | Beta 2 glycoprotein 1 IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 208,680 |
| 3002425 | Aspergillus fumigatus IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3023355 | Cladosporium herbarum IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3001190 | Centromere Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 0 |
| 3004312 | Aspergillus nidulans IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.940 | 3,340 |
| 3030321 | Francisella tularensis Ab [Titer] in Serum by Tube agglutination | LOINC | TRUE | 1 | 0.940 | 0 |
| 3040376 | Yersinia sp IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.940 | 0 |
| 3027790 | Aspergillus fumigatus+Aspergillus niger IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.940 | 0 |
| 3030190 | Liver kidney microsomal IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.940 | 0 |
| 3029737 | Francisella tularensis IgG Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.940 | 2,080 |
| 3021759 | Jo-1 extractable nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 3,690 |
| 3003332 | Smith extractable nuclear Ab+Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 73,490 |
| 3019622 | Aspergillus fumigatus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 1,490 |
| 3043763 | Adrenal cortex Ab [Presence] in Serum | LOINC | TRUE |  | 0.939 | 0 |
| 3017916 | Jo-1 extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.938 | 27,120 |
| 43533761 | Phospholipase A2 receptor IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 12,910 |
| 3035846 | HTLV I+II IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.938 | 0 |
| 36303263 | SCL-70 extractable nuclear Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 1,950 |
| 1617600 | Aspergillus repens IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.936 | 0 |
| 3006250 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.935 | 0 |
| 42529528 | Centromere protein B Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U] | 0.935 | 0 |
| 645430 | Glutamate decarboxylase 65 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.935 | 0 |
| 40766183 | Gliadin peptide IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.935 | 39,580 |
| 42528754 | Cyclic citrullinated peptide IgA Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.934 | 0 |
| 40766189 | Gliadin peptide IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 32,790 |
| 3045305 | Beta 2 glycoprotein 1 IgA Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 15,780 |
| 36660332 | Glutamate decarboxylase 65 Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.932 | 0 |
| 36660500 | Cyclic citrullinated peptide IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.932 | 9,480 |
| 3005546 | HTLV I Ab [Presence] in Serum | LOINC | TRUE |  | 0.931 | 3,580 |
| 3042331 | Ribonucleoprotein extractable nuclear Ab [Mass/volume] in Serum | LOINC | TRUE |  | 0.931 | 0 |
| 3042807 | Francisella tularensis IgA Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.930 | 0 |
| 3029765 | Francisella tularensis IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.930 | 2,090 |
| 3030954 | Francisella tularensis Ab [Titer] in Serum by Microagglutination | LOINC | TRUE | 1 | 0.930 | 0 |
| 3017903 | Francisella tularensis Ab [Presence] in Serum | LOINC | TRUE |  | 0.929 | 0 |
| 40759598 | Thyroperoxidase Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.929 | 99,600 |
| 3965091 | Gliadin peptide IgA+IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.929 | 0 |
| 3039592 | Liver kidney microsomal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.929 | 5,280 |
| 1989242 | Jo-1 extractable nuclear Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 1,600 |
| 3015830 | HTLV II Ab [Presence] in Serum | LOINC | TRUE |  | 0.928 | 0 |
| 3008751 | Glomerular basement membrane IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 6,150 |
| 40766129 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.928 | 0 |
| 3035973 | Thyroperoxidase IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 17,990 |
| 647180 | Proteinase 3 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.927 | 0 |
| 3037820 | Gliadin IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.927 | 78,960 |
| 646468 | Centromere Ab [Measurement] in Serum | LOINC | FALSE |  | 0.927 | 0 |
| 40766068 | SCL-70 extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 0 |
| 40766097 | Thyrotropin receptor Ab [Units/volume] in Body fluid | LOINC | TRUE | [iU]/L | 0.926 | 0 |
| 3017848 | HTLV I+II Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.926 | 36,020 |
| 645131 | SCL-70 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.926 | 0 |
| 3047089 | HTLV I+II p24 Ab [Presence] in Serum | LOINC | TRUE |  | 0.926 | 0 |
| 647285 | Jo-1 extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.926 | 0 |
| 3034959 | Clostridium tetani toxoid Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 4,640 |
| 648944 | Centromere protein B Ab [Measurement] in Serum | LOINC | FALSE |  | 0.925 | 0 |
| 3043197 | HTLV I+II p26 Ab [Presence] in Serum | LOINC | TRUE |  | 0.924 | 0 |
| 3010614 | Francisella tularensis Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 0 |
| 40766265 | Proteinase 3 Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 0 |
| 3016273 | Islet cell 512 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 14,660 |
| 44786763 | Proteinase 3 IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 23,720 |
| 3003568 | Cladosporium cladosporioides IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 0 |
| 647396 | Glomerular basement membrane Ab [Measurement] in Serum | LOINC | FALSE |  | 0.923 | 0 |
| 3003265 | Liver kidney microsomal Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.922 | 8,970 |
| 3004183 | Francisella tularensis Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.922 | 0 |
| 40764010 | Cladosporium herbarum IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.922 | 0 |
| 3046118 | Liver kidney microsomal 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.922 | 3,560 |
| 3003966 | Gliadin IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.920 | 72,770 |
| 40766124 | Jo-1 extractable nuclear Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.920 | 23,240 |
| 647177 | Yersinia sp IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.919 | 0 |
| 3017779 | Centromere IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 14,500 |
| 3028091 | Thyrotropin blocking Ab [Units/volume] in Serum | LOINC | TRUE | % | 0.919 | 0 |
| 3043403 | Acetylcholine receptor blocking Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.919 | 1,270 |
| 3027171 | Acetylcholine receptor binding Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 4,490 |
| 40760212 | Cyclic citrullinated peptide IgA+IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 552,920 |
| 40766262 | Jo-1 extractable nuclear Ab [Presence] in Body fluid | LOINC | TRUE |  | 0.918 | 0 |
| 3043186 | HTLV I+II p28 Ab [Presence] in Serum | LOINC | TRUE |  | 0.917 | 0 |
| 3035302 | Yersinia sp Ab panel - Serum | LOINC | TRUE |  | 0.917 | 0 |
| 647966 | Yersinia sp IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.917 | 0 |
| 645451 | Clostridium tetani Ab [Measurement] in Serum | LOINC | FALSE |  | 0.916 | 0 |
| 40762165 | Liver kidney microsomal 1 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.916 | 0 |
| 3043314 | HTLV I+II p19 Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 0 |
| 3035283 | Acetylcholine receptor ganglionic neuronal Ab [Moles/volume] in Serum | LOINC | TRUE | umol/L | 0.915 | 16,610 |
| 647473 | Ribonucleoprotein extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 3018510 | Ribonucleoprotein extractable nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 27,420 |
| 646053 | Cyclic citrullinated peptide Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 3008200 | HTLV I+II Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.914 | 8,310 |
| 40766070 | SCL-70 extractable nuclear Ab [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.913 | 0 |
| 645435 | Francisella tularensis Ab [Measurement] in Serum | LOINC | FALSE |  | 0.913 | 0 |
| 3045101 | Pancreatic islet cell IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.913 | 1,270 |
| 40766264 | Myeloperoxidase Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.911 | 0 |
| 3017726 | Gliadin Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.911 | 8,710 |
| 40766007 | Liver kidney microsomal 2 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.911 | 0 |
| 3018786 | Clostridium tetani toxoid IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.911 | 9,740 |
| 40760546 | Liver kidney microsomal 1 Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.910 | 0 |
| 3027113 | Smith extractable nuclear Ab+Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.910 | 197,170 |
| 3033099 | Centromere Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 3,300 |
| 36031415 | Gliadin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.909 | 0 |
| 646425 | Liver kidney microsomal Ab [Measurement] in Serum | LOINC | FALSE |  | 0.909 | 0 |
| 3015174 | Gliadin IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.907 | 138,440 |
| 3021168 | Ribonucleoprotein extractable nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.907 | 12,290 |
| 646600 | SCL-70 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.907 | 0 |
| 648694 | Thyrotropin receptor Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 3040606 | Yersinia sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.906 | 0 |
| 645669 | Acetylcholine receptor Ab [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 40766131 | SCL-70 extractable nuclear Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.905 | 0 |
| 3043428 | Acetylcholine receptor modulation Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3014505 | Jo-1 extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.905 | 1,220 |
| 648643 | Jo-1 extractable nuclear IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.905 | 0 |
| 646491 | Yersinia sp Ab [Measurement] in Serum | LOINC | FALSE |  | 0.905 | 0 |
| 3015352 | Thyroperoxidase Ab [Units/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 97,480 |
| 646428 | Myeloperoxidase Ab [Measurement] in Serum | LOINC | FALSE |  | 0.904 | 0 |
| 40762001 | Liver kidney microsomal 1 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.903 | 9,820 |
| 3019307 | Liver kidney microsomal Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.903 | 7,500 |
| 40766006 | Liver kidney microsomal 2 Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.903 | 0 |
| 42529053 | Jo-1 extractable nuclear IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.902 | 0 |
| 648849 | Myeloperoxidase IgG Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.902 | 0 |
| 40759837 | Islet cell 512 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 11,800 |
| 3037941 | Glutamate decarboxylase 65 Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.901 | 0 |
| 36660219 | Glutamate decarboxylase 65 IgG+IgM Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.900 | 3,010 |
| 3002044 | Basement membrane Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.900 | 2,230 |
| 3000307 | PM-SCL extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.899 | 8,210 |
| 648215 | Thyroperoxidase Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.899 | 0 |
| 3001660 | Gliadin IgM Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.899 | 0 |
| 1616941 | Acetylcholine receptor binding IgG+IgM Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.898 | 1,540 |
| 3043429 | Thyroperoxidase Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.898 | 73,150 |
| 647494 | Adrenal cortex Ab [Measurement] in Serum | LOINC | FALSE |  | 0.898 | 0 |
| 42868725 | Islet cell 512 IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 0 |
| 646079 | Neuronal Ab [Measurement] in Serum | LOINC | FALSE |  | 0.896 | 0 |
| 42868441 | Liver kidney microsomal 1 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.894 | 0 |
| 648742 | Phospholipase A2 receptor IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.894 | 0 |
| 42529566 | Thyroperoxidase IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.894 | 2,990 |
| 3039183 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.893 | 39,120 |
| 3042239 | Centromere protein B Ab [Presence] in Serum | LOINC | TRUE |  | 0.893 | 6,120 |
| 645498 | Muscle specific receptor tyrosine kinase Ab [Measurement] in Serum | LOINC | FALSE |  | 0.893 | 0 |
| 3014913 | Francisella tularensis Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.893 | 0 |
| 649579 | Glomerular basement membrane IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.893 | 0 |
| 3025760 | Thyroperoxidase IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.892 | 0 |
| 40766096 | Thyrotropin receptor Ab [Units/volume] in Cord blood | LOINC | TRUE | [iU]/L | 0.892 | 0 |
| 3043295 | Pancreatic islet cell Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.892 | 0 |
| 40766042 | Proteinase 3 Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.891 | 9,080 |
| 3025275 | Neuronal Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.888 | 0 |
| 42529527 | Centromere protein A Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.887 | 3,020 |
| 3026240 | Neuronal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.886 | 0 |
| 647277 | Liver kidney microsomal 1 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.883 | 0 |
| 3006320 | Francisella tularensis Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.883 | 0 |
| 1988317 | Clostridium tetani toxoid IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.883 | 0 |
| 649184 | Glutamate decarboxylase 65 Ab [Units/volume] in Cerebral spinal fluid by Immunoassay | LOINC | FALSE |  | 0.883 | 0 |
| 3052186 | Liver kidney microsomal IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.883 | 5,390 |
| 3045254 | Francisella tularensis Ab [Presence] in Serum by Microagglutination | LOINC | TRUE |  | 0.882 | 0 |
| 646518 | Clostridium tetani toxoid Ab [Measurement] in Serum | LOINC | FALSE |  | 0.882 | 0 |
| 3030880 | Pancreatic islet cell Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.880 | 76,900 |
| 40766095 | Thyrotropin receptor Ab [Units/volume] in Blood from Fetus | LOINC | TRUE | [iU]/L | 0.880 | 0 |
| 3049325 | Muscle specific receptor tyrosine kinase Ab [Presence] in Serum | LOINC | TRUE |  | 0.879 | 71,380 |
| 40765994 | Glomerular basement membrane Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.878 | 1,540 |
| 3041391 | Cyclic citrullinated peptide Ab [Presence] in Serum | LOINC | TRUE |  | 0.878 | 11,260 |
| 3041202 | Yersinia sp Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.877 | 0 |
| 3025879 | Neuronal nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.877 | 9,620 |
| 3014825 | Centromere Ab [Presence] in Serum | LOINC | TRUE |  | 0.876 | 96,340 |
| 3019784 | Adrenal cortex Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.876 | 0 |
| 649289 | Pancreatic islet cell Ab [Measurement] in Serum | LOINC | FALSE |  | 0.875 | 0 |
| 3017843 | Thyroxine (T4) Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 0 |
| 3037492 | Cardiolipin IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 759,510 |
| 40761864 | Clostridium tetani toxoid IgG Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.874 | 0 |
| 645601 | Beta 2 glycoprotein 1 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.873 | 0 |
| 40762119 | U1 small nuclear ribonucleoprotein 70kD Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 2,880 |
| 40765949 | Cyclic citrullinated peptide IgG Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 0 |
| 3002035 | Myeloperoxidase Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.872 | 14,060 |
| 3040917 | Yersinia enterocolitica Ab [Presence] in Serum | LOINC | TRUE |  | 0.872 | 0 |
| 3039955 | Muscle specific receptor tyrosine kinase Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.871 | 2,850 |
| 37474106 | Centromere protein B antibody arbitrary concentration in serum | SNOMED | FALSE |  | 0.870 | 0 |
| 3049645 | Basement membrane zone Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.870 | 0 |
| 3035294 | Centromere Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.870 | 0 |
| 648416 | Islet cell 512 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.870 | 0 |
| 3021865 | Basement membrane Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 6,220 |
| 21494711 | Islet cell 512 Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.869 | 2,420 |
| 1616512 | Necrotizing myopathy autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.869 | 0 |
| 42868446 | Proteinase 3 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.869 | 0 |
| 40766093 | Thyroperoxidase Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.868 | 95,280 |
| 3042341 | Yersinia pseudotuberculosis Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 0 |
| 40770973 | Glomerular basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.868 | 2,950 |
| 3028497 | Francisella tularensis Ag [Presence] in Serum | LOINC | TRUE |  | 0.867 | 0 |
| 3016080 | Myeloperoxidase Ab [Presence] in Serum | LOINC | TRUE |  | 0.867 | 10,370 |
| 3034960 | Yersinia sp IgA Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.867 | 1,320 |
| 3035544 | Cardiolipin IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.866 | 754,590 |
| 3025547 | Thyroglobulin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.865 | 1,417,220 |
| 648928 | Centromere Ab [Measurement] in Body fluid | LOINC | FALSE |  | 0.865 | 0 |
| 3043181 | Beta 2 glycoprotein 1 IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.864 | 38,580 |
| 37021531 | Myelin oligodendrocyte glycoprotein Ab [Presence] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE |  | 0.864 | 5,990 |
| 40766098 | Thyrotropin receptor Ab [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | [iU]/L | 0.863 | 0 |
| 21494260 | Myeloperoxidase IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.862 | 0 |
| 3024278 | Neutrophil IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.861 | 0 |
| 3004861 | Intercellular substance Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.861 | 1,130 |
| 3052065 | Yersinia sp IgM Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.860 | 0 |
| 3045355 | Beta 2 glycoprotein 1 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.859 | 395,920 |
| 3011219 | Adrenal cortex Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.858 | 0 |
| 3017005 | Myelin associated glycoprotein Ab [Presence] in Serum | LOINC | TRUE |  | 0.858 | 1,330 |
| 37173298 | Beta-2 glycoprotein 1 IgM antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.857 | 0 |
| 21493991 | Centromere protein A Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.857 | 0 |
| 646206 | Clostridium tetani IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.857 | 0 |
| 3029768 | Myelin associated glycoprotein Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.855 | 0 |
| 3040779 | Francisella tularensis Ab [Presence] in Specimen | LOINC | TRUE |  | 0.854 | 0 |
| 1469489 | Myelin oligodendrocyte glycoprotein IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.853 | 0 |
| 3037580 | Adrenal cortex Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.853 | 0 |
| 3032018 | Cyclic citrullinated peptide IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.852 | 37,360 |
| 3046854 | Neuronal IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.851 | 0 |
| 40760847 | Basement membrane Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.851 | 0 |
| 1988928 | Myeloperoxidase [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | ug/L | 0.850 | 0 |
| 3020955 | Proteinase 3 [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.850 | 10,500 |
| 3011628 | Adrenal Ab [Presence] in Serum | LOINC | TRUE |  | 0.850 | 1,930 |
| 40766048 | U1 small nuclear ribonucleoprotein 70kD Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.846 | 0 |
| 40759853 | Centromere protein B Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.846 | 0 |
| 37172580 | Skin basement membrane antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.845 | 0 |
| 3038347 | Centromere protein F Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.844 | 0 |
| 44816858 | Adrenal cortex IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.844 | 0 |
| 37474105 | Centromere protein B antibody in serum semi-quantitative result | SNOMED | FALSE |  | 0.844 | 0 |
| 21494860 | Phospholipase A2 receptor IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.844 | 2,540 |
| 3041131 | U1 small nuclear ribonucleoprotein 70kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.844 | 0 |
| 3027063 | Neuronal Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.844 | 0 |
| 3017536 | Myelin associated glycoprotein IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.844 | 0 |
| 646477 | Myelin associated glycoprotein Ab [Measurement] in Serum | LOINC | FALSE |  | 0.844 | 0 |
| 3014418 | Myelin associated glycoprotein Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.843 | 1,880 |
| 3032065 | Neuronal nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.843 | 2,420 |
| 648010 | Basement membrane Ab [Measurement] in Serum | LOINC | FALSE |  | 0.842 | 0 |
| 3021171 | Epidermis Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.842 | 0 |
| 3009400 | Neuronal nuclear Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.840 | 9,760 |
| 40769532 | Skin Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.839 | 0 |
| 42529447 | Myelin oligodendrocyte glycoprotein IgG Ab [Titer] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 1 | 0.838 | 1,260 |
| 40760548 | Muscle specific receptor tyrosine kinase Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.837 | 3,880 |
| 3033161 | Myelin associated glycoprotein/Sulfated glucuronic paragloboside Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.836 | 0 |
| 3030313 | Adrenal Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.835 | 0 |
| 37020271 | Myelin oligodendrocyte glycoprotein Ab [Titer] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.834 | 0 |
| 3006804 | Neuronal Ab [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.832 | 0 |
| 37208685 | Proteinase 3 antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.832 | 0 |
| 3041276 | Muscle specific receptor tyrosine kinase Ab [Moles/volume] in Serum | LOINC | TRUE | nmol/L | 0.831 | 3,130 |
| 40760855 | Adrenal Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.830 | 0 |
| 3020507 | Adrenal cortex Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[arb'U]/L | 0.829 | 0 |
| 42528688 | Phospholipase A2 receptor IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.828 | 5,440 |
| 649272 | U1 small nuclear ribonucleoprotein 70kD Ab [Measurement] in Serum | LOINC | FALSE |  | 0.828 | 0 |
| 647280 | Myositis specific Ab panel - Serum or Plasma | LOINC | FALSE |  | 0.827 | 0 |
| 646096 | Gliadin peptide IgA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.827 | 0 |
| 645268 | Gliadin peptide IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.826 | 0 |
| 4197865 | Skin basement membrane antibody measurement | SNOMED | TRUE |  | 0.825 | 0 |
| 40766151 | Gliadin peptide+tissue transglutaminase IgA+IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.824 | 19,090 |
| 3013968 | Basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.824 | 0 |
| 3048403 | Gliadin peptide IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.824 | 21,630 |
| 3050371 | Gliadin peptide IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.824 | 92,610 |
| 37474137 | Small nuclear ribonucleoprotein 70 antibody in serum semi-quantitative result | SNOMED | FALSE |  | 0.823 | 0 |
| 3018481 | Phospholipase IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.822 | 0 |
| 3041069 | Gliadin Ab [Presence] in Serum | LOINC | TRUE |  | 0.821 | 0 |
| 21494143 | U1 small nuclear ribonucleoprotein 70kD IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.821 | 2,640 |
| 42529060 | Phospholipase A2 receptor IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.818 | 0 |
| 3008025 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.818 | 103,210 |
| 3039086 | Intercellular substance Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.817 | 0 |
| 3001322 | Phospholipid Ab [Units/volume] in Serum | LOINC | TRUE | [GPL'U] | 0.815 | 2,660 |
| 1091452 | Basement membrane IgA Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.815 | 0 |
| 40759842 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.810 | 0 |
| 3010259 | Deoxyribonucleoprotein Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.809 | 1,970 |
| 46284252 | Serum phospholipase-A2 receptor antibody measurement | SNOMED | TRUE |  | 0.808 | 0 |
| 42528595 | U1 small nuclear ribonucleoprotein 70kD Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.807 | 0 |
| 42870501 | Ribonucleoprotein extractable nuclear 63kD Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.801 | 0 |
| 36660504 | Muscle specific receptor tyrosine kinase IgG Ab [Moles/volume] in Serum by Immunoassay | LOINC | TRUE | nmol/L | 0.800 | 0 |
| 40766263 | Muscle specific receptor tyrosine kinase IgG Ab [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | g/L | 0.800 | 0 |
| 3009831 | Phospholipid Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.798 | 0 |
| 4151013 | Ribonucleoprotein antibody detected | SNOMED | TRUE |  | 0.797 | 0 |
| 3019942 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.795 | 996,760 |
| 649324 | Intercellular substance Ab [Measurement] in Serum | LOINC | FALSE |  | 0.793 | 0 |
| 37172723 | PLA2R (phospholipase A2 receptor) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.792 | 0 |
| 3012432 | Epidermis Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.791 | 1,350 |
| 36660106 | Myelopathy autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.790 | 0 |
| 3029452 | Phosphatidate Ab [Presence] in Serum | LOINC | TRUE |  | 0.780 | 0 |
| 1616798 | Myasthenia gravis and Lambert-Eaton syndrome autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.779 | 0 |
| 3008980 | Intercellular substance Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.778 | 0 |
| 3037225 | Intercellular substance Ab [Presence] in Serum | LOINC | TRUE |  | 0.777 | 13,030 |
| 42868723 | Pyruvate dehydrogenase IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.777 | 0 |
| 44807339 | Muscle-specific receptor tyrosine kinase IgG antibody measurement | SNOMED | TRUE |  | 0.776 | 0 |
| 3015478 | Pyruvate kinase [Presence] in Blood | LOINC | TRUE |  | 0.774 | 0 |
| 40758526 | Short myasthenia gravis panel - Serum | LOINC | TRUE |  | 0.772 | 0 |
| 1091744 | Intercellular substance IgA Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.772 | 0 |
| 1092433 | Intercellular substance IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.769 | 0 |
| 3006486 | P Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.766 | 0 |
| 36303714 | Connective tissue autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.763 | 0 |
| 3033819 | Glucose-6-Phosphate dehydrogenase [Presence] in Serum | LOINC | TRUE |  | 0.761 | 11,630 |
| 3008388 | Pyruvate dehydrogenase.cytochrome [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.759 | 0 |
| 3005256 | PM-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.756 | 1,610 |
| 3966363 | PML Ab [Presence] in Serum | LOINC | TRUE |  | 0.753 | 0 |
| 3045420 | Muscle sarcolemma Ab [Presence] in Serum | LOINC | TRUE |  | 0.753 | 0 |
| 3018517 | Mitochondria Ab [Presence] in Serum | LOINC | TRUE |  | 0.753 | 190,160 |
| 37172647 | PDH (pyruvate dehydrogenase) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.750 | 0 |
| 1176416 | Thymoma and myasthenia gravis antibody panel - Serum | LOINC | TRUE |  | 0.739 | 0 |
| 646015 | Muscle sarcolemma Ab [Measurement] in Serum | LOINC | FALSE |  | 0.733 | 0 |
| 43055089 | Myosin Ab [Presence] in Serum or Plasma by Immunoblot | LOINC | TRUE |  | 0.732 | 0 |
| 1175673 | Myeloperoxidase Ab.IgG and Proteinase 3 Ab.IgG Panel - Serum | LOINC | TRUE |  | 0.731 | 0 |
| 1988361 | Dysautonomia autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.731 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3251 | -frtuab |  |  | 1237 | 1101 | 94% | name | 99.51 |  |  | N[257];A[7] | POS <1%, NEG 11%, BELOW 70% | -Francisella tularensis, vasta-aineet |  |  |  | Francisella tularensis Ab in Serum |
| 3252 | p-b2gpabg | u/ml | u/ml | 3972 | 3168 | 37% | name+unit+values | 3.37 | [1, 1, 1, 1, 1, 2, 2, 3, 11] | AF[,10] AM[,10] MF[,10] MM[,10] | N[1528];A[222];H[182] |  | P -Beeta-2-glykoproteiini, IgG-vasta-aineet |  | Plasma |  | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum or Plasma |
| 3253 | p-b2gpabg |  |  | 6623 | 5528 | 62% | name+values | 98.85 | [1, 1, 1, 2, 2, 2, 3, 4, 22] | AF[,10] AM[,10] MF[,10] MM[,10] | N[2286];A[43];H[42] | ABOVE 1%, BELOW 94% | P -Beeta-2-glykoproteiini, IgG-vasta-aineet |  | Plasma |  | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum or Plasma |
| 3254 | p-b2gpabm |  |  | 1009 | 873 | 69% | name | 98.32 |  | AF[,7] AM[,7] | N[113] | BELOW 96% | P -Beeta-2-glykoproteiini, IgM-vasta-aineet |  | Plasma |  | Beta 2 glycoprotein 1 IgM Ab [Units/volume] in Serum or Plasma |
| 3255 | p-tpoab | u/ml | u/ml | 3226 | 2734 | 42% | name+unit+values | 15.16 | [11, 16, 20, 31, 57, 98, 152, 232, 340] | AF[0,34] AM[0,34] MF[0,34] | N[203];A[1209];H[392] |  | P -Tyreoideaperoksidaasi, vasta-aineet |  | Plasma |  | Thyroid peroxidase Ab [Units/volume] in Serum or Plasma |
| 3256 | p-tpoab |  |  | 4413 | 3875 | 57% | name+values | 82.08 | [7, 8, 10, 11, 13, 16, 36, 91, 229] | AF[0,34] AM[0,34] MF[0,34] MM[0,34] | N[909];A[353];H[29] | ABOVE 3%, BELOW 72% | P -Tyreoideaperoksidaasi, vasta-aineet |  | Plasma |  | Thyroid peroxidase Ab [Units/volume] in Serum or Plasma |
| 3257 | s-achr-ab | nmol/l | nmol/l | 633 | 561 | 20% | name+unit+values | 4.9 | [0.07, 0.08, 0.09, 0.1, 0.12, 0.25, 1.09, 5.8, 13.84] | AF[,0.25] AM[,0.25] | N[56];A[176];H[58] |  | S -Asetyylikoliinireseptori, vasta-aineet |  | Serum | Antibodies | Acetylcholine receptor Ab [Moles/volume] in Serum |
| 3258 | s-achr-ab |  |  | 2551 | 2410 | 80% | name+values | 94.59 | [0.07, 0.08, 0.08, 0.09, 0.09, 0.1, 0.14, 2.17, 14.2] | AF[,0.25] AM[,0.25] | N[835];A[47] | ABOVE <1%, BELOW 93% | S -Asetyylikoliinireseptori, vasta-aineet |  | Serum | Antibodies | Acetylcholine receptor Ab [Moles/volume] in Serum |
| 3259 | s-adrab |  |  | 538 | 480 | 87% | name | 100 |  |  | N[137] | NEG 17%, BELOW 78% | S -Lisämunuainen, vasta-aineet |  | Serum |  | Adrenal cortex Ab in Serum |
| 3260 | s-aspfume | u/ml | u/ml | 2990 | 2107 | 66% | name+unit+values | 13.11 | [0, 0.01, 0.02, 0.03, 0.05, 0.16, 0.53, 1.69, 7.03] | AF[,0.35] AM[,0.35] | N[552];A[630];H[204] |  | S -Aspergillus fumigatus (m3), IgE-vasta-aineet |  | Serum |  | Aspergillus fumigatus IgE Ab [Units/volume] in Serum |
| 3261 | s-aspfume |  |  | 1514 | 1380 | 34% | name+values | 89.83 | [0, 0, 0, 0.02, 0.04, 0.18, 0.54, 1.46, 13.9] | AF[,0.35] AM[,0.35] | N[258];A[56];H[17] | BELOW 80% | S -Aspergillus fumigatus (m3), IgE-vasta-aineet |  | Serum |  | Aspergillus fumigatus IgE Ab [Units/volume] in Serum |
| 3262 | s-b2gpabg |  |  | 2112 | 1894 | 83% | name | 97.16 |  | AF[0,7] AM[0,7] | N[21];A[13] | BELOW 85% | S -Beeta-2-glykoproteiini, IgG-vasta-aineet |  | Serum |  | Beta 2 glycoprotein 1 IgG Ab [Units/volume] in Serum |
| 3263 | s-b2gpabm |  |  | 1017 | 893 | 90% | name | 98.92 |  | AF[0,7] AM[0,7] | N[18];A[11] | BELOW 78% | S -Beeta-2-glykoproteiini, IgM-vasta-aineet |  | Serum |  | Beta 2 glycoprotein 1 IgM Ab [Units/volume] in Serum |
| 3264 | s-ccpab | eliau/ml | eliau/ml | 5660 | 5286 | 5% | name+unit+values | 0 | [0.6, 0.7, 0.9, 1, 1.1, 1.2, 1.4, 1.7, 2.3] | AF[,7] AM[,7] | N[31];H[200] |  | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3265 | s-ccpab | u/ml | u/ml | 40167 | 31859 | 38% | name+unit+values | 0.05 | [0.6, 0.8, 0.9, 1, 1.2, 1.3, 1.6, 2.1, 16] | AF[0.4,7] AM[0.4,7] MF[0.4,7] MM[0.4,7] | N[9999];A[3366];H[1535] |  | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3266 | s-ccpab |  |  | 58708 | 47264 | 56% | name | 100 |  | AF[,7] AM[,7] MF[,7] MM[,7] | N[19815];A[3708];H[522] | ABOVE 4%, BELOW 92% | S -Sitrulliinipeptidi, vasta-aineet |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3267 | s-clahere | u/ml | u/ml | 2501 | 2337 | 33% | name+unit+values | 0.16 | [0, 0, 0.01, 0.01, 0.01, 0.02, 0.04, 0.12, 0.42] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1828];A[57];H[202] |  | S -Cladosporium herbarum (m2), IgE-vasta-aineet |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 3268 | s-clahere |  |  | 5022 | 4841 | 67% | name+values | 97.11 | [0, 0.01, 0.01, 0.02, 0.03, 0.08, 0.14, 0.31, 0.92] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1172];A[16];H[12] | NEG <1%, BELOW 92% | S -Cladosporium herbarum (m2), IgE-vasta-aineet |  | Serum |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 3269 | s-clteab | iu/ml | iu/ml | 520 | 443 | 69% | name+unit+values | 0 | [0.28, 0.6, 0.8, 0.98, 1.3, 1.6, 2, 2.7, 3.7] | AF[0.1,] | N[205];A[12];L[11] |  | S -Clostridium tetani, vasta-aineet |  | Serum |  | Clostridium tetani Ab [Units/volume] in Serum |
| 3270 | s-cnab |  |  | 872 | 800 | 100% | name | 100 |  |  | N[20] | NEG 4% | S -Neuronaaliset vasta-aineet |  | Serum |  | Neuronal Ab in Serum |
| 3271 | s-dgpab |  |  | 1995 | 1779 | 99% | name | 100 |  |  | N[235];A[6] | BELOW <1% | S -Gliadiinipeptidit, deamidoidut, vasta-aineet |  | Serum |  | Gliadin peptide.deamidated Ab in Serum |
| 3272 | s-dgpaba | eliau/ml | eliau/ml | 2482 | 2405 | 32% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.8, 1, 1.2, 1.5, 2, 3.2] | AF[,7] AM[,7] MF[,7] MM[,7] | H[87] |  | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  | Gliadin peptide.deamidated IgA Ab [Units/volume] in Serum |
| 3273 | s-dgpaba | u/ml | u/ml | 1026 | 962 | 13% | name+unit+values | 0.1 | [0.4, 0.7, 0.8, 1.1, 1.3, 1.9, 3.7, 8, 15] | AF[0,7] AM[0,7] MF[,7] MM[,7] | N[347];A[140];H[77] |  | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  | Gliadin peptide.deamidated IgA Ab [Units/volume] in Serum |
| 3274 | s-dgpaba |  |  | 4046 | 3796 | 52% | name+values | 96.17 | [0.8, 1.5, 7, 9, 14, 22, 32, 61, 157] | AF[,7] AM[,7] MF[,7] MM[,7] | N[664];A[61];H[15] | ABOVE <1%, BELOW 93% | S -Gliadiinipeptidit, deamidoidut, IgA-vasta-aineet |  | Serum |  | Gliadin peptide.deamidated IgA Ab [Units/volume] in Serum |
| 3275 | s-dgpabg | au | au | 593 | 569 | 4% | name+unit+values | 0 | [2, 3, 6, 8, 12, 15, 20, 26, 50] | AF[,150] AM[,150] | A[14] |  | S -Gliadiinipeptidit, deamidoidut, IgG-vasta-aineet |  | Serum |  | Gliadin peptide.deamidated IgG Ab [Units/volume] in Serum |
| 3276 | s-dgpabg | eliau/ml | eliau/ml | 1023 | 976 | 7% | name+unit+values | 0 | [0.4, 0.4, 0.5, 0.6, 0.7, 0.9, 1.3, 1.8, 4.4] | AF[,7] AM[,7] MF[,7] | H[67] |  | S -Gliadiinipeptidit, deamidoidut, IgG-vasta-aineet |  | Serum |  | Gliadin peptide.deamidated IgG Ab [Units/volume] in Serum |
| 3277 | s-dgpabg | u/ml | u/ml | 513 | 443 | 4% | name+unit+values | 0.19 | [0.6, 0.9, 1.6, 6, 9, 11, 15, 27, 47] | AF[0,7] AM[,7] MF[,7] | N[82];A[222];H[58] |  | S -Gliadiinipeptidit, deamidoidut, IgG-vasta-aineet |  | Serum |  | Gliadin peptide.deamidated IgG Ab [Units/volume] in Serum |
| 3278 | s-dgpabg |  |  | 12350 | 11461 | 85% | name+values | 95.94 | [2, 3, 6, 9, 12, 17, 23, 33, 75] | AF[,7] AM[,7] MF[,7] MM[,7] | N[1371];A[94];H[7] | ABOVE <1%, BELOW 94% | S -Gliadiinipeptidit, deamidoidut, IgG-vasta-aineet |  | Serum |  | Gliadin peptide.deamidated IgG Ab [Units/volume] in Serum |
| 3279 | s-frtuab |  |  | 1104 | 942 | 89% | name | 98.1 |  | AF[0,40] AM[0,20] | N[63];A[8] | NEG 3%, BELOW 80% |  | -Francisella tularensis, vasta-aineet | Serum |  | Francisella tularensis Ab [Titer] in Serum |
| 3280 | s-gadab | iu/ml | iu/ml | 1838 | 1679 | 20% | name+unit+values | 0.44 | [1, 1, 1, 1, 1, 3, 22.8, 71.4, 233] | AF[0,10] AM[,10] MF[,10] MM[,10] | N[79];A[408];H[218] |  | S -Glutamaattidekarboksylaasi (GAD), vasta-aineet |  | Serum |  | Glutamate decarboxylase 65 Ab [Units/volume] in Serum |
| 3281 | s-gadab |  |  | 7001 | 6361 | 75% | name+values | 86.83 | [0.1, 0.1, 0.23, 1, 1, 1, 1, 5, 55] | AF[0,10] AM[0,10] MF[,10] MM[,10] | N[2625];A[326];H[99] | NEG <1%, ABOVE 5%, BELOW 78% | S -Glutamaattidekarboksylaasi (GAD), vasta-aineet |  | Serum |  | Glutamate decarboxylase 65 Ab [Units/volume] in Serum |
| 3282 | s-gbmab |  |  | 5647 | 4534 | 97% | name | 100 |  | AF[,7] AM[,7] | N[1634] | NEG <1%, BELOW 93% | S -Glomerulustyvikalvo, vasta-aineet |  | Serum |  | Glomerular basement membrane Ab [Units/volume] in Serum |
| 3283 | s-histidyyli-trna-syntetaasi,vasta-aineet |  |  | 703 | 623 | 100% | name | 100 |  |  | N[18] | BELOW 11% |  |  | Serum |  | Jo-1 extractable nuclear Ab in Serum |
| 3284 | s-htlvab |  |  | 1300 | 987 | 100% | name | 100 |  |  | N[245] | NEG 99% | S -Human T-cell leukemiavirus, vasta-aineet |  | Serum |  | HTLV 1+2 Ab [Presence] in Serum |
| 3285 | s-ihotab |  |  | 3383 | 2776 | 89% | name | 99.02 |  | AF[,10] AM[,10] | N[989];A[36];H[26] | NEG 38%, ABOVE <1%, BELOW 58% | S -Ihon epiteelin tyvikalvon vasta-aineet |  | Serum |  | Skin basement membrane Ab [Titer] in Serum |
| 3286 | s-ihovab |  |  | 3380 | 2701 | 91% | name | 99.32 |  | AF[,10] AM[,10] | N[1053];A[15] | NEG 37%, BELOW 61% | S -Ihon epiteelin väliaineen vasta-aineet |  | Serum |  | Skin intercellular substance Ab [Titer] in Serum |
| 3287 | s-jo1ab |  |  | 12731 | 10562 | 99% | name+values | 99.35 | [0.3, 0.3, 0.4, 0.4, 0.5, 0.5, 0.6, 0.8, 8.7] | AF[,7] AM[,7] MF[,7] MM[,7] | N[3624];A[12] | NEG <1%, BELOW 39% | S -Histidyyli-tRNA -syntetaasi, vasta-aineet |  | Serum |  | Jo-1 extractable nuclear Ab [Units/volume] in Serum |
| 3288 | s-jo1ab-o |  |  | 938 | 868 | 100% | name | 100 |  |  | N[423] | POS 2%, NEG 98% |  |  | Serum | Qualitative test (also semi-quantitative) | Jo-1 extractable nuclear Ab [Presence] in Serum |
| 3289 | s-langab |  |  | 661 | 539 | 89% | name | 100 |  |  | N[237] | ABOVE <1%, BELOW 98% | S -Langerhansin saareke, vasta-aineet |  | Serum |  | Islet cell Ab [Units/volume] in Serum |
| 3290 | s-lkmab |  |  | 6436 | 4911 | 100% | name | 100 |  | AF[,10] AM[,10] MF[,10] MM[,10] | N[2468] | NEG 35%, BELOW 62% | S -Maksa- ja munuaismikrosomi, vasta-aineet |  | Serum |  | Liver kidney microsomal Ab [Titer] in Serum |
| 3291 | s-lkmab-o |  |  | 3147 | 2270 | 100% | name | 100 |  |  | N[1094] |  |  |  | Serum | Qualitative test (also semi-quantitative) | Liver kidney microsomal Ab [Presence] in Serum |
| 3292 | s-mogab |  |  | 591 | 518 | 97% | name | 100 |  |  | N[290] | NEG 23%, BELOW 74% | S -Myeliinioligodendrosyyttiglykoproteiini, vasta-aineet |  | Serum |  | Myelin oligodendrocyte glycoprotein Ab in Serum |
| 3293 | s-mpoab | u/ml | u/ml | 585 | 113 | 5% | name+unit+values | 11.28 | [5, 6.8, 8.9, 11, 15, 21, 29, 40, 60] | AF[0,3.5] AM[0,3.5] | A[495];H[20] |  | S -Myeloperoksidaasi, vasta-aineet |  | Serum |  | Myeloperoxidase Ab [Units/volume] in Serum |
| 3294 | s-mpoab |  |  | 10154 | 7435 | 91% | name+values | 98.76 | [3.1, 3.9, 4.5, 5.4, 6.8, 8, 9.9, 14, 28] | AF[0,3.5] AM[0,3.5] MF[,3.5] MM[,3.5] | N[949];A[132] | ABOVE <1%, BELOW 92% | S -Myeloperoksidaasi, vasta-aineet |  | Serum |  | Myeloperoxidase Ab [Units/volume] in Serum |
| 3295 | s-mpoabg | iu/ml | iu/ml | 2211 | 372 | 11% | name+unit+values | 0 | [3.9, 5.1, 6.4, 8.1, 10, 14, 21, 33, 53] | AF[,3.5] AM[,3.5] | N[36];A[1311];H[754] |  | S -Myeloperoksidaasi, IgG-vasta-aineet |  | Serum |  | Myeloperoxidase IgG Ab [Units/volume] in Serum |
| 3296 | s-mpoabg |  |  | 18247 | 13480 | 89% | name+values | 97.65 | [4.2, 5.7, 7.8, 10, 12, 15, 22, 32, 58] | AF[,3.5] AM[,3.5] MF[,3.5] MM[,3.5] | N[6886];A[467];H[47] | ABOVE <1%, BELOW 97% | S -Myeloperoksidaasi, IgG-vasta-aineet |  | Serum |  | Myeloperoxidase IgG Ab [Units/volume] in Serum |
| 3297 | s-muskab |  |  | 874 | 840 | 92% | name | 96.45 |  |  | N[316] | BELOW 96% | S -Lihasspesifinen tyrosiinikinaasi, vasta-aineet |  | Serum |  | Muscle-specific tyrosine kinase Ab in Serum |
| 3298 | s-myeloperoksidaasi,vasta-aineet |  |  | 548 | 472 | 85% | name | 100 |  | AF[,3.5] AM[,3.5] | N[31] | BELOW 50% |  |  | Serum |  | Myeloperoxidase Ab [Units/volume] in Serum |
| 3299 | s-myosab |  |  | 2991 | 2687 | 100% | name | 100 |  |  | N[386];A[19] | NEG <1% | S -Myosiittitutkimus, vasta-aineet |  | Serum |  | Myositis Ab panel - Serum |
| 3300 | s-pdhab-o |  |  | 3148 | 2271 | 100% | name | 100 |  |  | N[1094];A[17] | POS 5%, NEG 94% |  |  | Serum | Qualitative test (also semi-quantitative) | Pyruvate dehydrogenase Ab [Presence] in Serum |
| 3301 | s-pla2rab |  |  | 1852 | 1250 | 79% | name | 100 |  | AF[,10] AM[,10] | N[767];A[7] | BELOW 99% | S -Fosfolipaasi-A2-reseptori, vasta-aineet |  | Serum |  | Phospholipase A2 receptor Ab [Units/volume] in Serum |
| 3302 | s-pr3ab | iu/ml | iu/ml | 3550 | 490 | 11% | name+unit+values | 0 | [2.5, 3.9, 5.8, 8.1, 12, 18, 27, 41, 71] | AF[,2] AM[,2] MF[,2] MM[,2] | N[36];A[2261];H[1119] |  | S -Proteinaasi 3, vasta-aineet |  | Serum |  | Proteinase 3 Ab [Units/volume] in Serum |
| 3303 | s-pr3ab | u/ml | u/ml | 809 | 147 | 3% | name+unit+values | 11.37 | [2.5, 3.9, 6, 8, 11, 17, 23, 33, 57] | AF[0,2] AM[0,2] | A[670];H[19] |  | S -Proteinaasi 3, vasta-aineet |  | Serum |  | Proteinase 3 Ab [Units/volume] in Serum |
| 3304 | s-pr3ab |  |  | 27909 | 20180 | 86% | name+values | 96.66 | [2.6, 3.6, 5.2, 7.1, 10, 16, 27, 44, 67] | AF[,2] AM[,2] MF[,2] MM[,2] | N[7964];A[1033];H[61] | ABOVE <1%, BELOW 93% | S -Proteinaasi 3, vasta-aineet |  | Serum |  | Proteinase 3 Ab [Units/volume] in Serum |
| 3305 | s-proteinaasi3,vasta-aineet |  |  | 1019 | 852 | 88% | name | 100 |  | AF[,2] AM[,2] | N[51] | BELOW 40% |  |  | Serum |  | Proteinase 3 Ab [Units/volume] in Serum |
| 3306 | s-ribonukeliiniproteiini70,vasta-aineet |  |  | 1235 | 1155 | 85% | name | 100 |  |  | N[400] | BELOW 11% |  |  | Serum |  | Ribonucleoprotein 70 Ab in Serum |
| 3307 | s-ribonukleoproteiini,nukleaarinen,vasta-aineet |  |  | 630 | 563 | 89% | name | 100 |  | AF[,5] | N[101] | BELOW 16% |  |  | Serum |  | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum |
| 3308 | s-rnp70ab |  |  | 5107 | 4444 | 98% | name | 100 |  | AF[,7] AM[,7] | N[2516] | BELOW 30% | S -Ribonukleoproteiini, 70 kDa -antigeeni, vasta-aineet |  | Serum |  | Ribonucleoprotein 70 Ab [Units/volume] in Serum |
| 3309 | s-rnpab | u/ml | u/ml | 3029 | 1975 | 17% | name+unit+values | 0.07 | [1, 1.3, 1.9, 2, 2, 3, 4, 7, 22] | AF[,5] AM[,5] | N[492];A[524];H[191] |  | S -Ribonukleoproteiini, nukleaarinen, vasta-aineet |  | Serum |  | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum |
| 3310 | s-rnpab |  |  | 15002 | 12399 | 83% | name+values | 94 | [1, 1.2, 1.4, 1.6, 1.9, 2, 2.6, 3.2, 6] | AF[,5] AM[,5] MF[,5] MM[,5] | N[3652];A[192];H[20] | NEG <1%, ABOVE <1%, BELOW 35% | S -Ribonukleoproteiini, nukleaarinen, vasta-aineet |  | Serum |  | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum |
| 3311 | s-scl70ab | u/ml | u/ml | 874 | 630 | 6% | name+unit+values | 0.23 | [1, 1, 1, 1, 1.1, 1.3, 2, 2, 7] | AF[,7] AM[,7] | N[91];A[76];H[11] |  | S -Skleroderma 70, vasta-aineet |  | Serum |  | Scl-70 extractable nuclear Ab [Units/volume] in Serum |
| 3312 | s-scl70ab |  |  | 13397 | 10977 | 94% | name+values | 96.69 | [0.8, 1, 1, 1.1, 1.2, 1.3, 1.4, 1.7, 2.4] | AF[,7] AM[,7] MF[,7] MM[,7] | N[3624];A[26] | NEG <1%, ABOVE <1%, BELOW 37% | S -Skleroderma 70, vasta-aineet |  | Serum |  | Scl-70 extractable nuclear Ab [Units/volume] in Serum |
| 3313 | s-sentab |  |  | 2691 | 1899 | 86% | name+values | 91.97 | [0.4, 0.5, 0.6, 0.8, 1, 1.2, 1.6, 3.9, 33] | AF[0,7] AM[0,7] | N[196];A[158];H[18] | NEG <1%, ABOVE 7%, BELOW 59% | S -Sentromeeri, vasta-aineet |  | Serum |  | Centromere Ab [Units/volume] in Serum |
| 3314 | s-sentbab |  |  | 5643 | 4988 | 98% | name | 100 |  | AF[0,7] AM[,7] | N[2686];A[50];H[55] | ABOVE 2%, BELOW 34% | S -Sentromeeri (CENP-B), vasta-aineet |  | Serum |  | Centromere protein B Ab [Units/volume] in Serum |
| 3315 | s-sentromeerip,vasta-aineet |  |  | 1478 | 1351 | 96% | name | 100 |  |  | N[620];A[15] | ABOVE 1%, BELOW 20% |  |  | Serum |  | Centromere protein Ab in Serum |
| 3316 | s-sitrulliinipeptidi,vasta-aineet | u/ml | u/ml | 2385 | 2215 | 51% | name+unit+values | 0.04 | [0.7, 0.8, 1, 1.1, 1.2, 1.3, 1.5, 2, 19] | AF[0,7] AM[0,7] | N[161];A[295];H[13] | POS <1%, NEG 9% |  |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3317 | s-sitrulliinipeptidi,vasta-aineet |  |  | 2289 | 2149 | 49% | name | 100 |  | AF[,7] AM[0,7] | N[169];A[51] | POS <1%, NEG <1%, ABOVE 5%, BELOW 57% |  |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3318 | s-skleroderma70,vasta-aineet |  |  | 986 | 846 | 96% | name | 100 |  | AF[,7] | N[63] | BELOW 17% |  |  | Serum |  | Scl-70 extractable nuclear Ab [Units/volume] in Serum |
| 3319 | s-syklinensitrullinoitupeptidi,vasta-aineet |  |  | 599 | 585 | 96% | name | 100 |  | AF[,7] AM[,7] | N[158] | BELOW 99% |  |  | Serum |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3320 | s-tpoab | iu/ml | iu/ml | 10905 | 9081 | 30% | name+unit+values | 0 | [4, 8.7, 17.6, 35, 52, 100, 190, 350, 630] | AF[,25] AM[,25] MF[,25] MM[,25] | N[809];A[3876];H[2314] |  | S -Tyreoideaperoksidaasi, vasta-aineet |  | Serum |  | Thyroid peroxidase Ab [Units/volume] in Serum |
| 3321 | s-tpoab | u/ml | u/ml | 5290 | 4660 | 15% | name+unit+values | 0 | [2, 7.6, 20.4, 32, 37, 47, 90, 214, 478.2] | AF[,60] AM[,60] MF[,60] | N[831];A[626];H[1603] |  | S -Tyreoideaperoksidaasi, vasta-aineet |  | Serum |  | Thyroid peroxidase Ab [Units/volume] in Serum |
| 3322 | s-tpoab |  |  | 19569 | 16959 | 55% | name | 100 |  | AF[,25] AM[,25] MF[,25] MM[,25] | N[6258];A[737];H[99] | ABOVE 8%, BELOW 86% | S -Tyreoideaperoksidaasi, vasta-aineet |  | Serum |  | Thyroid peroxidase Ab [Units/volume] in Serum |
| 3323 | s-tsh-reseptori,vasta-aineet | iu/l | iu/l | 681 | 437 | 48% | name+unit+values | 0 | [1.8, 2, 2.3, 2.6, 3.1, 3.4, 4.1, 5.9, 11] | AF[,2.9] | A[320];H[31] |  |  |  | Serum |  | Thyrotropin receptor Ab [Units/volume] in Serum |
| 3324 | s-tsh-reseptori,vasta-aineet |  |  | 744 | 640 | 52% | name | 100 |  | AF[,2.9] AM[,2.9] | N[75] | BELOW 66% |  |  | Serum |  | Thyrotropin receptor Ab [Units/volume] in Serum |
| 3325 | s-tshrab | iu/l | iu/l | 10816 | 5490 | 45% | name+unit+values | 0.31 | [1.7, 2.1, 2.6, 3.1, 3.5, 4.3, 5.4, 8, 14] | AF[0,2.9] AM[0,2.9] MF[,2.9] MM[,2.9] | N[779];A[4235];H[2761] |  | S -TSH-reseptori, vasta-aineet |  | Serum |  | Thyrotropin receptor Ab [Units/volume] in Serum |
| 3326 | s-tshrab | u/l | u/l | 1279 | 745 | 5% | name+unit+values | 0 | [0.5, 0.6, 0.9, 1.3, 1.8, 2.5, 3.7, 5.5, 10] | AF[,0.4] AM[,0.4] MF[,0.4] MM[,0.4] | N[26];A[1043];H[123] |  | S -TSH-reseptori, vasta-aineet |  | Serum |  | Thyrotropin receptor Ab [Units/volume] in Serum |
| 3327 | s-tshrab |  |  | 12010 | 8768 | 50% | name | 100 |  | AF[0,2.9] AM[,2.9] MF[,2.9] MM[,2.9] | N[4148];A[173];H[47] | ABOVE 2%, BELOW 95% | S -TSH-reseptori, vasta-aineet |  | Serum |  | Thyrotropin receptor Ab [Units/volume] in Serum |
| 3328 | s-yersab |  |  | 1892 | 1769 | 100% | name | 100 |  |  | N[376];A[9] | NEG <1% | S -Yersinia, vasta-aineet |  | Serum |  | Yersinia sp Ab in Serum |
| 3329 | s-yersaba |  |  | 619 | 588 | 90% | name | 96.12 |  | AF[0,0.9] AM[0,0.9] | N[66];A[14] | POS 2%, NEG 21%, BELOW 67% | S -Yersinia, IgA-vasta-aineet |  | Serum |  | Yersinia sp IgA Ab [Units/volume] in Serum |
| 3330 | s-yersabg |  |  | 554 | 529 | 80% | name | 93.68 |  | AF[0,9] AM[0,9] | N[56];A[21];H[8] | POS 5%, NEG 21%, BELOW 61% | S -Yersinia, IgG-vasta-aineet |  | Serum |  | Yersinia sp IgG Ab [Units/volume] in Serum |
| 3331 | sitruliinipeptidi,vasta-aineet | u/ml | u/ml | 613 | 589 | 95% | name+unit+values | 0 | [0.6, 0.7, 0.9, 1, 1.1, 1.2, 1.3, 1.5, 1.7] | AF[,7] AM[,7] | N[599];H[14] |  |  |  |  |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3332 | sitrulliinipeptidi,vasta-aineet | u/ml | u/ml | 593 | 557 | 71% | name+unit+values | 0 | [0.7, 0.8, 0.9, 1, 1.1, 1.3, 1.4, 1.6, 2.1] | AF[0.4,] AM[0.4,] | N[69];A[31] |  |  |  |  |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |
| 3333 | sitrulliinipeptidi,vasta-aineet,seerumista | u/ml | u/ml | 800 | 713 | 97% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1, 1.2, 1.3, 1.4, 1.7, 2.3] |  | A[36] |  |  |  |  |  | Cyclic citrullinated peptide Ab [Units/volume] in Serum |

