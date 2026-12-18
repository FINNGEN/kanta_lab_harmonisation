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
Here is group 33.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3043723 | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 486,640 |
| 3043747 | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 489,520 |
| 3026725 | Estradiol (E2) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 50,210 |
| 3012920 | Ethanol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 8,811,250 |
| 3020191 | Ethanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 167,900 |
| 3008402 | Methanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3029080 | Hemoglobin [Entitic mass] in Reticulocytes | LOINC | TRUE | pg | 1.000 | 265,960 |
| 3010726 | Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 38,510 |
| 3035132 | Ketones [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 233,350 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 1.000 | 11,820,360 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 8,706,620 |
| 44816559 | Phosphatidylethanol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 15,780 |
| 3017324 | Toxicology panel - Blood | LOINC | TRUE |  | 1.000 | 4,180 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3046681 | Beta 2 globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.955 | 0 |
| 3035633 | Horse hair+Horse dander IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.955 | 8,200 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.947 | 1,470 |
| 40759577 | Horse dander IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.938 | 0 |
| 3000666 | Metamyelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.935 | 2,192,280 |
| 3040612 | Horse dander IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.931 | 0 |
| 3022101 | Horse epithelium IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.930 | 8,380 |
| 3025285 | Estradiol (E2) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.928 | 2,822,510 |
| 3010884 | Ethanol [Mass/volume] in Serum or Plasma by Gas chromatography | LOINC | TRUE | mg/L | 0.924 | 154,780 |
| 3018173 | Methanol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.924 | 15,100 |
| 42529214 | Estradiol (E2) [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.923 | 0 |
| 42868681 | Estrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.922 | 0 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.921 | 1,936,440 |
| 40758605 | Estradiol (E2) [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | pmol/L | 0.917 | 0 |
| 3030664 | Beta 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 12,710 |
| 3044821 | Beta 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.916 | 146,840 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.915 | 16,700 |
| 3035562 | Horse serum proteins IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.915 | 0 |
| 645949 | Ethanol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.914 | 0 |
| 43534046 | Estradiol (E2) [Moles/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | pmol/L | 0.912 | 0 |
| 42869451 | Hemoglobin [Entitic mass] in Reticulocytes by Automated count | LOINC | TRUE | pg | 0.911 | 182,920 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 23,396,520 |
| 3030947 | Beta 1 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.910 | 99,000 |
| 40757485 | Beta 2 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.908 | 6,790 |
| 40757484 | Beta 1 globulin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.907 | 1,400 |
| 647732 | Ketones [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.906 | 0 |
| 3014339 | Estrone (E1) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.905 | 0 |
| 3050201 | Ketones [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.902 | 0 |
| 3045129 | Metamyelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.901 | 227,620 |
| 1988587 | Horse hair+Horse dander IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.899 | 0 |
| 649456 | Horse IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.898 | 0 |
| 3011777 | Horse meat IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.897 | 0 |
| 3030972 | Beta 2 globulin/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.895 | 99,000 |
| 3014947 | Horse Fly IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.892 | 7,261,480 |
| 1988608 | Beta 2 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.890 | 0 |
| 3011419 | Ethanolamine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.889 | 30,200 |
| 1989002 | Beta 1 globulin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | g/L | 0.888 | 0 |
| 3036505 | Phosphoethanolamine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.886 | 0 |
| 3045286 | Beta globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.884 | 0 |
| 3004820 | Estradiol (E2) Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.884 | 22,650 |
| 3015953 | Ethanolamine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.883 | 21,600 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.881 | 3,680,570 |
| 3015322 | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.881 | 2,246,980 |
| 3026400 | Ethanol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.879 | 50,870 |
| 3046325 | Ketones [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.879 | 8,670 |
| 3012631 | Estriol (E3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.878 | 0 |
| 3044606 | Estradiol (E2) [Moles/volume] in Urine | LOINC | TRUE | pmol/L | 0.878 | 0 |
| 37168954 | Ethanol mass concentration in serum | SNOMED | TRUE |  | 0.877 | 0 |
| 646946 | Methanol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.877 | 0 |
| 3001626 | Ethanol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.875 | 19,090 |
| 3011454 | Metamyelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.873 | 12,060 |
| 3008938 | Methanol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.871 | 23,120 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.870 | 7,261,480 |
| 3001791 | Acetoacetate [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.865 | 1,740 |
| 44787071 | Metamyelocytes.neutrophilic/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.860 | 0 |
| 647477 | Ketones [Measurement] in Urine | LOINC | FALSE |  | 0.858 | 0 |
| 3022859 | Acetone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 169,680 |
| 3003556 | Acetoacetate [Presence] in Urine | LOINC | TRUE |  | 0.852 | 0 |
| 43533918 | Hemoglobin [Entitic substance] in Reticulocytes by Automated count | LOINC | TRUE | fmol | 0.849 | 81,850 |
| 3001888 | Ethyl acetate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.848 | 0 |
| 3009788 | Metamyelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.847 | 0 |
| 3016106 | Ethanol [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 26,390 |
| 3017085 | Methionine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.845 | 30,640 |
| 37168981 | Ethanol mass concentration in plasma | SNOMED | TRUE |  | 0.843 | 0 |
| 3017633 | Methanol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.842 | 8,430 |
| 3015616 | Isopropanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.840 | 0 |
| 40763806 | fentaNYL [Presence] in Specimen | LOINC | TRUE |  | 0.840 | 27,440 |
| 44816751 | Ethanol [Mass/volume] in Blood Estimated from serum or plasma level | LOINC | TRUE | mg/L | 0.840 | 10,740 |
| 3043006 | Beta hydroxybutyrate [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.840 | 5,420 |
| 3029348 | Methyl ethyl ketone [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.839 | 0 |
| 3024394 | Myelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.838 | 754,790 |
| 3014230 | Methadone [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.836 | 0 |
| 3019518 | Acetone [Presence] in Urine | LOINC | TRUE |  | 0.833 | 39,870 |
| 648732 | Reticulocyte - RBC Hemoglobin [Entitic mass difference] in Blood | LOINC | FALSE |  | 0.832 | 0 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.831 | 0 |
| 3032459 | Ketones [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.831 | 3,753,420 |
| 46235199 | Phosphatidylethanol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.831 | 1,050 |
| 3011562 | Phosphoethanolamine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.830 | 6,980 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.830 | 0 |
| 3004176 | fentaNYL [Presence] in Urine | LOINC | TRUE |  | 0.828 | 357,830 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.824 | 207,270 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.822 | 0 |
| 645600 | Synthetic fentanyl analogs [Presence] in Urine | LOINC | FALSE |  | 0.822 | 0 |
| 3023858 | Phenylketones [Presence] in Urine | LOINC | TRUE |  | 0.822 | 0 |
| 3021077 | Phosphoethanolamine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.821 | 1,540 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.818 | 0 |
| 4030799 | Blood gases, capillary measurement | SNOMED | TRUE |  | 0.817 | 7,160 |
| 3964626 | Phosphatidylethanol panel - Blood | LOINC | TRUE |  | 0.816 | 0 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.816 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.815 | 1,655,540 |
| 3008477 | fentaNYL [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.814 | 11,300 |
| 3022035 | Basic metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.809 | 4,632,130 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.809 | 0 |
| 36304718 | Metabolic panel.dialysis patient - Serum or Plasma | LOINC | TRUE |  | 0.806 | 0 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 0.805 | 554,540 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.805 | 76,920 |
| 3007268 | Ketones [Moles/volume] in Serum or Plasma by Test strip | LOINC | TRUE | mmol/L | 0.804 | 17,930 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.803 | 871,840 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.803 | 136,230 |
| 3039047 | Heavy metals panel - Serum or Plasma | LOINC | TRUE |  | 0.803 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 1091592 | Copper panel - Serum or Plasma | LOINC | TRUE |  | 0.800 | 0 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.800 | 0 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.798 | 655,680 |
| 3027241 | Phosphoethanolamine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.795 | 0 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.795 | 0 |
| 3027995 | Electrolytes 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.795 | 23,910 |
| 3026023 | Comprehensive metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.793 | 2,101,220 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 40757364 | Metabolic panel.small animal - Serum or Plasma | LOINC | TRUE |  | 0.792 | 0 |
| 1469562 | Drug toxicology panel - Specimen | LOINC | TRUE |  | 0.791 | 0 |
| 3027677 | Phosphoethanolamine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.789 | 0 |
| 3006343 | Basic metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.789 | 20,170 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.787 | 0 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.786 | 0 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.781 | 48,240 |
| 40763817 | Norfentanyl [Presence] in Specimen | LOINC | TRUE |  | 0.781 | 0 |
| 40757457 | Phosphoethanolamine [Moles/volume] in DBS | LOINC | TRUE | umol/L | 0.781 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 40763839 | fentaNYL [Presence] in Gastric fluid | LOINC | TRUE |  | 0.778 | 0 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.776 | 2,080,280 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.774 | 0 |
| 3001574 | Phosphoethanolamine [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.774 | 0 |
| 3044584 | Phosphoethanolamine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.770 | 0 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.769 | 0 |
| 4195512 | Toxicology screening test | SNOMED | TRUE |  | 0.769 | 468,850 |
| 3043061 | Norfentanyl [Presence] in Urine | LOINC | TRUE |  | 0.767 | 72,300 |
| 1616374 | PLPEth [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.767 | 4,000 |
| 3000443 | Phosphoethanolamine [Mass/volume] in Amniotic fluid | LOINC | TRUE | mg/L | 0.767 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 40757363 | Metabolic panel.large animal - Serum or Plasma | LOINC | TRUE |  | 0.765 | 0 |
| 3025200 | Comprehensive metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.765 | 159,590 |
| 40762735 | fentaNYL [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.764 | 405,930 |
| 40484161 | Measurement of blood gases in venous cord blood | SNOMED | TRUE |  | 0.763 | 37,530 |
| 43533958 | fentaNYL [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.762 | 22,720 |
| 3018148 | Heavy metals panel - Blood | LOINC | TRUE |  | 0.762 | 1,430 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.762 | 5,934,010 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.761 | 0 |
| 3661627 | Serum metabolic panel | SNOMED | TRUE |  | 0.760 | 0 |
| 3025157 | SUFentanil [Presence] in Urine | LOINC | TRUE |  | 0.758 | 0 |
| 3004775 | Volume in Urine collected for unspecified duration | LOINC | TRUE | mL | 0.758 | 540,620 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.757 | 2,300,850 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.752 | 0 |
| 3014104 | Phosphoethanolamine [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.750 | 0 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.750 | 3,770 |
| 4103460 | Oxygen measurement, partial pressure, arterial | SNOMED | TRUE |  | 0.748 | 0 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.748 | 1,095,870 |
| 46234968 | Reticulocyte cellular hemoglobin distribution width [Entitic mass] in Blood by calculation | LOINC | TRUE | pg | 0.744 | 65,900 |
| 4013965 | Oxygen saturation measurement, arterial | SNOMED | TRUE |  | 0.744 | 1,221,960 |
| 40758544 | Oxygen saturation and therapy panel | LOINC | TRUE |  | 0.739 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3003338 | MCHC [Entitic Mass/volume] in Red Blood Cells | LOINC | TRUE | g/L | 0.719 | 412,003,450 |
| 3051314 | MCHC [Entitic Mass/volume] in Red Blood Cells from Cord blood | LOINC | TRUE | g/L | 0.714 | 1,350 |
| 46235811 | Reticulocyte corpuscular hemoglobin concentration mean [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.711 | 2,797,090 |
| 3016750 | Collection duration of Urine | LOINC | TRUE | h | 0.708 | 1,005,460 |
| 36305093 | Veterinary toxicology panel [Presence] - Specimen | LOINC | TRUE |  | 0.706 | 0 |
| 3015749 | Type of Urine collection method | LOINC | TRUE |  | 0.704 | 153,390 |
| 4253036 | Toxicology substance measurement | SNOMED | TRUE |  | 0.698 | 0 |
| 3041041 | Hemoglobin [Mass/volume] in Cord blood | LOINC | TRUE | g/L | 0.698 | 2,080 |
| 3027945 | Reticulocytes/Erythrocytes in Blood | LOINC | TRUE | % | 0.691 | 3,837,440 |
| 21492887 | Urine collection associated observations panel - 24 hour Urine | LOINC | TRUE |  | 0.689 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.688 | 0 |
| 3004752 | Heavy metals panel - Urine | LOINC | TRUE |  | 0.685 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 37175376 | Toxicology laboratory observable | SNOMED | TRUE |  | 0.684 | 0 |
| 36304971 | Veterinary toxicology quantitative panel - Unspecified specimen | LOINC | TRUE |  | 0.682 | 0 |
| 3017817 | Protein [Mass] in Urine collected for unspecified duration | LOINC | TRUE | g | 0.673 | 7,700 |
| 3037052 | Creatinine [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.667 | 299,840 |
| 3015872 | Creatinine [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.662 | 4,320 |
| 3035511 | Protein [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.661 | 154,850 |
| 4065542 | Measurement of urine volume over 6 hours | SNOMED | TRUE |  | 0.657 | 0 |
| 3024240 | Urea [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.656 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1494 | ab-het-oks |  |  | 583 | 395 | 100% | name | 100 |  |  | N[248] |  |  |  | Arterial blood |  | Oximetry panel - Arterial blood |
| 1495 | ab-hetiogl |  |  | 3335 | 1276 | 100% | name | 100 |  |  | N[15] |  |  |  | Arterial blood |  | Blood gas panel - Arterial blood |
| 1496 | b-edta-blo |  |  | 764 | 745 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 1497 | b-edta-näy |  |  | 2102 | 1403 | 100% | name | 100 |  |  | N[266] |  |  |  | Blood |  |  |
| 1498 | b-edta10ml |  |  | 2369 | 1391 | 100% | name | 100 |  |  | N[303] |  |  |  | Blood |  |  |
| 1499 | b-edta20ml |  |  | 787 | 446 | 100% | name | 100 |  |  | N[97] |  |  |  | Blood |  |  |
| 1500 | b-edta5/4 |  |  | 568 | 408 | 100% | name | 100 |  |  | N[320] |  |  |  | Blood |  |  |
| 1501 | b-edtanäy |  |  | 3177 | 1960 | 100% | name | 100 |  |  | N[974] |  |  |  | Blood |  |  |
| 1502 | b-edtaproj |  |  | 580 | 407 | 100% | name | 100 |  |  | N[257] |  |  |  | Blood |  |  |
| 1503 | b-edtatutk |  |  | 702 | 554 | 100% | name | 100 |  |  | N[298] |  |  |  | Blood |  |  |
| 1504 | b-intoks |  |  | 1528 | 1112 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Toxicology panel - Blood |
| 1505 | b-peth | umol/l | mg/l | 22834 | 12098 | 53% | name+unit+values | 1.37 | [0.06, 0.1, 0.14, 0.21, 0.29, 0.41, 0.59, 0.88, 1.4] | AF[0,0.3] AM[0,0.3] | N[5013];A[4964];H[5655] |  |  |  | Blood |  | Phosphatidylethanol [Mass/volume] in Blood |
| 1506 | b-peth |  |  | 20184 | 14029 | 47% | name | 100 |  | AF[0,0.3] AM[0,0.3] MF[,0.3] MM[,0.3] | N[9912];A[90];H[111] | ABOVE 1%, BELOW 93% |  |  | Blood |  | Phosphatidylethanol [Moles/volume] in Blood |
| 1507 | b-rethe | pg | pg | 3994 | 1501 | 95% | name+unit+values | 0 | [26, 29, 31, 32, 33, 34, 35, 36, 37] | AF[28,35] AM[28,35] | N[162];A[1401] |  |  |  | Blood |  | Hemoglobin [Entitic mass] in Reticulocytes |
| 1508 | beeta-1 | g/l | g/l | 1630 | 746 | 100% | name+unit+values | 0 | [3.4, 3.6, 3.8, 3.9, 4.1, 4.2, 4.4, 4.7, 5] |  | A[133] |  |  |  |  |  | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1509 | beeta-2 | g/l | g/l | 1631 | 745 | 100% | name+unit+values | 0 | [2, 2.3, 2.6, 2.9, 3.2, 3.6, 4, 4.5, 5.5] |  | A[62] |  |  |  |  |  | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1510 | cb-hetiong |  |  | 1030 | 398 | 100% | name | 100 |  |  | N[603] |  |  |  | Capillary blood |  | Blood gas panel - Capillary blood |
| 1511 | cu-kesto | min | min | 2609 | 1064 | 72% | name+unit+values | 0 | [417, 447, 473, 491, 510, 532, 548, 575, 619] |  | N[14] |  |  |  | Collected urine |  | Collection duration of Urine |
| 1512 | cu-kesto |  |  | 1037 | 716 | 28% | name+values | 24.3 | [399, 435, 460, 479, 498, 517, 540, 567, 614] |  |  |  |  |  | Collected urine |  | Collection duration of Urine |
| 1513 | e-rethe | pg | pg | 12794 | 6012 | 98% | name+unit+values | 0.53 | [28, 30, 32, 33, 34, 35, 35, 36, 38] | AF[32,39] AM[32,39] MF[32,39] MM[32,39] | N[1091];A[2490];L[1202];H[118] |  |  |  | Erythrocyte |  | Hemoglobin [Entitic mass] in Reticulocytes |
| 1514 | fentanyyli |  |  | 710 | 88 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Fentanyl [Presence] |
| 1515 | fs-metabol |  |  | 9480 | 6841 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Metabolic panel - Serum or Plasma --fasting |
| 1516 | hevonen |  |  | 645 | 613 | 84% | name+values | 86.98 | [0, 0.35, 0.48, 0.72, 1, 1.9, 3.1, 5.6, 7.7] | AF[,0.35] AM[,0.35] | N[11];A[66] | BELOW 87% |  |  |  |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1517 | igehevonen |  |  | 514 | 511 | 80% | name | 100 |  |  |  |  |  |  |  |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1518 | l-meta | % | % | 6157 | 1882 | 86% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 2, 2.5, 4] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[127];A[2340];H[622] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 1519 | l-meta |  |  | 962 | 498 | 14% | name+values | 51.46 | [0, 0, 0, 0, 1, 1, 2, 3, 5] |  | N[611];A[207] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 1520 | l-meta-m | % | % | 2522 | 908 | 78% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 2, 2.5, 4] | AF[,0] AM[,0] MF[,0] | N[21];A[1350] |  |  |  | Leukocyte | Supine (lying down) | Metamyelocytes/100 leukocytes in Blood |
| 1521 | l-meta-m |  |  | 716 | 326 | 22% | name+values | 48.74 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,0] AM[,0] MF[,0] | N[76];A[136] |  |  |  | Leukocyte | Supine (lying down) | Metamyelocytes/100 leukocytes in Blood |
| 1522 | l-metam | % | % | 8994 | 2905 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 2, 3] | AF[,0] AM[,0] MF[,0] | A[4311] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 1523 | l-metamye | % | % | 19420 | 5216 | 13% | name+unit+values | 1.54 | [0, 0, 0, 0, 0, 1, 1, 2, 3] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[180];A[6514];H[1401] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 1524 | l-metamye |  |  | 135660 | 32538 | 87% | name+values | 99.64 | [0, 0, 0, 0, 0, 0, 0, 1, 1] | AF[0,0] AM[0,0] MF[0,0] MM[0,0] | N[2187];A[26];H[87] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 1525 | l-metamyel | % | % | 2522 | 753 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 2] | AF[,0] AM[,0] MF[,0] | A[678] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 1526 | l-metmye | % | % | 992 | 411 | 7% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 1, 2] | AF[0,0] AM[0,0] | A[285] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 1527 | l-metmye |  |  | 13287 | 3085 | 93% | name | 100 |  | AF[0,0] AM[0,0] | N[142] |  |  |  | Leukocyte |  | Metamyelocytes/100 leukocytes in Blood |
| 1528 | meta | % | % | 1219 | 376 | 93% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 2] |  | A[309] |  |  |  |  |  | Metamyelocytes/100 leukocytes in Blood |
| 1529 | metam | % | % | 4666 | 1698 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 1, 1, 3] | AF[,0] AM[,0] MF[,0] | N[6];A[1728] |  |  |  |  |  | Metamyelocytes/100 leukocytes in Blood |
| 1530 | p-edtapak |  |  | 761 | 293 | 100% | name | 100 |  |  | N[26] |  |  |  | Plasma |  |  |
| 1531 | p-etoh | mmol/l | mmol/l | 1073 | 821 | 10% | name+unit+values | 25.82 | [18.8, 31, 39.7, 47.3, 52, 58.4, 65, 74.8, 88.7] |  | A[153] |  | P -Etanoli |  | Plasma |  | Ethanol [Moles/volume] in Serum or Plasma |
| 1532 | p-etoh | promille | promille | 4635 | 2768 | 45% | name+unit+values | 0.45 | [0, 0, 0, 0.63, 1.57, 2.1, 2.6, 3, 3.7] |  | N[559];A[651];H[105] |  | P -Etanoli |  | Plasma |  | Ethanol [Mass/volume] in Serum or Plasma |
| 1533 | p-etoh |  |  | 4309 | 3508 | 42% | name | 99.61 |  | AM[,0.11] | N[477];A[97];H[97] | BELOW 87% | P -Etanoli |  | Plasma |  | Ethanol [Mass/volume] in Serum or Plasma |
| 1534 | p-keto-o |  |  | 569 | 466 | 100% | name | 100 |  |  | N[164];A[21] | POS 37%, NEG 61% |  | Asetoniaineet (kval) | Plasma | Qualitative test (also semi-quantitative) | Ketones [Presence] in Serum or Plasma |
| 1535 | s-beta-1 | g/l | g/l | 32472 | 14041 | 100% | name+unit+values | 0 | [3.3, 3.6, 3.7, 3.9, 4, 4.2, 4.4, 4.6, 5] | AF[3.3,5.7] AM[3.3,5.7] MF[3.3,5.7] | N[13502];A[1905];L[1652];H[558] |  |  |  | Serum |  | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1536 | s-beta-2 | g/l | g/l | 32421 | 14013 | 100% | name+unit+values | 0 | [2.2, 2.6, 2.8, 3.1, 3.3, 3.6, 4, 4.5, 5.4] | AF[2.1,5.2] AM[2.1,5.2] MF[2.1,5.2] | N[12785];A[2272];L[648];H[2408] |  |  |  | Serum |  | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1537 | s-beta1 | g/l | g/l | 1836 | 1021 | 95% | name+unit+values | 0 | [3.6, 3.8, 4.1, 4.2, 4.5, 4.6, 4.9, 5.1, 5.5] | AF[2,8] AM[2,8] | N[362];A[190] |  |  |  | Serum |  | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1538 | s-beta2 | g/l | g/l | 1843 | 1029 | 95% | name+unit+values | 0 | [2, 2.2, 2.5, 2.8, 3, 3.4, 3.8, 4.3, 5.3] | AF[2,8] AM[2,8] | N[347];A[219] |  |  |  | Serum |  | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 1539 | s-e2 | nmol/l | nmol/l | 11047 | 7538 | 80% | name+unit+values | 2.52 | [0.07, 0.1, 0.13, 0.155, 0.2, 0.26, 0.37, 0.54, 0.97] | AM[,0.16] | N[2740];A[111];H[386] |  | S -Estradioli |  | Serum |  | Estradiol (E2) [Moles/volume] in Serum or Plasma |
| 1540 | s-e2 |  |  | 2738 | 2197 | 20% | name+values | 85.35 | [0.068, 0.095, 0.114, 0.14, 0.17, 0.2, 0.264, 0.37, 0.6] | AM[,0.13] | N[362];A[32] | BELOW 74% | S -Estradioli |  | Serum |  | Estradiol (E2) [Moles/volume] in Serum or Plasma |
| 1541 | s-estdiol | nmol/l | nmol/l | 720 | 375 | 71% | name+unit+values | 0.97 | [0.013, 0.021, 0.04, 0.07, 0.09, 0.116, 0.15, 0.2, 0.37] |  | N[358] |  |  |  | Serum |  | Estradiol (E2) [Moles/volume] in Serum or Plasma |
| 1542 | s-etoh | promille | promille | 1634 | 1239 | 50% | name+unit+values | 0 | [0, 0, 0.1, 0.5, 1.3, 1.9, 2.3, 2.8, 3.6] |  | N[212] |  | S -Etanoli |  | Serum |  | Ethanol [Mass/volume] in Serum or Plasma |
| 1543 | s-etoh |  |  | 1454 | 1208 | 45% | name+values | 50.89 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  | N[113] | NEG 5%, BELOW 45% | S -Etanoli |  | Serum |  | Ethanol [Mass/volume] in Serum or Plasma |
| 1544 | s-hevonee | u/ml | u/ml | 1779 | 1701 | 60% | name+unit+values | 0 | [0, 0.01, 0.01, 0.02, 0.04, 0.1, 0.3, 1.03, 4.09] | AF[0,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[224];A[332];H[180] |  |  |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1545 | s-hevonee |  |  | 1169 | 1083 | 40% | name+values | 86.4 | [0.01, 0.01, 0.02, 0.04, 0.12, 0.38, 0.76, 2.02, 6.42] | AF[0,0.35] AM[0,0.35] MF[0,0.35] MM[,0.35] | N[77];A[32];H[50] | ABOVE 1%, BELOW 51% |  |  | Serum |  | Horse dander IgE Ab [Units/volume] in Serum |
| 1546 | s-kem |  |  | 1500 | 467 | 100% | name | 100 |  |  | N[347] |  |  |  | Serum |  | Chemistry panel - Serum or Plasma |
| 1547 | s-meoh |  |  | 690 | 534 | 93% | name | 100 |  |  | N[153] | NEG 21%, BELOW 77% | S -Metanoli |  | Serum |  | Methanol [Moles/volume] in Serum or Plasma |
| 1548 | u-kems-hy |  |  | 1450 | 960 | 100% | name | 100 |  |  |  | POS 21%, NEG 13% |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 1549 | u-ket |  |  | 821 | 466 | 100% | name | 94.4 |  |  |  | POS 8%, NEG 90% |  |  | Urine |  | Ketones [Presence] in Urine |
| 1550 | u-keto |  |  | 3886 | 2166 | 100% | name | 98.58 |  |  | N[120] | POS 9%, NEG 63% |  |  | Urine |  | Ketones [Presence] in Urine |
| 1551 | u-keto-0 |  |  | 2647 | 875 | 100% | name | 97.73 |  |  | N[1478];A[115] | POS 7%, NEG 44% |  |  | Urine |  | Ketones [Presence] in Urine |
| 1552 | u-keto-hy |  |  | 2642 | 1400 | 100% | name | 100 |  |  | A[298] | NEG 89% |  |  | Urine |  | Ketones [Presence] in Urine |
| 1553 | u-keto-o. |  |  | 25732 | 11462 | 100% | name | 99.96 |  |  | N[6956] | POS 2%, NEG 97% |  |  | Urine |  | Ketones [Presence] in Urine |
| 1554 | u-keto-ov |  |  | 813 | 547 | 100% | name | 99.02 |  |  |  | POS 12%, NEG 88% |  |  | Urine |  | Ketones [Presence] in Urine |
| 1555 | vb-hetiogl |  |  | 1993 | 1194 | 100% | name | 100 |  |  | N[114] |  |  |  | Venous blood |  | Blood gas panel - Venous blood |
| 1556 | vb-hetiong |  |  | 680 | 379 | 100% | name | 100 |  |  | N[347] |  |  |  | Venous blood |  | Blood gas panel - Venous blood |

