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
  - **A code that tests for several analytes or pathogens at once is a panel, not its first one.** When the name or `LongName` joins them (`ja`, `+`, or an abbreviation built from several, such as a respiratory test for influenza A and B and SARS-CoV-2), take the panel that covers all of them; mapping it to one of them silently drops the others.
  - **A row with no unit and no values of a bundle code is the order, not a value.** The same `TEST_NAME` often also arrives with a unit and numbers (a component reported under the panel's code); that does not make the empty row a component. If the code orders a bundle, answer the panel for the row with no unit and no values, whatever its other rows are.
  - **The cells of a body fluid** (`Li-`, `Pf-`, `Sy-`, `As-`, `Pd-Solut`: *solut*, cells) are counted and classified together; for the row with no unit and no values, take the fluid's `Cell count panel` when the candidates offer one, not `Cells [#/volume]`.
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
Here is group 220.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 1.000 | 15,315,560 |
| 3008607 | Semen analysis panel | LOINC | TRUE |  | 0.933 | 6,430 |
| 3047189 | Immunofixation for 24 hour Urine | LOINC | TRUE |  | 0.895 | 30,790 |
| 3017704 | Immunofixation for Urine | LOINC | TRUE |  | 0.879 | 214,990 |
| 3049200 | Immunofixation for 24 hour Urine Narrative | LOINC | TRUE |  | 0.874 | 3,390 |
| 3034212 | Protein Fractions [Interpretation] in Urine by Immunofixation | LOINC | TRUE |  | 0.861 | 40,640 |
| 3044503 | IgG [Presence] in 24 hour Urine by Immunofixation | LOINC | TRUE |  | 0.857 | 0 |
| 3053294 | Immunofixation for Urine Narrative | LOINC | TRUE |  | 0.856 | 10,520 |
| 3038222 | Protein Fractions [Interpretation] in Serum or Plasma by Immunofixation | LOINC | TRUE |  | 0.854 | 300,300 |
| 3045239 | IgM [Presence] in 24 hour Urine by Immunofixation | LOINC | TRUE |  | 0.849 | 0 |
| 40757362 | Semen analysis fertility panel | LOINC | TRUE |  | 0.847 | 3,960 |
| 3045219 | Protein Fractions [Interpretation] in Specimen by Immunofixation | LOINC | TRUE |  | 0.842 | 36,160 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.833 | 125,016,930 |
| 3048933 | Protein Fractions [Interpretation] in Urine by Immunofixation Narrative | LOINC | TRUE |  | 0.829 | 29,760 |
| 3034112 | Fetal cell screen [Interpretation] in Blood | LOINC | TRUE |  | 0.827 | 13,630 |
| 3026687 | IgG [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.826 | 9,580 |
| 3050745 | Protein Fractions [Interpretation] in Serum or Plasma by Immunofixation Narrative | LOINC | TRUE |  | 0.823 | 47,310 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.821 | 5,911,060 |
| 3044484 | IgA [Presence] in 24 hour Urine by Immunofixation | LOINC | TRUE |  | 0.821 | 0 |
| 4310464 | Urine immunofixation | SNOMED | TRUE |  | 0.820 | 0 |
| 3050441 | Protein Fractions [Interpretation] in Specimen by Immunofixation Narrative | LOINC | TRUE |  | 0.818 | 9,000 |
| 3037756 | Immunofixation for Serum or Plasma | LOINC | TRUE |  | 0.817 | 441,910 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.817 | 0 |
| 3012355 | IgG [Presence] in Urine by Immunofixation | LOINC | TRUE |  | 0.816 | 0 |
| 3009762 | IgM [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.814 | 10,130 |
| 3023318 | IgM [Presence] in Urine by Immunofixation | LOINC | TRUE |  | 0.813 | 0 |
| 3052992 | Immunofixation for Serum or Plasma Narrative | LOINC | TRUE |  | 0.812 | 39,130 |
| 4106543 | Complete semen analysis | SNOMED | TRUE |  | 0.810 | 652,380 |
| 4040728 | Semen analysis | SNOMED | TRUE |  | 0.807 | 7,670 |
| 3040042 | pH of 4 hour Urine | LOINC | TRUE | [pH] | 0.804 | 0 |
| 4309124 | Serum immunofixation | SNOMED | TRUE |  | 0.799 | 11,300 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.796 | 4,841,100 |
| 3020508 | IgA [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.795 | 8,060 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.791 | 613,875,770 |
| 37020081 | Noninvasive prenatal fetal aneuploidy and microdeletion panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.789 | 0 |
| 3015501 | pH of 24 hour Urine | LOINC | TRUE | [pH] | 0.786 | 81,270 |
| 4038339 | Gene mutation analysis | SNOMED | TRUE |  | 0.786 | 154,250 |
| 46234980 | Fetal Y chromosome [Interpretation] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.785 | 31,310 |
| 3041893 | Gene XXX mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.782 | 6,390 |
| 3964861 | Semen and urine analysis fertility panel - Specimen | LOINC | TRUE |  | 0.781 | 0 |
| 40761501 | Specimen pH acceptable of Urine | LOINC | TRUE |  | 0.780 | 150,700 |
| 3040007 | pH of 2 hour Urine | LOINC | TRUE | [pH] | 0.775 | 0 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.774 | 44,370 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.773 | 1,890 |
| 46257465 | Fetal chromosomal aneuploidy (eg, trisomy 21, monosomy X) genomic sequence analysis panel, circulating cell-free fetal DNA in maternal blood, must include analysis of chromosomes 13, 18, and 21 | CPT4 | TRUE |  | 0.770 | 1,998,680 |
| 21492679 | HBB gene full mutation analysis [Identifier] in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.770 | 0 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.769 | 2,700 |
| 3035792 | Gene XXX targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.765 | 5,740 |
| 46236733 | Noninvasive prenatal fetal 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.760 | 0 |
| 46234957 | Fetal Chromosome X and Y aneuploidy [interpretation] based on dosage of chromosome-specific cell-free DNA in Maternal plasma | LOINC | TRUE |  | 0.760 | 27,390 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.758 | 15,180,960 |
| 1761781 | IDH1 gene exon 4 targeted mutation analysis [Presence] in Blood or Marrow by Molecular genetics method | LOINC | TRUE |  | 0.757 | 0 |
| 43533989 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free DNA | LOINC | TRUE |  | 0.757 | 11,590 |
| 46236298 | ANG gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.756 | 0 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.756 | 2,670 |
| 3011482 | Spermatozoa motility and count panel | LOINC | TRUE |  | 0.753 | 6,330 |
| 3041430 | GLA gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.753 | 0 |
| 3052926 | Gene mutations tested for [#] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.752 | 2,220 |
| 46236732 | Noninvasive prenatal fetal 13 and 18 and 21 aneuploidy panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.751 | 3,640 |
| 1761371 | IDH2 gene exon 4 targeted mutation analysis [Presence] in Blood or Marrow by Molecular genetics method | LOINC | TRUE |  | 0.750 | 0 |
| 1617152 | Noninvasive prenatal fetal aneuploidy and 22q11.2 deletion panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.750 | 0 |
| 36031843 | Gene XXX mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.748 | 0 |
| 46235713 | Fetal Chromosome 21 trisomy [Interpretation] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA Qualitative | LOINC | TRUE |  | 0.748 | 17,760 |
| 3030682 | Semen analysis post vasectomy panel | LOINC | TRUE |  | 0.745 | 1,660 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.745 | 237,200 |
| 3039264 | MT-TK gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.744 | 0 |
| 4055298 | Urine pH test | SNOMED | TRUE |  | 0.742 | 6,066,250 |
| 46235497 | Fetal Chromosome 13 trisomy [Interpretation] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA Qualitative | LOINC | TRUE |  | 0.740 | 17,760 |
| 46235160 | Noninvasive prenatal fetal aneuploidy and microdeletion panel based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific circulating cell free (ccf) DNA | LOINC | TRUE |  | 0.740 | 0 |
| 46235715 | Fetal Chromosome 18 trisomy [Interpretation] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA Qualitative | LOINC | TRUE |  | 0.739 | 17,760 |
| 1988594 | MET gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.739 | 0 |
| 40765090 | Chromosome analysis panel - Blood from Fetus by G-banded | LOINC | TRUE |  | 0.737 | 0 |
| 40768790 | Lung Pathology biopsy report | LOINC | TRUE |  | 0.737 | 0 |
| 46236725 | Fetal Chromosome 21 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.737 | 0 |
| 46235339 | Cell-free DNA.fetal/Cell-free DNA.total in Plasma cell-free DNA by Dosage of chromosome-specific cfDNA Narrative | LOINC | TRUE |  | 0.734 | 17,100 |
| 42628023 | Fetal chromosomal microdeletion(s) genomic sequence analysis (eg, DiGeorge syndrome, Cri-du-chat syndrome), circulating cell-free fetal DNA in maternal blood | CPT4 | TRUE |  | 0.733 | 254,480 |
| 21492408 | Fetal Microdeletions risk [interpretation] in Plasma cell-free DNA Qualitative by Sequencing | LOINC | TRUE |  | 0.730 | 3,700 |
| 3049875 | Spermatozoa morphology panel | LOINC | TRUE |  | 0.730 | 0 |
| 1617363 | Noninvasive prenatal fetal aneuploidy panel - Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.729 | 0 |
| 46236726 | Fetal Chromosome 18 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.729 | 0 |
| 36305055 | Fetal 22q11.2 deletion risk [Interpretation] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA Qualitative | LOINC | TRUE |  | 0.729 | 0 |
| 3038971 | TH gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.723 | 0 |
| 3051038 | Chromosome [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.722 | 20,870 |
| 4211232 | Semen analysis, motility and count | SNOMED | TRUE |  | 0.720 | 113,630 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.719 | 0 |
| 4043595 | Semen examination - general | SNOMED | TRUE |  | 0.709 | 232,050 |
| 46235180 | Neurology study | LOINC | TRUE |  | 0.696 | 0 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.694 | 0 |
| 43531406 | Microscopic examination of cell block of sputum specimen | SNOMED | TRUE |  | 0.687 | 0 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.685 | 17,650 |
| 40768792 | Brain Pathology biopsy report | LOINC | TRUE |  | 0.685 | 0 |
| 43531409 | Microscopic examination of cell block of urine specimen | SNOMED | TRUE |  | 0.681 | 0 |
| 43531402 | Microscopic examination of cell block of specimen from lymph node | SNOMED | TRUE |  | 0.670 | 0 |
| 43531404 | Microscopic examination of cell block of specimen from pancreas | SNOMED | TRUE |  | 0.669 | 0 |
| 43530787 | Microscopic cytologic examination of specimen from nervous system | SNOMED | TRUE |  | 0.664 | 0 |
| 43531397 | Microscopic examination of cell block of specimen from liver | SNOMED | TRUE |  | 0.660 | 0 |
| 37168696 | Presence of carcinoma in situ at parenchymal surgical margin in resected specimen of lung | SNOMED | TRUE |  | 0.653 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.651 | 0 |
| 43531400 | Microscopic examination of cell block of specimen from kidney | SNOMED | TRUE |  | 0.646 | 0 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.645 | 0 |
| 4184058 | Lung, parenchymal surgical margin, involved by tumor | SNOMED | TRUE |  | 0.642 | 0 |
| 43531401 | Microscopic examination of cell block of specimen from lower gastrointestinal tract | SNOMED | TRUE |  | 0.642 | 0 |
| 37160176 | Surgical margin involved by primary malignant neoplasm of lung in resected lung specimen | SNOMED | TRUE |  | 0.641 | 0 |
| 2213215 | Cytopathology, concentration technique, smears and interpretation (eg, Saccomanno technique) | CPT4 | TRUE |  | 0.641 | 3,995,240 |
| 37160309 | Presence of primary malignant neoplasm of lung at vascular surgical margin in resected lung specimen | SNOMED | TRUE |  | 0.640 | 0 |
| 40756845 | Macroscopic examination, dissection, and preparation of tissue for non-microscopic analytical studies (eg, nucleic acid-based molecular studies); in conjunction with a touch imprint, intraoperative consultation, or frozen section, each tis... (Deprecated) | CPT4 | TRUE |  | 0.640 | 2,720 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.638 | 57,870 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.638 | 0 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.637 | 0 |
| 37168697 | Presence of lepidic component of carcinoma at parenchymal surgical margin in resected specimen of lung | SNOMED | TRUE |  | 0.637 | 0 |
| 40762347 | Cytologist who read Cyto stain of Specimen | LOINC | TRUE |  | 0.635 | 0 |
| 4184057 | Lung, vascular surgical margin, involved by tumor | SNOMED | TRUE |  | 0.632 | 0 |
| 37167619 | Surgical margin closest to primary malignant neoplasm in lung resection specimen | SNOMED | TRUE |  | 0.629 | 0 |
| 2213280 | Level I - Surgical pathology, gross examination only | CPT4 | TRUE |  | 0.628 | 5,702,030 |
| 37167618 | Presence of in situ neoplasm at parenchymal surgical margin in resected lung specimen | SNOMED | TRUE |  | 0.626 | 0 |
| 37168695 | Presence of carcinoma in situ at bronchial surgical margin in resected specimen of lung | SNOMED | TRUE |  | 0.626 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.624 | 0 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.624 | 2,719,960 |
| 42869893 | Pathology report.section heading | LOINC | TRUE |  | 0.612 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.612 | 0 |
| 35226096 | Metastasis to central nervous system | Cancer Modifier | TRUE |  | 0.593 | 439,820 |
| 3012320 | Pathologist interpretation of Cerebral spinal fluid tests | LOINC | TRUE |  | 0.559 | 9,560 |
| 43531312 | Microscopic cytologic examination of smear of specimen from nervous system prepared using Papanicolaou technique | SNOMED | TRUE |  | 0.539 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9705 | -histologinensolublokkisytologisestanäytteestä |  |  | 334 | 281 | 100% | name | 100 |  |  | N[64] |  |  |  |  |  | Pathology study in Cytology specimen by Cell block |
| 9706 | -lisämaksukiireellisenäpyydetyllenäytteelle |  |  | 801 | 721 | 100% | name | 100 |  |  | N[177] |  |  |  |  |  |  |
| 9707 | -lisätutkimuspyyntöaiemmintutkitullenäytteelle |  |  | 191 | 176 | 100% | name | 100 |  |  | N[63] |  |  |  |  |  |  |
| 9708 | -lisävastaus2laskutuskuitatullenäytteelle |  |  | 641 | 604 | 100% | name | 100 |  |  | N[135] |  |  |  |  |  |  |
| 9709 | -lisävastaus3laskutuskuitatullenäytteelle |  |  | 119 | 117 | 100% | name | 100 |  |  | N[26] |  |  |  |  |  |  |
| 9710 | -lisävastauslaskutuskuitatullenäytteelle |  |  | 4384 | 3523 | 100% | name | 100 |  |  | N[880] |  |  |  |  |  |  |
| 9711 | b-niptdel |  |  | 388 | 342 | 100% | name | 100 |  |  | N[10] |  | B -Sikiön trisomia- ja mikrodeleetiotutkimus äidin verinäytteestä |  | Blood |  | Fetal trisomy and microdeletion panel - Maternal Blood |
| 9712 | b-nipttri |  |  | 2476 | 2222 | 96% | name | 100 |  |  | N[399] |  | B -Sikiön trisomiatutkimus äidin verinäytteestä |  | Blood |  | Fetal trisomy panel - Maternal Blood |
| 9713 | b-pvk+t,osatutkimusb-morfonosatutkimukselle |  |  | 7455 | 6469 | 100% | name | 100 |  |  | A[129] |  |  |  | Blood |  | CBC panel - Blood |
| 9714 | b-talteen.kttutkimusnäytteille |  |  | 134 | 95 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 9715 | cn-pad |  |  | 165 | 157 | 100% | name | 100 |  |  | N[41] |  | Cn-Keskushermoston erillinen neuropatologinen tutkimus, obduktionäyte |  | Central nervous system |  | Pathology study in Central nervous system |
| 9716 | du-immfix |  |  | 3538 | 1963 | 100% | name | 100 |  |  | N[769];A[92] |  | dU-Immunofiksaatiotutkimus |  | 24-hour urine |  | Immunofixation [Interpretation] in 24 hour Urine |
| 9717 | immunofiksaatiotutkimus,seerumi |  |  | 150 | 88 | 100% | name | 100 |  |  |  |  |  |  |  |  | Immunofixation [Interpretation] in Serum |
| 9718 | kudoksenhistologinentutkimus,pienikudosnäyte |  |  | 2104 | 1324 | 100% | name | 100 |  |  | A[322] |  |  |  |  |  | Surgical pathology study in Tissue |
| 9719 | kudosnäytteenhistologinentutkimus,pienikudosnäyte |  |  | 4570 | 3066 | 100% | name | 100 |  |  | N[181];A[465] |  |  |  |  |  | Surgical pathology study in Tissue |
| 9720 | lisälausuntotutkimukselle |  |  | 465 | 356 | 100% | name | 100 |  |  | A[230] |  |  |  |  |  |  |
| 9721 | lisävastauslaskutuskuitatullenäytteelle |  |  | 544 | 524 | 100% | name | 100 |  |  | N[100] |  |  |  |  |  |  |
| 9722 | lu-pad |  |  | 2366 | 1653 | 100% | name | 100 |  |  | N[488];A[14];AA[657] |  | Lu-Keuhkon histologinen tutkimus, parenkyymitaudin selvittely; Lu-Keuhkon parenkyymitaudin selvittely, biopsianäyte |  | Lung |  | Surgical pathology study in Lung |
| 9723 | mutaatiotutkimus,kudos |  |  | 106 | 94 | 100% | name | 100 |  |  |  |  |  |  |  |  | Gene mutation analysis [Identifier] in Tissue |
| 9724 | mutaatiotutkimus,veri |  |  | 150 | 140 | 100% | name | 100 |  |  |  |  |  |  |  |  | Gene mutation analysis [Identifier] in Blood |
| 9725 | p-talteen.kttutkimusnäytteille |  |  | 306 | 157 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |  |
| 9726 | perustutkimus,esitiedot |  |  | 7384 | 4810 | 100% | name | 100 |  |  | N[982] |  |  |  |  |  |  |
| 9727 | perustutkimus,esitiedot(360u-tutkesi) |  |  | 273 | 209 | 100% | name | 100 |  |  | N[273] |  |  |  |  |  |  |
| 9728 | perustutkimus,esitiedot(u-tutkesi) |  |  | 655 | 486 | 100% | name | 100 |  |  | N[655] |  |  |  |  |  |  |
| 9729 | pt-sper-1 |  |  | 766 | 664 | 99% | name | 98.83 |  |  | N[60];A[15] | POS 4%, NEG 21% | Pt-Siemennestetutkimus, suppea |  | Patient |  | Semen analysis panel - Semen |
| 9730 | pt-sper-2 |  |  | 516 | 435 | 93% | name | 100 |  |  | N[28] |  | Pt-Siemennestetutkimus, laaja |  | Patient |  | Semen analysis panel - Semen |
| 9731 | pt-sper-3 |  |  | 745 | 645 | 100% | name | 100 |  |  |  |  | Pt-Siemennestetutkimus, laaja lisätutkimuksin |  | Patient |  | Semen analysis panel - Semen |
| 9732 | pt-tutkimusnäyte2 |  |  | 110 | 70 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 9733 | pt-tutkimusnäyte3 |  |  | 341 | 38 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 9734 | s-immfix | form | form | 287 | 233 | 2% | name+unit | 100 |  |  |  |  | S -Immunofiksaatiotutkimus |  | Serum |  | Immunofixation [Interpretation] in Serum |
| 9735 | s-immfix |  |  | 15667 | 9229 | 98% | name | 100 |  |  | N[1800];A[385] |  | S -Immunofiksaatiotutkimus |  | Serum |  | Immunofixation [Interpretation] in Serum |
| 9736 | s-immunofiksaatiotutkimus |  |  | 730 | 545 | 100% | name | 100 |  |  | N[23];A[31] |  |  |  | Serum |  | Immunofixation [Interpretation] in Serum |
| 9737 | s-talteen.kttutkimusnäytteille |  |  | 298 | 157 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 9738 | sikiöperäisendna:ntutkimusäidinverinäytteestä |  |  | 219 | 163 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cell-free fetal DNA [Interpretation] in Maternal Blood |
| 9739 | ts-histologinentutkimus,1-3kudosnäytettä |  |  | 160 | 153 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Tissue |
| 9740 | ts-histologinentutkimus,1-3näytettä |  |  | 948 | 587 | 100% | name | 100 |  |  | N[553] |  |  |  | Tissue |  | Surgical pathology study in Tissue |
| 9741 | ts-kudosnäytteenhistologinentutkimus,pienikudosnäyte |  |  | 3013 | 1835 | 100% | name | 100 |  |  | A[534] |  |  |  | Tissue |  | Surgical pathology study in Tissue |
| 9742 | ts-pad-1 |  |  | 274076 | 151330 | 100% | name | 100 |  |  | N[26649];A[2125];AA[8620] |  | Ts-Kudosnäytteen histologinen tutkimus, 1-3 eriteltyä pientä näytettä, samaan kokonaisuuteen kuuluvia |  | Tissue |  | Surgical pathology study in Tissue |
| 9743 | ts-pad-2 |  |  | 10499 | 9053 | 100% | name | 100 |  |  | N[381];A[14];AA[208] |  | Ts-Kudosnäytteen histologinen tutkimus, 4 tai useampia eriteltyjä pieniä näytteitä |  | Tissue |  | Surgical pathology study in Tissue |
| 9744 | ts-padcns |  |  | 1224 | 1021 | 100% | name | 100 |  |  | N[35] |  | Ts-Keskushermoston histologinen tutkimus, kirurginen näyte |  | Tissue |  | Surgical pathology study in Central nervous system |
| 9745 | ts-yksinkertainenhistologinentutkimus(perusterv |  |  | 519 | 455 | 100% | name | 100 |  |  | N[186] |  |  |  | Tissue |  | Surgical pathology study in Tissue |
| 9746 | ts-yksinkertainenhistologinentutkimus(perusterv.huolto)turku |  |  | 1471 | 1364 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Tissue |
| 9747 | ts-yksinkertainenhistologinentutkimus(perusterveyshuolto) |  |  | 147 | 119 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Surgical pathology study in Tissue |
| 9748 | u-immfix |  |  | 3801 | 2298 | 100% | name | 100 |  |  | N[147];A[16] |  | U -Immunofiksaatiotutkimus |  | Urine |  | Immunofixation [Interpretation] in Urine |
| 9749 | u-ph,huumetutkimuksiin |  |  | 313 | 252 | 100% | name+values | 5.43 | [5.5, 5.5, 5.5, 6, 6.5, 6.5, 6.5, 7, 7.5] |  | N[11] |  |  |  | Urine |  | pH of Urine |

