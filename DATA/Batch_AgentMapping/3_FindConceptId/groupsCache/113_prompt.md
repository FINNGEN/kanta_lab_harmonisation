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
Here is group 113.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020682 | Albumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 1.000 | 547,330 |
| 3023419 | Bacteria identified in Sputum by Culture | LOINC | TRUE |  | 1.000 | 992,120 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 3034485 | Albumin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.957 | 18,042,310 |
| 3002812 | Albumin/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*3 | 0.947 | 77,890 |
| 46235897 | Albumin/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | g/mol | 0.946 | 0 |
| 3025099 | Bacteria identified in Sputum by Respiratory culture | LOINC | TRUE |  | 0.945 | 835,070 |
| 3023601 | Vancomycin resistant enterococcus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.943 | 68,020 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.935 | 3,119,440 |
| 649500 | Albumin/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.927 | 0 |
| 3025233 | Bacteria identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.921 | 29,730 |
| 3000819 | Albumin/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.918 | 137,720 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.905 | 225,450 |
| 1761558 | Vancomycin resistant enterococcus [Identifier] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.899 | 0 |
| 3029287 | Urinalysis microscopic panel [#/volume] - Urine by Automated count | LOINC | TRUE |  | 0.897 | 131,020 |
| 3022826 | Microalbumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.897 | 527,850 |
| 40762244 | Vancomycin resistant enterococcus [Presence] in Urine by Organism specific culture | LOINC | TRUE |  | 0.896 | 0 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 3041668 | Urinalysis microscopic panel [#/area] - Urine sediment by Automated count | LOINC | TRUE |  | 0.886 | 69,690 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 40762243 | Vancomycin resistant enterococcus [Presence] in Anal by Organism specific culture | LOINC | TRUE |  | 0.884 | 0 |
| 37173201 | Albumin/creatinine mass concentration ratio in urine | SNOMED | TRUE |  | 0.880 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 1246791 | Identification of bacteria in sputum by culture | SNOMED | TRUE |  | 0.879 | 0 |
| 1091341 | Vancomycin resistant enterococcus [Presence] in Specimen | LOINC | TRUE |  | 0.878 | 0 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 1092049 | Bacteria identified in Bronchial specimen by Culture | LOINC | TRUE |  | 0.877 | 0 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3040138 | Bacteria identified in Sputum tracheal aspirate by Culture | LOINC | TRUE |  | 0.875 | 0 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.873 | 667,050 |
| 3000837 | Albumin/Creatinine [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.863 | 19,700 |
| 4108431 | Albumin/creatinine ratio measurement | SNOMED | TRUE |  | 0.861 | 2,174,500 |
| 3000448 | Bacteria # 2 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.858 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.854 | 989,750 |
| 3023764 | Bacteria identified in Specimen by Respiratory culture | LOINC | TRUE |  | 0.852 | 1,460,670 |
| 3002611 | Bacteria # 4 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.851 | 0 |
| 3020072 | Bacteria # 6 identified in Sputum by Aerobe culture | LOINC | TRUE |  | 0.850 | 0 |
| 21491103 | Multiple drug resistant gram negative organism [Identifier] in Specimen by Culture | LOINC | TRUE |  | 0.849 | 15,120 |
| 40766210 | Pseudomonas aeruginosa.multidrug resistant isolate [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.835 | 0 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 0.833 | 282,360 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.829 | 1,136,100 |
| 645112 | Stenotrophomonas maltophilia.multidrug resistant [Presence] in Specimen by Organism specific culture | LOINC | FALSE |  | 0.828 | 0 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.827 | 139,050 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.826 | 211,150 |
| 3040541 | Urinalysis other formed elements panel - Urine by Computer assisted method | LOINC | TRUE |  | 0.826 | 0 |
| 1761775 | Enterobacteriaceae.extended spectrum beta lactamase resistance phenotype [Identifier] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.824 | 0 |
| 43054874 | Cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.824 | 17,590 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.824 | 267,200 |
| 1469591 | Tubular cells [#/volume] in Urine sediment | LOINC | TRUE | /uL | 0.817 | 0 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.816 | 2,559,630 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.805 | 2,371,690 |
| 4033233 | Peripheral blood smear interpretation | SNOMED | TRUE |  | 0.805 | 2,052,220 |
| 4304958 | Vancomycin resistant Enterococcus culture | SNOMED | TRUE |  | 0.803 | 0 |
| 4328024 | Vancomycin resistant Enterococcus isolated by culture | SNOMED | TRUE |  | 0.802 | 0 |
| 43533858 | Bacteria.extended spectrum beta lactamase resistance [Identifier] in Anal by Organism specific culture | LOINC | TRUE |  | 0.801 | 0 |
| 3041369 | Urinalysis other formed elements panel [#/area] - Urine by Computer assisted method | LOINC | TRUE |  | 0.800 | 0 |
| 3022036 | Colony count [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.798 | 131,340 |
| 40770392 | Thromboelastography panel - Blood | LOINC | TRUE |  | 0.794 | 82,760 |
| 3039350 | Urinalysis other formed elements panel [#/volume] - Urine by Computer assisted method | LOINC | TRUE |  | 0.794 | 0 |
| 4150222 | Blood coagulation panel | SNOMED | TRUE |  | 0.791 | 520,380 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.790 | 0 |
| 3019902 | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.789 | 5,977,360 |
| 4195642 | Thrombophilia screening test | SNOMED | TRUE |  | 0.787 | 0 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.783 | 221,540 |
| 4106876 | Coagulation panel for thrombosis | SNOMED | TRUE |  | 0.782 | 0 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.782 | 0 |
| 3038950 | Acinetobacter sp multidrug resistant identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.780 | 0 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.777 | 0 |
| 3048571 | Activated protein C resistance panel - Platelet poor plasma | LOINC | TRUE |  | 0.773 | 0 |
| 4202372 | Blood coagulation panel, DIC | SNOMED | TRUE |  | 0.773 | 0 |
| 46235561 | Vancomycin resistance vanD gene [Presence] by Molecular method | LOINC | TRUE |  | 0.770 | 0 |
| 43055052 | Vancomycin resistance vanB gene [Presence] by Molecular method | LOINC | TRUE |  | 0.768 | 1,260 |
| 1616701 | Thrombin generation test panel - Platelet poor plasma | LOINC | TRUE |  | 0.758 | 0 |
| 3048268 | PT and aPTT and Fibrinogen panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.757 | 0 |
| 1092259 | Beta lactamase.extended spectrum [Presence] | LOINC | TRUE |  | 0.753 | 0 |
| 3964720 | Bacteria.extended spectrum beta lactamase (ESBL) [Presence] in Stool based on lab data | LOINC | TRUE |  | 0.750 | 0 |
| 3028334 | Neisseria gonorrhoeae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.747 | 10,740 |
| 46236183 | Bacillus cereus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.744 | 0 |
| 3041678 | Intrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.743 | 11,540 |
| 3051608 | Shigella sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.742 | 0 |
| 1091107 | Blood smear finding [Identifier] in Blood | LOINC | TRUE |  | 0.741 | 0 |
| 3043075 | Burkholderia sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.740 | 0 |
| 3045509 | PT and aPTT panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.740 | 160,480 |
| 3006863 | Aeromonas sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.739 | 80,560 |
| 3041106 | Extrinsic coagulation system thromboelastography panel - Blood | LOINC | TRUE |  | 0.739 | 11,540 |
| 3024740 | Streptococcus.beta-hemolytic [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.739 | 1,086,600 |
| 3031750 | Smear morphology panel - Blood | LOINC | TRUE |  | 0.738 | 65,850 |
| 3018760 | Blood smear finding [Identifier] in Blood by Light microscopy | LOINC | TRUE |  | 0.738 | 998,290 |
| 43055495 | Intrinsic coagulation factor activity 4 panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.737 | 0 |
| 1616369 | Campylobacter sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.737 | 0 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.735 | 0 |
| 3017803 | Neisseria meningitidis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.734 | 0 |
| 3044762 | Menorrhagia coagulation panel - Platelet poor plasma | LOINC | TRUE |  | 0.733 | 0 |
| 43055496 | Extrinsic coagulation factor activity 4 panel - Platelet poor plasma | LOINC | TRUE |  | 0.733 | 0 |
| 1617361 | Intravascular coagulation and fibrinolysis panel | LOINC | TRUE |  | 0.729 | 0 |
| 1176129 | Coagulation factor VII activity and inhibitor panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.729 | 0 |
| 36032226 | Coagulation factor XI activity and inhibitor panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.725 | 0 |
| 37398157 | Thrombophilia deoxyribonucleic marker screening test | SNOMED | TRUE |  | 0.723 | 0 |
| 3049242 | von Willebrand panel - Platelet poor plasma | LOINC | TRUE |  | 0.721 | 2,800 |
| 4143609 | Blood cell morphology | SNOMED | TRUE |  | 0.720 | 0 |
| 40480557 | Thrombophilia deoxyribonucleic acid marker screening test | SNOMED | TRUE |  | 0.717 | 0 |
| 3051257 | Erythrocyte morphology [Interpretation] in Urine sediment by Light microscopy Narrative | LOINC | TRUE |  | 0.704 | 154,800 |
| 3028315 | Blood smear finding positive [Identifier] in Blood by Light microscopy | LOINC | TRUE |  | 0.690 | 0 |
| 3015697 | Hemoglobin pattern [Interpretation] in Blood | LOINC | TRUE |  | 0.686 | 385,130 |
| 3048249 | Leukocytes+Platelets [Morphology] in Blood | LOINC | TRUE |  | 0.685 | 0 |
| 3008757 | Leukocyte morphology finding [Identifier] in Blood | LOINC | TRUE |  | 0.684 | 1,063,690 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5069 | -esblvi |  |  | 2661 | 1256 | 100% | name | 100 |  |  | N[713];A[57] | NEG 2% | -Bakteeri, laajakirjoista beta-laktamaasia tuottava, viljely |  |  |  | Extended spectrum beta-lactamase producing bacteria [Presence] in Specimen by Organism specific culture |
| 5070 | -lisämaksukiireellisenäpyydetyllenäytteelle |  |  | 801 | 721 | 100% | name | 100 |  |  | N[177] |  |  |  |  |  |  |
| 5071 | -lisävastaus2laskutuskuitatullenäytteelle |  |  | 641 | 604 | 100% | name | 100 |  |  | N[135] |  |  |  |  |  |  |
| 5072 | -lisävastauslaskutuskuitatullenäytteelle |  |  | 4384 | 3523 | 100% | name | 100 |  |  | N[880] |  |  |  |  |  |  |
| 5073 | -mdrsvi |  |  | 5345 | 2555 | 100% | name | 100 |  |  | N[1105];A[81] | NEG 23% | -Moniresistentit gramnegatiiviset sauvat, viljely |  |  |  | Multidrug resistant gram negative rods [Presence] in Specimen by Organism specific culture |
| 5074 | -vrevi |  |  | 11412 | 4120 | 100% | name | 100 |  |  | N[370];A[35] | NEG 12% | -Enterokokki, vankomysiiniresistentti, viljely |  |  |  | Enterococcus sp.vancomycin resistant [Presence] in Specimen by Organism specific culture |
| 5075 | b-morfo |  |  | 5181 | 4507 | 97% | name | 100 |  |  | N[677];A[30] |  | B -Solujen morfologinen tarkastelu |  | Blood |  | Blood smear morphology [Interpretation] in Blood |
| 5076 | b-trombot |  |  | 1568 | 1458 | 100% | name | 100 |  |  | N[19] |  | B -Tromboositaipumuksen selvittely |  | Blood |  | Thrombophilia panel - Blood |
| 5077 | lisävastauslaskutuskuitatullenäytteelle |  |  | 544 | 524 | 100% | name | 100 |  |  | N[100] |  |  |  |  |  |  |
| 5078 | p-trombot |  |  | 8368 | 7029 | 100% | name | 100 |  |  | N[1820];A[12] |  | P -Tromboositaipumuksen selvittely |  | Plasma |  | Thrombophilia panel - Plasma |
| 5079 | p-vuotot |  |  | 2132 | 1716 | 100% | name | 100 |  |  | N[329] |  | P -Vuototaipumuksen selvittely |  | Plasma |  | Coagulation disorder panel - Plasma |
| 5080 | pt-meeting |  |  | 13276 | 10531 | 100% | name | 100 |  |  | N[1017];A[36];AA[2761] |  | Pt-Potilastapauksen kliinispatologinen käsittely |  | Patient |  |  |
| 5081 | pt-näytteensaapuminenjakäsittely |  |  | 1323 | 731 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 5082 | u-bakteeri,virtsanäytteenjatkoviljely |  |  | 6177 | 2860 | 100% | name | 100 |  |  |  | NEG 5% |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 5083 | u-bakteeriviljely,seulottunäyte,jatkoviljely |  |  | 759 | 272 | 100% | name | 100 |  |  | A[440] |  |  |  | Urine |  | Bacteria identified in Urine by Culture |
| 5084 | u-partikkelienperuslaskenta,koneellinen |  |  | 16093 | 6866 | 100% | name | 100 |  |  | N[389] |  |  |  | Urine |  | Urinalysis microscopic panel - Urine by Automated count |
| 5085 | virtsanalb/kreasuhde | mg/mmol | mg/mmol | 6300 | 4828 | 65% | name+unit+values | 0 | [0.4, 0.5, 0.7, 0.9, 1.2, 1.7, 2.7, 4.7, 10.9] | AF[0,3] AM[0,3] | N[4571];H[1729] |  |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 5086 | virtsanalb/kreasuhde |  |  | 3329 | 2825 | 35% | name | 100 |  |  |  |  |  |  |  |  | Albumin/Creatinine [Ratio] in Urine |
| 5087 | virtsanbakteeriviljely |  |  | 13498 | 6448 | 100% | name | 100 |  |  | N[10];A[318] | NEG 37% |  |  |  |  | Bacteria identified in Urine by Culture |
| 5088 | virtsanbakteeriviljely,erikoisviljely |  |  | 540 | 335 | 100% | name | 100 |  |  |  | NEG 2% |  |  |  |  | Bacteria identified in Urine by Culture |
| 5089 | virtsanpartikkelienlaskenta(solut) |  |  | 3892 | 1779 | 100% | name | 100 |  |  |  |  |  |  |  |  | Urinalysis microscopic panel - Urine |
| 5090 | virtsanpartikkelienperuslaskenta |  |  | 10265 | 3293 | 100% | name | 100 |  |  | N[34] |  |  |  |  |  | Urinalysis microscopic panel - Urine |
| 5091 | virtsansolujenhl7-siirtoon | e6/l | e6/l | 5530 | 3080 | 94% | name+unit+values | 0 | [0.1, 0.3, 0.6, 0.9, 1.3, 2.1, 3.3, 5.9, 12.6] | AF[0,10] AM[0,10] MM[0,10] | N[1911];A[618];H[472] |  |  |  |  |  | Cells [#/volume] in Urine |
| 5092 | vrevi |  |  | 5662 | 1930 | 100% | name | 100 |  |  |  | NEG 2% |  | -Enterokokki, vankomysiiniresistentti, viljely |  |  | Enterococcus sp.vancomycin resistant [Presence] in Specimen by Organism specific culture |
| 5093 | ysköksenkolonisaatioviljely |  |  | 863 | 502 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Sputum by Culture |

