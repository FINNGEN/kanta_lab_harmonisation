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
Here is group 190.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40763794 | 7-Aminoclonazepam [Presence] in Urine | LOINC | TRUE |  | 1.000 | 20,550 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,355,120 |
| 36304419 | Bacteria [Presence] in Urine | LOINC | TRUE |  | 1.000 | 560,830 |
| 3032172 | Bacteria [Presence] in Urine by Automated | LOINC | TRUE |  | 1.000 | 2,897,760 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 1.000 | 49,285,820 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 1.000 | 10,082,680 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 1.000 | 38,093,470 |
| 3007463 | Buprenorphine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 3,135,670 |
| 3028300 | Cannabinoids [Presence] in Urine | LOINC | TRUE |  | 1.000 | 647,870 |
| 3030467 | Casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 1.000 | 211,150 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 14,571,980 |
| 3000850 | Epithelial cells [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 667,050 |
| 3002864 | Erythrocytes [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 1.000 | 4,886,040 |
| 40758478 | Ethyl glucuronide [Presence] in Urine | LOINC | TRUE |  | 1.000 | 62,730 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 1.000 | 38,093,470 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 1.000 | 11,820,360 |
| 3045414 | Leukocytes [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,498,510 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,729,720 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 252,300 |
| 3011069 | Methylphenidate [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,700 |
| 3042812 | Nitrite [Presence] in Urine | LOINC | TRUE |  | 1.000 | 8,603,460 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,972,810 |
| 3026782 | Osmolality of Urine | LOINC | TRUE | mmol/kg | 1.000 | 1,849,520 |
| 3045284 | traMADol [Presence] in Urine | LOINC | TRUE |  | 1.000 | 23,580 |
| 36303442 | Epithelial cells [#/volume] in Urine by Automated | LOINC | TRUE | 10*6/L | 0.974 | 211,150 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.956 | 0 |
| 1092245 | Leukocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.955 | 0 |
| 40763795 | 7-Aminoclonazepam [Presence] in Specimen | LOINC | TRUE |  | 0.947 | 2,970 |
| 3004391 | Epithelial cells [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.943 | 139,050 |
| 40763814 | Methylphenidate [Presence] in Specimen | LOINC | TRUE |  | 0.940 | 1,790 |
| 37208989 | Nitrite presence in urine | SNOMED | TRUE |  | 0.938 | 0 |
| 3052141 | Buprenorphine+Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.937 | 132,200 |
| 3001695 | Erythrocytes [#/volume] in Urine by Manual count | LOINC | TRUE | 10*6/L | 0.933 | 221,540 |
| 3013542 | traMADol [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.930 | 223,770 |
| 40763793 | 7-Aminoclonazepam [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.929 | 0 |
| 647628 | Cannabinoids synthetic [Presence] in Urine | LOINC | FALSE |  | 0.926 | 0 |
| 3009272 | traMADol [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.925 | 728,920 |
| 3029879 | Epithelial cells.squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.925 | 208,750 |
| 3030306 | Epithelial cells.non-squamous [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.925 | 33,740 |
| 1001753 | 7-Aminoclonazepam [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.924 | 1,880 |
| 40760857 | Erythrocytes [#/volume] in Urine by Automated test strip | LOINC | TRUE | 10*6/L | 0.922 | 211,150 |
| 3015116 | Methadone [Presence] in Specimen | LOINC | TRUE |  | 0.922 | 253,490 |
| 3039550 | Methamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.921 | 26,740 |
| 1260020 | traMADol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.920 | 0 |
| 1259667 | Ethyl glucuronide [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.917 | 0 |
| 3009451 | Bacteria identified in 24 hour Urine by Culture | LOINC | TRUE |  | 0.916 | 46,470 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 59,780 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.915 | 16,700 |
| 3047166 | Epithelial cells [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.913 | 162,840 |
| 40761466 | 7-Aminoclonazepam [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.912 | 129,640 |
| 3045874 | Casts [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.911 | 221,840 |
| 1001926 | Buprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.911 | 30,570 |
| 3006462 | Nitrate [Presence] in Urine | LOINC | TRUE |  | 0.911 | 102,610 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 23,396,520 |
| 3021601 | Nitrite [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 124,044,480 |
| 3024604 | Methylphenidate [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 0 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.907 | 220,404,730 |
| 40761478 | Ethyl glucuronide [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.907 | 95,580 |
| 3033843 | Methylphenidate [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.907 | 0 |
| 3006932 | Cannabinoids [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.905 | 20,704,000 |
| 3011402 | Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.904 | 246,110 |
| 3014028 | Methamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.903 | 155,360 |
| 3051227 | Blood [Presence] in Urine by Visual | LOINC | TRUE |  | 0.903 | 772,800 |
| 3014603 | Buprenorphine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.903 | 745,350 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.900 | 2,559,630 |
| 3034147 | Methylphenidate [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.900 | 388,170 |
| 40761476 | Ethyl glucuronide [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.900 | 201,610 |
| 3022547 | Leukocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.898 | 407,940 |
| 3019479 | Bacteria # 2 identified in Urine by Culture | LOINC | TRUE |  | 0.896 | 9,020 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.896 | 535,060 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.895 | 634,720 |
| 645995 | 7-Aminoclonazepam [Measurement] in Urine | LOINC | FALSE |  | 0.895 | 0 |
| 3007308 | Glucose [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.895 | 0 |
| 3014310 | Cannabinoids [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.894 | 576,000 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.893 | 45,780 |
| 647198 | Ethyl glucuronide [Measurement] in Urine | LOINC | FALSE |  | 0.893 | 0 |
| 3013830 | Methadone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.892 | 770,660 |
| 3040639 | Cocaine [Presence] in Specimen | LOINC | TRUE |  | 0.892 | 35,110 |
| 40763832 | 7-Aminoclonazepam [Presence] in Gastric fluid | LOINC | TRUE |  | 0.892 | 0 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.892 | 25,430,930 |
| 3041096 | Erythrocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.892 | 3,715,640 |
| 3048402 | Erythrocytes [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.891 | 1,298,800 |
| 3046030 | Erythrocytes [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.890 | 827,210 |
| 645740 | traMADol [Measurement] in Urine | LOINC | FALSE |  | 0.890 | 0 |
| 1092178 | Bacteria [Presence] in Urine by Computer assisted method | LOINC | TRUE |  | 0.889 | 0 |
| 3040340 | Leukocytes [Presence] in Urine by Visual | LOINC | TRUE |  | 0.889 | 3,590 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.889 | 5,203,540 |
| 1091601 | Epithelial cells [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.888 | 0 |
| 648306 | Methamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.888 | 0 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.887 | 6,580,830 |
| 647935 | Buprenorphine [Measurement] in Urine | LOINC | FALSE |  | 0.887 | 0 |
| 646979 | Cannabinoids [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 648586 | Methylphenidate [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 3003392 | Bacteria # 4 identified in Urine by Culture | LOINC | TRUE |  | 0.885 | 8,980 |
| 1092450 | 7-Aminonitrazepam [Presence] in Urine | LOINC | TRUE |  | 0.885 | 0 |
| 3003159 | Erythrocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.885 | 80,110 |
| 3040517 | Leukocytes [Presence] in Urine by Automated | LOINC | TRUE |  | 0.885 | 379,610 |
| 3019121 | Opiates [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.885 | 0 |
| 3035722 | Cocaine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.884 | 617,240 |
| 3030758 | Nitrite [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.884 | 3,676,940 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.884 | 0 |
| 3008524 | Methamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 5,360 |
| 3023562 | Opiates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.883 | 1,023,680 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.883 | 73,560,830 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.882 | 19,218,720 |
| 3028064 | Tetrahydrocannabinol [Presence] in Urine | LOINC | TRUE |  | 0.882 | 1,599,510 |
| 3025767 | Methamphetamine [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.882 | 0 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.881 | 3,680,570 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 62,320 |
| 1092182 | Bacteria [Presence] in Urine sediment by Microscopy | LOINC | TRUE |  | 0.881 | 0 |
| 3026895 | Opiates [Presence] in Stool | LOINC | TRUE |  | 0.879 | 0 |
| 3046484 | Bacteria # 8 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 3045335 | Bacteria # 7 identified in Urine by Culture | LOINC | TRUE |  | 0.879 | 0 |
| 21492215 | traMADol [Presence] in Blood by Confirmatory method | LOINC | TRUE |  | 0.879 | 2,480 |
| 3003113 | Bacteria # 5 identified in Urine by Culture | LOINC | TRUE |  | 0.878 | 0 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.877 | 0 |
| 3005024 | Bacteria # 3 identified in Urine by Culture | LOINC | TRUE |  | 0.877 | 8,980 |
| 4077498 | Leukocytes in urine | SNOMED | TRUE |  | 0.876 | 37,480 |
| 3025791 | Fasting glucose [Presence] in Urine | LOINC | TRUE |  | 0.876 | 3,060 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.876 | 9,018,420 |
| 3002013 | Bacteria # 6 identified in Urine by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3027641 | Methadone [Presence] in Stool | LOINC | TRUE |  | 0.876 | 0 |
| 3034832 | Methadone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.876 | 114,070 |
| 3037955 | Cannabinoids [Presence] in Blood | LOINC | TRUE |  | 0.875 | 4,140 |
| 4198266 | Nitrite detected in urine | SNOMED | TRUE |  | 0.874 | 0 |
| 3009220 | Epithelial cells.squamous [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.874 | 4,177,890 |
| 40761460 | Buprenorphine+Norbuprenorphine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.872 | 19,000 |
| 40760950 | Erythrocytes [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*12/L | 0.872 | 0 |
| 3046137 | Ethyl glucuronide [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.871 | 429,960 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.871 | 0 |
| 3020297 | Epithelial cells.renal [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.870 | 71,820 |
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 0.870 | 0 |
| 1092378 | Norbuprenorphine [Presence] in Urine | LOINC | TRUE |  | 0.869 | 0 |
| 3043798 | Albumin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 15,160 |
| 647067 | Opiates [Measurement] in Urine | LOINC | FALSE |  | 0.869 | 0 |
| 3027772 | Cannabinoids [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 55,780 |
| 42529510 | Buprenorphine [Presence] in Specimen by Screen method | LOINC | TRUE |  | 0.869 | 39,530 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.868 | 0 |
| 21492216 | traMADol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.868 | 21,860 |
| 43533388 | Cannabinoids [Presence] in Urine by Screen method >50 ng/mL | LOINC | TRUE |  | 0.867 | 371,900 |
| 648045 | Methadone [Measurement] in Urine | LOINC | FALSE |  | 0.867 | 0 |
| 21491346 | Pathologic casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.867 | 0 |
| 3035132 | Ketones [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.866 | 233,350 |
| 42868626 | Cannabinoids [Presence] in Urine by Screen method >20 ng/mL | LOINC | TRUE |  | 0.865 | 35,110 |
| 648307 | Cocaine [Measurement] in Urine | LOINC | FALSE |  | 0.865 | 0 |
| 3046816 | Methadone [Presence] in Meconium | LOINC | TRUE |  | 0.865 | 8,470 |
| 1469855 | Buprenorphine [Presence] in Hair | LOINC | TRUE |  | 0.863 | 0 |
| 3037242 | Nitrite [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.863 | 2,313,390 |
| 1092008 | Casts [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.861 | 0 |
| 40763797 | 7-Aminoflunitrazepam [Presence] in Urine | LOINC | TRUE |  | 0.860 | 0 |
| 3034662 | Methadone+Metabolite [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.860 | 7,670 |
| 3006147 | Osmolality of 24 hour Urine | LOINC | TRUE | mmol/kg | 0.859 | 10,800 |
| 3018965 | Methylphenidate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.859 | 37,690 |
| 3001858 | Opiates [Presence] in Meconium | LOINC | TRUE |  | 0.859 | 5,960 |
| 647477 | Ketones [Measurement] in Urine | LOINC | FALSE |  | 0.858 | 0 |
| 3030814 | Protein [Interpretation] in Urine | LOINC | TRUE |  | 0.856 | 7,230 |
| 40758490 | Osmolality of Urine--baseline | LOINC | TRUE | mmol/kg | 0.855 | 0 |
| 3020216 | 7-Aminoclonazepam [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.854 | 155,040 |
| 3039904 | Epithelial cells.renal [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.854 | 19,440 |
| 3013632 | Cocaine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 25,400 |
| 1001608 | traMADol [Presence] in Meconium by Screen method | LOINC | TRUE |  | 0.853 | 2,330 |
| 3004562 | Bacteria [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.852 | 16,579,350 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.852 | 3,683,640 |
| 3001272 | Opiates [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.852 | 0 |
| 3003556 | Acetoacetate [Presence] in Urine | LOINC | TRUE |  | 0.852 | 0 |
| 3022890 | Cocaine [Presence] in Blood | LOINC | TRUE |  | 0.852 | 21,010 |
| 37398646 | Urine osmolality | SNOMED | TRUE |  | 0.851 | 0 |
| 1175818 | Buprenorphine-3-glucuronide [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.851 | 3,480 |
| 3012516 | Albumin [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.851 | 18,841,060 |
| 647761 | Protein [Measurement] in Urine | LOINC | FALSE |  | 0.851 | 0 |
| 40763846 | Methylphenidate [Presence] in Gastric fluid | LOINC | TRUE |  | 0.850 | 0 |
| 3029162 | Epithelial cells.squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.849 | 6,848,910 |
| 3009803 | traMADol [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.849 | 630,690 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.849 | 1,687,850 |
| 44786767 | traMADol [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.849 | 44,600 |
| 3044629 | Leukocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.848 | 1,250 |
| 3009105 | Erythrocytes [#/volume] in Urine by Test strip | LOINC | TRUE | 10*6/L | 0.848 | 21,201,480 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.847 | 3,715,660 |
| 645854 | Glucose [Measurement] in Urine | LOINC | FALSE |  | 0.846 | 0 |
| 1091414 | Leukocyte esterase [Presence] in Urine | LOINC | TRUE |  | 0.846 | 0 |
| 3044637 | Erythrocytes [Presence] in Body fluid | LOINC | TRUE |  | 0.846 | 2,430 |
| 1988166 | Bacteria [Presence] in Body fluid by Automated | LOINC | TRUE |  | 0.846 | 0 |
| 3051698 | Osmolality of Urine by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.845 | 18,180 |
| 44816656 | Ethyl sulfate+Ethyl glucuronide [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.843 | 41,880 |
| 3028016 | Galactose [Presence] in Urine | LOINC | TRUE |  | 0.841 | 0 |
| 3043714 | Erythrocytes [Presence] in Stool | LOINC | TRUE |  | 0.841 | 15,200 |
| 3041412 | Epithelial cells.non-squamous [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.840 | 186,910 |
| 3030981 | Hyaline casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.840 | 813,770 |
| 3044864 | Leukocytes [Presence] in Semen | LOINC | TRUE |  | 0.837 | 2,760 |
| 36203273 | Bacterial identification and susceptibility panel - Isolate | LOINC | TRUE |  | 0.835 | 0 |
| 37168531 | Presence of blood in urine | SNOMED | TRUE |  | 0.834 | 0 |
| 3039379 | Sucrose [Presence] in Urine | LOINC | TRUE |  | 0.834 | 0 |
| 4193226 | Osmolality measurement, urine | SNOMED | TRUE |  | 0.834 | 5,086,180 |
| 3036634 | Albumin [Presence] in 24 hour Urine by Electrophoresis | LOINC | TRUE |  | 0.833 | 29,280 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.833 | 1,410 |
| 647537 | Epithelial cells [Measurement] in Urine sediment | LOINC | FALSE |  | 0.833 | 0 |
| 3019518 | Acetone [Presence] in Urine | LOINC | TRUE |  | 0.833 | 39,870 |
| 1091727 | Methylphenidate [Mass/volume] in Urine by LC/MS/MS | LOINC | TRUE | mg/L | 0.833 | 0 |
| 3032459 | Ketones [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.831 | 3,753,420 |
| 40761479 | Ethyl glucuronide [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.830 | 281,050 |
| 3018019 | Cocaine [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.830 | 798,810 |
| 37173006 | Ethyl glucuronide mass concentration in urine | SNOMED | TRUE |  | 0.830 | 0 |
| 3040799 | Casts [Presence] in Urine by Automated | LOINC | TRUE |  | 0.830 | 31,820 |
| 3017756 | Protein [Units/volume] in Urine | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 999,130 |
| 3020399 | Glucose [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.830 | 12,905,940 |
| 3023886 | Methylphenidate [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.829 | 0 |
| 3042736 | Bacteria [Presence] in Specimen | LOINC | TRUE |  | 0.829 | 0 |
| 3041694 | Casts type not specified [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.828 | 0 |
| 3039801 | Cocaine [Presence] in Meconium | LOINC | TRUE |  | 0.827 | 7,480 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.826 | 18,259,490 |
| 3031040 | Bacteria [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.825 | 2,363,030 |
| 36304468 | Casts [Presence] in Urine | LOINC | TRUE |  | 0.824 | 11,270 |
| 3023858 | Phenylketones [Presence] in Urine | LOINC | TRUE |  | 0.822 | 0 |
| 3010109 | Ethanol [Presence] in Urine | LOINC | TRUE |  | 0.821 | 4,452,730 |
| 3044221 | Cocaine [Presence] in Hair | LOINC | TRUE |  | 0.820 | 0 |
| 1469831 | Hyaline casts [#/volume] in Urine sediment by Automated count | LOINC | TRUE | 10*6/L | 0.817 | 0 |
| 3040980 | Glucose [Presence] in Stool | LOINC | TRUE |  | 0.816 | 0 |
| 645382 | Bacteria [Measurement] in Urine | LOINC | FALSE |  | 0.816 | 0 |
| 3051266 | Erythrocytes.non-dysmorphic [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.815 | 0 |
| 3038906 | Protein [Presence] in Urine by SSA method | LOINC | TRUE |  | 0.815 | 899,490 |
| 43055192 | Yeast [Presence] in Urine by Automated | LOINC | TRUE |  | 0.815 | 16,020 |
| 3041130 | Mixed cellular casts [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.812 | 0 |
| 21491345 | Pathologic casts [#/area] in Urine by Automated count | LOINC | TRUE | /[HPF] | 0.812 | 0 |
| 3040501 | WBC casts [#/volume] in Urine by Computer assisted method | LOINC | TRUE | 10*6/L | 0.811 | 0 |
| 1091200 | Bacteria [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.809 | 0 |
| 1092199 | Hyaline casts [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.808 | 0 |
| 1988257 | Bacilliform bacteria [Presence] in Urine sediment by Automated | LOINC | TRUE |  | 0.807 | 0 |
| 40760486 | Osmolality of 12 hour Urine | LOINC | TRUE | mmol/kg | 0.806 | 0 |
| 1988670 | Cocci bacteria [Presence] in Urine sediment by Automated | LOINC | TRUE |  | 0.804 | 0 |
| 4065777 | Urine nitrite | SNOMED | TRUE |  | 0.804 | 15,320 |
| 4014489 | Cell count, urine | SNOMED | TRUE |  | 0.803 | 0 |
| 3009531 | Nitrite [Mass/volume] in Urine by Test strip | LOINC | TRUE | g/L | 0.803 | 6,760,160 |
| 1092319 | Casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.801 | 0 |
| 3028160 | Osmolality of Specimen | LOINC | TRUE | mmol/kg | 0.800 | 30,430 |
| 3008960 | Albumin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.798 | 25,290 |
| 3044039 | Cell count panel - Body fluid | LOINC | TRUE |  | 0.797 | 35,050 |
| 4198267 | Nitrite not detected in urine | SNOMED | TRUE |  | 0.796 | 0 |
| 3024291 | Alpha 1 globulin [Presence] in Urine | LOINC | TRUE |  | 0.796 | 24,700 |
| 36659836 | Osmolality of Urine from Fetus | LOINC | TRUE | mmol/kg | 0.795 | 0 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.795 | 11,072,790 |
| 4237146 | Osmolality | SNOMED | TRUE |  | 0.792 | 0 |
| 3043079 | Bacterial Ag panel - Urine | LOINC | TRUE |  | 0.792 | 0 |
| 3042209 | Waxy casts [#/volume] in Urine sediment | LOINC | TRUE | 10*3/L | 0.791 | 560,830 |
| 3028923 | Bacteria [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.790 | 6,735,360 |
| 37173623 | Albumin mass concentration in urine | SNOMED | TRUE |  | 0.784 | 0 |
| 3028855 | Bacteria [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.780 | 54,870 |
| 36304340 | Urinary cell count CNAMTS panel - 3 hour Urine | LOINC | TRUE |  | 0.774 | 0 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.774 | 45,060 |
| 3029287 | Urinalysis microscopic panel [#/volume] - Urine by Automated count | LOINC | TRUE |  | 0.773 | 131,020 |
| 648891 | Bacteria [Measurement] in Urine sediment | LOINC | FALSE |  | 0.771 | 0 |
| 1091309 | Bacteria [#/area] in Urine sediment | LOINC | TRUE | 10*6/L | 0.769 | 0 |
| 43054974 | Bacteria [Presence] in Prostatic fluid by Light microscopy | LOINC | TRUE |  | 0.768 | 0 |
| 3044007 | Cell count panel - Peritoneal fluid | LOINC | TRUE |  | 0.768 | 10,420 |
| 40761535 | Cells panel - Urine sediment | LOINC | TRUE |  | 0.767 | 0 |
| 3044941 | Cell count panel - Synovial fluid | LOINC | TRUE |  | 0.766 | 2,680 |
| 40761537 | Casts [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.759 | 633,130 |
| 3020896 | Bacterial susceptibility panel | LOINC | TRUE |  | 0.757 | 1,810 |
| 3025041 | Antibody coated bacteria [Presence] in Urine by Immunofluorescence | LOINC | TRUE |  | 0.752 | 0 |
| 3045788 | Cell count panel - Pleural fluid | LOINC | TRUE |  | 0.752 | 0 |
| 1761772 | Urinary tract pathogens panel - Urine by Culture | LOINC | TRUE |  | 0.752 | 0 |
| 3044290 | Cell count panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.751 | 15,300 |
| 3041668 | Urinalysis microscopic panel [#/area] - Urine sediment by Automated count | LOINC | TRUE |  | 0.745 | 69,690 |
| 4059318 | Microbial identification and susceptibility test | SNOMED | TRUE |  | 0.744 | 0 |
| 1259947 | Bacteria Identification and Susceptibility in Positive blood culture Document | LOINC | TRUE |  | 0.741 | 0 |
| 4014502 | Bacterial culture, urine, with organism identification | SNOMED | TRUE |  | 0.718 | 29,299,330 |
| 4205241 | Identification of microorganisms in urine culture | SNOMED | TRUE |  | 0.714 | 0 |
| 1989494 | Urinary tract pathogens panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.705 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8277 | albumiini,osoitus,virtsa | estimate | estimate | 5280 | 2708 | 83% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | N[59] |  |  |  |  |  | Albumin [Presence] in Urine |
| 8278 | albumiini,osoitus,virtsa |  |  | 1101 | 710 | 17% | name+values | 42.23 | [1, 1, 1, 1, 1, 1, 2, 2, 2] |  | A[87] | POS 66%, NEG 26% |  |  |  |  | Albumin [Presence] in Urine |
| 8279 | bakt.vilj.,virtsasta |  |  | 132 | 47 | 100% | name | 100 |  |  | N[110] | POS 7%, NEG 79% |  |  |  |  | Bacteria identified in Urine by Culture |
| 8280 | bakteerit,virtsa |  |  | 9687 | 3292 | 100% | name | 100 |  |  | N[34] | NEG 67% |  |  |  |  | Bacteria [Presence] in Urine |
| 8281 | bakteerit,virtsasta,partikkelinlaskijalla,osatutk. |  |  | 353 | 192 | 100% | name | 100 |  |  | A[57] | POS 14%, NEG 83% |  |  |  |  | Bacteria [Presence] in Urine by Automated |
| 8282 | bakteerit,virtsasta,uf5000 |  |  | 139 | 121 | 100% | name | 100 |  |  | N[32];A[14] | NEG 78% |  |  |  |  | Bacteria [Presence] in Urine by Flow cytometry |
| 8283 | bakteeritvirtsasta |  |  | 6814 | 5260 | 100% | name | 100 |  |  | A[673] | POS 18%, NEG 77% |  |  |  |  | Bacteria [Presence] in Urine |
| 8284 | buprenorfiini(kval),virtsasta |  |  | 183 | 93 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Buprenorphine [Presence] in Urine |
| 8285 | epiteelisolut,virtsa | e6/l | e6/l | 9501 | 3274 | 98% | name+unit+values | 0 | [0.3, 0.6, 1, 1.5, 2.2, 3.3, 5.3, 9.1, 19.6] | AF[0,10] AM[0,10] MF[0,10] | N[29];A[1702] |  |  |  |  |  | Epithelial cells [#/volume] in Urine |
| 8286 | epiteelisolut,virtsa |  |  | 191 | 159 | 2% | name | 100 |  | AF[0,10] |  |  |  |  |  |  | Epithelial cells [#/volume] in Urine |
| 8287 | epiteelisolut,virtsasta | e6/l | e6/l | 5964 | 2177 | 98% | name+unit+values | 0 | [0.1, 0.4, 0.7, 1.2, 1.8, 2.7, 4.2, 7.1, 14.8] | AF[,10] AM[,10] | A[668] |  |  |  |  |  | Epithelial cells [#/volume] in Urine |
| 8288 | epiteelisolut,virtsasta |  |  | 102 | 88 | 2% | name | 100 |  |  |  |  |  |  |  |  | Epithelial cells [#/volume] in Urine |
| 8289 | epiteelisolut,virtsasta,partikkelinlaskijalla,osatutk. | e6/l | e6/l | 343 | 190 | 97% | name+unit+values | 0 | [0.2, 0.4, 0.5, 1, 1.3, 1.9, 2.6, 3.8, 8.7] |  | A[26] |  |  |  |  |  | Epithelial cells [#/volume] in Urine by Automated count |
| 8290 | erytrosyytit,virtsasta,partikkelinlaskijalla,osatutk. | e6/l | e6/l | 342 | 189 | 97% | name+unit+values | 0 | [3.2, 4.3, 5.6, 7, 8.9, 11.2, 15.6, 24.9, 81.6] |  | A[77];H[6] |  |  |  |  |  | Erythrocytes [#/volume] in Urine by Automated count |
| 8291 | etyyliglukuronidinosoitusvirtsasta |  |  | 137 | 17 | 100% | name | 100 |  |  |  |  |  |  |  |  | Ethyl glucuronide [Presence] in Urine |
| 8292 | glukoosi(kval),virtsasta,osatutk. |  |  | 1832 | 931 | 100% | name+values | 88.97 | [2, 2, 2, 3, 3, 3, 3, 3, 3] |  | A[204] | POS 11%, NEG 87% |  |  |  |  | Glucose [Presence] in Urine |
| 8293 | glukoosinosoitusvirtsasta |  |  | 110 | 67 | 100% | name | 84.55 |  |  |  | POS 18%, NEG 69% |  |  |  |  | Glucose [Presence] in Urine |
| 8294 | kannabis(kval),virtsasta |  |  | 186 | 94 | 100% | name | 100 |  |  |  | NEG 92% |  |  |  |  | Cannabinoids [Presence] in Urine |
| 8295 | ketoaineetvirtsasta |  |  | 114 | 70 | 100% | name | 91.23 |  |  |  | POS 9%, NEG 75% |  |  |  |  | Ketones [Presence] in Urine |
| 8296 | klonatsepaamin(7acl)osoitusvirtsasta. |  |  | 517 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | 7-Aminoclonazepam [Presence] in Urine |
| 8297 | kokaiini(kval),virtsasta |  |  | 184 | 93 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cocaine [Presence] in Urine |
| 8298 | leukosyytit,virtsasta,osoitus,osatutk. |  |  | 1832 | 931 | 100% | name+values | 75.55 | [1, 1, 2, 2, 2, 2, 3, 3, 3] |  | A[458] | POS 25%, NEG 73% |  |  |  |  | Leukocytes [Presence] in Urine |
| 8299 | leukosyyttienosoittaminenvirtsasta |  |  | 112 | 68 | 100% | name | 72.32 |  |  |  | POS 29%, NEG 52% |  |  |  |  | Leukocytes [Presence] in Urine |
| 8300 | lieriöt,virtsa | e6/l | e6/l | 9501 | 3275 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0.13, 0.14, 0.28, 0.54, 1.12] | AF[0,1] AM[0,1] MF[0,1] | N[31];A[1008] |  |  |  |  |  | Casts [#/volume] in Urine |
| 8301 | lieriöt,virtsa |  |  | 200 | 169 | 2% | name | 100 |  | AF[0,1] AM[0,1] |  |  |  |  |  |  | Casts [#/volume] in Urine |
| 8302 | lieriöt,virtsasta | e6/l | e6/l | 5963 | 2177 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.13, 0.27, 0.41, 0.96] | AF[,1] AM[,1] | A[416] |  |  |  |  |  | Casts [#/volume] in Urine |
| 8303 | lieriöt,virtsasta |  |  | 107 | 94 | 2% | name | 100 |  |  |  |  |  |  |  |  | Casts [#/volume] in Urine |
| 8304 | lieriöt,virtsasta,partikkelinlaskijalla,osatutk. | e6/l | e6/l | 343 | 190 | 97% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0.1, 0.1, 0.7] |  | A[20] |  |  |  |  |  | Casts [#/volume] in Urine by Automated count |
| 8305 | metadoni(kval),virtsasta |  |  | 183 | 93 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Methadone [Presence] in Urine |
| 8306 | metamfetamiini(kval),virtsasta |  |  | 183 | 93 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Methamphetamine [Presence] in Urine |
| 8307 | metyylifenidaatinosoitus,virtsasta |  |  | 516 | 22 | 100% | name | 100 |  |  |  |  |  |  |  |  | Methylphenidate [Presence] in Urine |
| 8308 | nitriitinosoittaminenvirtsasta |  |  | 112 | 68 | 100% | name | 100 |  |  |  | POS 11%, NEG 76% |  |  |  |  | Nitrite [Presence] in Urine |
| 8309 | nitriitti(kval),virtsasta,osatutk. |  |  | 1832 | 931 | 100% | name | 100 |  |  | A[174] | POS 10%, NEG 88% |  |  |  |  | Nitrite [Presence] in Urine |
| 8310 | opiaatit(kval),virtsasta |  |  | 185 | 94 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Opiates [Presence] in Urine |
| 8311 | osmolaliteetti,virtsasta,partikkelinlaskijalla,osatutk. | mosm/kgh2o | mosm/kgh2o | 343 | 190 | 97% | name+unit+values | 0 | [314, 373, 431, 481, 527, 575, 623, 678, 739] |  | A[30] |  |  |  |  |  | Osmolality of Urine |
| 8312 | proteiini,(kval),virtsasta,osatutk. |  |  | 1832 | 931 | 100% | name+values | 88.92 | [1, 1, 1, 1, 1, 2, 2, 2, 2] |  | A[208] | POS 11%, NEG 87% |  |  |  |  | Protein [Presence] in Urine |
| 8313 | solut,virtsa |  |  | 329 | 251 | 100% | name | 100 |  |  | N[53] |  |  |  |  |  | Cell count panel - Urine |
| 8314 | solut,virtsasta |  |  | 6919 | 2383 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cell count panel - Urine |
| 8315 | tramadol(kval),virtsasta |  |  | 183 | 93 | 100% | name | 100 |  |  |  | NEG 91% |  |  |  |  | Tramadol [Presence] in Urine |
| 8316 | u-albumiini(kval)tykslab.osat. |  |  | 451 | 383 | 100% | name | 100 |  |  | N[451] | NEG 97% |  |  | Urine |  | Albumin [Presence] in Urine |
| 8317 | u-albumiini(kval)tyksosat. |  |  | 159 | 137 | 100% | name | 100 |  |  | N[159] |  |  |  | Urine |  | Albumin [Presence] in Urine |
| 8318 | u-bakteerintunnistusjaherkkyys |  |  | 136 | 76 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Bacteria identification and susceptibility panel - Urine |
| 8319 | u-bakteerit,lausunt |  |  | 22902 | 9235 | 100% | name | 100 |  |  | N[14026] | NEG 62% |  |  | Urine |  | Bacteria [Presence] in Urine |
| 8320 | u-buprenorfiini(kval),virtsasta |  |  | 251 | 199 | 100% | name | 100 |  |  |  | POS 3%, NEG 90% |  |  | Urine |  | Buprenorphine [Presence] in Urine |
| 8321 | u-erytrosyytit(kval)tykslab.osat. |  |  | 451 | 383 | 100% | name | 100 |  |  | N[451] | NEG 82% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 8322 | u-erytrosyytit(kval)tyksosat. |  |  | 159 | 137 | 100% | name | 100 |  |  | N[159] | NEG 76% |  |  | Urine |  | Erythrocytes [Presence] in Urine |
| 8323 | u-glukoosi(kval)tykslabosastutk. |  |  | 451 | 383 | 100% | name | 100 |  |  | N[451] | NEG 94% |  |  | Urine |  | Glucose [Presence] in Urine |
| 8324 | u-glukoosi(kval)tyksosatutk. |  |  | 159 | 137 | 100% | name | 100 |  |  | N[159] | NEG 94% |  |  | Urine |  | Glucose [Presence] in Urine |
| 8325 | u-leukosyytit(kval)tykslab.osat. |  |  | 451 | 383 | 100% | name | 100 |  |  | N[451] | NEG 75% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 8326 | u-leukosyytit(kval)tyksosat. |  |  | 159 | 137 | 100% | name | 100 |  |  | N[159] | NEG 68% |  |  | Urine |  | Leukocytes [Presence] in Urine |
| 8327 | u-nitriitti(kval)tykslab. |  |  | 451 | 383 | 100% | name | 100 |  |  | N[451] | NEG 93% |  |  | Urine |  | Nitrite [Presence] in Urine |
| 8328 | u-nitriitti(kval)tyksosat. |  |  | 159 | 137 | 100% | name | 100 |  |  | N[159] | NEG 92% |  |  | Urine |  | Nitrite [Presence] in Urine |
| 8329 | valkuaisaineetvirtsasta |  |  | 111 | 68 | 100% | name | 74.77 |  |  |  | POS 27%, NEG 48% |  |  |  |  | Protein [Presence] in Urine |
| 8330 | verenosoittaminenvirtsasta |  |  | 112 | 68 | 100% | name | 68.75 |  |  |  | POS 32%, NEG 38% |  |  |  |  | Blood [Presence] in Urine |
| 8331 | veri,virtsasta(osoitus),osatutk. |  |  | 1832 | 931 | 100% | name+values | 71.4 | [1, 1, 1, 1, 1, 2, 2, 2, 3] |  | A[533] | POS 29%, NEG 69% |  |  |  |  | Blood [Presence] in Urine |

