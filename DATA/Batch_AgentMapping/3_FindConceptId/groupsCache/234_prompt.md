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
Here is group 234.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 233,686,740 |
| 3003245 | Complement C1 esterase inhibitor [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 28,390 |
| 3023993 | Large unstained cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 14,851,800 |
| 3010224 | Large unstained cells/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 14,851,780 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 1.000 | 0 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.960 | 64,100 |
| 3024117 | Large unstained cells/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.933 | 6,674,520 |
| 3024944 | Large unstained cells [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.931 | 162,330 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.930 | 16,160 |
| 3004339 | Complement C1 esterase inhibitor.functional [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.923 | 13,380 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.918 | 11,270 |
| 3001110 | Alkaline phosphatase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.918 | 1,880,530 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 0 |
| 3020233 | Acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 8,620 |
| 3039655 | Complement C1 esterase inhibitor bound Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.911 | 0 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.911 | 17,390 |
| 3036758 | Complement C1 esterase inhibitor [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.909 | 0 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.905 | 0 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.903 | 0 |
| 37174072 | Complement C1 esterase inhibitor mass concentration in plasma | SNOMED | TRUE |  | 0.892 | 0 |
| 3000391 | Complement C1 esterase inhibitor.functional [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 1,780 |
| 3023659 | Complement C1 esterase inhibitor.functional/Complement C1 esterase inhibitor.total in Serum or Plasma | LOINC | TRUE | % | 0.882 | 19,650 |
| 3049801 | Complement C1 esterase inhibitor actual/normal in Serum or Plasma | LOINC | TRUE | % | 0.880 | 6,300 |
| 3025552 | Complement C1 esterase inhibitor free IgG Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 3006448 | Complement C1 esterase inhibitor bound IgG Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.876 | 0 |
| 37173276 | Large unstained cell count in blood | SNOMED | TRUE |  | 0.875 | 0 |
| 3002818 | Complement C1s [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.873 | 0 |
| 3023286 | Complement C1 esterase inhibitor bound IgM Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 0 |
| 4265529 | Carbon monoxide diffusing capacity measurement | SNOMED | TRUE |  | 0.857 | 3,013,090 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.856 | 78,070,970 |
| 3009559 | Thyrotropin [Units/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | 10*-3.[iU]/L | 0.853 | 0 |
| 37471414 | Single breath carbon monoxide diffusing capacity | SNOMED | FALSE |  | 0.846 | 0 |
| 37174160 | Complement C1 esterase inhibitor, functional percent in plasma | SNOMED | TRUE |  | 0.844 | 0 |
| 3030381 | Thyrotropin [Units/volume] in Serum or Plasma --pre or post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.843 | 0 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.839 | 0 |
| 4254487 | Large unstained cell count | SNOMED | TRUE |  | 0.838 | 0 |
| 3021133 | Inter alpha trypsin inhibitor [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.838 | 0 |
| 3030277 | Thyrotropin [Units/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.830 | 0 |
| 40768056 | Thyrotropin [Units/volume] in Serum or Plasma --pre or post XXX challenge | LOINC | TRUE | 10*-3.[iU]/L | 0.830 | 0 |
| 3033186 | Complement C1 esterase inhibitor.functional [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.830 | 0 |
| 3005951 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen post XXX challenge | LOINC | TRUE | 10*-3.[iU]/L | 0.827 | 0 |
| 3030188 | Thyrotropin [Units/volume] in Serum or Plasma --7th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.827 | 0 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.827 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.826 | 0 |
| 44787101 | Large unstained cells/Leukocytes in Blood from Fetus by Automated count | LOINC | TRUE | % | 0.822 | 0 |
| 3966389 | Mitochondrial metabolites panel - Serum or Plasma | LOINC | TRUE |  | 0.806 | 0 |
| 44787039 | Large unstained cells/Leukocytes in Cord blood by Automated count | LOINC | TRUE | % | 0.796 | 0 |
| 3030073 | Trypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.791 | 3,520 |
| 37397927 | Large unstained cells | SNOMED | TRUE |  | 0.786 | 0 |
| 42529012 | Complement C1 esterase inhibitor [Units/volume] in Serum or Plasma by Chromogenic method | LOINC | TRUE | 10*3.[iU]/L | 0.780 | 0 |
| 3049207 | Fetal Trisomy 21 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.776 | 248,480 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.770 | 0 |
| 3021925 | Trypsin+Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.769 | 0 |
| 3043238 | Trisomy 21 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.765 | 253,240 |
| 46235244 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.764 | 0 |
| 3023763 | Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.764 | 0 |
| 3026023 | Comprehensive metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.763 | 2,101,220 |
| 44786758 | Tissue inhibitor of metalloproteinases 1 [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.760 | 3,910 |
| 3023300 | Diffusion capacity/Alveolar volume by Single breath.carbon monoxide+Helium | LOINC | TRUE |  | 0.757 | 0 |
| 21493439 | Airway resistance --post bronchodilation | LOINC | TRUE |  | 0.754 | 0 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.753 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.751 | 0 |
| 46235246 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.749 | 1,960 |
| 3008905 | Diffusion capacity.carbon monoxide | LOINC | TRUE |  | 0.748 | 69,320 |
| 3964942 | Vitamin B3 and metabolites panel - Serum or Plasma by LC/MS/MS | LOINC | TRUE |  | 0.745 | 0 |
| 3000275 | Trypsinogen I Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.742 | 0 |
| 3007558 | Diffusion capacity.carbon monoxide adjusted for hemoglobin by Helium single breath | LOINC | TRUE |  | 0.740 | 25,880 |
| 3024028 | Trypsin [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.738 | 0 |
| 3042084 | Tryptase [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.736 | 0 |
| 3019420 | Tryptase [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.734 | 267,340 |
| 3042818 | Melanoma inhibitory activity protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.732 | 0 |
| 3027837 | Diffusion capacity adjusted to body conditions by Single breath.carbon monoxide+Helium | LOINC | TRUE |  | 0.731 | 0 |
| 21493440 | Airway resistance --pre bronchodilation | LOINC | TRUE |  | 0.730 | 0 |
| 3047123 | Acylcarnitine panel - Serum or Plasma | LOINC | TRUE |  | 0.730 | 104,100 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.727 | 0 |
| 46235238 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.718 | 0 |
| 3027652 | Tissue polypeptide Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.718 | 0 |
| 3015145 | Diffusion capacity.carbon monoxide Predicted | LOINC | TRUE |  | 0.717 | 0 |
| 3052868 | Fetal Trisomy 18 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.717 | 205,910 |
| 3022035 | Basic metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.717 | 4,632,130 |
| 21492520 | Carnitine biosynthesis intermediates panel - Serum or Plasma | LOINC | TRUE |  | 0.714 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.714 | 48,240 |
| 3030860 | Tumor necrosis factor.alpha [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.714 | 0 |
| 1617019 | Specific effective resistance.airway mean Calculated --post bronchodilation | LOINC | TRUE |  | 0.711 | 0 |
| 21493442 | Maximum inspiratory pressure Respiratory system --post bronchodilation | LOINC | TRUE |  | 0.711 | 0 |
| 46234766 | Alpha 1 antitrypsin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.711 | 0 |
| 37473074 | Post-bronchodilator response evaluation by plethysmography | SNOMED | FALSE |  | 0.711 | 0 |
| 3966347 | Thyroglobulin heterophile Ab interference [Interpretation] in Serum Narrative | LOINC | TRUE |  | 0.709 | 0 |
| 3965999 | Heterophile ACTH Interpretation in Plasma Narrative | LOINC | TRUE |  | 0.709 | 0 |
| 3006400 | Diffusion capacity.carbon monoxide adjusted for hemoglobin | LOINC | TRUE |  | 0.709 | 8,000 |
| 21493223 | Uroflowmetry panel | LOINC | TRUE |  | 0.708 | 0 |
| 44790103 | Measurement of alveolar carbon monoxide | SNOMED | TRUE |  | 0.708 | 0 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.708 | 0 |
| 3002815 | Trypsinogen [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.707 | 0 |
| 4154961 | Immunology interpretation | SNOMED | TRUE |  | 0.705 | 0 |
| 37165677 | Measurement of airway resistance using impulse oscillometry | SNOMED | TRUE |  | 0.704 | 0 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.703 | 0 |
| 46235159 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.702 | 0 |
| 1617356 | Specific airway resistance mean by Plethysmograph body box --post bronchodilation | LOINC | TRUE |  | 0.702 | 0 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.701 | 0 |
| 1617567 | Carnitine free and total and acylcarnitine panel - Serum or Plasma | LOINC | TRUE |  | 0.698 | 0 |
| 21491055 | Catecholamine metabolites panel - Serum or Plasma | LOINC | TRUE |  | 0.698 | 0 |
| 46235240 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.697 | 1,920 |
| 1617715 | Specific airway resistance mean by Plethysmograph body box --pre bronchodilation | LOINC | TRUE |  | 0.696 | 0 |
| 40762502 | Oxygen saturation in Arterial blood by Pulse oximetry --post bronchodilation | LOINC | TRUE |  | 0.691 | 0 |
| 1617183 | Specific effective resistance.airway mean Calculated --pre bronchodilation | LOINC | TRUE |  | 0.691 | 0 |
| 21490867 | Respiratory rate by Impedance.transthoracic | LOINC | TRUE |  | 0.690 | 0 |
| 4028272 | Respiration impedance waveform | SNOMED | TRUE |  | 0.689 | 0 |
| 46235163 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.688 | 1,920 |
| 46236306 | HLA class I and II IgG Ab in Serum or Plasma by Immunoassay [interpretation] Narrative | LOINC | TRUE |  | 0.686 | 89,790 |
| 46235250 | Fetal Monosomy X prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.681 | 0 |
| 4190497 | Immunoassay method | SNOMED | TRUE |  | 0.680 | 1,330 |
| 40757351 | Immune response markers [Interpretation] in Specimen Narrative | LOINC | TRUE |  | 0.679 | 0 |
| 3966261 | Thyroglobulin heterophile Ab interference [Presence] in Serum | LOINC | TRUE |  | 0.679 | 0 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.670 | 0 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.668 | 0 |
| 3049871 | Immunodeficiency markers [Interpretation] in Specimen | LOINC | TRUE |  | 0.668 | 0 |
| 3034937 | Oxygen saturation device panel | LOINC | TRUE |  | 0.665 | 0 |
| 21490762 | IEEE 11073 Rosetta respiratory panel | LOINC | TRUE |  | 0.663 | 0 |
| 3042661 | HIV 1 [Interpretation] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.662 | 0 |
| 3032152 | HIV 1 [Interpretation] in Serum or Plasma by Immunoassay Narrative | LOINC | TRUE |  | 0.659 | 0 |
| 4183424 | Determination of resistance to airflow by oscillatory method | SNOMED | TRUE |  | 0.645 | 0 |
| 36305393 | Pure tone threshold audiometry panel | LOINC | TRUE |  | 0.640 | 0 |
| 3031443 | Body temperature panel | LOINC | TRUE |  | 0.637 | 1,450 |
| 37019516 | Specific airway resistance by Plethysmograph body box | LOINC | TRUE |  | 0.635 | 0 |
| 1761861 | Pure tone bone conduction threshold audiometry panel | LOINC | TRUE |  | 0.628 | 0 |
| 40768344 | Test challenge type Respiratory system | LOINC | TRUE |  | 0.626 | 0 |
| 44802592 | Semmes-Weinstein monofilament score | SNOMED | TRUE |  | 0.593 | 0 |
| 21495002 | Tendon reflex assessment panel | LOINC | TRUE |  | 0.563 | 0 |
| 21490759 | IEEE 11073 Rosetta temperature panel | LOINC | TRUE |  | 0.561 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.560 | 0 |
| 1617107 | Pain severity and Body site panel | LOINC | TRUE |  | 0.555 | 0 |
| 21491760 | Tonometry panel | LOINC | TRUE |  | 0.553 | 0 |
| 21490585 | Toe temperature | LOINC | TRUE |  | 0.552 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10172 | -imm-ong |  |  | 190 | 172 | 100% | name | 100 |  |  | N[78] |  | -Immunologisen määrityksen häiriötekijän selvitys |  |  |  | Immunoassay interference [Interpretation] |
| 10173 | b-suuretvärjäytymättömätsolut | e9/l | e9/l | 171 | 153 | 100% | name+unit+values | 1.17 | [0.07, 0.09, 0.1, 0.11, 0.12, 0.13, 0.14, 0.15, 0.18] |  |  |  |  |  | Blood |  | Large unstained cells [#/volume] in Blood |
| 10174 | dcos-b1 |  |  | 5320 | 3403 | 100% | name | 100 |  |  | N[7] |  | Diffuusiokapasiteetti, single-breath-menetelmä, tavallinen perusmittaus |  |  |  | Carbon monoxide diffusing capacity single breath panel |
| 10175 | ikäriski/sikiönkehityshäiriöidenseulonta |  |  | 603 | 584 | 100% | name | 100 |  |  |  |  |  |  |  |  | Down syndrome age related risk [Likelihood] |
| 10176 | l-suuretvärjääntymättömätsolut | % | % | 171 | 153 | 100% | name+unit+values | 0.58 | [1.2, 1.4, 1.5, 1.6, 1.8, 2, 2.2, 2.5, 2.9] |  |  |  |  |  | Leukocyte |  | Large unstained cells/100 leukocytes in Blood |
| 10177 | oskhi-r |  |  | 129 | 89 | 100% | name | 100 |  |  |  |  | Oskillometrisen hengityselimistön impedanssi, altistus |  |  | Exercise / functional test | Respiratory impedance panel by Oscillometry --post challenge |
| 10178 | oskhid |  |  | 128 | 85 | 100% | name | 100 |  |  |  |  | Oskillometrisen hengityselimistön impedanssi ja bronkodilataatiokoe |  |  |  | Respiratory impedance panel by Oscillometry --pre and post bronchodilation |
| 10179 | p-c1inh | g/l | g/l | 188 | 171 | 84% | name+unit+values | 0 | [0.21, 0.23, 0.25, 0.26, 0.28, 0.3, 0.33, 0.34, 0.38] | AF[0.15,0.45] AM[0.15,0.45] | N[18];A[6] |  | P -C1-Esteraasin inhibiittori |  | Plasma |  | Complement C1 esterase inhibitor [Mass/volume] in Serum or Plasma |
| 10180 | p-c1inhbk | % | % | 1496 | 1236 | 87% | name+unit+values | 0.07 | [78, 91, 99, 105, 111, 118, 125, 131, 144] | AF[70,130] AM[70,] | N[123];A[85];H[23] |  | P -C1-Esteraasin inhibiittori, aktiivisuus |  | Plasma |  | Complement C1 esterase inhibitor.functional [Relative activity] in Serum or Plasma |
| 10181 | p-c1inhbk |  |  | 213 | 196 | 12% | name+values | 61.03 | [73, 86, 95, 101, 110, 113, 118, 128, 139] | AF[70,] AM[70,] | N[12];A[20] | ABOVE 23% | P -C1-Esteraasin inhibiittori, aktiivisuus |  | Plasma |  | Complement C1 esterase inhibitor.functional [Relative activity] in Serum or Plasma |
| 10182 | p-tshmääritykseenvaikuttavienhäiriötekijöidenselvitys | mu/l | mu/l | 106 | 98 | 100% | name+unit+values | 0 | [0.88, 1.63, 3.04, 3.76, 5.31, 5.94, 7.69, 11.27, 21] |  |  |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma --post interference removal |
| 10183 | pt-diffuusiokapasiteetti,single-breath-menetelmä,tavallinenperusmittaus |  |  | 4781 | 2437 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Carbon monoxide diffusing capacity single breath panel |
| 10184 | pt-spirom |  |  | 821 | 673 | 100% | name | 100 |  |  | N[159] |  |  | Spirometria, tavallinen dynaaminen aikatilavuusmittaus | Patient |  | Spirometry panel |
| 10185 | pt-st-temp |  |  | 117 | 113 | 100% | name | 100 |  |  |  |  | Pt-Terminen tuntokynnysmittaus |  | Patient |  | Thermal sensory threshold panel |
| 10186 | s-afos(isoentsyymeihinliittyvä) | u/l | u/l | 128 | 123 | 100% | name+unit+values | 0.78 | [93, 111, 124, 134, 142, 154, 177, 267, 421] |  | N[12];A[74];H[34] |  |  |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 10187 | s-c1inh | g/l | g/l | 1672 | 1394 | 79% | name+unit+values | 0.12 | [0.23, 0.25, 0.27, 0.28, 0.3, 0.31, 0.33, 0.35, 0.4] | AF[0.21,0.39] AM[0.2,0.45] | N[449];A[90];L[26];H[27] |  | S -C1-Esteraasin inhibiittori |  | Serum |  | Complement C1 esterase inhibitor [Mass/volume] in Serum or Plasma |
| 10188 | s-c1inh |  |  | 438 | 362 | 21% | name+values | 10.05 | [0.22, 0.25, 0.26, 0.28, 0.29, 0.31, 0.33, 0.35, 0.38] | AF[0.2,0.45] AM[0.2,0.45] | N[14];A[19] |  | S -C1-Esteraasin inhibiittori |  | Serum |  | Complement C1 esterase inhibitor [Mass/volume] in Serum or Plasma |
| 10189 | s-c1inhbk | % | % | 462 | 415 | 95% | name+unit+values | 0 | [88, 97, 100, 105, 107, 109, 114, 117, 123] | AF[67,130] | N[309];L[13] |  | S -C1-Esteraasin inhibiittori, aktiivisuus |  | Serum |  | Complement C1 esterase inhibitor.functional [Relative activity] in Serum or Plasma |
| 10190 | s-nightingale-mittaus |  |  | 267 | 245 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Metabolomics panel - Serum or Plasma by NMR |
| 10191 | s-tati | nmol/l | nmol/l | 551 | 482 | 51% | name+unit+values | 0 | [1.3, 1.5, 1.6, 1.8, 2.1, 2.4, 2.7, 3.4, 6.1] | AF[,2.9] | N[68];A[133];H[36] |  | S -Tuumoriin liittyvä trypsiini-inhibiittori |  | Serum |  | Tumor associated trypsin inhibitor [Moles/volume] in Serum or Plasma |
| 10192 | s-tati | ug/l | ug/l | 446 | 394 | 41% | name+unit+values | 0 | [6.7, 8.1, 9, 10, 11, 12, 14, 17, 32] | AF[,16] | A[88];H[6] |  | S -Tuumoriin liittyvä trypsiini-inhibiittori |  | Serum |  | Tumor associated trypsin inhibitor [Mass/volume] in Serum or Plasma |
| 10193 | spirom |  |  | 645 | 575 | 100% | name | 98.6 |  |  | N[105];L[18] |  | Spirometria, tavallinen dynaaminen aikatilavuusmittaus |  |  |  | Spirometry panel |
| 10194 | spirometria,tavall.dyn.aikatilavuusmittaus |  |  | 111 | 108 | 100% | name | 100 |  |  |  |  |  |  |  |  | Spirometry panel |

