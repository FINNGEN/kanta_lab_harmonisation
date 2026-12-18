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
Here is group 1044.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 535,060 |
| 3020891 | Body temperature | LOINC | TRUE |  | 1.000 | 1,936,061,220 |
| 3032068 | Clostridioides difficile toxin A+B [Presence] in Stool | LOINC | TRUE |  | 1.000 | 4,120,010 |
| 3014792 | Clue cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 12,060 |
| 3034860 | Kappa light chains.free [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 705,000 |
| 3016436 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 11,396,950 |
| 3003479 | Legionella pneumophila Ag [Presence] in Urine | LOINC | TRUE |  | 1.000 | 44,050 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 1.000 | 0 |
| 1091621 | Kappa light chains.free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.986 | 0 |
| 3047169 | Lambda light chains.free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.983 | 745,680 |
| 3009220 | Epithelial cells.squamous [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.974 | 4,177,890 |
| 3053209 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.970 | 651,890 |
| 3046861 | Legionella sp Ag [Presence] in Urine | LOINC | TRUE |  | 0.967 | 125,130 |
| 1091281 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.966 | 0 |
| 3005783 | Lactate dehydrogenase 1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.964 | 1,060 |
| 3036072 | Legionella pneumophila 1 Ag [Presence] in Urine | LOINC | TRUE |  | 0.962 | 22,580 |
| 21493214 | Lambda light chains.free [Mass/volume] in Serum by Nephelometry | LOINC | TRUE | mg/L | 0.960 | 37,830 |
| 21493213 | Kappa light chains.free [Mass/volume] in Serum by Nephelometry | LOINC | TRUE | mg/L | 0.959 | 3,420 |
| 3017861 | Lactate dehydrogenase 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.959 | 21,760 |
| 3023270 | Clostridioides difficile toxin B [Presence] in Stool | LOINC | TRUE |  | 0.958 | 264,680 |
| 647478 | Clue cells [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.955 | 0 |
| 1092204 | Epithelial cells.squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.951 | 0 |
| 3006769 | Lactate dehydrogenase 3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.949 | 0 |
| 3047152 | Clue cells [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.948 | 85,900 |
| 21493215 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum by Nephelometry | LOINC | TRUE | 1 | 0.947 | 6,660 |
| 3002623 | Legionella pneumophila Ag [Presence] in Urine by Latex agglutination | LOINC | TRUE |  | 0.947 | 0 |
| 3025124 | Lactate dehydrogenase 4 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.945 | 0 |
| 3022250 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma by Lactate to pyruvate reaction | LOINC | TRUE | U/L | 0.944 | 16,976,410 |
| 3021320 | Legionella pneumophila Ag [Presence] in Urine by Immunoassay | LOINC | TRUE |  | 0.943 | 87,590 |
| 3027010 | Lactate dehydrogenase 5 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.942 | 0 |
| 3007858 | Lactate dehydrogenase 3/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.942 | 26,380 |
| 3019812 | Kappa light chains [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.941 | 189,920 |
| 3003733 | Legionella pneumophila Ag [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3024830 | Lactate dehydrogenase 4/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.938 | 26,420 |
| 40764031 | Gluten IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.938 | 0 |
| 3050765 | Latex IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.935 | 0 |
| 3023919 | Lactate dehydrogenase 2/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.934 | 26,350 |
| 3033152 | Legionella pneumophila 1 Ag [Presence] in Urine by Immunoassay | LOINC | TRUE |  | 0.933 | 16,770 |
| 1092089 | Epithelial cells.squamous [Presence] in Urine | LOINC | TRUE |  | 0.932 | 0 |
| 3001533 | Legionella pneumophila Ag [Presence] in Urine by Immunofluorescence | LOINC | TRUE |  | 0.932 | 0 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 3005225 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma by Pyruvate to lactate reaction | LOINC | TRUE | U/L | 0.929 | 404,010 |
| 3044936 | Clostridioides difficile toxin A+B [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.929 | 449,910 |
| 3034597 | Kappa light chains.free [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.924 | 53,540 |
| 3036587 | Legionella pneumophila Ag [Presence] in Sputum | LOINC | TRUE |  | 0.922 | 0 |
| 3025307 | Clostridioides difficile toxin A+B [Presence] in Stool by Cytotoxin tissue culture assay | LOINC | TRUE |  | 0.918 | 17,460 |
| 3007869 | Lactate dehydrogenase [Enzymatic activity/volume] in Specimen | LOINC | TRUE | U/L | 0.917 | 150,490 |
| 3004640 | Lambda light chains [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 184,340 |
| 37172908 | Kappa free light chains mass concentration in serum | SNOMED | TRUE |  | 0.915 | 0 |
| 3029162 | Epithelial cells.squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.915 | 6,848,910 |
| 3037043 | Lambda light chains.free [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.915 | 76,090 |
| 3029879 | Epithelial cells.squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.915 | 208,750 |
| 3009004 | Clostridioides difficile toxin A [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.914 | 54,420 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.913 | 2,660 |
| 37173033 | Kappa/Lambda free light chain ratio in serum | SNOMED | TRUE |  | 0.912 | 0 |
| 46236374 | Legionella pneumophila 1 Ag [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.912 | 16,320 |
| 3048569 | Kappa light chains.free [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.910 | 0 |
| 3046475 | Kappa light chains.free [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.910 | 1,000 |
| 1091537 | Epithelial cells.squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.909 | 0 |
| 3046731 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.909 | 154,750 |
| 3007778 | Kappa light chains/Lambda light chains [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.908 | 325,930 |
| 1091171 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool | LOINC | TRUE |  | 0.906 | 0 |
| 3053300 | Lambda light chains.free [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.906 | 0 |
| 648002 | Kappa light chains [Measurement] in Serum | LOINC | FALSE |  | 0.906 | 0 |
| 1092008 | Casts [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.905 | 0 |
| 3031501 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Urine | LOINC | TRUE |  | 0.904 | 32,790 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.904 | 919,580 |
| 3020489 | Escherichia coli shiga-like toxin [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.904 | 567,380 |
| 1092420 | Epithelial cells.non-squamous [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.903 | 0 |
| 3001951 | Fetal Crown Rump length US | LOINC | TRUE |  | 0.903 | 160,500 |
| 3016213 | Lactate dehydrogenase 2 [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.902 | 0 |
| 3001008 | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.901 | 11,910,750 |
| 3041798 | Escherichia coli shiga-like toxin 1 [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.901 | 18,200 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.901 | 667,050 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 483,130 |
| 3040222 | Escherichia coli shiga-like toxin 2 [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.899 | 18,200 |
| 3032461 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in 24 hour Urine | LOINC | TRUE |  | 0.899 | 3,390 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.896 | 1,355,120 |
| 3046198 | Clostridioides difficile toxin B [Presence] in Stool by Cytotoxin tissue culture assay | LOINC | TRUE |  | 0.894 | 34,040 |
| 3048227 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.894 | 0 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.891 | 0 |
| 3028520 | Gluten IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.891 | 31,460 |
| 37172937 | Free kappa/lambda light chain ratio in serum | SNOMED | TRUE |  | 0.890 | 0 |
| 1092035 | Epithelial cells.squamous [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.890 | 0 |
| 3032057 | Clostridioides difficile [Presence] in Stool | LOINC | TRUE |  | 0.888 | 64,100 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.888 | 0 |
| 3040323 | Lambda light chains.free [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.888 | 0 |
| 647267 | Clostridioides difficile toxin A+B [Measurement] in Stool | LOINC | FALSE |  | 0.884 | 0 |
| 3006898 | Lactate dehydrogenase 1/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.884 | 39,460 |
| 42870546 | LDLR gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.881 | 0 |
| 40761537 | Casts [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.881 | 633,130 |
| 3008325 | Epithelial cells.squamous [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.880 | 3,252,920 |
| 42529405 | Escherichia coli shiga-like toxin 1+2 [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.879 | 0 |
| 3041957 | Epithelial cells.non-squamous [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.876 | 259,220 |
| 3040549 | Epithelial cells.squamous [Presence] in Urine by Automated | LOINC | TRUE |  | 0.875 | 833,830 |
| 3000481 | Estrogen+Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.873 | 0 |
| 3019406 | Latex IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.872 | 42,290 |
| 3025564 | Escherichia coli verotoxin 2 [Presence] in Stool | LOINC | TRUE |  | 0.871 | 0 |
| 37172973 | Lambda free light chains mass concentration in serum | SNOMED | TRUE |  | 0.870 | 0 |
| 1091794 | Escherichia coli Stx1 and Stx2 toxin stx1+stx2 genes [Presence] in Stool | LOINC | TRUE |  | 0.869 | 0 |
| 3006574 | Escherichia coli verotoxin 1 [Presence] in Stool | LOINC | TRUE |  | 0.869 | 0 |
| 3012481 | Lactate dehydrogenase 5/Lactate dehydrogenase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.867 | 26,680 |
| 3041449 | Collagen crosslinked C-telopeptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.865 | 321,910 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.861 | 2,326,960 |
| 1092007 | Epithelial cells.non-squamous [Presence] in Urine | LOINC | TRUE |  | 0.857 | 0 |
| 3037010 | Lambda light chains.free [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.856 | 10,590 |
| 40759389 | Gluten IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.855 | 7,250 |
| 40765823 | Gluten IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.855 | 8,920 |
| 40768505 | Medication [Mass/volume] Dose | LOINC | TRUE |  | 0.854 | 358,470 |
| 3003291 | Casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.853 | 4,190,140 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.852 | 0 |
| 3046567 | Escherichia coli O157:H7 Ag [Presence] in Stool | LOINC | TRUE |  | 0.852 | 0 |
| 21490586 | Blood temperature | LOINC | TRUE |  | 0.851 | 0 |
| 1176451 | LDLR gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.850 | 0 |
| 3020297 | Epithelial cells.renal [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.849 | 71,820 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.848 | 73,560,830 |
| 3016307 | Lactate dehydrogenase 3/Lactate dehydrogenase.total in Urine by Electrophoresis | LOINC | TRUE | % | 0.848 | 0 |
| 3030306 | Epithelial cells.non-squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.848 | 33,740 |
| 1469864 | Clostridioides difficile toxin A+B DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.847 | 0 |
| 1091713 | Lactate dehydrogenase 1/Lactate dehydrogenase.total in Urine | LOINC | TRUE | % | 0.846 | 0 |
| 3036637 | Gluten IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.843 | 1,270 |
| 3003624 | Lipids [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.843 | 282,740 |
| 1091041 | Epithelial cells.non-squamous [Presence] in Urine sediment | LOINC | TRUE |  | 0.843 | 0 |
| 3008270 | Lactate dehydrogenase 4/Lactate dehydrogenase.total in Urine by Electrophoresis | LOINC | TRUE | % | 0.843 | 0 |
| 3964723 | Gluten IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.841 | 9,020 |
| 36304468 | Casts [Presence] in Urine | LOINC | TRUE |  | 0.841 | 11,270 |
| 3030467 | Casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.840 | 211,150 |
| 3966284 | Latex IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.840 | 4,050 |
| 3015475 | Lactate dehydrogenase 2/Lactate dehydrogenase.total in Urine by Electrophoresis | LOINC | TRUE | % | 0.839 | 0 |
| 3005658 | Casts [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.837 | 36,778,250 |
| 4172711 | Crown rump length of fetus | SNOMED | TRUE |  | 0.836 | 0 |
| 37174432 | Clue cells in high vaginal swab microscopy qualitative result | SNOMED | TRUE |  | 0.831 | 0 |
| 3039291 | Wheat IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.827 | 0 |
| 3017830 | Gliadin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.827 | 14,400 |
| 3045874 | Casts [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.826 | 221,840 |
| 3009841 | Latex IgE Ab [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.825 | 0 |
| 3040526 | Collagen crosslinked C-telopeptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.824 | 0 |
| 3966098 | Gluten IgG Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.824 | 0 |
| 3039118 | Lactate dehydrogenase 4/Lactate dehydrogenase.total in Pleural fluid by Electrophoresis | LOINC | TRUE | % | 0.824 | 0 |
| 1092438 | Escherichia coli shiga-like toxin 1 and 2 [Identifier] in Stool | LOINC | TRUE |  | 0.824 | 0 |
| 3005662 | Lactate dehydrogenase 1/Lactate dehydrogenase 2 [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE |  | 0.824 | 1,840 |
| 3042406 | Lactate dehydrogenase 3/Lactate dehydrogenase.total in Pleural fluid by Electrophoresis | LOINC | TRUE | % | 0.823 | 0 |
| 3023822 | Latex glove extract IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.823 | 0 |
| 1092319 | Casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.820 | 0 |
| 3032740 | LMNA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.820 | 0 |
| 37208809 | Lactate dehydrogenase 3 enzyme activity in serum | SNOMED | TRUE |  | 0.820 | 0 |
| 3025839 | Triglyceride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.820 | 3,225,460 |
| 3042126 | Lactate dehydrogenase 2/Lactate dehydrogenase.total in Pleural fluid by Electrophoresis | LOINC | TRUE | % | 0.819 | 0 |
| 3041343 | Estrogen receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.819 | 11,420 |
| 3041608 | Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.818 | 11,390 |
| 3017317 | Gliadin IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.816 | 15,150 |
| 3964824 | Latex glove extract IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.816 | 0 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 37208810 | Lactate dehydrogenase 4 enzyme activity in serum | SNOMED | TRUE |  | 0.815 | 0 |
| 645736 | Latex (Rubber plant) IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.814 | 0 |
| 3009292 | Casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.813 | 1,335,990 |
| 42870547 | LDLR gene deletion and duplication mutation analysis in Blood or Tissue by MLPA | LOINC | TRUE |  | 0.812 | 0 |
| 3035037 | Phospholipid [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.812 | 0 |
| 36303790 | Epithelial cells [Presence] in Urine | LOINC | TRUE |  | 0.811 | 34,860 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.811 | 1,410 |
| 3013678 | Triglyceride [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.810 | 4,620 |
| 3036634 | Albumin [Presence] in 24 hour Urine by Electrophoresis | LOINC | TRUE |  | 0.809 | 29,280 |
| 3016103 | Fatty acids [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.808 | 3,620 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.808 | 0 |
| 1092199 | Hyaline casts [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.808 | 0 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.808 | 39,235,080 |
| 3019038 | Triglyceride [Moles/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mmol/L | 0.808 | 0 |
| 3965167 | Latex glove extract buffered IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.807 | 0 |
| 40763545 | LCA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.807 | 0 |
| 3049714 | Procollagen type I.N-terminal propeptide [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.806 | 129,690 |
| 3040237 | Opiates [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.806 | 41,420 |
| 1469822 | Escherichia coli shiga-like toxin DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.806 | 0 |
| 3037160 | Latex glove extract buffered IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.805 | 4,590 |
| 1092033 | Epithelial cells [Presence] in Urine sediment | LOINC | TRUE |  | 0.805 | 0 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.804 | 3,715,660 |
| 3011241 | Epithelial cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.804 | 3,590 |
| 40765893 | Latex IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.804 | 0 |
| 3050912 | CILD2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.803 | 0 |
| 645775 | Hypercholesterolemia multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.802 | 0 |
| 3003289 | Progesterone receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.802 | 4,870 |
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.801 | 3,139,390 |
| 3049183 | Collagen crosslinked C-telopeptide [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.801 | 0 |
| 37170328 | Carboxy-terminal telopeptide of type I collagen mass concentration in serum | SNOMED | TRUE |  | 0.800 | 0 |
| 3008440 | Collagen crosslinked N-telopeptide [Moles/volume] in Serum | LOINC | TRUE | umol/L | 0.798 | 35,490 |
| 3044610 | GLA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.797 | 0 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.796 | 0 |
| 3032218 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --3rd specimen fasting | LOINC | TRUE | mmol/L | 0.796 | 0 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.795 | 0 |
| 46236075 | Procollagen type I.N-terminal propeptide [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.794 | 17,060 |
| 3029054 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --5th specimen fasting | LOINC | TRUE | mmol/L | 0.794 | 0 |
| 40761054 | Collagen crosslinked C-telopeptide [Mass/volume] in 24 hour Urine | LOINC | TRUE | ng/L | 0.794 | 0 |
| 44816885 | Collagen crosslinked C-telopeptide [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 0.793 | 0 |
| 3025926 | Body temperature - Core | LOINC | TRUE |  | 0.792 | 0 |
| 36303515 | Broad casts [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.792 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3042209 | Waxy casts [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.791 | 560,830 |
| 21494283 | HSD17B4 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.791 | 3,480 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 871,840 |
| 3032697 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --4th specimen fasting | LOINC | TRUE | mmol/L | 0.789 | 0 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.789 | 14,770 |
| 3004147 | Gestational age estimated from Crown rump length on US | LOINC | TRUE |  | 0.789 | 8,180 |
| 3029555 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --1st specimen fasting | LOINC | TRUE | mmol/L | 0.789 | 0 |
| 3000600 | Renal tubular casts [#/area] in Urine by Light microscopy | LOINC | TRUE | /[LPF] | 0.789 | 24,490 |
| 40765159 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --10th specimen fasting | LOINC | TRUE | mmol/L | 0.788 | 0 |
| 3038894 | ABCD1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.787 | 0 |
| 37172253 | Collagen N-telopeptide fragments mass concentration in serum | SNOMED | TRUE |  | 0.787 | 0 |
| 40761579 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --7th specimen fasting | LOINC | TRUE | mmol/L | 0.786 | 0 |
| 40761580 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma --6th specimen fasting | LOINC | TRUE | mmol/L | 0.786 | 0 |
| 3010039 | Pathologist interpretation of Body fluid tests | LOINC | TRUE |  | 0.785 | 42,050 |
| 3022192 | Triglyceride [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.784 | 122,062,100 |
| 3045918 | Clue cells [#/area] in Vaginal fluid by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.784 | 18,510 |
| 3039691 | Amphetamines [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.783 | 24,500 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 3049411 | Cytology report of Body fluid Cyto stain | LOINC | TRUE |  | 0.782 | 2,670 |
| 43055031 | Methadone [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.780 | 31,380 |
| 37019573 | Body temperature - Brain | LOINC | TRUE |  | 0.779 | 0 |
| 3034667 | Cannabinoids [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.776 | 35,900 |
| 3020432 | Chylomicrons [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.775 | 2,290 |
| 43055033 | oxyCODONE [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.775 | 1,710 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.774 | 2,300,850 |
| 3009471 | Fatty acids.nonesterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.773 | 125,160 |
| 21491346 | Pathologic casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.773 | 0 |
| 3040799 | Casts [Presence] in Urine by Automated | LOINC | TRUE |  | 0.772 | 31,820 |
| 3002225 | Fatty acids [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.771 | 25,590 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.770 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.769 | 15,520 |
| 3005833 | Gas panel - Blood | LOINC | TRUE |  | 0.768 | 404,120 |
| 3004390 | Estrogen receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.768 | 4,480 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.767 | 0 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.767 | 61,170 |
| 36306212 | Acetaminophen [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.765 | 0 |
| 43055038 | Benzoylecgonine [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.765 | 4,040 |
| 3002766 | Leukocytes [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.764 | 7,890 |
| 3041694 | Casts type not specified [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.764 | 0 |
| 3002656 | Lipoproteins [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.764 | 33,730 |
| 1617335 | Artifact [#/area] in Urine sediment by Light microscopy | LOINC | TRUE | /[HPF] | 0.763 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.763 | 1,655,540 |
| 40761533 | Casts panel - Urine sediment | LOINC | TRUE |  | 0.763 | 0 |
| 3027114 | Cholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.760 | 125,403,880 |
| 3030665 | Fetal Crown Rump length estimated from gestational age by method of Australian Society of Ultrasound Medicine 2000 (US) | LOINC | TRUE |  | 0.759 | 0 |
| 46235610 | Promethazine [Presence] in Blood or Urine by Screen method | LOINC | TRUE |  | 0.759 | 0 |
| 3026876 | Triglyceride+ester in LDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.758 | 0 |
| 4055838 | Urine microscopy for casts | SNOMED | TRUE |  | 0.758 | 73,550 |
| 1988263 | Crown Rump length Measured | LOINC | TRUE |  | 0.758 | 0 |
| 606318 | Blood gas finding | SNOMED | TRUE |  | 0.755 | 0 |
| 21491929 | Buprenorphine [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.754 | 14,900 |
| 21491383 | Alfentanil [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.754 | 0 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.753 | 0 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.752 | 1,095,870 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.751 | 0 |
| 43055193 | Pathologic casts [Presence] in Urine by Automated | LOINC | TRUE |  | 0.751 | 14,660 |
| 3019016 | Fetal Femur length/Head circumference derived by US | LOINC | TRUE |  | 0.748 | 0 |
| 37398307 | Sample microscopy - clue cells | SNOMED | TRUE |  | 0.747 | 13,860 |
| 21490688 | Body surface temperature | LOINC | TRUE |  | 0.747 | 0 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.745 | 0 |
| 3036978 | Fetal Foot [Length] US | LOINC | TRUE |  | 0.745 | 0 |
| 1091069 | Medication maximum dose [Dosage] Medication | LOINC | TRUE |  | 0.744 | 0 |
| 3029787 | Gestational age estimated from Crown rump length on US by Rempen 1991 method | LOINC | TRUE |  | 0.741 | 0 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.740 | 0 |
| 3010441 | Fetal Femur length/Abdominal circumference derived by US | LOINC | TRUE |  | 0.740 | 0 |
| 3036652 | Cell Fractions/Differential [Interpretation] in Body fluid | LOINC | TRUE |  | 0.740 | 17,110 |
| 44786712 | Dose form of Medication | LOINC | TRUE |  | 0.739 | 0 |
| 4174894 | Core body temperature | SNOMED | TRUE |  | 0.738 | 1,367,330 |
| 21494138 | Phytanate and pristanate panel - Serum or Plasma | LOINC | TRUE |  | 0.738 | 0 |
| 3004750 | Body temperature 10 hour | LOINC | TRUE |  | 0.735 | 0 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.732 | 0 |
| 3965477 | Pathologic casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.731 | 0 |
| 1988377 | Body temperature - Hand surface | LOINC | TRUE |  | 0.731 | 0 |
| 3002307 | Progesterone receptor [Mass/mass] in Tissue | LOINC | TRUE |  | 0.730 | 0 |
| 3002155 | Fetal Femur diaphysis [Length] US | LOINC | TRUE |  | 0.730 | 0 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.729 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.728 | 48,240 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.727 | 0 |
| 4082632 | Body temperature medium | SNOMED | TRUE |  | 0.727 | 0 |
| 4173097 | Estrogen-progesterone receptor assay measurement | SNOMED | TRUE |  | 0.726 | 0 |
| 4077498 | Leukocytes in urine | SNOMED | TRUE |  | 0.723 | 37,480 |
| 3038359 | Dose form Current medication | LOINC | TRUE |  | 0.723 | 0 |
| 3020692 | Microscopic exam [Interpretation] of Urine by Cytology | LOINC | TRUE |  | 0.723 | 665,710 |
| 44809207 | Target body temperature | SNOMED | TRUE |  | 0.720 | 0 |
| 3022156 | Cells.progesterone receptor/cells in Tissue by Immune stain | LOINC | TRUE | % | 0.717 | 7,340 |
| 3015210 | Progesterone receptor [Moles/mass] in Tissue | LOINC | TRUE | nmol/kg | 0.715 | 0 |
| 3025431 | Microscopic exam [Interpretation] of Sputum by Cytology | LOINC | TRUE |  | 0.710 | 0 |
| 1092016 | Medication maximum dose allowed period Medication | LOINC | TRUE |  | 0.710 | 0 |
| 21493223 | Uroflowmetry panel | LOINC | TRUE |  | 0.708 | 0 |
| 37394163 | Leucocyte count | SNOMED | TRUE |  | 0.704 | 1,200 |
| 3016825 | Microscopic observation [Identifier] in Body fluid by Cyto stain | LOINC | TRUE |  | 0.704 | 2,530 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.703 | 0 |
| 1092036 | Medication total daily effective dose [Dosage] Medication | LOINC | TRUE |  | 0.703 | 0 |
| 3025763 | Microscopic exam [Interpretation] of Tissue fine needle aspirate by Cytology | LOINC | TRUE |  | 0.702 | 2,660 |
| 3029735 | Chlamydia sp Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.699 | 0 |
| 1092369 | Medication maximum dose amount [#] Medication | LOINC | TRUE |  | 0.698 | 0 |
| 40760874 | Microscopic exam [Interpretation] of Bone marrow by Cytology | LOINC | TRUE |  | 0.693 | 2,770 |
| 3005616 | Methadone [Mass] of Dose | LOINC | TRUE | mg | 0.686 | 0 |
| 3013727 | Leukocytes other/Leukocytes in Blood | LOINC | TRUE | % | 0.682 | 75,710 |
| 3043591 | Medication route [Identifier] of Dose | LOINC | TRUE |  | 0.682 | 622,780 |
| 3001368 | Midazolam [Mass] of Dose | LOINC | TRUE | mg | 0.679 | 0 |
| 3012196 | Lidocaine [Mass] of Dose | LOINC | TRUE | mg | 0.676 | 3,510 |
| 3035665 | Morphine [Mass] of Dose | LOINC | TRUE | mg | 0.674 | 0 |
| 3033634 | Methylphenidate [Mass] of Dose | LOINC | TRUE | mg | 0.672 | 0 |
| 3008757 | Leukocyte morphology finding [Identifier] in Blood | LOINC | TRUE |  | 0.670 | 1,063,690 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.670 | 0 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.668 | 0 |
| 4218157 | Leukocyte feature | SNOMED | TRUE |  | 0.668 | 0 |
| 3044629 | Leukocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.667 | 1,250 |
| 1092245 | Leukocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.666 | 0 |
| 3023547 | Leukocytes other/Leukocytes in Body fluid | LOINC | TRUE | % | 0.665 | 56,710 |
| 3049772 | Pathologist interpretation of Synovial fluid tests | LOINC | TRUE |  | 0.665 | 0 |
| 3034937 | Oxygen saturation device panel | LOINC | TRUE |  | 0.665 | 0 |
| 1091842 | Medication dosage justification Medication Narrative | LOINC | TRUE |  | 0.664 | 0 |
| 1091735 | Medication administration method Medication | LOINC | TRUE |  | 0.663 | 0 |
| 3045414 | Leukocytes [Presence] in Urine | LOINC | TRUE |  | 0.661 | 1,498,510 |
| 3013794 | Leukocytes other/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.657 | 11,570 |
| 40762372 | US Heart Transthoracic | LOINC | TRUE |  | 0.520 | 11,020 |
| 36769336 | Heart | Cancer Modifier | TRUE |  | 0.513 | 0 |
| 36203319 | US Heart Transesophageal | LOINC | TRUE |  | 0.505 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1901 | -llajitt |  |  | 369 | 322 | 100% | name | 100 |  |  | N[144] |  |  |  |  |  |  |
| 1902 | -lähete |  |  | 216 | 162 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1903 | 2575ts-resepto |  |  | 155 | 144 | 100% | name | 100 |  |  | A[149] |  |  |  |  |  | Estrogen and progesterone receptor [Presence] in Tissue |
| 1904 | b-ldlre-4 |  |  | 136 | 133 | 72% | name | 100 |  |  | N[7] |  |  |  | Blood |  | LDLR gene targeted mutation analysis in Blood by Molecular genetics method |
| 1905 | b-lääk-hu |  |  | 169 | 123 | 100% | name | 100 |  |  | N[72] |  |  |  | Blood |  | Drug screen [Presence] in Blood |
| 1906 | clue-celle |  |  | 286 | 139 | 100% | name | 100 |  |  | N[286] | POS 13%, NEG 85% |  |  |  |  | Clue cells [Presence] in Vaginal fluid |
| 1907 | crl-mitta |  |  | 105 | 105 | 54% | name | 100 |  |  |  |  |  |  |  |  | Crown rump length [Length] Fetus by US |
| 1908 | f-cldivtx |  |  | 377 | 285 | 100% | name | 100 |  |  | N[31] |  |  |  | Feces |  | Clostridioides difficile toxin A+B [Presence] in Stool |
| 1909 | f-ehecvtx |  |  | 357 | 204 | 100% | name | 100 |  |  | N[8];A[82] | POS 6%, NEG 8% |  |  | Feces |  | Escherichia coli Shiga-like toxin [Presence] in Stool |
| 1910 | f-uloste |  |  | 174 | 105 | 100% | name | 100 |  |  | N[40] |  |  |  | Feces |  |  |
| 1911 | fd-syto |  |  | 340 | 328 | 100% | name | 100 |  |  |  |  |  | -Irtosolututkimus, muu; Peritoneaalinesteen irtosolututkimus; Bronkuseritteen irtosolututkimus; Likvorin irtosolututkimus; Mahalaukun irtosolututkimus; Nenän irtosolututkimus; Pleuranesteen irtosolututkimus; Rintarauhaseritteen irtosolututkimus; Virtsan irtosolututkimus; Ysköksen irtosolututkimus; Kohdun irtosolututkimus; Irtosolututkimus, nivelneste; Irtosolututkimus, poskiontelo; Irtosolututkimus, silmän sidekalvo |  |  | Cytology [Interpretation] in Body fluid |
| 1912 | fl-clue-na |  |  | 104 | 88 | 100% | name | 100 |  |  |  | POS 35%, NEG 65% |  |  | Vaginal discharge | Native preparation | Clue cells [Presence] in Vaginal fluid by Wet preparation |
| 1913 | fp-ctx | ug/l | ug/l | 1474 | 889 | 74% | name+unit+values | 0.34 | [0.09, 0.14, 0.19, 0.25, 0.3, 0.38, 0.48, 0.61, 0.82] | AF[,0.57] | N[283];A[89];H[15] |  |  |  | Fasting plasma |  | Collagen type I.C-telopeptide [Mass/volume] in Serum or Plasma --fasting |
| 1914 | fp-ctx |  |  | 493 | 375 | 25% | name+values | 17.04 | [0.11, 0.19, 0.26, 0.33, 0.41, 0.53, 0.63, 0.86, 1.5] | AF[0.15,1] AM[,0.84] | N[60];A[66];L[10];H[10] | BELOW 11% |  |  | Fasting plasma |  | Collagen type I.C-telopeptide [Mass/volume] in Serum or Plasma --fasting |
| 1915 | fs-lipider |  |  | 297 | 172 | 100% | name | 96.63 |  | AF[0,5] |  |  |  |  | Fasting serum |  | Lipid panel - Serum or Plasma --fasting |
| 1916 | fs-lipidit | g/l | g/l | 161 | 124 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[0,5] | N[150];A[11] |  | fS-Lipidit |  | Fasting serum |  | Lipids.total [Mass/volume] in Serum or Plasma --fasting |
| 1917 | fs-lipidit | mmol/l | mmol/l | 512 | 127 | 0% | name+unit+values | 0 | [0.94, 1.23, 1.5, 1.79, 2.44, 3.4, 4, 5, 5.6] | AF[0,5] | N[8];A[20];L[12];H[162] |  | fS-Lipidit |  | Fasting serum |  | Lipids.total [Moles/volume] in Serum or Plasma --fasting |
| 1918 | fs-lipidit | paketti | paketti | 259 | 220 | 0% | name+unit+values | 0 | [0, 1, 1, 1, 1, 1, 1, 1, 1] |  | N[131] |  | fS-Lipidit |  | Fasting serum |  | Lipid panel - Serum or Plasma --fasting |
| 1919 | fs-lipidit |  |  | 147640 | 72060 | 99% | name | 99.95 |  |  | N[28807];A[70] | POS <1% | fS-Lipidit |  | Fasting serum |  | Lipid panel - Serum or Plasma --fasting |
| 1920 | gluteeni |  |  | 234 | 228 | 87% | name | 100 |  |  |  |  |  |  |  |  | Gluten IgE Ab in Serum |
| 1921 | lateksi |  |  | 159 | 156 | 94% | name | 100 |  |  |  |  |  |  |  |  | Latex IgE Ab in Serum |
| 1922 | leuc |  |  | 286 | 139 | 100% | name | 100 |  |  | N[286] | NEG 3% |  |  |  |  | Leukocytes |
| 1923 | lipidit | mmol/l | mmol/l | 119 | 112 | 1% | name+unit+values | 0 | [2.4, 2.8, 3, 3.3, 3.6, 4, 4.4, 4.8, 5.2] |  | H[14] |  |  | Lipidit |  |  | Lipids.total [Moles/volume] in Serum or Plasma |
| 1924 | lipidit |  |  | 12272 | 8353 | 99% | name | 100 |  |  | N[1068] |  |  | Lipidit |  |  | Lipid panel - Serum or Plasma |
| 1925 | lähetys |  |  | 149 | 127 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1926 | lämpöt. | °c | °c | 103 | 75 | 100% | name+unit+values | 0 | [37, 37, 37, 37, 37, 37, 37, 37, 37] |  |  |  |  |  |  |  | Body temperature |
| 1927 | lääkmää | mg/24h | mg/24h | 489 | 169 | 33% | name+unit+values | 0 | [150, 150, 250, 300, 350, 400, 450, 500, 700] |  |  |  |  |  |  |  | Medication dose [Mass/time] |
| 1928 | lääkmää |  |  | 1015 | 286 | 67% | name | 100 |  |  |  |  |  |  |  |  | Medication dose |
| 1929 | mb-he-tase |  |  | 384 | 46 | 100% | name | 100 |  |  |  |  |  | Happoemästase; Happoemästase ja pO2 |  |  | Blood gas panel - Blood |
| 1930 | pt-aiv-pet |  |  | 106 | 102 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | PET Brain |
| 1931 | pt-klr-spi |  |  | 372 | 342 | 100% | name | 100 |  |  | N[25] |  |  |  | Patient |  | Spirometry panel |
| 1932 | pt-klr-tje | form | form | 111 | 111 | 3% | name+unit | 100 |  |  |  |  |  |  | Patient |  |  |
| 1933 | pt-klr-tje |  |  | 3301 | 3035 | 97% | name | 100 |  |  | N[83] |  |  |  | Patient |  |  |
| 1934 | pt-klr-tjm |  |  | 393 | 369 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 1935 | pt-lähetys |  |  | 431 | 313 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 1936 | pt-lämpöt | °c | °c | 66463 | 12750 | 100% | name+unit+values | 0 | [36.3, 36.7, 37, 37, 37, 37, 37, 37.3, 37.7] |  |  |  |  |  | Patient |  | Body temperature |
| 1937 | pt-lämpöt |  |  | 298 | 248 | 0% | name+values | 59.73 | [36.3, 36.9, 37, 37, 37, 37, 37, 37, 37.2] |  |  |  |  |  | Patient |  | Body temperature |
| 1938 | pt-som-pet |  |  | 448 | 351 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | PET Somatostatin receptor Whole body |
| 1939 | pt-syd-pet |  |  | 270 | 230 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | PET Heart |
| 1940 | s-k/l-ex |  |  | 163 | 122 | 92% | name+values | 0 | [0.11, 0.84, 1.05, 1.24, 1.52, 1.97, 3.16, 6.25, 17.07] |  | A[95] |  |  |  | Serum |  | Kappa light chains.free/Lambda light chains.free [Ratio] in Serum |
| 1941 | s-kap-ex |  |  | 172 | 124 | 91% | name+values | 3.49 | [10.3, 13.1, 18.9, 23.7, 32.4, 44.6, 68.8, 107, 267] |  | A[122] |  |  |  | Serum |  | Kappa light chains.free [Mass/volume] in Serum |
| 1942 | s-lam-ex |  |  | 174 | 124 | 92% | name+values | 3.45 | [5.9, 8.8, 10, 12.3, 15.7, 19.9, 30.4, 49.5, 186] |  | A[79] |  |  |  | Serum |  | Lambda light chains.free [Mass/volume] in Serum |
| 1943 | s-ld-2 | % | % | 200 | 192 | 92% | name+unit+values | 1 | [31.2, 33, 34, 35.1, 36.5, 37.5, 38.6, 39.5, 41.4] | AF[29,42] AM[29,42] | N[33];A[18] |  |  |  | Serum |  | Lactate dehydrogenase 2/Lactate dehydrogenase.total in Serum or Plasma |
| 1944 | s-ld-3 | % | % | 198 | 190 | 91% | name+unit+values | 1.01 | [16.7, 18.6, 20, 20.8, 21.5, 22.4, 23.4, 24.4, 25.8] | AF[17,26] AM[17,26] | N[25];A[28];H[7] |  |  |  | Serum |  | Lactate dehydrogenase 3/Lactate dehydrogenase.total in Serum or Plasma |
| 1945 | s-ld-4 | % | % | 195 | 189 | 91% | name+unit+values | 1.03 | [5.6, 6.8, 7.4, 8.1, 8.5, 9.3, 10, 10.9, 12.2] | AF[6,12] AM[6,12] | N[29];A[33];H[6] |  |  |  | Serum |  | Lactate dehydrogenase 4/Lactate dehydrogenase.total in Serum or Plasma |
| 1946 | s-ldpit | u/l | u/l | 146 | 140 | 81% | name+unit+values | 0.68 | [154, 168, 188, 197, 205, 213, 233, 252, 301] |  | N[13];A[40];H[7] |  |  |  | Serum |  | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma |
| 1947 | u-alb-stix |  |  | 346 | 291 | 100% | name | 84.68 |  |  |  | POS 34%, NEG 42% |  |  | Urine |  | Albumin [Presence] in Urine by Test strip |
| 1948 | u-legi-o |  |  | 123 | 115 | 100% | name | 100 |  |  |  |  |  | -Legionella (kval) | Urine | Qualitative test (also semi-quantitative) | Legionella pneumophila Ag [Presence] in Urine |
| 1949 | u-levyep | e6/l | e6/l | 235415 | 74712 | 95% | name+unit+values | 0 | [0, 0, 0, 0, 0.6, 1, 2, 4, 10] | AF[,10] AM[,10] MF[,10] MM[,10] | N[139283];A[6803];H[16371] |  |  |  | Urine |  | Epithelial cells.squamous [#/volume] in Urine |
| 1950 | u-levyep | u/field | u/field | 396 | 341 | 0% | name+unit+values | 2.27 | [0, 1, 1, 1, 1, 1, 1, 2, 3] |  |  |  |  |  | Urine |  | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy light |
| 1951 | u-levyep |  |  | 11335 | 8478 | 5% | name | 100 |  | AF[,10] AM[,10] MF[,10] | N[2793];A[155];H[797] | ABOVE 8%, BELOW <1% |  |  | Urine |  | Epithelial cells.squamous [#/volume] in Urine |
| 1952 | u-levyepi | u/field | u/field | 1272 | 519 | 90% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 1, 1, 2] |  |  |  |  |  | Urine |  | Epithelial cells.squamous [#/area] in Urine sediment by Microscopy light |
| 1953 | u-levyepi |  |  | 131 | 102 | 9% | name | 100 |  |  |  | ABOVE 40% |  |  | Urine |  | Epithelial cells.squamous in Urine |
| 1954 | u-lieri?t | e6/l | e6/l | 408 | 296 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] | AF[,1] | N[380];A[28] |  |  |  | Urine |  | Casts [#/volume] in Urine |
| 1955 | u-lieriöt | e6/l | e6/l | 83480 | 34112 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.14, 0.42, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[15783];A[5341];H[1040] |  |  |  | Urine |  | Casts [#/volume] in Urine |
| 1956 | u-lieriöt | u/field | u/field | 278 | 201 | 0% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  |  |  |  |  | Urine |  | Casts [#/area] in Urine sediment by Microscopy light |
| 1957 | u-lieriöt |  |  | 1415 | 1171 | 2% | name | 100 |  | AF[0,1] AM[0,1] | N[388];A[45] | ABOVE 2%, BELOW 7% |  |  | Urine |  | Casts in Urine |

