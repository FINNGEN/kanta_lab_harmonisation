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
Here is group 79.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 1.000 | 362,010,460 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 2,559,630 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 33,315,770 |
| 3027475 | Erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 1.000 | 91,870 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 1.000 | 10,082,680 |
| 3029187 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 2,860,760 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 79,800 |
| 3002869 | Propylene glycol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3020876 | Protein [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 1.000 | 1,339,360 |
| 3020630 | Protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 233,663,530 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 18,259,490 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 1.000 | 38,093,470 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 73,560,830 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 76,920 |
| 3045462 | Protein/Creatinine [Ratio] in Urine | LOINC | TRUE | kg/mol | 1.000 | 225,930 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.987 | 7,160 |
| 3029435 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.961 | 1,930 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.960 | 0 |
| 3017840 | Spermatozoa Motile/Spermatozoa in Semen | LOINC | TRUE | % | 0.958 | 34,470 |
| 648637 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.957 | 0 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.956 | 0 |
| 3020287 | Protein C actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.956 | 80,090 |
| 42529224 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.955 | 5,650 |
| 42870364 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ng/L | 0.944 | 4,964,660 |
| 3001582 | Protein/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.943 | 6,359,740 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.943 | 1,410 |
| 1469712 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ng/L | 0.941 | 0 |
| 3011705 | Protein [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.941 | 1,065,270 |
| 3033812 | Protein [Mass/time] in 12 hour Urine | LOINC | TRUE | g/(24.h) | 0.937 | 0 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.935 | 3,715,660 |
| 649308 | Natriuretic peptide.B prohormone N-Terminal [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.935 | 0 |
| 3023078 | Propylene glycol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.933 | 3,180 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.933 | 0 |
| 42529225 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.932 | 0 |
| 40762085 | Protein [Mass/time] in 18 hour Urine | LOINC | TRUE | g/(24.h) | 0.931 | 0 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 1,509,540 |
| 3038404 | Protein/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | kg/mol | 0.930 | 15,480 |
| 3040816 | Protein [Mass/time] in 1 hour Urine | LOINC | TRUE | g/(24.h) | 0.929 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.927 | 0 |
| 3012986 | Erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.927 | 21,630 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.925 | 4,420 |
| 3028129 | Nucleated erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.923 | 12,080 |
| 3037384 | Protein C actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.922 | 29,520 |
| 42529228 | Prolactin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*-3.[iU]/L | 0.922 | 0 |
| 3010409 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.920 | 14,509,840 |
| 1616424 | Nucleated erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.918 | 0 |
| 3028250 | Protein [Mass/time] in 6 hour Urine | LOINC | TRUE | g/(24.h) | 0.916 | 151,250 |
| 1469767 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Body fluid by Immunoassay | LOINC | TRUE | ng/L | 0.916 | 0 |
| 3017756 | Protein [Units/volume] in Urine | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 999,130 |
| 3002022 | Protein C Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.913 | 40,750 |
| 3007238 | Nucleated erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.913 | 20,005,040 |
| 3010910 | Erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.910 | 11,519,080 |
| 3053322 | Second trimester quad maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.910 | 4,920 |
| 3006135 | Nucleated erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.908 | 9,040,580 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.907 | 1,300 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.906 | 0 |
| 3034708 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood | LOINC | TRUE | % | 0.902 | 9,465,980 |
| 3015637 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 3002864 | Erythrocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.900 | 4,886,040 |
| 44816844 | Macroprolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.899 | 0 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.898 | 221,540 |
| 3031042 | Nucleated cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.893 | 43,730 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.892 | 3,715,640 |
| 3037791 | Protein/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.892 | 161,310 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.890 | 827,210 |
| 3036669 | Protein S actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.890 | 118,250 |
| 3027225 | Protein nitrogen [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.889 | 0 |
| 3039271 | Protein [Mass/time] in 12 hour Urine --resting | LOINC | TRUE | g/(24.h) | 0.889 | 0 |
| 3031569 | Natriuretic peptide B [Mass/volume] in Blood | LOINC | TRUE | ng/L | 0.887 | 11,995,540 |
| 3005897 | Protein [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.886 | 129,934,090 |
| 37208677 | Protein mass concentration in urine | SNOMED | TRUE |  | 0.886 | 0 |
| 3052191 | Erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*15/L | 0.886 | 0 |
| 3001237 | Protein [Mass/volume] in 12 hour Urine | LOINC | TRUE | mg/L | 0.885 | 39,890 |
| 1469680 | Protein [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.885 | 0 |
| 3011960 | Natriuretic peptide B [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.885 | 6,007,880 |
| 3040443 | Protein [Mass/time] in 12 hour Urine --upright | LOINC | TRUE | g/(24.h) | 0.884 | 0 |
| 3008392 | Creatinine/Protein [Mass Ratio] in Urine | LOINC | TRUE |  | 0.884 | 64,610 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.883 | 21,201,480 |
| 37171137 | Protein mass concentration in 24 hr urine | SNOMED | TRUE |  | 0.883 | 0 |
| 3022976 | Prolactin [Units/volume] in Serum or Plasma by 3rd IS | LOINC | TRUE |  | 0.882 | 0 |
| 3035511 | Protein [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.881 | 154,850 |
| 646651 | Prolactin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.879 | 220,404,730 |
| 3007399 | Protein C Ag [Mass/volume] in Platelet poor plasma | LOINC | TRUE |  | 0.878 | 1,930 |
| 646827 | Protein/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.877 | 0 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.877 | 0 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.876 | 211,150 |
| 647761 | Protein [Measurement] in Urine | LOINC | FALSE |  | 0.876 | 0 |
| 3027017 | Erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*12/L | 0.875 | 83,150 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.875 | 9,380 |
| 3015481 | Prolactin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.874 | 97,750 |
| 645788 | Propylene glycol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.872 | 0 |
| 40765176 | Nucleated erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.872 | 0 |
| 3019314 | Propylene glycol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.871 | 0 |
| 3027318 | Ethylene glycol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 40761514 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Automated count | LOINC | TRUE | % | 0.866 | 71,043,200 |
| 40765009 | Nucleated erythrocytes [#/volume] in Blood from Fetus by Automated count | LOINC | TRUE | 10*9/L | 0.865 | 0 |
| 3003311 | Nucleated erythrocytes/Leukocytes [Ratio] in Blood by Manual count | LOINC | TRUE | % | 0.864 | 16,986,780 |
| 40763732 | Protein/Creatinine [Mass Ratio] in 12 hour Urine | LOINC | TRUE | /10*3 | 0.864 | 26,180 |
| 3006032 | Nucleated erythrocytes [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.864 | 49,780 |
| 3053291 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid | LOINC | TRUE | % | 0.862 | 2,380,050 |
| 37173249 | Protein/creatinine mass concentration ratio in urine | SNOMED | TRUE |  | 0.861 | 0 |
| 3019599 | Protein S actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.859 | 19,870 |
| 3047130 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --3rd tube | LOINC | TRUE | 10*6/L | 0.859 | 0 |
| 1092445 | Erythrocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.857 | 0 |
| 3010144 | Erythrocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.857 | 24,580 |
| 3000955 | Protein/Creatinine [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.857 | 110,860 |
| 40769422 | Nucleated erythrocytes/Leukocytes [Ratio] in Cord blood | LOINC | TRUE | % | 0.856 | 0 |
| 3030814 | Protein [Interpretation] in Urine | LOINC | TRUE |  | 0.856 | 7,230 |
| 3038276 | Urea/Creatinine [Ratio] in Urine | LOINC | TRUE | mol/kg | 0.855 | 4,370 |
| 3043031 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --4th tube | LOINC | TRUE | 10*6/L | 0.855 | 0 |
| 46235775 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --1st tube | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 3029872 | Protein [Mass/volume] in Urine by Automated test strip | LOINC | TRUE | mg/L | 0.853 | 1,383,240 |
| 40765174 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*6/L | 0.850 | 0 |
| 3019212 | Propylene glycol [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.850 | 0 |
| 3046467 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --2nd tube | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 3014833 | Spermatozoa Motile/Spermatozoa in Semen --1 hour post ejaculation | LOINC | TRUE | % | 0.849 | 5,260 |
| 3037945 | Nucleated erythrocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.849 | 2,100 |
| 42868644 | Nucleated erythrocytes/cells in Pleural fluid | LOINC | TRUE | % | 0.848 | 0 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.848 | 535,060 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.847 | 39,235,080 |
| 3044175 | Glycerol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.847 | 0 |
| 3040005 | Erythroid cells [#/volume] in Blood or Marrow | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 3044637 | Erythrocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.846 | 2,430 |
| 3053315 | Nucleated erythrocytes/cells in Cerebral spinal fluid | LOINC | TRUE | % | 0.846 | 0 |
| 3027984 | Protein [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.845 | 26,960 |
| 3037201 | Protein S Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.845 | 48,140 |
| 3010739 | Spermatozoa Viable/Spermatozoa in Semen | LOINC | TRUE | % | 0.843 | 3,890 |
| 40771454 | Erythrocytes [#/volume] by Light microscopy in Urine sediment collected for unspecified duration | LOINC | TRUE | 10*6/L | 0.842 | 0 |
| 3028597 | Spermatozoa Immotile/Spermatozoa in Semen | LOINC | TRUE | % | 0.842 | 8,410 |
| 37208676 | Protein mass concentration in serum | SNOMED | TRUE |  | 0.842 | 0 |
| 3003296 | Protein C cofactor [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.841 | 0 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.841 | 15,200 |
| 40765177 | Nucleated erythrocytes/Leukocytes [Ratio] in Body fluid by Automated count | LOINC | TRUE | % | 0.840 | 0 |
| 3000596 | Propylene glycol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.838 | 0 |
| 3020665 | Protein C [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 28,310 |
| 3036416 | Protein.monoclonal [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.836 | 40,520 |
| 40771130 | Nucleated erythrocytes/Leukocytes [Ratio] in Synovial fluid | LOINC | TRUE | % | 0.836 | 0 |
| 3005029 | Protein [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.834 | 485,620 |
| 3018977 | Spermatozoa Progressive/Spermatozoa in Semen | LOINC | TRUE | % | 0.833 | 8,430 |
| 1176181 | Protein electrophoresis and M protein isotype panel - Serum or Plasma | LOINC | TRUE |  | 0.832 | 0 |
| 3020629 | Protein S Free Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.832 | 41,160 |
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.832 | 246,772,240 |
| 3008826 | Spermatozoa Motile/Spermatozoa in Semen --2 hours post ejaculation | LOINC | TRUE | % | 0.826 | 0 |
| 37208675 | Protein mass concentration in plasma | SNOMED | TRUE |  | 0.825 | 0 |
| 1616736 | Protein/Creatinine Qualitative in Urine by Test strip | LOINC | TRUE |  | 0.824 | 0 |
| 3025060 | Spermatozoa Motile/Spermatozoa in Semen --24 hours post ejaculation | LOINC | TRUE | % | 0.823 | 0 |
| 3007709 | Spermatozoa Motile/Spermatozoa in Semen --3 hours post ejaculation | LOINC | TRUE | % | 0.822 | 2,600 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.821 | 58,160 |
| 3051433 | Spermatozoa Motile/Spermatozoa in Semen --pre washing | LOINC | TRUE | % | 0.821 | 6,670 |
| 3015616 | Isopropanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.818 | 0 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.817 | 19,218,720 |
| 36660607 | Microalbumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.817 | 0 |
| 1175452 | Monoclonal gammopathy panel - Serum or Plasma | LOINC | TRUE |  | 0.816 | 0 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.816 | 1,355,120 |
| 3051266 | Erythrocytes.non-dysmorphic [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.815 | 0 |
| 3038906 | Protein [Presence] in Urine by SSA method | LOINC | TRUE |  | 0.815 | 899,490 |
| 21490942 | Phenylpropionylglycine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.813 | 0 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 0.812 | 0 |
| 1091125 | Protein.monoclonal [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.811 | 0 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.807 | 44,370 |
| 36304575 | Protein and creatinine panel - Urine | LOINC | TRUE |  | 0.798 | 280,910 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.797 | 754,820 |
| 40758424 | Protein electrophoresis and Immunoglobulins panel - Serum | LOINC | TRUE |  | 0.794 | 0 |
| 42529420 | Cytokines panel - Serum or Plasma | LOINC | TRUE |  | 0.787 | 0 |
| 36305551 | Protein electrophoresis panel - Body fluid | LOINC | TRUE |  | 0.786 | 0 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.786 | 2,660 |
| 3044927 | Protein electrophoresis panel - Urine | LOINC | TRUE |  | 0.780 | 10,820 |
| 3016782 | Immunoelectrophoresis panel - Serum | LOINC | TRUE |  | 0.768 | 76,720 |
| 40757377 | Protein and Glucose panel [Mass/volume] - Body fluid | LOINC | TRUE |  | 0.766 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.765 | 0 |
| 3049557 | Second trimester penta maternal screen [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.759 | 7,280 |
| 40481341 | Measurement of protein and glucose in urine specimen using reagent test strip | SNOMED | TRUE |  | 0.746 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.746 | 0 |
| 3032802 | Second trimester triple maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.744 | 9,020 |
| 3029645 | Glucose screen gestational panel - Urine and Serum or Plasma | LOINC | TRUE |  | 0.743 | 4,240 |
| 3049229 | Second trimester quad maternal screen [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.734 | 162,700 |
| 40758523 | Protein and Glucose panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.731 | 15,900 |
| 3032641 | Amino acids panel - Urine | LOINC | TRUE |  | 0.700 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3497 | -pr+np | % | % | 1415 | 1060 | 100% | name+unit+values | 0 | [21, 31, 39, 44, 50, 56, 61, 67, 74] | AM[40,] | N[520];A[191];L[239] |  |  |  |  |  | Spermatozoa.motile/100 spermatozoa in Semen |
| 3498 | b-erybla | e9/l | e9/l | 1256425 | 99802 | 99% | name+unit+values | 0.31 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] MF[,0.02] MM[,0.02] | N[228338];A[31312];H[8345] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 3499 | b-erybla |  |  | 16161 | 9888 | 1% | name | 100 |  | AF[,0.02] AM[,0.02] MF[,0.02] | N[1220];A[21] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 3500 | b-erytbl | e9/l | e9/l | 1110 | 613 | 34% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0.02] AM[,0.02] | N[1110] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 3501 | b-erytbl | u/100l | u/100l | 1457 | 563 | 45% | name+unit+values | 0 | [0, 0, 1, 1, 1, 1, 2, 3, 6] | AF[,0] AM[,0] MF[,0] | A[1067] |  |  |  | Blood |  | Nucleated erythrocytes/100 leukocytes in Blood |
| 3502 | b-erytbl |  |  | 619 | 275 | 19% | name+values | 56.06 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | A[87] |  |  |  | Blood |  | Nucleated erythrocytes [#/volume] in Blood |
| 3503 | b-erytp | e12/l | e12/l | 7635 | 4767 | 100% | name+unit+values | 0 | [4.07, 4.3, 4.4, 4.5, 4.67, 4.8, 4.9, 5, 5.29] | AF[3.85,5.2] AM[4.2,5.7] MF[3.85,5.2] MM[4.2,5.7] | N[1167];L[576];H[241] |  |  |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 3504 | b-ntprobnp | ng/l | ng/l | 898 | 449 | 67% | name+unit+values | 0 | [116, 197, 288, 454, 651, 980, 1592, 2401, 4419] | AF[,125] AM[,125] | A[798] |  |  |  | Blood |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood |
| 3505 | b-ntprobnp |  |  | 434 | 258 | 33% | name+values | 30.18 | [127, 184, 281, 410, 592, 865, 1467, 2558, 4192] | AF[,125] | A[314] | ABOVE 9%, BELOW 21% |  |  | Blood |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood |
| 3506 | du-prot. | mg | mg/24h | 1702 | 1075 | 83% | name+unit+values | 0 | [130, 172, 216, 289, 419, 600, 954, 1630, 3350] | AF[0,150] AM[0,150] | N[199];A[111];H[1366] |  |  |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 3507 | du-prot. |  |  | 339 | 241 | 17% | name | 100 |  |  | N[216] |  |  |  | 24-hour urine |  | Protein [Mass/time] in 24 hour Urine |
| 3508 | e-erybla | e9/l | e9/l | 380 | 143 | 89% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Erythrocyte |  | Nucleated erythrocytes [#/volume] in Blood |
| 3509 | e-erytbla | e9/l | e9/l | 20587 | 2926 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0.01] | AF[,0.02] AM[,0.02] | A[397] |  |  |  | Erythrocyte |  | Nucleated erythrocytes [#/volume] in Blood |
| 3510 | e-erytbla |  |  | 730 | 492 | 3% | name | 100 |  | AF[,0.02] AM[,0.02] |  |  |  |  | Erythrocyte |  | Nucleated erythrocytes [#/volume] in Blood |
| 3511 | li-eryt-1 |  |  | 221 | 207 | 89% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 3512 | li-eryt-3 | e6/l | e6/l | 240 | 224 | 96% | name+unit+values | 0 | [0, 0, 0, 1, 1, 3, 8, 24, 131] |  | A[148] |  |  |  | Cerebrospinal fluid |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 3513 | p-ntprobnp | ng/l | ng/l | 1429 | 409 | 88% | name+unit+values | 0 | [162, 293, 451, 669, 946, 1310, 1878, 2747, 5293] | AF[0,300] AM[0,300] | N[295];A[1134] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 3514 | p-ntprobnp |  |  | 204 | 104 | 12% | name | 100 |  | AF[0,300] | N[85];A[119] | BELOW 40% |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 3515 | p-pbnp-o | ng/l | ng/l | 223 | 165 | 86% | name+unit+values | 0 | [128, 233, 362, 716, 1077, 1724, 2546, 4639, 5969] |  | A[16];H[78] |  |  |  | Plasma | Qualitative test (also semi-quantitative) | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 3516 | p-prbnpvt | ng/l | ng/l | 110 | 94 | 66% | name+unit+values | 0 | [89, 156, 240, 391, 557, 1343, 2173, 2986, 5537] | AF[,125] AM[,125] | A[83] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 3517 | p-pro-bnp | ng/l | ng/l | 715 | 262 | 96% | name+unit+values | 0 | [75, 158, 322, 557, 868, 1328, 1866, 2519, 4730] | AF[0,738] AM[0,486] | N[283];A[432] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 3518 | p-probnp(k | ng/l | ng/l | 199 | 145 | 96% | name+unit+values | 0 | [48, 110, 184, 299, 434, 592, 818, 1650, 2800] | AF[,285] AM[,486] | A[105] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 3519 | p-probnp(ksks) | ng/l | ng/l | 594 | 298 | 89% | name+unit+values | 0 | [97, 155, 233, 362, 540, 832, 1340, 2280, 3430] | AF[0,285] AM[0,486] | A[349] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 3520 | p-probnp(pika) | ng/l | ng/l | 103 | 61 | 87% | name+unit+values | 0 | [143, 302, 503, 748, 1080, 1523, 2349, 2912, 4372] | AF[0,352] AM[0,229] | N[18];H[85] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 3521 | p-probnpvt | ng/l | ng/l | 198 | 87 | 85% | name+unit+values | 0 | [110, 201, 320, 458, 733, 1106, 1750, 2468, 3728] | AF[0,125] AM[0,] | N[22];A[176] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 3522 | p-protc | % | % | 163 | 161 | 68% | name+unit+values | 0 | [88, 96, 104, 109, 114, 124, 128, 136, 153] | AF[73,126] AM[73,126] | A[30];H[23] |  |  |  | Plasma |  | Protein C actual/normal in Platelet poor plasma |
| 3523 | p-vprobnp | ng/l | ng/l | 109 | 46 | 100% | name+unit | 0 |  |  | A[96] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 3524 | s-prltot | mu/l | mu/l | 252 | 228 | 93% | name+unit+values | 0 | [208, 263, 326, 385, 436, 512, 642, 795, 1273] | AF[102,496] AM[86,324] | A[123] |  |  |  | Serum |  | Prolactin [Units/volume] in Serum or Plasma |
| 3525 | s-propgly |  |  | 376 | 248 | 100% | name | 100 |  |  | N[151] |  |  |  | Serum |  | Propylene glycol [Moles/volume] in Serum or Plasma |
| 3526 | s-prot+fr |  |  | 239 | 178 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Protein electrophoresis panel - Serum or Plasma |
| 3527 | s-protks | g/l | g/l | 215 | 158 | 100% | name+unit+values | 0 | [57, 61, 64, 65, 67, 68, 70, 72.7, 75.6] |  | A[53] |  |  |  | Serum |  | Protein [Mass/volume] in Serum or Plasma |
| 3528 | s-tr1tutk |  |  | 213 | 199 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | 1st trimester maternal screen panel - Serum or Plasma |
| 3529 | u-ery |  |  | 3782 | 2080 | 100% | name+values | 97.65 | [1, 2, 2, 2, 2, 3, 3, 3, 3] |  |  | POS 41%, NEG 31% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 3530 | u-eryt,tk |  |  | 127 | 117 | 100% | name+values | 37.01 | [0, 0, 1, 1, 2, 3, 3, 4, 4] | AF[,0] AM[,0] |  | POS 36%, NEG 11% |  |  | Urine |  | Erythrocytes [Presence] in Urine by Test strip |
| 3531 | u-eryt-0 |  |  | 1007 | 437 | 100% | name | 98.71 |  |  | A[140] | POS 14%, NEG 85% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 3532 | u-eryt-fk |  |  | 123 | 111 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 3533 | u-eryt-hy |  |  | 2694 | 1408 | 100% | name | 100 |  |  | A[1349] | POS 50%, NEG 48% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 3534 | u-eryt-ov |  |  | 813 | 548 | 100% | name | 97.54 |  |  |  | POS 43%, NEG 41% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 3535 | u-eryt-pi |  |  | 421 | 272 | 100% | name+values | 66.98 | [1, 1, 2, 2, 2, 2, 3, 3, 3] |  |  | POS 38%, NEG 48% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 3536 | u-eryt-pika |  |  | 247 | 185 | 100% | name | 74.49 |  |  |  | POS 32%, NEG 51% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 3537 | u-eryt. |  |  | 320 | 290 | 97% | name+values | 1.25 | [2.6, 3.8, 4.4, 5.7, 7.3, 10.2, 13.2, 22.4, 76.8] |  |  |  |  |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 3538 | u-erytla | e6/l | e6/l | 2595 | 1462 | 97% | name+unit+values | 0.04 | [5, 6, 8, 9, 12, 15, 20, 31, 73] | AF[,20] AM[,20] | A[841] |  |  |  | Urine |  | Erythrocytes [#/volume] in Urine |
| 3539 | u-erytstix |  |  | 1439 | 1006 | 100% | name+values | 73.8 | [1, 2, 2, 2, 3, 3, 3, 4, 25] |  |  | POS 44%, NEG 31% |  |  | Urine |  | Erythrocytes [Presence] in Urine by Test strip |
| 3540 | u-prot,tk |  |  | 128 | 118 | 100% | name+values | 39.84 | [0, 0, 0, 1, 1, 1, 1, 1, 2] | AF[,0] AM[,0] |  | POS 34%, NEG 12% |  |  | Urine |  | Protein [Presence] in Urine by Test strip |
| 3541 | u-prot,u-gluk |  |  | 134 | 23 | 100% | name | 100 |  |  |  | NEG 90% |  |  | Urine |  | Protein and Glucose panel - Urine |
| 3542 | u-prot-0 |  |  | 182 | 130 | 100% | name | 71.98 |  |  | N[167] | POS 10% |  |  | Urine |  | Protein [Presence] in Urine |
| 3543 | u-prot-de |  |  | 155 | 152 | 100% | name+values | 0 | [1101, 1185, 1256, 1322, 1375, 1443, 1551, 1652, 1812] |  |  |  |  |  | Urine |  | Protein [Mass/volume] in Urine |
| 3544 | u-prot-hy |  |  | 2720 | 1412 | 100% | name | 100 |  |  | A[945] | POS 35%, NEG 65% |  |  | Urine |  | Protein [Presence] in Urine |
| 3545 | u-prot-o. |  |  | 25728 | 11456 | 100% | name | 99.96 |  |  | N[6955] | POS 22%, NEG 77% |  |  | Urine |  | Protein [Presence] in Urine |
| 3546 | u-prot-ou |  |  | 1081 | 562 | 100% | name | 100 |  |  | A[179] | NEG 83% |  |  | Urine |  | Protein [Presence] in Urine |
| 3547 | u-prot-ov |  |  | 799 | 546 | 100% | name | 98 |  |  |  | POS 32%, NEG 60% |  |  | Urine |  | Protein [Presence] in Urine |
| 3548 | u-prot-pi |  |  | 420 | 272 | 100% | name+values | 75.71 | [1, 1, 1, 1, 2, 2, 2, 2, 3] |  |  | POS 29%, NEG 64% |  |  | Urine |  | Protein [Presence] in Urine |
| 3549 | u-prot-pika |  |  | 247 | 185 | 100% | name | 77.33 |  |  |  | POS 28%, NEG 60% |  |  | Urine |  | Protein [Presence] in Urine |
| 3550 | u-protkre | mg/mmol | mg/mmol | 121 | 20 | 100% | name+unit | 0 |  |  |  |  |  |  | Urine |  | Protein/Creatinine [Ratio] in Urine |

