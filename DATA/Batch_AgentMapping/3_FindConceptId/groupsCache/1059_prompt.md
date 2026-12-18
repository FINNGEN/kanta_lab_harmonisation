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
Here is group 1059.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010189 | Epithelial cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 1.000 | 71,435,870 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 667,050 |
| 3030793 | Esophageal manometry study | LOINC | TRUE |  | 1.000 | 0 |
| 3026725 | Estradiol (E2) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 50,210 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.981 | 0 |
| 3009220 | Epithelial cells.squamous [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.974 | 4,177,890 |
| 3001008 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.950 | 11,910,750 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.934 | 0 |
| 3043366 | Epithelial cells [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.928 | 463,900 |
| 3025285 | Estradiol (E2) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.928 | 2,822,510 |
| 3015023 | Epithelial cells.renal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.925 | 3,211,370 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.925 | 9,380 |
| 3042062 | Epithelial cells.non-squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.924 | 4,094,730 |
| 42529214 | Estradiol (E2) [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.923 | 0 |
| 42868681 | Estrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.922 | 0 |
| 3030306 | Epithelial cells.non-squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.921 | 33,740 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.919 | 211,150 |
| 647628 | Cannabinoids synthetic [Presence] in Urine | LOINC | FALSE |  | 0.917 | 0 |
| 40758605 | Estradiol (E2) [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | pmol/L | 0.917 | 0 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.915 | 139,050 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.915 | 79,800 |
| 3029879 | Epithelial cells.squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.915 | 208,750 |
| 43534046 | Estradiol (E2) [Moles/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | pmol/L | 0.912 | 0 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 0.909 | 1,972,810 |
| 3011760 | Epithelial cells.extrarenal [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.906 | 50,240 |
| 1092204 | Epithelial cells.squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.905 | 0 |
| 1092420 | Epithelial cells.non-squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.905 | 0 |
| 3014339 | Estrone (E1) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.905 | 0 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.897 | 0 |
| 21491980 | Prolactin monomeric/Prolactin in Serum or Plasma | LOINC | TRUE | % | 0.893 | 0 |
| 4049641 | Esophageal manometry | SNOMED | TRUE |  | 0.892 | 28,870 |
| 3020322 | Bladder cells [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.891 | 0 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.891 | 59,780 |
| 3004820 | Estradiol (E2) Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.884 | 22,650 |
| 3012631 | Estriol (E3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.878 | 0 |
| 3044606 | Estradiol (E2) [Moles/volume] in Urine | LOINC | TRUE | pmol/L | 0.878 | 0 |
| 3043863 | Epithelial casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.876 | 0 |
| 3031309 | Prolactin monomeric/Prolactin.total in Serum or Plasma | LOINC | TRUE | % | 0.873 | 3,590 |
| 1092089 | Epithelial cells.squamous [Presence] in Urine | LOINC | TRUE |  | 0.873 | 0 |
| 42529228 | Prolactin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*-3.[iU]/L | 0.871 | 0 |
| 44816844 | Macroprolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.871 | 0 |
| 3020297 | Epithelial cells.renal [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.870 | 71,820 |
| 3046731 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.869 | 154,750 |
| 1092007 | Epithelial cells.non-squamous [Presence] in Urine | LOINC | TRUE |  | 0.867 | 0 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.864 | 1,509,540 |
| 3028300 | Cannabinoids [Presence] in Urine | LOINC | TRUE |  | 0.863 | 647,870 |
| 1091537 | Epithelial cells.squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.859 | 0 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.858 | 62,320 |
| 3041412 | Epithelial cells.non-squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.856 | 186,910 |
| 3029162 | Epithelial cells.squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.854 | 6,848,910 |
| 1091041 | Epithelial cells.non-squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.853 | 0 |
| 3035336 | Opiates [Presence] in Unknown substance | LOINC | TRUE |  | 0.852 | 0 |
| 37169326 | Monomeric prolactin arbitrary concentration in serum | SNOMED | TRUE |  | 0.850 | 0 |
| 3047166 | Epithelial cells [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.844 | 162,840 |
| 40769760 | Cannabinoids synthetic [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.842 | 17,350 |
| 3026895 | Opiates [Presence] in Stool | LOINC | TRUE |  | 0.838 | 0 |
| 3001858 | Opiates [Presence] in Meconium | LOINC | TRUE |  | 0.838 | 5,960 |
| 647537 | Epithelial cells [Measurement] in Urine sediment | LOINC | FALSE |  | 0.833 | 0 |
| 40758301 | Cytoplasmic Ab pattern [Interpretation] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.828 | 2,940 |
| 43533965 | Cannabinoids synthetic [Presence] in Blood | LOINC | TRUE |  | 0.825 | 0 |
| 43533967 | UR-144 (synthetic cannabinoid) [Presence] in Blood | LOINC | TRUE |  | 0.822 | 0 |
| 4091138 | Speech audiometry | SNOMED | TRUE |  | 0.820 | 239,540 |
| 43055010 | Cannabinoids synthetic [Presence] in Specimen by Screen method | LOINC | TRUE |  | 0.820 | 14,150 |
| 3040934 | Opiates [Presence] in Hair | LOINC | TRUE |  | 0.819 | 0 |
| 646786 | Synthetic opioids [Presence] in Urine | LOINC | FALSE |  | 0.814 | 0 |
| 3024536 | Nuclear Ab pattern [Interpretation] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.810 | 986,800 |
| 3021022 | Opiates [Presence] in Gastric fluid | LOINC | TRUE |  | 0.810 | 0 |
| 645600 | Synthetic fentanyl analogs [Presence] in Urine | LOINC | FALSE |  | 0.806 | 0 |
| 3019395 | Neutrophil cytoplasmic Ab pattern [Interpretation] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.804 | 20,000 |
| 3006932 | Cannabinoids [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.801 | 20,704,000 |
| 40766292 | Basement membrane Ab pattern [Interpretation] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.798 | 0 |
| 3028064 | Tetrahydrocannabinol [Presence] in Urine | LOINC | TRUE |  | 0.797 | 1,599,510 |
| 3035428 | Opiates [Presence] in Vitreous fluid | LOINC | TRUE |  | 0.796 | 0 |
| 3023562 | Opiates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.792 | 1,023,680 |
| 40766293 | Neutrophil cytoplasmic Ab pattern [Interpretation] in Body fluid by Immunofluorescence | LOINC | TRUE |  | 0.792 | 0 |
| 3050143 | Nuclear Ab pattern [Interpretation] in Serum by Immunofluorescence Narrative | LOINC | TRUE |  | 0.787 | 29,540 |
| 3028045 | Nuclear Ab pattern [Interpretation] in Body fluid by Immunofluorescence | LOINC | TRUE |  | 0.781 | 82,710 |
| 3049503 | Neutrophil cytoplasmic Ab pattern [Interpretation] in Serum by Immunofluorescence Narrative | LOINC | TRUE |  | 0.779 | 1,400 |
| 36305393 | Pure tone threshold audiometry panel | LOINC | TRUE |  | 0.771 | 0 |
| 40766296 | Nuclear Ab pattern [Interpretation] in Pleural fluid by Immunofluorescence | LOINC | TRUE |  | 0.770 | 0 |
| 40761559 | Mitochondria Ab pattern [Interpretation] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.770 | 0 |
| 1617160 | Diagnostic audiology results panel | LOINC | TRUE |  | 0.751 | 0 |
| 3002083 | Esophagoscopy study | LOINC | TRUE |  | 0.745 | 0 |
| 40487877 | 24 hour esophageal pH study | SNOMED | TRUE |  | 0.728 | 0 |
| 1761861 | Pure tone bone conduction threshold audiometry panel | LOINC | TRUE |  | 0.723 | 0 |
| 4071702 | Audiometric test | SNOMED | TRUE |  | 0.721 | 511,750 |
| 4202350 | Basic comprehensive audiometry testing | SNOMED | TRUE |  | 0.714 | 0 |
| 1616467 | Auditory brainstem response panel | LOINC | TRUE |  | 0.709 | 0 |
| 3050392 | Hearing loss newborn screening interpretation | LOINC | TRUE |  | 0.709 | 0 |
| 40763629 | HC gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.700 | 7,310 |
| 646344 | Bone marrow failure multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.696 | 0 |
| 4079440 | Speech audiometry using adult wordlists | SNOMED | TRUE |  | 0.689 | 0 |
| 3050943 | Newborn hearing screening panel | LOINC | TRUE |  | 0.684 | 0 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.679 | 9,850 |
| 3035542 | Esophagoscopy Study observation | LOINC | TRUE |  | 0.673 | 0 |
| 1260049 | CD34 recipient derived/CD34 cells in Bone marrow by Molecular genetics method --post stem cell transplant | LOINC | TRUE | % | 0.673 | 0 |
| 4081506 | Ascending/descending threshold audiometry | SNOMED | TRUE |  | 0.669 | 0 |
| 1259483 | Plasma cell myeloma multigene analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.668 | 0 |
| 40757578 | FLT3 gene targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.668 | 1,840 |
| 44816911 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.665 | 0 |
| 44816903 | t(4;11)(q21.3;q23)(AFF1,MLL) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.665 | 0 |
| 44786879 | Disease category [Interpretation] in Bone marrow | LOINC | TRUE |  | 0.664 | 1,290 |
| 4321858 | Esophagus acid reflux test with intraluminal pH electrode | SNOMED | TRUE |  | 0.664 | 6,930 |
| 4091134 | Pure tone audiometry | SNOMED | TRUE |  | 0.663 | 459,010 |
| 1091264 | Cells.recipient derived/cells in Bone marrow by Molecular genetics method --post stem cell transplant | LOINC | TRUE | % | 0.660 | 0 |
| 4090979 | Hematology test | SNOMED | TRUE |  | 0.659 | 1,692,360 |
| 4091136 | Performance test of hearing | SNOMED | TRUE |  | 0.659 | 0 |
| 4141733 | Hematology procedure | SNOMED | TRUE |  | 0.653 | 964,210 |
| 40481776 | Measurement of beta 2 microglobulin in cerebrospinal fluid specimen | SNOMED | TRUE |  | 0.649 | 0 |
| 4131365 | Hematology battery test | SNOMED | TRUE |  | 0.639 | 0 |
| 4222478 | Measurement of protein in cerebrospinal fluid specimen | SNOMED | TRUE |  | 0.638 | 104,900 |
| 4105236 | Special audiometric function test | SNOMED | TRUE |  | 0.635 | 0 |
| 4091876 | Rudmose audiometry | SNOMED | TRUE |  | 0.634 | 0 |
| 37397797 | Haematology test | SNOMED | TRUE |  | 0.631 | 0 |
| 37017257 | Anorectal manometry | SNOMED | TRUE |  | 0.631 | 177,520 |
| 3036957 | EGD Study | LOINC | TRUE |  | 0.629 | 0 |
| 4098203 | Cerebrospinal fluid microscopy | SNOMED | TRUE |  | 0.627 | 0 |
| 36305125 | Microbiology CNAMTS panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.627 | 0 |
| 4098503 | Cerebrospinal fluid culture | SNOMED | TRUE |  | 0.623 | 2,180 |
| 3029876 | CD16B cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.622 | 0 |
| 3030186 | CD42 cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.622 | 0 |
| 40482474 | Finding related to cerebrospinal fluid | SNOMED | TRUE |  | 0.621 | 0 |
| 3030485 | CD42b cells/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.621 | 0 |
| 3025428 | Microscopic observation [Identifier] in Cerebral spinal fluid | LOINC | TRUE |  | 0.619 | 0 |
| 1175857 | Donor blood study | LOINC | TRUE |  | 0.612 | 0 |
| 21490514 | Intraluminal [Pressure] Esophagus | LOINC | TRUE |  | 0.611 | 0 |
| 4152369 | Hematology interpretation | SNOMED | TRUE |  | 0.606 | 0 |
| 40762529 | Hematologist review of results | LOINC | TRUE |  | 0.604 | 47,820 |
| 36031203 | Mononuclear cells [#] in Blood product unit | LOINC | TRUE | 10*9 | 0.600 | 0 |
| 1389570 | Hematology (genetic thrombosis), genomic sequence analysis of 12 genes, blood, buccal swab, or amniotic fluid | CPT4 | TRUE |  | 0.599 | 0 |
| 1761511 | Lymphocytes/cells in Blood mononuclear cells by Immunoassay | LOINC | TRUE |  | 0.598 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.597 | 0 |
| 1389562 | Hematology (autosomal dominant congenital thrombocytopenia), genomic sequence analysis of 14 genes, blood, buccal swab, or amniotic fluid | CPT4 | TRUE |  | 0.593 | 0 |
| 1389569 | Hematology (inherited thrombocytopenia), genomic sequence analysis of 23 genes, blood, buccal swab, or amniotic fluid | CPT4 | TRUE |  | 0.592 | 0 |
| 3045112 | BCL2 cells/cells in Specimen | LOINC | TRUE | % | 0.584 | 0 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.579 | 28,650 |
| 36305266 | Plasma cells monotypic population [Identifier] in Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.572 | 0 |
| 43534083 | Drug induced neutrophil Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.569 | 0 |
| 46236881 | CD42b cells/cells in Specimen | LOINC | TRUE | % | 0.568 | 0 |
| 43533998 | CD158b cells/cells in Specimen | LOINC | TRUE | % | 0.567 | 0 |
| 1002183 | Plasma cells monotypic population [Identifier] in Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.567 | 0 |
| 3029733 | CD138 cells/cells in Specimen | LOINC | TRUE | % | 0.563 | 9,340 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2666 | -ifkuvio |  |  | 330 | 261 | 100% | name | 100 |  |  |  |  |  |  |  |  | Immunofluorescence pattern [Interpretation] |
| 2667 | bm-molbiot |  |  | 116 | 44 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Molecular genetics study [Interpretation] in Bone marrow |
| 2668 | erisopimus |  |  | 286 | 267 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2669 | li-bio |  |  | 199 | 188 | 100% | name | 100 |  |  | N[39] |  |  |  | Cerebrospinal fluid |  | Biobank specimen in Cerebral spinal fluid |
| 2670 | oma-audio |  |  | 157 | 142 | 100% | name | 100 |  |  |  |  |  |  |  |  | Audiometry [Interpretation] |
| 2671 | opi |  |  | 135 | 53 | 100% | name | 100 |  |  |  |  |  |  |  |  | Opiates [Presence] |
| 2672 | p-pbmcbio |  |  | 448 | 445 | 100% | name | 100 |  |  | N[367] |  |  |  | Plasma |  | Peripheral blood mononuclear cells biobank specimen in Plasma |
| 2673 | pt-esopais |  |  | 157 | 155 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Esophageal manometry study |
| 2674 | pt-esozmot |  |  | 499 | 487 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Esophageal motility and impedance study |
| 2675 | pt-hembio |  |  | 138 | 111 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Hematology biobank study |
| 2676 | puheaudio |  |  | 156 | 154 | 100% | name | 100 |  |  |  |  |  |  |  |  | Speech audiometry panel |
| 2677 | s-estdio | nmol/l | nmol/l | 344 | 302 | 70% | name+unit+values | 0 | [0.08, 0.09, 0.12, 0.15, 0.18, 0.21, 0.3, 0.44, 0.63] | AM[,0.13] | N[15];A[16];H[22] |  |  |  | Serum |  | Estradiol (E2) [Moles/volume] in Serum or Plasma |
| 2678 | s-estdio |  |  | 146 | 143 | 30% | name+values | 43.84 | [0.1, 0.11, 0.13, 0.15, 0.17, 0.19, 0.24, 0.31, 0.5] |  |  | BELOW 41% |  |  | Serum |  | Estradiol (E2) [Moles/volume] in Serum or Plasma |
| 2679 | s-estdiol | nmol/l | nmol/l | 720 | 375 | 71% | name+unit+values | 0.97 | [0.013, 0.021, 0.04, 0.07, 0.09, 0.116, 0.15, 0.2, 0.37] |  | N[358] |  |  |  | Serum |  | Estradiol (E2) [Moles/volume] in Serum or Plasma |
| 2680 | s-estdiol |  |  | 297 | 193 | 29% | name | 87.21 |  |  | N[156] | ABOVE 2%, BELOW 81% |  |  | Serum |  | Estradiol (E2) [Moles/volume] in Serum or Plasma |
| 2681 | s-prlbio | mu/l | mu/l | 2635 | 1850 | 94% | name+unit+values | 0 | [126, 173, 214, 264, 328, 422, 544, 727, 1284] |  | N[617] |  |  |  | Serum |  | Prolactin.monomeric [Units/volume] in Serum or Plasma |
| 2682 | s-prlbio |  |  | 119 | 113 | 4% | name+values | 26.89 | [113, 142, 195, 248, 306, 397, 526, 694, 996] |  | N[7] |  |  |  | Serum |  | Prolactin.monomeric [Units/volume] in Serum or Plasma |
| 2683 | u-epi | e6/l | e6/l | 8723 | 2678 | 98% | name+unit+values | 0 | [0.2, 0.8, 1, 1.7, 2.2, 3.4, 5, 8.8, 18.4] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] |  |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 2684 | u-epi |  |  | 199 | 183 | 2% | name | 100 |  | AF[0,10] |  |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 2685 | u-epilevy | e6/l | e6/l | 15950 | 8480 | 98% | name+unit+values | 0 | [0, 0.1, 0.3, 0.6, 1, 1.4, 2.5, 4.8, 11.6] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | A[771];H[1052] |  |  |  | Urine |  | Epithelial cells.squamous [#/volume] in Urine |
| 2686 | u-epilevy |  |  | 248 | 233 | 2% | name | 100 |  | AF[0,10] | A[9];H[8] | ABOVE 7% |  |  | Urine |  | Epithelial cells.squamous [#/volume] in Urine |
| 2687 | u-epipien | e6/l | e6/l | 17739 | 9134 | 99% | name+unit+values | 0 | [0.1, 0.2, 0.4, 0.6, 0.9, 1.1, 1.7, 2.7, 5.2] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | A[3247];H[3945] |  |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 2688 | u-epipien |  |  | 240 | 226 | 1% | name | 100 |  |  |  |  |  |  | Urine |  | Epithelial cells.non-squamous [#/volume] in Urine |
| 2689 | u-epit | e6/l | e6/l | 189498 | 74467 | 94% | name+unit+values | 0.13 | [0.2, 1, 1, 1.8, 2, 3.1, 5, 8, 16.3] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[3511];A[19793];H[2070] |  |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 2690 | u-epit | u/field | u/field | 324 | 235 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 2, 4] |  | A[47] |  |  |  | Urine |  | Epithelial cells [#/area] in Urine sediment by Microscopy high power field |
| 2691 | u-epit |  |  | 10746 | 7848 | 5% | name | 100 |  | AF[0,10] AM[0,10] MF[,10] MM[0,10] | N[1072];A[112];H[18] | NEG <1%, ABOVE 1% |  |  | Urine |  | Epithelial cells [#/volume] in Urine |
| 2692 | u-spice-o |  |  | 263 | 52 | 100% | name | 100 |  |  | N[185] |  |  |  | Urine | Qualitative test (also semi-quantitative) | Synthetic cannabinoids [Presence] in Urine |

