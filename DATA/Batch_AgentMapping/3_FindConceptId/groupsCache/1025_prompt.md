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
Here is group 1025.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3027923 | C peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 25,620 |
| 3032836 | C peptide [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3049479 | C peptide [Moles/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 1.000 | 164,060 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 1.000 | 6,953,000 |
| 3038026 | Centromere Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 105,230 |
| 40759853 | Centromere protein B Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 534,400 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 4,788,950 |
| 3025156 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 1.000 | 17,230 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 1.000 | 28,990,570 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 1.000 | 682,320 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 4,817,960 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 4,832,210 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 544,310 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 2,453,870 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 1.000 | 118,510 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 544,340 |
| 40761606 | C peptide [Moles/volume] in Serum or Plasma --2.5 hours post dose glucose | LOINC | TRUE | nmol/L | 0.981 | 0 |
| 3048845 | C peptide [Moles/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | nmol/L | 0.971 | 0 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 40761617 | C peptide [Moles/volume] in Serum or Plasma --4 hours post dose glucose | LOINC | TRUE | nmol/L | 0.963 | 0 |
| 3051746 | C peptide [Moles/volume] in Serum or Plasma --1.5 hours post dose glucose | LOINC | TRUE | nmol/L | 0.963 | 0 |
| 3052365 | C peptide [Moles/volume] in Serum or Plasma --3 hours post dose glucose | LOINC | TRUE | nmol/L | 0.962 | 0 |
| 40761786 | C peptide [Mass/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | ug/L | 0.962 | 0 |
| 21494120 | RNA polymerase III RP155 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.961 | 0 |
| 21494119 | RNA polymerase III RP11 Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.960 | 0 |
| 40761619 | C peptide [Moles/volume] in Serum or Plasma --5 hours post dose glucose | LOINC | TRUE | nmol/L | 0.958 | 0 |
| 3035364 | C peptide [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ug/L | 0.956 | 15,970 |
| 3025991 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain Narrative | LOINC | TRUE |  | 0.955 | 47,800 |
| 3049810 | C peptide [Moles/volume] in Serum or Plasma --1 minute post dose glucose | LOINC | TRUE | nmol/L | 0.955 | 0 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.952 | 2,280,550 |
| 40761613 | C peptide [Moles/volume] in Serum or Plasma --4.5 hours post dose glucose | LOINC | TRUE | nmol/L | 0.951 | 0 |
| 21493991 | Centromere protein A Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.946 | 0 |
| 3010084 | C peptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.944 | 510,920 |
| 3001190 | Centromere Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 0 |
| 3042239 | Centromere protein B Ab [Presence] in Serum | LOINC | TRUE |  | 0.941 | 6,120 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.931 | 2,422,920 |
| 40759842 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.929 | 0 |
| 3018006 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep | LOINC | TRUE |  | 0.928 | 2,172,990 |
| 646468 | Centromere Ab [Measurement] in Serum | LOINC | FALSE |  | 0.927 | 0 |
| 42529048 | Centromere protein B IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.923 | 2,660 |
| 46234771 | C reactive protein [Moles/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | nmol/L | 0.921 | 1,340 |
| 36303286 | RNA polymerase III Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.920 | 0 |
| 3017779 | Centromere IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 14,500 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 40759040 | C peptide [Moles/volume] in Serum or Plasma --post meal | LOINC | TRUE | nmol/L | 0.916 | 0 |
| 40760849 | Centromere Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.914 | 0 |
| 3035330 | Microscopic observation [Identifier] in Cervix by Other stain | LOINC | TRUE |  | 0.914 | 17,760 |
| 3031579 | Sodium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.914 | 229,070 |
| 40766060 | RNA polymerase III Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.914 | 0 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.914 | 15,852,820 |
| 3050769 | C peptide [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | nmol/L | 0.913 | 0 |
| 43055281 | RNA polymerase III RP155 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.912 | 0 |
| 3033099 | Centromere Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 3,300 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.909 | 7,525,580 |
| 1761323 | Chloride [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.908 | 0 |
| 43055282 | RNA polymerase III RP11 IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.908 | 0 |
| 3049840 | Microscopic observation [Identifier] in Endocervical brush by Cyto stain | LOINC | TRUE |  | 0.908 | 0 |
| 3030808 | C peptide [Moles/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | nmol/L | 0.907 | 0 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.905 | 6,720,790 |
| 3031219 | Potassium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.905 | 228,640 |
| 3030298 | C peptide [Moles/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3029605 | C peptide [Moles/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 3030208 | C peptide [Moles/volume] in Serum or Plasma --7th specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 3029593 | C peptide [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 40762119 | U1 small nuclear ribonucleoprotein 70kD Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.899 | 2,880 |
| 3039162 | Centromere protein B Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.892 | 340,150 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.889 | 0 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3038347 | Centromere protein F Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.887 | 0 |
| 1091494 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep.computer assisted | LOINC | TRUE |  | 0.887 | 0 |
| 43055283 | Centromere protein A IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.887 | 0 |
| 3052060 | C peptide [Moles/volume] in Serum or Plasma --5 minutes pre dose glucose | LOINC | TRUE | nmol/L | 0.887 | 0 |
| 3053233 | C peptide [Moles/volume] in Serum or Plasma --10 minutes post dose glucose | LOINC | TRUE | nmol/L | 0.886 | 0 |
| 36304876 | RNA polymerase III RP155 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.882 | 2,600 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3001529 | Microscopic observation [Identifier] in Cervix by Gram stain | LOINC | TRUE |  | 0.881 | 179,440 |
| 3018559 | Microscopic observation [Identifier] in Buccal smear by Cyto stain | LOINC | TRUE |  | 0.880 | 0 |
| 40759851 | Ribosomal P Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.880 | 0 |
| 36305957 | RNA polymerase III RP11 Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.877 | 2,600 |
| 3014825 | Centromere Ab [Presence] in Serum | LOINC | TRUE |  | 0.876 | 96,340 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.876 | 78,560 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.873 | 35,200 |
| 647718 | RNA polymerase III Ab [Measurement] in Serum | LOINC | FALSE |  | 0.872 | 0 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.871 | 3,040,140 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 3035294 | Centromere Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.870 | 0 |
| 40766048 | U1 small nuclear ribonucleoprotein 70kD Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.868 | 0 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.867 | 421,865,550 |
| 42528595 | U1 small nuclear ribonucleoprotein 70kD Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.867 | 0 |
| 3013534 | RNA polymerase I+II+III Ab [Presence] in Serum | LOINC | TRUE |  | 0.867 | 1,040 |
| 1092084 | Beta hydroxybutyrate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 648928 | Centromere Ab [Measurement] in Body fluid | LOINC | FALSE |  | 0.865 | 0 |
| 42529528 | Centromere protein B Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U] | 0.863 | 0 |
| 3013159 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.862 | 0 |
| 3008025 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.862 | 103,210 |
| 42529527 | Centromere protein A Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.862 | 3,020 |
| 3003379 | Centromere Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.860 | 30,750 |
| 3019942 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.858 | 996,760 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.858 | 410,617,930 |
| 3006598 | pH of Arterial cord blood | LOINC | TRUE | [pH] | 0.855 | 1,096,240 |
| 3041131 | U1 small nuclear ribonucleoprotein 70kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.855 | 0 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.854 | 1,125,480 |
| 40766258 | Centromere protein B Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.852 | 0 |
| 3006999 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.851 | 548,880 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.850 | 1,226,520 |
| 648944 | Centromere protein B Ab [Measurement] in Serum | LOINC | FALSE |  | 0.850 | 0 |
| 21494143 | U1 small nuclear ribonucleoprotein 70kD IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 2,640 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.849 | 394,272,380 |
| 3039744 | RNA polymerase III Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.849 | 8,890 |
| 3030327 | pH of Capillary blood from Fetus | LOINC | TRUE | [pH] | 0.845 | 0 |
| 42528596 | U1 small nuclear ribonucleoprotein A Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.845 | 0 |
| 42528597 | U1 small nuclear ribonucleoprotein C Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.842 | 0 |
| 649272 | U1 small nuclear ribonucleoprotein 70kD Ab [Measurement] in Serum | LOINC | FALSE |  | 0.841 | 0 |
| 3034254 | C reactive protein [Quintile] in Serum or Plasma by High sensitivity method | LOINC | TRUE |  | 0.840 | 5,440 |
| 40762274 | C reactive protein [Mass/volume] in Cerebral spinal fluid by High sensitivity method | LOINC | TRUE | mg/L | 0.837 | 0 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.835 | 350,670 |
| 3018510 | Ribonucleoprotein extractable nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.835 | 27,420 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.835 | 9,793,470 |
| 3013928 | Ribonucleoprotein extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.832 | 2,390 |
| 3003985 | Beta hydroxybutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.831 | 208,010 |
| 42870501 | Ribonucleoprotein extractable nuclear 63kD Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.829 | 0 |
| 3038792 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.829 | 12,900 |
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.829 | 24,831,800 |
| 3051588 | U1 small nuclear ribonucleoprotein A Ab [Presence] in Serum | LOINC | TRUE |  | 0.829 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.828 | 33,200 |
| 3050941 | U1 small nuclear ribonucleoprotein C Ab [Presence] in Serum | LOINC | TRUE |  | 0.826 | 0 |
| 3036357 | Ribonucleoprotein extractable nuclear IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.825 | 6,870 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.824 | 34,440 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.823 | 34,820 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 40759835 | Nuclear pore protein gp210 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.822 | 0 |
| 3043986 | U1 small nuclear ribonucleoprotein IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.821 | 22,910 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.819 | 1,240,060 |
| 3018114 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | [arb'U] | 0.818 | 28,760 |
| 44806434 | pH of umbilical cord arterial blood | SNOMED | TRUE |  | 0.815 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.815 | 32,160 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.815 | 589,080 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 42868350 | 3-Hydroxyisobutyrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.814 | 0 |
| 3028166 | Beta hydroxybutyrate [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.811 | 6,080 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.810 | 2,130 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.808 | 0 |
| 37171117 | 3-Hydroxybutyrate molar concentration in plasma | SNOMED | TRUE |  | 0.807 | 0 |
| 3040135 | pH of Capillary blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.804 | 0 |
| 40769111 | Beta hydroxybutyrate [Moles/volume] in Blood by Test strip | LOINC | TRUE | mmol/L | 0.803 | 58,060 |
| 43055437 | Beta hydroxybutyrate + Acetoacetate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.799 | 0 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.799 | 3,403,090 |
| 3015235 | Bicarbonate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.798 | 953,280 |
| 3026788 | Beta hydroxybutyrate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 0.797 | 0 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.791 | 1,537,530 |
| 40761785 | Beta hydroxybutyrate [Moles/volume] in Vitreous fluid | LOINC | TRUE | mmol/L | 0.791 | 0 |
| 21492239 | Systolic blood pressure by Noninvasive | LOINC | TRUE |  | 0.790 | 17,579,560 |
| 44786996 | Sodium and Potassium panel [Moles/volume] - Blood | LOINC | TRUE |  | 0.785 | 0 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.774 | 0 |
| 3045783 | Sodium and Potassium panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.763 | 3,062,840 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.761 | 409,190 |
| 3022670 | pH of Venous cord blood | LOINC | TRUE | [pH] | 0.757 | 114,270 |
| 1469660 | pH of Arterial cord blood by calculation adjusted to eucapnic level | LOINC | TRUE | [pH] | 0.753 | 0 |
| 21490779 | Systolic blood pressure by Continuous non-invasive monitoring | LOINC | TRUE |  | 0.751 | 0 |
| 3028737 | Systolic blood pressure by palpation | LOINC | TRUE |  | 0.745 | 0 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.730 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.730 | 0 |
| 3004249 | Systolic blood pressure | LOINC | TRUE |  | 0.727 | 3,897,796,720 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.722 | 0 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.709 | 0 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.705 | 0 |
| 4098042 | Strain gauge plethysmography | SNOMED | TRUE |  | 0.701 | 0 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.700 | 0 |
| 37394652 | Non-invasive central systolic blood pressure | SNOMED | TRUE |  | 0.697 | 0 |
| 4101912 | Pulse volume recorder plethysmography | SNOMED | TRUE |  | 0.697 | 0 |
| 1259761 | Pulse pressure by Noninvasive | LOINC | TRUE |  | 0.694 | 0 |
| 4217013 | Systolic arterial pressure | SNOMED | TRUE |  | 0.692 | 26,552,990 |
| 1260125 | Pulse pressure by Invasive | LOINC | TRUE |  | 0.691 | 0 |
| 36659643 | Aldosterone and sodium panel - 24 hour Urine | LOINC | TRUE |  | 0.685 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1095 | -cenp-a-ab(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] | NEG 100% |  |  |  |  | Centromere protein A Ab [Presence] in Serum by Immunoblot |
| 1096 | -cenp-b-ab(ib) |  |  | 149 | 146 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | Centromere protein B Ab [Presence] in Serum by Immunoblot |
| 1097 | -rp11(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | RNA polymerase III RP11 Ab [Presence] in Serum by Immunoblot |
| 1098 | -rp155(ib) |  |  | 126 | 123 | 100% | name | 100 |  |  | N[30] |  |  |  |  |  | RNA polymerase III RP155 Ab [Presence] in Serum by Immunoblot |
| 1099 | ap-cl | mmol/l | mmol/l | 271 | 208 | 76% | name+unit+values | 0 | [96, 102, 104, 106, 107, 109, 110, 111, 114] |  | A[141] |  |  | Kloridi |  | Clearance | Chloride [Moles/volume] in Arterial blood |
| 1100 | ap-k | mmol/l | mmol/l | 50273 | 10798 | 100% | name+unit+values | 0.04 | [3.4, 3.6, 3.7, 3.8, 3.9, 4, 4.1, 4.3, 4.6] | AF[3.4,4.7] AM[3.4,4.7] MF[3.4,4.7] MM[3.4,4.7] | A[6416];L[916];H[633];HH[66] |  |  | Kalium |  |  | Potassium [Moles/volume] in Arterial blood |
| 1101 | ap-k |  |  | 226 | 212 | 0% | name | 92.48 |  | AM[3.4,4.7] |  |  |  | Kalium |  |  | Potassium [Moles/volume] in Arterial blood |
| 1102 | ap-na | mmol/l | mmol/l | 50288 | 10809 | 100% | name+unit+values | 0.07 | [131, 133, 135, 136, 137, 138, 139, 140, 142] | AF[137,144] AM[137,144] MF[137,144] MM[137,144] | N[16];A[18534];L[4460];LL[632];H[452] |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Arterial blood |
| 1103 | ap-na |  |  | 240 | 225 | 0% | name | 92.92 |  | AM[137,144] | A[11];L[6] |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Arterial blood |
| 1104 | ap-nak |  |  | 155 | 70 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sodium and Potassium panel - Arterial blood |
| 1105 | ap-ph |  |  | 265 | 190 | 100% | name+values | 1.89 | [7.35, 7.38, 7.41, 7.43, 7.44, 7.45, 7.46, 7.48, 7.5] |  | A[132] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  | pH of Arterial blood |
| 1106 | b-crp-0 | mg/l | mg/l | 280 | 137 | 64% | name+unit+values | 0 | [6, 8, 10, 13, 19, 26, 38, 55, 95] | AF[,10] | N[86];H[194] |  |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 1107 | b-crp-0 |  |  | 159 | 92 | 36% | name | 100 |  | AF[,10] | N[150] | BELOW 95% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 1108 | b-crp-pt | mg/l | mg/l | 479 | 383 | 35% | name+unit+values | 0 | [7, 9, 13, 18, 26, 36, 49, 69, 108] | AF[0,9] AM[0,10] | N[68];A[372] |  |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 1109 | b-crp-pt |  |  | 895 | 696 | 65% | name+values | 71.06 | [7, 10, 13, 18, 26, 38, 55, 87, 119] | AF[0,10] AM[0,10] | N[447];A[94] | ABOVE 1%, BELOW 67% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 1110 | cenp-a-ib |  |  | 466 | 436 | 100% | name | 100 |  |  | A[8] | NEG 92% |  |  |  |  | Centromere protein A Ab [Presence] in Serum by Immunoblot |
| 1111 | cp-crp-lb | mg/l | mg/l | 247 | 127 | 66% | name+unit+values | 0 | [6, 8.8, 12, 17, 24, 34, 46, 67, 93] |  | A[212] |  |  |  |  |  | C reactive protein [Mass/volume] in Capillary blood |
| 1112 | cp-crp-lb |  |  | 128 | 92 | 34% | name | 100 |  |  | A[38] | BELOW 89% |  |  |  |  | C reactive protein [Mass/volume] in Capillary blood |
| 1113 | cp-k | mmol/l | mmol/l | 307 | 134 | 94% | name+unit+values | 0 | [3.7, 3.9, 4.1, 4.2, 4.4, 4.5, 4.7, 4.9, 5.2] |  | A[16] |  |  | Kalium |  |  | Potassium [Moles/volume] in Capillary blood |
| 1114 | cp-na | mmol/l | mmol/l | 305 | 133 | 94% | name+unit+values | 0 | [132, 134, 136, 137, 138, 139, 140, 142, 143] |  | A[13] |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Capillary blood |
| 1115 | cp-ohbutlb | mmol/l | mmol/l | 245 | 144 | 100% | name+unit+values | 0 | [0.1, 0.1, 0.2, 0.2, 0.3, 0.6, 1, 1.9, 3.2] |  | A[124] |  |  |  |  |  | 3-Hydroxybutyrate [Moles/volume] in Capillary blood |
| 1116 | cp-ph |  |  | 204 | 115 | 100% | name+values | 0.49 | [7.35, 7.38, 7.4, 7.41, 7.42, 7.43, 7.44, 7.46, 7.48] |  | A[63] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  | pH of Capillary blood |
| 1117 | crp-p | mg/l | mg/l | 1050 | 388 | 74% | name+unit+values | 0 | [7, 11, 15, 21, 28, 36, 49, 68, 105] | AF[0,10] AM[0,10] | N[205];A[845] |  |  | Metakoliinialtistuskoe, keuhkoputket |  | Upright (standing) | C reactive protein [Mass/volume] in Serum or Plasma |
| 1118 | crp-p |  |  | 364 | 251 | 26% | name | 100 |  | AF[0,10] AM[0,10] | N[350];A[14] | ABOVE 4%, BELOW 93% |  | Metakoliinialtistuskoe, keuhkoputket |  | Upright (standing) | C reactive protein [Mass/volume] in Serum or Plasma |
| 1119 | fs-jc-pept | nmol/l | nmol/l | 166 | 166 | 100% | name+unit+values | 0 | [0.37, 0.52, 0.64, 0.74, 0.85, 0.98, 1.16, 1.38, 1.8] |  | A[66] |  |  |  | Fasting serum |  | C peptide [Moles/volume] in Serum or Plasma --fasting |
| 1120 | j-papa |  |  | 185 | 138 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 1121 | p-c-pept-120min |  |  | 128 | 121 | 100% | name+values | 0 | [0.44, 0.7, 0.86, 1.1, 1.3, 1.6, 2, 2.3, 2.7] |  |  |  |  |  | Plasma |  | C peptide [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 1122 | p-c-peptidi | nmol/l | nmol/l | 232 | 169 | 86% | name+unit+values | 0 | [0.45, 0.61, 0.81, 1, 1.2, 1.5, 1.8, 2.4, 3] |  | N[52] |  |  |  | Plasma |  | C peptide [Moles/volume] in Serum or Plasma |
| 1123 | p-crp-hoi | mg/l | mg/l | 1174 | 336 | 75% | name+unit+values | 0 | [5, 7, 9.1, 14, 20, 30, 44, 66, 106] |  | A[533] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1124 | p-crp-hoi |  |  | 391 | 199 | 25% | name | 100 |  |  |  | BELOW 89% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1125 | p-crp-p | mg/l | mg/l | 197 | 133 | 16% | name+unit+values | 0 | [1.2, 2.5, 4.6, 8.6, 15, 21, 30, 45, 70] | AF[,10] AM[,10] | A[107] |  |  |  | Plasma | Upright (standing) | C reactive protein [Mass/volume] in Serum or Plasma |
| 1126 | p-crp-p |  |  | 1066 | 588 | 84% | name+values | 29.27 | [4.3, 6, 9, 13, 18, 26, 37, 54, 89] | AF[,10] AM[,10] | A[489] | ABOVE <1%, BELOW 28% |  |  | Plasma | Upright (standing) | C reactive protein [Mass/volume] in Serum or Plasma |
| 1127 | p-crp-poc | mg/l | mg/l | 281 | 142 | 52% | name+unit+values | 0 | [4.4, 8, 12, 17, 24, 35, 50, 70, 100] |  | A[45] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1128 | p-crp-poc |  |  | 257 | 150 | 48% | name+values | 46.3 | [1.3, 2.3, 3.8, 6, 9.4, 14, 27, 42, 79] |  |  | BELOW 45% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1129 | p-crp-päi | mg/l | mg/l | 122 | 92 | 95% | name+unit+values | 0 | [0, 0, 1, 1, 3, 6, 12, 24, 44] |  | A[38] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1130 | p-crp. | mg/l | mg/l | 761 | 332 | 73% | name+unit+values | 0 | [2, 4, 9, 13, 19, 27, 40, 62, 106] | AF[,10] | A[502] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1131 | p-crp. |  |  | 275 | 214 | 27% | name | 100 |  | AF[,10] AM[,10] |  |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1132 | p-crpos | mg/l | mg/l | 385 | 230 | 60% | name+unit+values | 1.56 | [7, 9, 12, 15, 21, 29, 37, 57, 81] |  | A[280] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1133 | p-crpos |  |  | 259 | 180 | 40% | name | 100 |  |  |  | BELOW 97% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1134 | pt-vp-ple |  |  | 104 | 101 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Systolic blood pressure by Plethysmography |
| 1135 | rnp-70k-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Ribonucleoprotein 70 kD Ab [Presence] in Serum by Immunoblot |
| 1136 | rnp-a-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  | Ribonucleoprotein A Ab [Presence] in Serum by Immunoblot |
| 1137 | rnp-c-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Ribonucleoprotein C Ab [Presence] in Serum by Immunoblot |
| 1138 | rp11 |  |  | 466 | 436 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | RNA polymerase III RP11 Ab [Presence] in Serum |
| 1139 | rp155 |  |  | 466 | 436 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | RNA polymerase III RP155 Ab [Presence] in Serum |
| 1140 | s-c-pept | nmol/l | nmol/l | 1585 | 1171 | 84% | name+unit+values | 0 | [0.25, 0.44, 0.63, 0.79, 0.94, 1.13, 1.38, 1.73, 2.34] | AF[0.25,0.7] AM[0.25,0.7] | N[34];A[62] |  | S -C-peptidi |  | Serum |  | C peptide [Moles/volume] in Serum or Plasma |
| 1141 | s-c-pept |  |  | 300 | 264 | 16% | name+values | 48.67 | [0.29, 0.48, 0.65, 0.85, 0.99, 1.21, 1.51, 1.93, 2.61] |  | N[46];A[47] | BELOW 23% | S -C-peptidi |  | Serum |  | C peptide [Moles/volume] in Serum or Plasma |
| 1142 | s-cenp-ab | u/ml | u/ml | 185 | 143 | 5% | name+unit+values | 0 | [1, 1, 1.2, 2, 6, 28, 51, 95, 152] |  | A[86] |  |  |  | Serum | Antibodies | Centromere Ab [Units/volume] in Serum |
| 1143 | s-cenp-ab |  |  | 3703 | 3075 | 95% | name | 100 |  | AF[,7] | A[78] | ABOVE 2%, BELOW 28% |  |  | Serum | Antibodies | Centromere Ab [Units/volume] in Serum |
| 1144 | s-rnp70 |  |  | 334 | 288 | 97% | name | 100 |  | AF[,7] AM[,7] |  | BELOW 43% |  |  | Serum |  | Ribonucleoprotein 70 kD Ab [Units/volume] in Serum |
| 1145 | s-rnp70-ab | u/ml | u/ml | 262 | 225 | 7% | name+unit+values | 0 | [1, 1, 2, 2, 2, 3, 3, 4, 29] |  | A[41] |  |  |  | Serum | Antibodies | Ribonucleoprotein 70 kD Ab [Units/volume] in Serum |
| 1146 | s-rnp70-ab |  |  | 3626 | 3029 | 93% | name | 100 |  | AF[,7] |  | BELOW 28% |  |  | Serum | Antibodies | Ribonucleoprotein 70 kD Ab [Units/volume] in Serum |
| 1147 | s-ucrp | mg/l | mg/l | 3231 | 1928 | 88% | name+unit+values | 0 | [0.4, 0.6, 1, 1.4, 1.9, 2.8, 4.2, 6.4, 10] | AF[,3] | A[1278] |  |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 1148 | s-ucrp |  |  | 422 | 361 | 12% | name+values | 45.97 | [1, 1, 1, 2, 2, 3, 4, 5, 7] | AF[,3] | A[81] | BELOW 45% |  |  | Serum |  | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method |
| 1149 | v-k |  |  | 265 | 149 | 100% | name+values | 0.75 | [3.4, 3.6, 3.7, 3.9, 4, 4.1, 4.2, 4.3, 4.6] |  | N[265] |  |  | Kalium |  |  | Potassium [Moles/volume] in Venous blood |
| 1150 | vp-cl | mmol/l | mmol/l | 10891 | 4603 | 98% | name+unit+values | 0 | [100, 102, 104, 105, 106, 107, 108, 110, 111] | AF[100,110] AM[100,110] MF[96,107] MM[100,110] | A[3297] |  |  | Kloridi |  | Clearance | Chloride [Moles/volume] in Venous blood |
| 1151 | vp-cl |  |  | 175 | 170 | 2% | name | 100 |  |  |  |  |  | Kloridi |  | Clearance | Chloride [Moles/volume] in Venous blood |
| 1152 | vp-k | mmol/l | mmol/l | 10892 | 4606 | 98% | name+unit+values | 0 | [3.6, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.5, 4.7] | AF[3.5,4.8] AM[3.5,4.8] | A[1524] |  |  | Kalium |  |  | Potassium [Moles/volume] in Venous blood |
| 1153 | vp-k |  |  | 176 | 171 | 2% | name | 100 |  | AM[3.5,4.8] |  |  |  | Kalium |  |  | Potassium [Moles/volume] in Venous blood |
| 1154 | vp-na | mmol/l | mmol/l | 10895 | 4607 | 98% | name+unit+values | 0 | [133, 135, 137, 138, 139, 140, 140, 141, 143] | AF[137,145] AM[137,145] MF[137,145] MM[137,145] | A[3165] |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Venous blood |
| 1155 | vp-na |  |  | 174 | 169 | 2% | name | 100 |  |  |  |  |  | Natrium |  | Native preparation | Sodium [Moles/volume] in Venous blood |

