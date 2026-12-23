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
Here is group 194.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 1.000 | 1,860,420 |
| 1091762 | Alpha 1 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 1092292 | Alpha 2 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 1091526 | Gamma globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 3000185 | Iron saturation [Mass Fraction] in Serum or Plasma | LOINC | TRUE | % | 1.000 | 9,230,980 |
| 21494890 | Protein electrophoresis panel - 24 hour Urine | LOINC | TRUE |  | 1.000 | 2,370 |
| 3044927 | Protein electrophoresis panel - Urine | LOINC | TRUE |  | 1.000 | 10,820 |
| 3015399 | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 26,540 |
| 3007847 | Interleukin 2 Receptor Soluble [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.975 | 4,530 |
| 3043509 | Interleukin 2 receptor alpha chain soluble [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.949 | 1,040 |
| 3046569 | Transferrin receptor.soluble [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.945 | 42,230 |
| 3009814 | Iron saturation [Molar fraction] in Serum or Plasma | LOINC | TRUE | % | 0.941 | 308,110 |
| 3043723 | Beta 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.936 | 486,640 |
| 3043747 | Beta 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.934 | 489,520 |
| 3023465 | Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.933 | 2,355,980 |
| 3044138 | Interleukin 2 receptor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.933 | 0 |
| 46235736 | Interleukin 2 Receptor Soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.931 | 9,460 |
| 3044301 | Interleukin 2 Receptor Soluble [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.924 | 0 |
| 3015322 | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.922 | 2,246,980 |
| 3005229 | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.919 | 2,244,770 |
| 1091804 | Beta globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.914 | 0 |
| 3008512 | Albumin [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | g/L | 0.907 | 111,620 |
| 649439 | Interleukin 2 Receptor Soluble [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.902 | 0 |
| 3045561 | Albumin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.899 | 0 |
| 3031190 | Immunoelectrophoresis panel - 24 hour Urine | LOINC | TRUE |  | 0.894 | 2,000 |
| 40758424 | Protein electrophoresis and Immunoglobulins panel - Serum | LOINC | TRUE |  | 0.890 | 0 |
| 3037124 | Interleukin 2 [Units/volume] in Serum or Plasma | LOINC | TRUE |  | 0.888 | 0 |
| 3002590 | Prealbumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.888 | 8,740 |
| 1988791 | Gamma globulin [Mass/volume] in Serum or Plasma by Immunofixation | LOINC | TRUE | g/L | 0.887 | 0 |
| 3005719 | IgG [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.886 | 2,866,830 |
| 43055432 | Albumin/Protein.total [Pure mass fraction] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.886 | 49,490 |
| 3012584 | Beta 2 glycoprotein 1 [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.882 | 0 |
| 3009827 | Alpha-2-Macroglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.882 | 117,980 |
| 3048248 | Gamma 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.880 | 0 |
| 3046681 | Beta 2 globulin+Gamma globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.879 | 0 |
| 3053118 | Interleukin 2 receptor [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.879 | 1,040 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.878 | 76,920 |
| 3046948 | Albumin/Globulin [Mass Ratio] in Serum or Plasma by Electrophoresis | LOINC | TRUE | 1 | 0.878 | 99,050 |
| 3016782 | Immunoelectrophoresis panel - Serum | LOINC | TRUE |  | 0.877 | 76,720 |
| 3013201 | Beta-2-Microglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.877 | 409,800 |
| 3008366 | Immunoelectrophoresis panel - Urine | LOINC | TRUE |  | 0.876 | 14,550 |
| 3005166 | Alpha 1 globulin [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.875 | 55,930 |
| 3030511 | Albumin [Mass/volume] in 24 hour Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.874 | 0 |
| 3026285 | Alpha 1 antitrypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.873 | 522,450 |
| 3049125 | Alpha-1-Microglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.873 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.872 | 16,730,830 |
| 3010541 | Alpha 2 globulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.871 | 55,520 |
| 46235791 | Protein electrophoresis panel in Urine collected for unspecified duration | LOINC | TRUE |  | 0.871 | 0 |
| 3004789 | Transferrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.870 | 7,008,090 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.870 | 0 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.869 | 246,772,240 |
| 3009581 | Albumin [Mass/volume] in Synovial fluid by Electrophoresis | LOINC | TRUE | g/L | 0.868 | 0 |
| 3030664 | Beta 1 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.866 | 12,710 |
| 3021886 | Globulin [Mass/volume] in Serum | LOINC | TRUE | g/L | 0.866 | 12,450,240 |
| 44816699 | Transferrin receptor.soluble/log Ferritin index [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.864 | 14,490 |
| 3044821 | Beta 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.863 | 146,840 |
| 3007059 | Interleukin 2 receptor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.859 | 2,530 |
| 3008877 | Alpha-1-acid glycoprotein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.859 | 0 |
| 3026591 | Protein S Free Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.858 | 10,000 |
| 36305551 | Protein electrophoresis panel - Body fluid | LOINC | TRUE |  | 0.858 | 0 |
| 3010568 | Globulin [Mass/volume] in Plasma | LOINC | TRUE | g/L | 0.854 | 5,787,200 |
| 3020192 | Gamma globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.851 | 163,820 |
| 3046299 | Protein.monoclonal [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.848 | 952,780 |
| 3026848 | Alpha subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.848 | 10,230 |
| 3016520 | Beta globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.845 | 1,936,440 |
| 37208683 | Iron saturation in serum | SNOMED | TRUE |  | 0.840 | 0 |
| 3966294 | Protein electrophoresis and M protein isotype panel - 24 hour Urine | LOINC | TRUE |  | 0.837 | 0 |
| 37173307 | Protein S, free arbitrary concentration in plasma | SNOMED | TRUE |  | 0.835 | 0 |
| 3010043 | Alpha 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.833 | 146,640 |
| 37208684 | Iron saturation in plasma | SNOMED | TRUE |  | 0.827 | 0 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.826 | 35,660 |
| 3004268 | Protein electrophoresis panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.825 | 1,280 |
| 3966433 | Protein monoclonal panel 24Hr Urine | LOINC | TRUE |  | 0.824 | 0 |
| 3000804 | Protein S+Acarboxy Free Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.824 | 0 |
| 40760569 | Immunoelectrophoresis for 24 hour Urine | LOINC | TRUE |  | 0.822 | 0 |
| 3002346 | Protein S [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[iU]/L | 0.822 | 52,420 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.821 | 0 |
| 40759046 | IgM [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.821 | 0 |
| 3965721 | Protein electrophoresis and M protein isotype panel - Urine | LOINC | TRUE |  | 0.817 | 0 |
| 43054971 | Protein S Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.817 | 1,990 |
| 4251338 | Urine protein electrophoresis | SNOMED | TRUE |  | 0.816 | 46,330 |
| 3045699 | Interleukin 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.815 | 4,550 |
| 3023017 | Iron/Transferrin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | /10*6 | 0.815 | 166,840 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.814 | 324,020 |
| 37208861 | Transferrin mass concentration in serum | SNOMED | TRUE |  | 0.814 | 0 |
| 4274809 | Protein S, free assay | SNOMED | TRUE |  | 0.813 | 999,150 |
| 40763571 | Iron/Transferrin [Ratio] in Serum or Plasma | LOINC | TRUE | mmol/kg | 0.806 | 74,510 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.805 | 0 |
| 648872 | Transferrin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.803 | 0 |
| 3045398 | Protein.monoclonal [Units/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE |  | 0.803 | 1,530 |
| 3031114 | Protein.monoclonal/Protein.total in 24 hour Urine by Electrophoresis | LOINC | TRUE | % | 0.803 | 282,640 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.802 | 17,170,840 |
| 37208860 | Transferrin mass concentration in plasma | SNOMED | TRUE |  | 0.799 | 0 |
| 3032794 | Iron [Mass/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | ug/L | 0.799 | 0 |
| 3028938 | Iron [Mass/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | ug/L | 0.797 | 0 |
| 36303967 | Iron saturation goal Serum or Plasma | LOINC | TRUE |  | 0.796 | 105,460 |
| 3001182 | Protein S [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.793 | 6,750 |
| 3002906 | Protein S+Acarboxy Ag [Units/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.790 | 0 |
| 40759043 | IgG [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.789 | 0 |
| 3046859 | Protein.monoclonal/Protein.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.786 | 83,190 |
| 37170309 | sTfR (soluble transferrin receptor) mass concentration in serum | SNOMED | TRUE |  | 0.786 | 0 |
| 37161900 | Protein S arbitrary concentration in plasma | SNOMED | TRUE |  | 0.781 | 0 |
| 4136596 | Serum protein profile | SNOMED | TRUE |  | 0.778 | 0 |
| 3046728 | Iron [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.772 | 2,930 |
| 37171531 | Free protein S/total protein S ratio in plasma | SNOMED | TRUE |  | 0.771 | 0 |
| 3039818 | Protein.monoclonal [Mass/volume] in Urine by Electrophoresis | LOINC | TRUE | mg/L | 0.771 | 20,630 |
| 1176181 | Protein electrophoresis and M protein isotype panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 3029379 | Protein.monoclonal band 4 [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.768 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8498 | -trfesat | % | % | 63344 | 27750 | 99% | name+unit+values | 0.04 | [9, 13.1, 17, 20, 23, 26, 30, 34, 42] | AF[15,50] AM[15,50] MF[15,50] MM[15,50] | N[12109];A[5306];L[4069];H[1099] |  | -Transferriinin rautakyllästeisyys |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 8499 | -trfesat |  |  | 728 | 625 | 1% | name | 100 |  | AF[15,50] AM[15,50] | N[71];A[41] |  | -Transferriinin rautakyllästeisyys |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 8500 | du-prot-fr |  |  | 9283 | 4484 | 100% | name | 100 |  |  | N[1345];A[132] |  | dU-Proteiini, fraktiot |  | 24-hour urine | Fractions | Protein electrophoresis panel - 24 hour Urine |
| 8501 | du-proteiini,fraktiot |  |  | 253 | 189 | 100% | name | 100 |  |  |  |  |  |  | 24-hour urine |  | Protein electrophoresis panel - 24 hour Urine |
| 8502 | fp-transferriininrautakyllästeisyys | % | % | 5447 | 3140 | 99% | name+unit+values | 0 | [9, 13, 17, 20, 23, 26, 29, 34, 41] | AF[17,52] AM[17,52] | N[941];A[1442];L[235];H[15] |  |  |  | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 8503 | fp-transferriininrautakyllästeisyys,plasmasta | % | % | 190 | 151 | 100% | name+unit+values | 0 | [8, 12, 15, 18, 20, 23, 27, 32, 39] |  | A[76] |  |  |  | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 8504 | fp-transferriininrautasaturaatio | % | % | 730 | 600 | 98% | name+unit+values | 0.14 | [7, 11, 15, 17, 20, 23, 27, 31, 38] |  | A[306] |  |  |  | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 8505 | fp-trfesat | % | % | 98266 | 35128 | 98% | name+unit+values | 0.03 | [9, 13, 16, 19, 22, 25, 28, 33, 40] | AF[17,52] AM[17,52] MF[17,52] MM[17,52] | N[31921];A[12114];L[17265];H[2123] |  |  | -Transferriinin rautakyllästeisyys | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 8506 | fp-trfesat |  |  | 2401 | 1942 | 2% | name | 100 |  | AF[17,52] AM[17,52] | N[23] |  |  | -Transferriinin rautakyllästeisyys | Fasting plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 8507 | fs-transferiininrautakyllästeisyys |  |  | 3833 | 2212 | 100% | name+values | 41.04 | [0.08, 0.12, 0.15, 0.19, 0.22, 0.25, 0.28, 0.32, 0.4] | AF[0.15,0.45] AM[0.15,0.45] | N[818];A[812];L[359];H[69] |  |  |  | Fasting serum |  | Iron saturation [Ratio] in Serum or Plasma --fasting |
| 8508 | fs-transferiininrautakyllästeisyys,osatutk. |  |  | 123 | 99 | 100% | name+values | 0 | [0.09, 0.11, 0.16, 0.18, 0.21, 0.24, 0.27, 0.3, 0.36] | AF[0.15,0.45] AM[0.15,0.45] | N[86];A[37] |  |  |  | Fasting serum |  | Iron saturation [Ratio] in Serum or Plasma --fasting |
| 8509 | fs-transferiininrautakyllästeisyys,paastotilassa |  |  | 198 | 135 | 100% | name+values | 2.02 | [0.09, 0.14, 0.17, 0.21, 0.23, 0.28, 0.31, 0.34, 0.43] | AF[0.15,0.45] | N[56];A[61] |  |  |  | Fasting serum |  | Iron saturation [Ratio] in Serum or Plasma --fasting |
| 8510 | fs-transferriininrautakyllästeisyys | % | % | 148 | 132 | 24% | name+unit+values | 0 | [5, 8, 12, 17, 21, 24, 27, 32, 43] |  |  |  |  |  | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 8511 | fs-transferriininrautakyllästeisyys |  |  | 461 | 309 | 76% | name+values | 1.3 | [7, 10, 13, 17, 20, 23, 27, 31, 41] |  |  |  |  |  | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 8512 | fs-trfesat | % | % | 1915 | 1017 | 14% | name+unit+values | 0 | [7, 11, 14, 17, 20, 23, 27, 32, 39] | AF[17,52] AM[17,52] | A[7];L[67];H[11] |  |  | -Transferriinin rautakyllästeisyys | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 8513 | fs-trfesat | osuus | ratio | 11503 | 5198 | 81% | name+unit+values | 0 | [0.09, 0.13, 0.16, 0.19, 0.22, 0.25, 0.29, 0.34, 0.42] | AF[0.15,0.45] AM[0.15,0.45] MF[0.15,0.45] MM[0.15,0.45] | N[202];A[3842];L[46] |  |  | -Transferriinin rautakyllästeisyys | Fasting serum |  | Iron saturation [Ratio] in Serum or Plasma --fasting |
| 8514 | fs-trfesat |  |  | 692 | 439 | 5% | name | 100 |  | AF[0.15,0.45] AM[0.15,0.45] | A[143] |  |  | -Transferriinin rautakyllästeisyys | Fasting serum |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 8515 | interleukiini-2:nreseptori,liukoinen | u/ml | u/ml | 163 | 119 | 87% | name+unit+values | 0 | [23.2, 32.4, 38.7, 48.6, 62.3, 93.8, 247, 431, 777] |  | A[48] |  |  |  |  |  | Interleukin 2 receptor.soluble [Units/volume] in Serum or Plasma |
| 8516 | p-il2r | u/ml | u/ml | 8100 | 3122 | 99% | name+unit+values | 0.04 | [233, 280, 328, 383, 452, 545, 692, 965, 1808] | AF[160,620] AM[160,620] MF[160,620] MM[160,620] | N[2967];A[1531];L[52];H[1329] |  | P -Interleukiini-2:n reseptori, liukoinen |  | Plasma |  | Interleukin 2 receptor.soluble [Units/volume] in Serum or Plasma |
| 8517 | p-proteiinis,antigeeni,vapaa | % | % | 167 | 158 | 100% | name+unit+values | 0 | [82, 87, 95, 102, 107, 112, 118, 126, 136] | AF[56,130] | N[14];A[20] |  |  |  | Plasma |  | Protein S.free Ag [Units/volume] in Plasma |
| 8518 | p-ps-agv | % | % | 6028 | 5354 | 93% | name+unit+values | 0 | [65, 77, 84, 90, 96, 102, 109, 118, 131] | AF[56,130] AM[66,150] MF[50,137] MM[66,150] | N[2265];A[374];L[161];H[176] |  | P -Proteiini S, antigeeni, vapaa |  | Plasma |  | Protein S.free Ag [Units/volume] in Plasma |
| 8519 | p-ps-agv |  |  | 478 | 449 | 7% | name+values | 22.59 | [56, 72, 79, 85, 90, 98, 105, 114, 125] | AF[56,130] AM[70,145] | N[51];A[43];L[22] | ABOVE 3% | P -Proteiini S, antigeeni, vapaa |  | Plasma |  | Protein S.free Ag [Units/volume] in Plasma |
| 8520 | p-tfr | mg/l | mg/l | 204689 | 84473 | 92% | name+unit+values | 0.01 | [0.9, 1.5, 2.2, 2.6, 3, 3.4, 4, 4.8, 6.4] | AF[1.8,4.4] AM[1.8,4.7] MF[0,1.8] MM[0,1.8] | N[46683];A[44009];L[800];H[20802] |  | P -Transferriinireseptori, liukoinen |  | Plasma |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 8521 | p-tfr |  |  | 17356 | 12822 | 8% | name | 100 |  | AF[0,1.2] AM[0,1.4] MF[0,1.8] MM[0,1.8] | N[9800];A[32];H[29] | ABOVE <1%, BELOW 88% | P -Transferriinireseptori, liukoinen |  | Plasma |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 8522 | p-transferriininrautakyllästeisyys | % | % | 395 | 288 | 100% | name+unit+values | 0 | [8, 12, 16, 19, 22, 26, 29, 34, 42] | AF[12,61] AM[14,59] | N[61];A[99] |  |  |  | Plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 8523 | p-transferriininrautakyllästeisyys,fp-fe/tr,fp-fe/tran,fp-fe/trans | % | % | 628 | 423 | 100% | name+unit+values | 0 | [9, 13, 15, 18, 21, 24, 27, 32, 38] |  | L[123];H[7] |  |  |  | Plasma |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 8524 | p-transferriinireseptori | mg/l | mg/l | 2398 | 1454 | 52% | name+unit+values | 0 | [0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.3, 1.5, 2] | AF[0,1.2] AM[0,1.4] | N[148];A[669];H[58] |  |  |  | Plasma |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 8525 | p-transferriinireseptori |  |  | 2179 | 1859 | 48% | name+values | 11.66 | [2.2, 2.5, 2.8, 3, 3.4, 3.8, 4.3, 5.1, 6.3] | AF[1.7,4.1] AM[1.7,4.1] | N[1347];A[628] | BELOW 11% |  |  | Plasma |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 8526 | p-transferriinireseptori,liukoinen | mg/l | mg/l | 2963 | 2069 | 97% | name+unit+values | 0 | [0.9, 1.2, 1.9, 2.4, 2.8, 3.2, 3.8, 4.6, 6.2] | AF[1.8,4.6] | A[906] |  |  |  | Plasma |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 8527 | proteiini,fraktiot,seerumi |  |  | 448 | 209 | 100% | name | 100 |  |  |  |  |  |  |  |  | Protein electrophoresis panel - Serum |
| 8528 | proteiini,fraktiot,seerumista |  |  | 1357 | 396 | 100% | name | 100 |  |  |  |  |  |  |  |  | Protein electrophoresis panel - Serum |
| 8529 | s-alfa-1-fraktio | g/l | g/l | 4594 | 2077 | 98% | name+unit+values | 0 | [1.4, 1.6, 1.7, 1.9, 2.1, 2.4, 2.6, 2.9, 3.3] | AF[1,2.1] AM[1,2.1] | N[2686];A[827] |  |  |  | Serum |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma |
| 8530 | s-alfa-2-fraktio | g/l | g/l | 4589 | 2075 | 98% | name+unit+values | 0 | [5.5, 6, 6.4, 6.7, 7, 7.3, 7.6, 8.1, 8.9] | AF[5.1,8.1] AM[5.1,8.1] | N[2702];A[813] |  |  |  | Serum |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma |
| 8531 | s-beta-1-fraktio | g/l | g/l | 4579 | 2066 | 98% | name+unit+values | 0 | [3.5, 3.7, 3.9, 4.1, 4.2, 4.4, 4.6, 4.8, 5.2] | AF[3.8,5.8] AM[3.8,5.8] | N[2823];A[782] |  |  |  | Serum |  | Beta 1 globulin [Mass/volume] in Serum or Plasma |
| 8532 | s-beta-2-fraktio | g/l | g/l | 4550 | 2046 | 98% | name+unit+values | 0 | [1.9, 2.2, 2.4, 2.6, 2.8, 3.1, 3.4, 4, 4.9] | AF[0.9,3.4] AM[0.9,3.4] | N[2749];A[891] |  |  |  | Serum |  | Beta 2 globulin [Mass/volume] in Serum or Plasma |
| 8533 | s-gamma-fraktio | g/l | g/l | 3537 | 1622 | 98% | name+unit+values | 0 | [3.7, 5, 6.2, 7.1, 8.1, 9.1, 10.3, 11.8, 15.7] | AF[4.7,12.2] AM[4.7,12.2] | N[2225];A[1229] |  |  |  | Serum |  | Gamma globulin [Mass/volume] in Serum or Plasma |
| 8534 | s-gammafraktio | g/l | g/l | 1056 | 454 | 100% | name+unit+values | 0 | [3.2, 5.1, 7.2, 8.3, 9, 10.2, 11.5, 13.1, 17.4] |  | A[483] |  |  |  | Serum |  | Gamma globulin [Mass/volume] in Serum or Plasma |
| 8535 | s-il2r | u/ml | u/ml | 495 | 402 | 97% | name+unit+values | 0 | [47, 195, 296, 361, 445, 533, 642, 926, 1681] | AF[19.1,68.5] AM[19.1,68.5] | N[88];A[152];H[21] |  | S -Interleukin 2-reseptori |  | Serum |  | Interleukin 2 receptor.soluble [Units/volume] in Serum or Plasma |
| 8536 | s-prot-fr |  |  | 73748 | 29952 | 100% | name | 99.99 |  |  | N[11366];A[935] |  | S -Proteiini, fraktiot |  | Serum | Fractions | Protein electrophoresis panel - Serum |
| 8537 | s-proteiini,fraktiot |  |  | 3941 | 1947 | 100% | name | 100 |  |  | N[67] |  |  |  | Serum |  | Protein electrophoresis panel - Serum |
| 8538 | s-proteiini,fraktiot,seerumi |  |  | 395 | 82 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Protein electrophoresis panel - Serum |
| 8539 | s-proteiinifraktioidenalbumiinifraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [31.5, 34.1, 35.8, 37.3, 38.7, 39.8, 40.9, 42.6, 44] |  | A[218] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8540 | s-proteiinifraktioidenalfa-1-fraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [1.6, 2.1, 2.3, 2.4, 2.6, 2.8, 3, 3.2, 3.5] |  | A[57] |  |  |  | Serum |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma |
| 8541 | s-proteiinifraktioidenalfa-2-fraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [4.8, 5.4, 5.9, 6.2, 6.5, 6.8, 7, 7.4, 8.1] |  | A[82] |  |  |  | Serum |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma |
| 8542 | s-proteiinifraktioidenbeeta-1-fraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [3.2, 3.4, 3.6, 3.8, 4, 4.1, 4.3, 4.5, 4.9] |  | A[78] |  |  |  | Serum |  | Beta 1 globulin [Mass/volume] in Serum or Plasma |
| 8543 | s-proteiinifraktioidenbeeta-2-fraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [1.8, 2.1, 2.3, 2.6, 2.9, 3.1, 3.4, 3.7, 4.2] |  | A[77] |  |  |  | Serum |  | Beta 2 globulin [Mass/volume] in Serum or Plasma |
| 8544 | s-proteiinifraktioidengammafraktio | g/l | g/l | 342 | 84 | 100% | name+unit+values | 0 | [5.9, 7, 8, 9.1, 10.3, 11.5, 13.4, 17.6, 25] |  | A[195] |  |  |  | Serum |  | Gamma globulin [Mass/volume] in Serum or Plasma |
| 8545 | s-proteiinifraktioidenm-komponentti1 | g/l | g/l | 150 | 9 | 100% | name+unit | 0 |  |  | A[150] |  |  |  | Serum |  | M-protein [Mass/volume] in Serum or Plasma by Electrophoresis |
| 8546 | s-tfr | mg/l | mg/l | 84856 | 40329 | 98% | name+unit+values | 0 | [1, 1.2, 1.5, 1.9, 2.31, 2.8, 3.3, 4.1, 5.6] | AF[0.8,1.8] AM[0.8,1.8] MF[0.8,2.7] MM[0.8,1.8] | N[8563];A[17812];L[701];H[8443];HH[79] |  | S -Transferriinireseptori, liukoinen |  | Serum |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 8547 | s-tfr |  |  | 1564 | 1309 | 2% | name | 100 |  | AF[0.8,1.8] AM[0.8,1.8] | N[11];A[376] | ABOVE 12%, BELOW <1% | S -Transferriinireseptori, liukoinen |  | Serum |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 8548 | s-transferriinireseptori | mg/l | mg/l | 3526 | 2314 | 100% | name+unit+values | 0 | [2.3, 2.6, 2.9, 3.3, 3.6, 4, 4.5, 5.3, 7] | AF[1.7,4.1] | N[2214];L[19];H[1293] |  |  |  | Serum |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 8549 | s-transferriinireseptori,liukoinen | mg/l | mg/l | 144 | 105 | 100% | name+unit+values | 2.78 | [0.9, 1.1, 1.2, 1.3, 1.4, 1.6, 1.8, 2.2, 3.2] | AF[0.8,1.8] | N[109] |  |  |  | Serum |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 8550 | transferiininrautakyllästeisyys,seerumista,paastotilassa | osuus | osuus | 267 | 138 | 41% | name+unit+values | 0 | [0.09, 0.14, 0.18, 0.21, 0.24, 0.28, 0.31, 0.34, 0.43] |  | A[77] |  |  |  |  |  | Iron saturation [Ratio] in Serum or Plasma --fasting |
| 8551 | transferiininrautakyllästeisyys,seerumista,paastotilassa |  |  | 367 | 214 | 56% | name+values | 4.09 | [0.1, 0.13, 0.16, 0.18, 0.22, 0.25, 0.3, 0.34, 0.42] |  | A[73];L[30];H[8] |  |  |  |  |  | Iron saturation [Ratio] in Serum or Plasma --fasting |
| 8552 | transferriininrautakyllästeisyys | % | % | 4448 | 2485 | 90% | name+unit+values | 0 | [8, 11, 15, 18, 21, 24, 27, 32, 39] | AF[15,50] AM[15,50] | N[124];A[1332] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 8553 | transferriininrautakyllästeisyys |  |  | 511 | 445 | 10% | name+values | 11.55 | [8.1, 11.4, 14.6, 17.7, 20.1, 23.1, 26.9, 30.6, 36.6] |  |  |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 8554 | transferriininrautakyllästeisyys(fp-) | % | % | 612 | 459 | 97% | name+unit+values | 0 | [11, 15, 18, 21, 25, 28, 32, 37, 43] | AF[17,52] AM[17,52] | N[451];A[161] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma --fasting |
| 8555 | transferriinirautakyllästeisyys | % | % | 233 | 148 | 100% | name+unit+values | 0 | [8, 14, 16, 22, 26, 29, 32, 36, 42] |  | N[166];L[59];H[8] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 8556 | transferriinireseptori,liukoinen | mg/l | mg/l | 201 | 150 | 79% | name+unit+values | 0 | [1.6, 2.1, 2.4, 2.6, 2.8, 3, 3.1, 3.5, 4.2] | AF[1.8,4.4] AM[1.8,4.7] | N[174];A[27] |  |  |  |  |  | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma |
| 8557 | transferriinisaturaatio | % | % | 292 | 239 | 100% | name+unit+values | 0 | [7, 9.9, 12.6, 16, 19.1, 22.4, 26, 32.3, 39.2] |  | N[165] |  |  |  |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 8558 | trfesat | % | % | 140 | 103 | 100% | name+unit+values | 0 | [6.6, 12, 17, 21.5, 25, 29, 33, 39.7, 44.2] |  | N[52];L[21];H[7] |  |  | -Transferriinin rautakyllästeisyys |  |  | Iron saturation [Mass Fraction] in Serum or Plasma |
| 8559 | u-prot-fr |  |  | 4807 | 4031 | 100% | name | 100 |  |  | N[283];A[27] |  | U -Proteiini, fraktiot |  | Urine | Fractions | Protein electrophoresis panel - Urine |
| 8560 | u-proteiini,fraktiot |  |  | 116 | 98 | 100% | name | 100 |  |  | N[13] |  |  |  | Urine |  | Protein electrophoresis panel - Urine |

