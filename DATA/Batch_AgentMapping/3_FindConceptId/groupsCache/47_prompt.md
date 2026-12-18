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
Here is group 47.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006923 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 246,945,240 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 252,239,060 |
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 262,177,290 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 16,728,500 |
| 3025159 | Blasts/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3023643 | Blasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 903,970 |
| 3007315 | Brazil Nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 73,550 |
| 3007015 | Cashew nut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 189,160 |
| 3005136 | Cladosporium herbarum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 508,870 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 36031415 | Gliadin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 0 |
| 3013603 | Prostate specific Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 64,853,740 |
| 3025547 | Thyroglobulin Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 1,417,220 |
| 3006451 | Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 384,870 |
| 46236949 | Alanine aminotransferase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.975 | 12,980 |
| 3011841 | English Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.966 | 2,380 |
| 3003966 | Gliadin IgG Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.965 | 72,770 |
| 40759848 | Cladosporium cladosporioides IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.964 | 0 |
| 3037820 | Gliadin IgA Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.964 | 78,960 |
| 3042514 | Cladosporium sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.963 | 63,620 |
| 647241 | Brazil Nut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.963 | 0 |
| 3017726 | Gliadin Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.960 | 8,710 |
| 3006832 | Cladosporium herbarum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.960 | 5,000 |
| 3024774 | Black Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 5,070 |
| 3019084 | Cladosporium sphaerospermum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 13,560 |
| 3000978 | Cashew nut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.954 | 0 |
| 647643 | Cashew nut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.954 | 0 |
| 40759656 | Thyroglobulin Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.954 | 85,080 |
| 3001660 | Gliadin IgM Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U]/L | 0.953 | 0 |
| 647567 | Cladosporium herbarum IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.952 | 0 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.952 | 164,852,120 |
| 40759754 | Thyroglobulin IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.948 | 7,580 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.947 | 17,330 |
| 3023289 | California Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.945 | 11,490 |
| 3038057 | Cladosporium herbarum IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.945 | 0 |
| 42529565 | Thyroglobulin IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.943 | 2,700 |
| 3012647 | Walnut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3023355 | Cladosporium herbarum IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.942 | 0 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.940 | 1,900 |
| 40761803 | Gliadin peptide IgA Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 250,340 |
| 3011580 | Brazil Nut IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 3007708 | Blasts/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.937 | 25,430 |
| 40761804 | Gliadin peptide IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.937 | 214,350 |
| 3015174 | Gliadin IgA Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.935 | 138,440 |
| 42529229 | Prostate specific Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.934 | 470,000 |
| 46235106 | Alanine aminotransferase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.933 | 3,050,320 |
| 3023465 | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.933 | 2,355,980 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.933 | 73,930 |
| 3015468 | Gliadin IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U]/L | 0.931 | 143,310 |
| 3009923 | Basophils/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.931 | 8,390 |
| 3042333 | Brazil Nut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.930 | 0 |
| 3025612 | Black Western Walnut IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.926 | 2,330 |
| 3037249 | Prostate specific Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 0 |
| 3021302 | Basophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.924 | 1,744,760 |
| 3052099 | Cashew nut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.923 | 0 |
| 3003568 | Cladosporium cladosporioides IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.923 | 0 |
| 40764010 | Cladosporium herbarum IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.922 | 0 |
| 3021200 | Thyroglobulin Ab [Units/volume] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 234,560 |
| 3028520 | Gluten IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 31,460 |
| 3013429 | Basophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.921 | 140,363,950 |
| 3026596 | Blasts/Leukocytes in Body fluid | LOINC | TRUE | % | 0.919 | 1,060 |
| 40765841 | Cashew nut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.918 | 1,260 |
| 647626 | Cashew nut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.917 | 0 |
| 3041778 | Walnut IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.916 | 0 |
| 40767663 | Brazil Nut recombinant (rBer e) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 5,860 |
| 646486 | English Walnut IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.915 | 0 |
| 3006219 | Thyroglobulin IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.914 | 0 |
| 3026744 | English Walnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.914 | 0 |
| 40759329 | Cashew nut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.912 | 0 |
| 3026187 | Black Walnut Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.912 | 2,460 |
| 40759319 | Brazil Nut IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.911 | 0 |
| 646349 | Brazil Nut IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.909 | 0 |
| 3027651 | Basophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.909 | 5,629,740 |
| 40765813 | Brazil Nut IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.909 | 0 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.908 | 9,500 |
| 3052018 | Alanine aminotransferase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.908 | 0 |
| 3005755 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by With P-5'-P | LOINC | TRUE | U/L | 0.907 | 5,494,120 |
| 3030548 | Basophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.903 | 1,330,220 |
| 3013721 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.903 | 244,847,400 |
| 3042793 | Prostate specific Ag.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.903 | 35,240 |
| 3005940 | Basophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.900 | 2,500 |
| 3010332 | Basophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.900 | 0 |
| 3035973 | Thyroperoxidase IgG Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.900 | 17,990 |
| 37170763 | Cashew nut specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.894 | 0 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.894 | 0 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.894 | 1,397,470 |
| 3026119 | Basophils/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.893 | 8,670 |
| 1091804 | Beta globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.892 | 0 |
| 3032915 | Prostate specific Ag [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.892 | 0 |
| 3019056 | Alanine aminotransferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.890 | 20,710 |
| 3025311 | HLA-B [Type] | LOINC | TRUE |  | 0.888 | 35,120 |
| 3038697 | Lupus anticoagulant neutralization platelet [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.888 | 2,790 |
| 1988791 | Gamma globulin [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.887 | 0 |
| 3005719 | IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.886 | 2,866,830 |
| 40767662 | Cashew nut recombinant (rAna o) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 0 |
| 648243 | Thyroglobulin Ab [Measurement] in Serum | LOINC | FALSE |  | 0.885 | 0 |
| 3038011 | Prostate specific Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.884 | 0 |
| 3000784 | Alanine aminotransferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.884 | 6,111,260 |
| 3052038 | Prostate specific Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.884 | 385,950 |
| 42528717 | Cashew nut recombinant (rAna o) 3 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.884 | 9,050 |
| 645672 | Alanine aminotransferase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.883 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.881 | 2,990 |
| 3042733 | HLA Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 12,760 |
| 37170483 | Brazil nut specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.880 | 0 |
| 3048248 | Gamma 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.880 | 0 |
| 44787049 | Basophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 43055362 | Blasts/Leukocytes [Pure number fraction] in Blood by Manual count | LOINC | TRUE |  | 0.879 | 0 |
| 40766091 | Thyroglobulin Ab [Units/volume] in Body fluid by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.879 | 0 |
| 3027184 | Lupus anticoagulant [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.878 | 113,720 |
| 3027388 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by No addition of P-5'-P | LOINC | TRUE | U/L | 0.878 | 3,425,910 |
| 3021056 | Basophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.876 | 0 |
| 3017427 | Lupus anticoagulant neutralization dilute phospholipid [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.872 | 16,880 |
| 3021886 | Globulin [Mass/volume] in Serum | LOINC | TRUE | g/L | 0.866 | 12,450,240 |
| 3020896 | Bacterial susceptibility panel | LOINC | TRUE |  | 0.861 | 1,810 |
| 3032890 | Immature basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 36659999 | Blasts/Leukocytes in Stem cell product by Manual count | LOINC | TRUE | % | 0.858 | 0 |
| 647081 | HLA-A and B and C (class I) and HLA-DP and DQ and DR (class II) Ab.IgG donor specific [Presence] in Serum or Plasma | LOINC | FALSE |  | 0.858 | 0 |
| 3008833 | Blasts/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.858 | 53,160 |
| 3014390 | Basophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.857 | 9,610 |
| 44816743 | Blasts/cells in Lymph node by Manual count | LOINC | TRUE | % | 0.856 | 0 |
| 3009992 | Blasts/cells in Bone marrow | LOINC | TRUE | % | 0.855 | 79,400 |
| 3010568 | Globulin [Mass/volume] in Plasma | LOINC | TRUE | g/L | 0.854 | 5,787,200 |
| 3030571 | Basophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.853 | 57,750 |
| 3011786 | Fungal susceptibility panel | LOINC | TRUE |  | 0.851 | 3,920 |
| 3020192 | Gamma globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.851 | 163,820 |
| 4016516 | Russell viper venom time | SNOMED | TRUE |  | 0.848 | 85,240 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 255,264,390 |
| 3041717 | Basophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.846 | 211,920 |
| 3030902 | Basophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.846 | 0 |
| 40768825 | Basophils [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.845 | 1,936,440 |
| 44787098 | Blasts/Leukocytes in Cord blood | LOINC | TRUE | % | 0.842 | 0 |
| 44787103 | Blasts/Leukocytes in Blood from Fetus | LOINC | TRUE | % | 0.839 | 0 |
| 3043889 | HLA Ab in Serum | LOINC | TRUE | % | 0.838 | 35,540 |
| 3052599 | HLA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.830 | 26,800 |
| 3035516 | HLA Ab [Presence] | LOINC | TRUE |  | 0.829 | 3,710 |
| 3028880 | Blasts/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.827 | 0 |
| 3009299 | Lupus anticoagulant neutralization platelet [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.826 | 58,100 |
| 36032264 | HLA-Bw [Type] | LOINC | TRUE |  | 0.821 | 0 |
| 1259791 | Lupus anticoagulant aPTT screening panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.820 | 0 |
| 3007245 | HLA-A+B [Type] | LOINC | TRUE |  | 0.818 | 0 |
| 40760300 | Lupus anticoagulant neutralization dilute phospholipid/Lupus anticoagulant neutralization.high phospholipid [Ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.816 | 28,260 |
| 646132 | HLA-A and B and C (class I) and HLA-DP and DQ and DR (class II) Ab.IgG donor specific [Identifier] in Serum or Plasma | LOINC | FALSE |  | 0.815 | 0 |
| 1616853 | HLA-A and B and C (class I) IgG donor specific [Identifier] in Serum or Plasma | LOINC | TRUE |  | 0.814 | 0 |
| 3033295 | Lupus anticoagulant neutralization dilute phospholipid actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.813 | 0 |
| 36031232 | HLA-B [Type] in Donor | LOINC | TRUE |  | 0.809 | 0 |
| 3039189 | Lupus anticoagulant neutralization dilute phospholipid [Time] in Platelet poor plasma | LOINC | TRUE |  | 0.809 | 28,000 |
| 40762648 | HLA IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.808 | 0 |
| 3024471 | HLA-A [Type] | LOINC | TRUE |  | 0.807 | 34,740 |
| 3029285 | HLA Ab [Type] in Serum | LOINC | TRUE |  | 0.802 | 9,140 |
| 3027627 | Lupus anticoagulant neutralization high phospholipid [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.794 | 2,440 |
| 3047091 | Lupus anticoagulant neutralization buffer [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.794 | 0 |
| 3013968 | Basement membrane Ab [Presence] in Serum | LOINC | TRUE |  | 0.790 | 0 |
| 648009 | HLA Ab [Measurement] in Serum | LOINC | FALSE |  | 0.789 | 0 |
| 40760410 | HLA-B [Type] by High resolution | LOINC | TRUE |  | 0.785 | 4,580 |
| 40758907 | Lupus anticoagulant neutralization high phospholipid.factor substitution [Time] in Platelet poor plasma by Coagulation assay --immediately after 1:2 addition of platelet lysate | LOINC | TRUE |  | 0.785 | 0 |
| 3046082 | Antithrombin Ag [Presence] in Platelet poor plasma by Immunoassay | LOINC | TRUE |  | 0.785 | 1,190 |
| 3006143 | HLA-A+B+Bw [Type] | LOINC | TRUE |  | 0.784 | 0 |
| 3038478 | HLA-A+B+Bw+DR [Type] | LOINC | TRUE |  | 0.781 | 0 |
| 3049406 | HLA-B*51 [Type] in Leukocytes | LOINC | TRUE |  | 0.781 | 0 |
| 3044051 | Lupus anticoagulant neutralization high phospholipid.factor substitution [Time] in Platelet poor plasma by Coagulation assay --immediately after 1:2 addition of normal plasma | LOINC | TRUE |  | 0.776 | 0 |
| 44816911 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.775 | 0 |
| 4289228 | Dilute Russell viper venom time | SNOMED | TRUE |  | 0.774 | 1,406,830 |
| 40758906 | Lupus anticoagulant neutralization high phospholipid.factor substitution [Time] in Platelet poor plasma by Coagulation assay --immediately after 1:2 addition of saline | LOINC | TRUE |  | 0.774 | 0 |
| 46235717 | Delta dRVVT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.772 | 0 |
| 1091158 | Fungal susceptibility panel - Isolate by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.769 | 0 |
| 44816903 | t(4;11)(q21.3;q23)(AFF1,MLL) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.769 | 0 |
| 44810401 | Lupus anticoagulant positive | SNOMED | TRUE |  | 0.766 | 0 |
| 3030687 | Bacterial susceptibility panel by Minimum inhibitory concentration (MIC) | LOINC | TRUE |  | 0.765 | 22,150 |
| 3049001 | Basement membrane zone Ab [Presence] in Serum | LOINC | TRUE |  | 0.763 | 0 |
| 44816905 | t(9;12)(q34.1;p13)(ABL1,ETV6) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.761 | 0 |
| 42529040 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.752 | 0 |
| 44816908 | t(9;22)(q34.1;q11)(ABL1,BCR) e19a2 fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.752 | 0 |
| 3053306 | t(12;21)(p13;q22.3)(ETV6,RUNX1) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.747 | 0 |
| 3051038 | Chromosome [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.743 | 20,870 |
| 44816910 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.742 | 0 |
| 3037009 | MLL gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.742 | 0 |
| 36659662 | Chromosome rearrangement [Identifier] in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.740 | 0 |
| 1176291 | B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.740 | 0 |
| 4059318 | Microbial identification and susceptibility test | SNOMED | TRUE |  | 0.738 | 0 |
| 1092060 | Bacterial resistance panel | LOINC | TRUE |  | 0.738 | 0 |
| 3011893 | Reptilase time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.736 | 0 |
| 3001270 | Basement membrane Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.733 | 0 |
| 4032801 | Antimicrobial susceptibility test | SNOMED | TRUE |  | 0.731 | 104,640 |
| 4306273 | Dilute Russell viper venom ratio measurement | SNOMED | TRUE |  | 0.731 | 0 |
| 44806458 | Leukaemia/lymphoma cell marker test | SNOMED | TRUE |  | 0.730 | 0 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.728 | 0 |
| 1175938 | Lymphocyte subset and B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.725 | 0 |
| 1001826 | Large B-cell lymphoma classification panel - Tissue | LOINC | TRUE |  | 0.724 | 0 |
| 3043485 | Basement membrane IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.721 | 0 |
| 3000452 | Basement membrane IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.721 | 0 |
| 3966204 | Leukemia and lymphoma immunophenotyping in Specimen Document by Flow cytometry (FC) | LOINC | TRUE |  | 0.721 | 0 |
| 3015042 | Viral susceptibility panel | LOINC | TRUE |  | 0.720 | 0 |
| 3031939 | Bacterial susceptibility panel by Gradient strip | LOINC | TRUE |  | 0.718 | 0 |
| 3022634 | Basement membrane IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.717 | 0 |
| 40757357 | Lymphoma panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.716 | 66,260 |
| 40771493 | Specimen condition [Interpretation] of Urine Narrative | LOINC | TRUE |  | 0.715 | 0 |
| 40757360 | Lymphoma - T-cell screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.714 | 0 |
| 3045592 | Acute leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.713 | 1,250 |
| 36303629 | Bacterial susceptibility panel - Isolate by Minimum lethal concentration (MLC) | LOINC | TRUE |  | 0.712 | 0 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 0.711 | 3,040 |
| 40761508 | Leukocyte morphology panel - Blood | LOINC | TRUE |  | 0.707 | 0 |
| 3050452 | Leukogram panel - Blood | LOINC | TRUE |  | 0.706 | 0 |
| 40757358 | Lymphoma - acute screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.704 | 0 |
| 3002044 | Basement membrane Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.702 | 2,230 |
| 3047142 | Chronic leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.693 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.693 | 2,250 |
| 3010888 | Basement membrane IgA Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.692 | 0 |
| 3011222 | Basement membrane IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.690 | 2,160 |
| 3008561 | Activated protein C resistance [Time Ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.688 | 29,200 |
| 3043901 | Basement membrane zone IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.688 | 0 |
| 3019174 | dRVVT (LA screen) | LOINC | TRUE | s | 0.688 | 330,650 |
| 40757359 | Lymphoma - CLL screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.687 | 2,190 |
| 3035969 | Recalcification time in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.686 | 1,840 |
| 3046312 | Clarity of Specimen | LOINC | TRUE |  | 0.685 | 4,140,490 |
| 3023055 | Clot Lysis [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | min | 0.681 | 25,530 |
| 3030243 | Pathologist interpretation of Specimen tests | LOINC | TRUE |  | 0.675 | 80,820 |
| 40769406 | Specimen type | LOINC | TRUE |  | 0.673 | 2,876,440 |
| 3039363 | dRVVT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.664 | 0 |
| 3005080 | Thrombin time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.664 | 1,570 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.662 | 3,020 |
| 37021329 | Specimen condition [Type] | LOINC | TRUE |  | 0.662 | 9,000 |
| 3003891 | Specimen preparation [Type] | LOINC | TRUE |  | 0.661 | 92,200 |
| 4021679 | Consistency of specimen | SNOMED | TRUE |  | 0.658 | 0 |
| 3046572 | Appearance of Specimen | LOINC | TRUE |  | 0.657 | 208,260 |
| 40765106 | Diagnostic impression [Interpretation] in Specimen Narrative | LOINC | TRUE |  | 0.654 | 115,300 |
| 1091858 | Prothrombin time (PT) factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE |  | 0.654 | 0 |
| 44817246 | Macroscopic observation [Interpretation] in Specimen Narrative | LOINC | TRUE |  | 0.645 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2132 | ab-laaj-he |  |  | 951 | 548 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood | Antibiotic sensitivity | Microbial susceptibility panel |
| 2133 | b-bas | % | % | 15327 | 10586 | 59% | name+unit+values | 0 | [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.9, 1, 1] | AF[0,1] AM[0,1] | H[1509] |  |  |  | Blood |  | Basophils/100 leukocytes in Blood |
| 2134 | b-bas | e9/l | e9/l | 10542 | 1961 | 41% | name+unit+values | 0 | [0.01, 0.01, 0.02, 0.02, 0.03, 0.03, 0.04, 0.05, 0.06] | AF[0,0.2] AM[0,0.2] MF[0,0.2] | N[9907];A[19];H[46] |  |  |  | Blood |  | Basophils [#/volume] in Blood |
| 2135 | b-basof | e9/l | e9/l | 25863 | 10127 | 100% | name+unit+values | 0 | [0.02, 0.03, 0.03, 0.04, 0.04, 0.05, 0.06, 0.07, 0.08] | AF[0,0.1] AM[0,0.1] MF[0,0.1] | A[1042] |  |  |  | Blood |  | Basophils [#/volume] in Blood |
| 2136 | b-hla-bw |  |  | 611 | 603 | 93% | name | 100 |  |  | N[117] |  |  |  | Blood |  | HLA-B [Type] in Blood |
| 2137 | basof | % | % | 18762 | 13271 | 100% | name+unit+values | 0 | [0.2, 0.2, 0.3, 0.4, 0.5, 0.5, 0.6, 0.8, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[7];H[1524] |  |  |  |  |  | Basophils/100 leukocytes in Blood |
| 2138 | bla | % | % | 4769 | 1742 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0] AM[,0] MF[,0] | N[6];A[390] |  |  |  |  |  | Blasts/100 leukocytes in Blood |
| 2139 | blasti | % | % | 1162 | 349 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | A[66] |  |  |  |  |  | Blasts/100 leukocytes in Blood |
| 2140 | bm-blamark |  |  | 998 | 786 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Leukemia/lymphoma immunophenotyping panel - Bone marrow |
| 2141 | bm-blapcr |  |  | 753 | 227 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Leukemia translocation [Identifier] in Bone marrow by Molecular genetics method |
| 2142 | cladosp.he |  |  | 680 | 650 | 89% | name | 93.82 |  | AF[,0.35] AM[,0.35] | N[12];A[14] | BELOW 94% |  |  |  |  | Cladosporium herbarum IgE Ab [Units/volume] in Serum |
| 2143 | gamma | g/l | g/l | 1629 | 743 | 100% | name+unit+values | 0 | [4.3, 6.1, 7.2, 8.2, 9.4, 10.9, 12.7, 15.3, 21.9] |  | A[222] |  |  |  |  |  | Gamma globulin [Mass/volume] in Serum or Plasma |
| 2144 | l-bas | % | % | 9123 | 2482 | 99% | name+unit+values | 0 | [0.1, 0.2, 0.3, 0.4, 0.4, 0.5, 0.6, 0.7, 0.9] | AF[0,1] AM[0,1] MF[0,1] | N[5789];A[520] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 2145 | l-baso-m | % | % | 6826 | 2076 | 90% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 1, 2] | AF[,1] AM[,1] MF[,1] MM[,1] | N[26];A[1342] |  |  |  | Leukocyte | Supine (lying down) | Basophils/100 leukocytes in Blood by Manual count |
| 2146 | l-baso-m |  |  | 765 | 352 | 10% | name+values | 47.06 | [0, 0, 0, 0, 0, 1, 1, 1, 2] | AF[0,1] AM[,1] MF[,1] | N[71];A[115] |  |  |  | Leukocyte | Supine (lying down) | Basophils/100 leukocytes in Blood by Manual count |
| 2147 | l-basof | % | % | 105413 | 22698 | 100% | name+unit+values | 0 | [0, 0, 1, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | A[5933] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood |
| 2148 | l-bla | % | % | 10971 | 3261 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0] AM[,0] MF[,0] | A[899] |  |  |  | Leukocyte |  | Blasts/100 leukocytes in Blood |
| 2149 | l-blast | % | % | 5234 | 1673 | 89% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 2] | AF[0,0] AM[0,0] MF[,0] MM[,0] | N[140];A[942];H[200];HH[21] |  |  |  | Leukocyte |  | Blasts/100 leukocytes in Blood |
| 2150 | l-blast |  |  | 670 | 360 | 11% | name+values | 75.67 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,0] AM[,0] | N[542];A[17] |  |  |  | Leukocyte |  | Blasts/100 leukocytes in Blood |
| 2151 | l-blast-m | % | % | 1522 | 513 | 68% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 1.5, 6] | AF[,0] AM[,0] MF[,0] | N[15];A[586] |  |  |  | Leukocyte | Supine (lying down) | Blasts/100 leukocytes in Blood by Manual count |
| 2152 | l-blast-m |  |  | 711 | 324 | 32% | name+values | 48.8 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0] AM[,0] MF[,0] | N[80];A[64] |  |  |  | Leukocyte | Supine (lying down) | Blasts/100 leukocytes in Blood by Manual count |
| 2153 | ln-blamark |  |  | 545 | 453 | 100% | name | 100 |  |  |  |  |  |  | Lymph node |  | Leukemia/lymphoma immunophenotyping panel - Lymph node |
| 2154 | nlaatu |  |  | 36739 | 9338 | 100% | name | 100 |  |  |  |  |  |  |  |  | Specimen quality [Interpretation] |
| 2155 | p-alat. | u/l | u/l | 896 | 626 | 99% | name+unit+values | 0 | [12, 15, 18, 20, 22, 25, 29, 36, 47] |  | A[125] |  |  |  | Plasma |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 2156 | p-la1 | s | s | 1064 | 917 | 94% | name+unit+values | 0 | [30, 32, 33, 35, 36, 38, 40, 45, 55] |  | N[9] |  |  |  | Plasma |  | Russell viper venom time [Time] in Platelet poor plasma by Coagulation assay |
| 2157 | p-la1/la2 |  |  | 1903 | 1514 | 100% | name+values | 73.46 | [1.11, 1.17, 1.22, 1.27, 1.31, 1.35, 1.42, 1.52, 1.74] |  | N[33] |  |  |  | Plasma |  | Russell viper venom time.screen/Russell viper venom time.confirm [Ratio] in Platelet poor plasma by Coagulation assay |
| 2158 | p-la2 |  |  | 1421 | 1205 | 74% | name | 99.44 |  |  | N[31] |  |  |  | Plasma |  | Russell viper venom time.confirm [Time] in Platelet poor plasma by Coagulation assay |
| 2159 | p-laaptva |  |  | 508 | 425 | 100% | name | 100 |  |  |  | POS 7%, NEG 13% |  |  | Plasma |  | Lupus anticoagulant [Presence] in Platelet poor plasma by APTT |
| 2160 | p-lam/m |  |  | 1897 | 1510 | 100% | name+values | 95.99 | [1.02, 1.07, 1.11, 1.14, 1.16, 1.19, 1.21, 1.24, 1.28] |  | N[33] |  |  |  | Plasma |  | Lupus anticoagulant mixing [Ratio] in Platelet poor plasma by Coagulation assay |
| 2161 | p-psasäde | ug/l | ug/l | 1491 | 327 | 63% | name+unit+values | 0 | [0.08, 0.11, 0.16, 0.23, 0.31, 0.4, 0.57, 0.88, 1.73] |  | A[27] |  |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 2162 | p-psasäde |  |  | 876 | 207 | 37% | name | 100 |  |  |  | BELOW 99% |  |  | Plasma |  | Prostate specific Ag [Mass/volume] in Serum or Plasma |
| 2163 | pt-ttlaite |  |  | 589 | 130 | 100% | name | 100 |  |  | N[208] |  |  |  | Patient |  |  |
| 2164 | s-caspähe | u/ml | u/ml | 972 | 892 | 90% | name+unit+values | 0 | [0, 0, 0, 0, 0.01, 0.01, 0.04, 0.12, 1.29] |  | N[590];A[60];H[85] |  |  |  | Serum |  | Cashew nut IgE Ab [Units/volume] in Serum |
| 2165 | s-gamma | g/l | g/l | 33588 | 14956 | 100% | name+unit+values | 0 | [4.6, 6.3, 7.5, 8.5, 9.5, 10.4, 11.7, 13.5, 17.2] | AF[7.5,15.1] AM[7.5,15.1] MF[7.5,15.1] | N[8817];A[6595];L[5147];H[2586] |  |  |  | Serum |  | Gamma globulin [Mass/volume] in Serum or Plasma |
| 2166 | s-gliadie | u/ml | u/ml | 579 | 538 | 83% | name+unit+values | 0.35 | [0, 0, 0, 0, 0.01, 0.01, 0.02, 0.07, 0.26] |  | N[287];A[18];H[29] |  |  |  | Serum |  | Gliadin IgE Ab [Units/volume] in Serum |
| 2167 | s-hladsa |  |  | 913 | 480 | 100% | name | 100 |  |  | N[342] |  |  |  | Serum |  | HLA donor specific Ab [Presence] in Serum |
| 2168 | s-parapäe | u/ml | u/ml | 908 | 836 | 96% | name+unit+values | 0 | [0, 0, 0, 0, 0.01, 0.01, 0.02, 0.05, 0.28] |  | N[619];A[24];H[54] |  |  |  | Serum |  | Brazil nut IgE Ab [Units/volume] in Serum |
| 2169 | s-sakspäe | u/ml | u/ml | 961 | 889 | 91% | name+unit+values | 0 | [0, 0, 0, 0.01, 0.01, 0.02, 0.06, 0.19, 1.39] |  | N[574];A[56];H[93] |  |  |  | Serum |  | Walnut IgE Ab [Units/volume] in Serum |
| 2170 | s-tygl-va | u/ml | u/ml | 1189 | 437 | 11% | name+unit+values | 0.42 | [6.6, 8.5, 20, 24.7, 31.2, 42.3, 68.4, 143, 548] | AF[,40] AM[,40] | N[64];A[389];H[83] |  |  |  | Serum |  | Thyroglobulin Ab [Units/volume] in Serum or Plasma |
| 2171 | s-tygl-va |  |  | 9327 | 1434 | 89% | name | 99.67 |  | AF[,40] AM[,40] | N[2651];A[17] | NEG 1%, BELOW 97% |  |  | Serum |  | Thyroglobulin Ab [Units/volume] in Serum or Plasma |
| 2172 | ts-basave |  |  | 591 | 527 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Basement membrane [Presence] in Tissue |
| 2173 | yliannos |  |  | 1059 | 212 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |

