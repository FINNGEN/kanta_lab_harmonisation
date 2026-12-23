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
Here is group 131.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3030793 | Esophageal manometry study | LOINC | TRUE |  | 1.000 | 0 |
| 3012565 | Volume of 24 hour Urine | LOINC | TRUE | mL | 1.000 | 1,170,300 |
| 21491979 | Prolactin monomeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.981 | 0 |
| 3009542 | Hematocrit [Volume Fraction] of Blood by calculation | LOINC | TRUE | % | 0.979 | 394,980,000 |
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.967 | 0 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 0.962 | 361,155,380 |
| 3026725 | Estradiol (E2) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.958 | 50,210 |
| 3044928 | Microscopic observation [Identifier] in Specimen by Electron microscopy | LOINC | TRUE |  | 0.950 | 0 |
| 42868681 | Estrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.946 | 0 |
| 21491864 | Prolactin.dimeric [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.934 | 0 |
| 3039784 | Hemoglobin F [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.930 | 0 |
| 3023884 | Cholesterol in HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.927 | 5,105,590 |
| 3011258 | Bilirubin.total [Presence] in Urine | LOINC | TRUE |  | 0.927 | 12,079,710 |
| 3034933 | Prolactin monomeric [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.925 | 9,380 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 0.917 | 12,736,890 |
| 3021387 | Prolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.915 | 79,800 |
| 3017768 | Volume [Flow] of 24 hour Urine | LOINC | TRUE | L/(24.h) | 0.914 | 200,510 |
| 3045723 | Viable cells/cells in Specimen | LOINC | TRUE | % | 0.913 | 61,970 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.913 | 0 |
| 42868674 | Cholesterol in HDL/Cholesterol.total [Molar ratio] in Serum or Plasma | LOINC | TRUE | /10*3 | 0.911 | 0 |
| 36305393 | Pure tone threshold audiometry panel | LOINC | TRUE |  | 0.909 | 0 |
| 3032467 | Bilirubin+Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.909 | 6,010 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.908 | 1,963,280 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.898 | 55,160 |
| 3014339 | Estrone (E1) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.898 | 0 |
| 4227850 | Timed urine volume | SNOMED | TRUE |  | 0.897 | 0 |
| 3038071 | Oxygen [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.897 | 416,130 |
| 3008108 | Hematocrit [Volume Fraction] of Body fluid by calculation | LOINC | TRUE | % | 0.896 | 9,094,230 |
| 1616654 | Oxygen [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.896 | 0 |
| 3028494 | Microscopic observation [Identifier] in Tissue by Dry mount | LOINC | TRUE |  | 0.895 | 0 |
| 21491980 | Prolactin monomeric/Prolactin in Serum or Plasma | LOINC | TRUE | % | 0.893 | 0 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.893 | 0 |
| 4049641 | Esophageal manometry | SNOMED | TRUE |  | 0.892 | 28,870 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.889 | 0 |
| 1617445 | Oxygen content in Central venous blood | LOINC | TRUE | mol/L | 0.889 | 0 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.888 | 0 |
| 42529214 | Estradiol (E2) [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.887 | 0 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.886 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.883 | 49,040 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.883 | 0 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.882 | 3,880,820 |
| 3025285 | Estradiol (E2) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.881 | 2,822,510 |
| 648666 | Hemoglobin F [Measurement] in Blood | LOINC | FALSE |  | 0.880 | 0 |
| 40758605 | Estradiol (E2) [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | pmol/L | 0.880 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.878 | 0 |
| 43534046 | Estradiol (E2) [Moles/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | pmol/L | 0.875 | 0 |
| 1761861 | Pure tone bone conduction threshold audiometry panel | LOINC | TRUE |  | 0.874 | 0 |
| 3023230 | Hematocrit [Volume Fraction] of Arterial blood by calculation | LOINC | TRUE | % | 0.874 | 3,170,000 |
| 3011163 | Cholesterol.total/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.873 | 75,064,970 |
| 3031309 | Prolactin monomeric/Prolactin.total in Serum or Plasma | LOINC | TRUE | % | 0.873 | 3,590 |
| 3012631 | Estriol (E3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.872 | 0 |
| 42529228 | Prolactin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*-3.[iU]/L | 0.871 | 0 |
| 44816844 | Macroprolactin [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.871 | 0 |
| 3035870 | Volume of 24 hour Specimen | LOINC | TRUE | mL | 0.868 | 18,700 |
| 3017835 | Volume of 4 hour Urine | LOINC | TRUE | mL | 0.866 | 0 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.866 | 1,080,290 |
| 40761551 | Bilirubin [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.865 | 381,440 |
| 3045560 | Bacteria # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.865 | 191,810 |
| 3004722 | Prolactin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.864 | 1,509,540 |
| 42869601 | Oxygen saturation [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.862 | 0 |
| 3043867 | Bacteria # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.862 | 0 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.862 | 18,125,380 |
| 3019909 | Hematocrit [Volume Fraction] of Blood by Centrifugation | LOINC | TRUE | % | 0.861 | 64,470 |
| 3045058 | Bacteria # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.860 | 149,150 |
| 3027646 | Estrogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.860 | 323,000 |
| 3046647 | Bacteria # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.860 | 119,400 |
| 3026434 | Volume of 12 hour Urine | LOINC | TRUE | mL | 0.859 | 0 |
| 3018465 | Oxygen saturation in Mixed venous blood | LOINC | TRUE |  | 0.858 | 2,218,670 |
| 3028813 | Hematocrit [Volume Fraction] of Capillary blood by calculation | LOINC | TRUE | % | 0.858 | 544,310 |
| 3017396 | Urobilin [Presence] in Urine | LOINC | TRUE |  | 0.857 | 0 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.856 | 0 |
| 3046136 | Bacteria # 7 identified in Specimen by Culture | LOINC | TRUE |  | 0.856 | 0 |
| 40762366 | Oxygen capacity [Volume Fraction] in Arterial blood | LOINC | TRUE | % | 0.855 | 98,620 |
| 3044420 | Bacteria # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.855 | 0 |
| 3024461 | Microorganism identified in Specimen by Culture | LOINC | TRUE |  | 0.855 | 3,642,490 |
| 37209030 | Haematocrit volume fraction of blood | SNOMED | TRUE |  | 0.854 | 0 |
| 42869583 | Hematocrit [Pure volume fraction] of Body fluid by calculation | LOINC | TRUE |  | 0.852 | 0 |
| 3034976 | Hematocrit [Volume Fraction] of Venous blood by calculation | LOINC | TRUE | % | 0.852 | 232,970 |
| 37169326 | Monomeric prolactin arbitrary concentration in serum | SNOMED | TRUE |  | 0.850 | 0 |
| 3027247 | Bacteria identified in Specimen | LOINC | TRUE |  | 0.850 | 85,160 |
| 3016087 | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.850 | 1,334,960 |
| 3043578 | Bacteria # 5 identified in Specimen by Culture | LOINC | TRUE |  | 0.848 | 108,580 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.848 | 0 |
| 3017842 | Microscopic observation [Identifier] in Stool by Electron microscopy | LOINC | TRUE |  | 0.848 | 0 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.847 | 156,950 |
| 3050746 | Hematocrit [Volume Fraction] of Blood by Estimated | LOINC | TRUE | % | 0.846 | 487,640 |
| 3018834 | Bilirubin.total [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.844 | 59,610,140 |
| 1616373 | Oxygen saturation in Central venous blood | LOINC | TRUE | % | 0.844 | 0 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.844 | 30,240,600 |
| 3042353 | Volume of 72 hour Urine | LOINC | TRUE | mL | 0.842 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.839 | 0 |
| 647620 | Estrogen [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.838 | 0 |
| 3039222 | Hemoglobin F [Mass/volume] in Blood by Electrophoresis | LOINC | TRUE | g/L | 0.837 | 0 |
| 3022345 | Volume of 8 hour Urine | LOINC | TRUE | mL | 0.837 | 0 |
| 4091134 | Pure tone audiometry | SNOMED | TRUE |  | 0.836 | 459,010 |
| 3010132 | Cholesterol in LDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.836 | 111,830 |
| 3007222 | Microscopic observation [Identifier] in Tissue by Silver nitrate stain | LOINC | TRUE |  | 0.836 | 0 |
| 4077510 | Bilirubin in urine - finding | SNOMED | TRUE |  | 0.834 | 0 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.832 | 2,069,150 |
| 3015745 | Hemoglobin F [Presence] in Blood | LOINC | TRUE |  | 0.830 | 8,370 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.829 | 32,190 |
| 3030477 | Bilirubin.total [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.827 | 3,677,780 |
| 3027939 | Cholesterol in HDL/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.827 | 142,360 |
| 3007070 | Cholesterol in HDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.825 | 120,196,300 |
| 3020381 | Volume of 2 hour Urine | LOINC | TRUE | mL | 0.824 | 0 |
| 3003905 | Microscopic observation [Identifier] in Specimen by Smear | LOINC | TRUE |  | 0.823 | 10,540 |
| 3014553 | Volume of 10 hour Urine | LOINC | TRUE | mL | 0.821 | 0 |
| 3035140 | Volume of 24 hour Stool | LOINC | TRUE | mL | 0.821 | 0 |
| 4091138 | Speech audiometry | SNOMED | TRUE |  | 0.820 | 239,540 |
| 3046897 | Bilirubin.total [Presence] in Specimen | LOINC | TRUE |  | 0.820 | 7,550 |
| 3049783 | Cholesterol in HDL/Cholesterol in HDL+VLDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 3034037 | Hematocrit [Volume Fraction] of Mixed venous blood by calculation | LOINC | TRUE | % | 0.819 | 2,510 |
| 3021565 | Hemoglobin F [Units/volume] in Blood by Electrophoresis | LOINC | TRUE | 10*3.[arb'U]/L | 0.819 | 9,140 |
| 3052202 | Cholesterol non HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 882,520 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 0.818 | 3,100,570 |
| 3037320 | Microscopic observation [Identifier] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.818 | 8,890 |
| 3044963 | Bilirubin.total [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.818 | 7,100 |
| 40767502 | Oxygen content in Mixed venous blood by calculation | LOINC | TRUE | % | 0.815 | 0 |
| 3012236 | Microscopic observation [Identifier] in Specimen by Wet preparation | LOINC | TRUE |  | 0.813 | 175,490 |
| 3032663 | Fractional oxyhemoglobin in Mixed venous blood | LOINC | TRUE | % | 0.811 | 97,900 |
| 3016360 | Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.810 | 7,868,940 |
| 40763941 | Hemoglobin [Mass/volume] in Blood from Fetus | LOINC | TRUE | g/L | 0.808 | 16,760 |
| 37208667 | HDL (high density lipoprotein) cholesterol/total cholesterol ratio in serum | SNOMED | TRUE |  | 0.807 | 0 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.806 | 11,134,140 |
| 1617160 | Diagnostic audiology results panel | LOINC | TRUE |  | 0.806 | 0 |
| 3003155 | Microscopic observation [Identifier] in Specimen by Dark field examination | LOINC | TRUE |  | 0.805 | 0 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.804 | 417,580 |
| 36031764 | Microscopic observation [Identifier] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.802 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.798 | 10,283,980 |
| 3036603 | Volume of Urine | LOINC | TRUE | mL | 0.796 | 621,310 |
| 1617021 | Hemoglobin [Mass/volume] in Central venous blood by Oximetry | LOINC | TRUE | g/L | 0.795 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.795 | 622,250 |
| 40762495 | Oxygen capacity [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.795 | 28,970 |
| 1616855 | Fractional oxyhemoglobin in Central venous blood | LOINC | TRUE | % | 0.795 | 0 |
| 40758859 | Fetal blood [Volume] in Blood | LOINC | TRUE | mL | 0.794 | 12,860 |
| 3026677 | Oxygen [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.792 | 117,690 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.787 | 39,847,170 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.787 | 5,390,340 |
| 3020277 | Hemoglobin F1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.786 | 0 |
| 647343 | Viable cells.CD34/Cells in Specimen | LOINC | FALSE |  | 0.784 | 0 |
| 3018738 | Hemoglobin F/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.782 | 990,390 |
| 40763791 | Oxygen content in Venous blood by calculation | LOINC | TRUE | % | 0.782 | 7,280 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 0.778 | 52,179,580 |
| 4014026 | Specimen volume measurement for timed urine collection | SNOMED | TRUE |  | 0.774 | 1,795,890 |
| 3002453 | Volume of 6 hour Urine | LOINC | TRUE | mL | 0.774 | 0 |
| 37392929 | Haemoglobin F level | SNOMED | TRUE |  | 0.773 | 0 |
| 42869587 | Hematocrit [Pure volume fraction] of Arterial blood by calculation | LOINC | TRUE |  | 0.770 | 0 |
| 40760502 | Volume [Flow] of 12 hour Urine | LOINC | TRUE | L/(24.h) | 0.770 | 0 |
| 3015227 | Volume of 5 hour Urine | LOINC | TRUE | mL | 0.769 | 0 |
| 3045702 | Viable cells/cells in Blood | LOINC | TRUE | % | 0.768 | 31,560 |
| 4071702 | Audiometric test | SNOMED | TRUE |  | 0.764 | 511,750 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.758 | 2,795,540 |
| 3027315 | Oxygen [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 0.755 | 2,596,140 |
| 1616467 | Auditory brainstem response panel | LOINC | TRUE |  | 0.750 | 0 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.747 | 59,584,140 |
| 3002083 | Esophagoscopy study | LOINC | TRUE |  | 0.745 | 0 |
| 4202350 | Basic comprehensive audiometry testing | SNOMED | TRUE |  | 0.735 | 0 |
| 40487877 | 24 hour esophageal pH study | SNOMED | TRUE |  | 0.728 | 0 |
| 3050943 | Newborn hearing screening panel | LOINC | TRUE |  | 0.725 | 0 |
| 4079014 | Pure tone audiometry using attention raising techniques | SNOMED | TRUE |  | 0.723 | 0 |
| 4069408 | Basic pure tone audiometry, air and bone | SNOMED | TRUE |  | 0.722 | 0 |
| 4027244 | Hemodynamic impedance waveform | SNOMED | TRUE |  | 0.719 | 0 |
| 3045749 | Viable cells/cells in Bone marrow | LOINC | TRUE | % | 0.717 | 0 |
| 3051399 | Genetic variant clinical significance [Interpretation] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.717 | 1,100 |
| 3034479 | Hemodynamic measurement method | LOINC | TRUE |  | 0.715 | 0 |
| 4091727 | Air conduction pure tone audiometry, manual with ear phones | SNOMED | TRUE |  | 0.715 | 0 |
| 4091729 | Automated pure tone audiometry | SNOMED | TRUE |  | 0.714 | 0 |
| 3029094 | Microorganism [#/volume] in Specimen by Viability count | LOINC | TRUE | 10*3/L | 0.713 | 0 |
| 44816731 | CD3-CD4+ cells/cells in Specimen | LOINC | TRUE | % | 0.708 | 0 |
| 40763401 | Viable CD34 cells/CD34 cells in Body fluid | LOINC | TRUE | % | 0.705 | 0 |
| 40763629 | HC gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.700 | 7,310 |
| 40763400 | Viable CD34 cells/cells in Body fluid | LOINC | TRUE | % | 0.700 | 0 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.697 | 28,650 |
| 3029547 | Molecular diagnostic overall interpretation [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.696 | 18,070 |
| 646344 | Bone marrow failure multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.696 | 0 |
| 4105236 | Special audiometric function test | SNOMED | TRUE |  | 0.694 | 0 |
| 43533765 | Newborn hearing screen panel of Ear - left | LOINC | TRUE |  | 0.694 | 0 |
| 4079440 | Speech audiometry using adult wordlists | SNOMED | TRUE |  | 0.689 | 0 |
| 1761578 | Genetic disease analysis overall carrier interpretation in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.687 | 0 |
| 1002204 | Genetic variant diagnostic significance [Interpretation] in Blood or Tissue Narrative | LOINC | TRUE |  | 0.683 | 0 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.679 | 9,850 |
| 1761511 | Lymphocytes/cells in Blood mononuclear cells by Immunoassay | LOINC | TRUE |  | 0.679 | 0 |
| 1002087 | Genetic variant prognostic significance [Interpretation] in Blood or Tissue Narrative | LOINC | TRUE |  | 0.677 | 0 |
| 4236344 | Vascular impedance determination | SNOMED | TRUE |  | 0.674 | 0 |
| 3035542 | Esophagoscopy Study observation | LOINC | TRUE |  | 0.673 | 0 |
| 1260049 | CD34 recipient derived/CD34 cells in Bone marrow by Molecular genetics method --post stem cell transplant | LOINC | TRUE | % | 0.673 | 0 |
| 1259483 | Plasma cell myeloma multigene analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.668 | 0 |
| 40757578 | FLT3 gene targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.668 | 1,840 |
| 40757582 | CYP2C9 and VKORC1 [Interpretation] in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.668 | 0 |
| 1091656 | Hereditary multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.666 | 0 |
| 44816911 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.665 | 0 |
| 44816903 | t(4;11)(q21.3;q23)(AFF1,MLL) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.665 | 0 |
| 44786879 | Disease category [Interpretation] in Bone marrow | LOINC | TRUE |  | 0.664 | 1,290 |
| 4321858 | Esophagus acid reflux test with intraluminal pH electrode | SNOMED | TRUE |  | 0.664 | 6,930 |
| 3039076 | Gene product metabolic activity interpretation in Blood or Tissue Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.663 | 0 |
| 36031203 | Mononuclear cells [#] in Blood product unit | LOINC | TRUE | 10*9 | 0.663 | 0 |
| 3001870 | Mononuclear cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.661 | 18,830 |
| 1091264 | Cells.recipient derived/cells in Bone marrow by Molecular genetics method --post stem cell transplant | LOINC | TRUE | % | 0.660 | 0 |
| 4091136 | Performance test of hearing | SNOMED | TRUE |  | 0.659 | 0 |
| 1092115 | Hereditary thrombosis disorders multigene analysis in Blood by Molecular genetics method | LOINC | TRUE |  | 0.653 | 0 |
| 37020629 | N Ag inferred phenotype [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.652 | 0 |
| 4099827 | Mononuclear cell function assay | SNOMED | TRUE |  | 0.651 | 0 |
| 4098516 | Impedance plethysmography | SNOMED | TRUE |  | 0.649 | 0 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.648 | 20,300 |
| 3013700 | Promonocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.641 | 0 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.640 | 58,800 |
| 3014648 | Hemodynamic method Type of | LOINC | TRUE |  | 0.640 | 0 |
| 3018718 | Plasma cells/Leukocytes in Blood | LOINC | TRUE | % | 0.637 | 5,924,140 |
| 4082814 | Thoracic impedance cardiography | SNOMED | TRUE |  | 0.637 | 0 |
| 37017257 | Anorectal manometry | SNOMED | TRUE |  | 0.631 | 177,520 |
| 3036957 | EGD Study | LOINC | TRUE |  | 0.629 | 0 |
| 4134283 | Hemodynamic waveform | SNOMED | TRUE |  | 0.625 | 0 |
| 21490713 | Transthoracic impedance | LOINC | TRUE |  | 0.622 | 0 |
| 21490768 | Velocity index Aorta Non-invasive impedance cardiography (NI-ICG) | LOINC | TRUE |  | 0.618 | 0 |
| 3013752 | Hematocrit [Volume Fraction] of Blood by Impedance | LOINC | TRUE | % | 0.614 | 106,980 |
| 21490514 | Intraluminal [Pressure] Esophagus | LOINC | TRUE |  | 0.611 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.597 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6009 | -em-bl |  |  | 104 | 97 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] by Electron microscopy |
| 6010 | -hdl/kol | % | % | 5342 | 3622 | 100% | name+unit+values | 0 | [21, 25, 28, 31, 34, 37, 40, 44, 49] |  | N[912] |  |  |  |  |  | Cholesterol in HDL/Cholesterol.total in Serum or Plasma |
| 6011 | -hdl/kol. | % | % | 6937 | 4436 | 100% | name+unit+values | 0 | [21, 25, 29, 32, 35, 38, 41, 46, 51] |  | N[1234] |  |  |  |  |  | Cholesterol in HDL/Cholesterol.total in Serum or Plasma |
| 6012 | -vi |  |  | 110 | 98 | 100% | name | 100 |  |  |  |  |  |  |  | Culture | Bacteria identified in Unspecified specimen by Culture |
| 6013 | ab-o2-vol | % | % | 266987 | 26383 | 96% | name+unit+values | 0 | [11.7, 12.6, 13.3, 14, 14.8, 15.6, 16.4, 17.4, 18.8] | AF[18,23] AM[18,23] MF[18,23] MM[18,23] | N[29317];A[38823];L[170923];H[499] |  |  |  | Arterial blood |  | Oxygen [Volume/volume] in Arterial blood |
| 6014 | ab-o2-vol | vol% | vol% | 1492 | 427 | 1% | name+unit+values | 0 | [11.9, 13.1, 14.1, 15, 15.7, 16.5, 17.4, 18.4, 19.7] | AF[16,23] AM[16,23] | A[795] |  |  |  | Arterial blood |  | Oxygen [Volume/volume] in Arterial blood |
| 6015 | ab-o2-vol |  |  | 9286 | 1920 | 3% | name | 99.5 |  | AF[15,23] AM[15,23] | N[28];A[4867] |  |  |  | Arterial blood |  | Oxygen [Volume/volume] in Arterial blood |
| 6016 | b-hbfvol |  |  | 156 | 146 | 91% | name | 100 |  |  | N[75] | BELOW 94% |  |  | Blood |  | Hemoglobin F [Volume] in Blood |
| 6017 | b-hkr.fol |  |  | 153 | 116 | 85% | name+values | 0 | [0.36, 0.37, 0.38, 0.4, 0.41, 0.42, 0.43, 0.45, 0.46] |  | A[32] |  |  |  | Blood |  | Hematocrit [Volume Fraction] in Blood |
| 6018 | b-molbiol |  |  | 592 | 380 | 100% | name | 100 |  |  | N[30] |  |  |  | Blood |  | Molecular genetics study [Interpretation] in Blood |
| 6019 | bm-molbiol |  |  | 2435 | 1084 | 100% | name | 100 |  |  | N[151] |  |  |  | Bone marrow |  | Molecular genetics study [Interpretation] in Bone marrow |
| 6020 | bm-molbiot |  |  | 116 | 44 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Molecular genetics study [Interpretation] in Bone marrow |
| 6021 | cu-vm | ml | ml | 2756 | 1051 | 77% | name+unit+values | 0.07 | [297, 375, 450, 524, 604, 682, 783, 909, 1100] |  | N[461] |  |  |  | Collected urine |  | Volume of Timed urine |
| 6022 | cu-vm |  |  | 828 | 599 | 23% | name+values | 11.47 | [282, 375, 448, 517, 596, 673, 789, 938, 1165] |  | N[710] |  |  |  | Collected urine |  | Volume of Timed urine |
| 6023 | du-vm | ml | ml | 866 | 478 | 92% | name+unit+values | 0 | [1036, 1280, 1530, 1739, 1930, 2161, 2399, 2690, 3031] |  | N[62] |  |  |  | 24-hour urine |  | Volume of 24 hour Urine |
| 6024 | du-vmml | ml | ml | 261 | 132 | 78% | name+unit+values | 0.38 | [710, 1100, 1450, 1650, 1850, 2100, 2350, 2600, 2900] |  | N[65] |  |  |  | 24-hour urine |  | Volume of 24 hour Urine |
| 6025 | e-rdw(ko) | % | % | 509 | 414 | 100% | name+unit+values | 0 | [12, 12, 13, 13, 13, 13, 13, 14, 14] |  | N[488];A[21] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Blood |
| 6026 | erisopimus |  |  | 286 | 267 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6027 | hdl/kol | % | % | 229219 | 49629 | 99% | name+unit+values | 0 | [21, 25, 28, 30, 33, 35, 38, 42, 47] |  | N[23298] |  |  |  |  |  | Cholesterol in HDL/Cholesterol.total in Serum or Plasma |
| 6028 | hdl/kol |  |  | 2193 | 2047 | 1% | name | 100 |  |  | N[7] |  |  |  |  |  | Cholesterol in HDL/Cholesterol.total in Serum or Plasma |
| 6029 | hdl/kol. | % | % | 20997 | 15359 | 99% | name+unit+values | 0 | [23, 27, 30, 33, 36, 39, 42, 45, 50] |  |  |  |  |  |  |  | Cholesterol in HDL/Cholesterol.total in Serum or Plasma |
| 6030 | hdl/kol. |  |  | 175 | 174 | 1% | name | 100 |  |  |  |  |  |  |  |  | Cholesterol in HDL/Cholesterol.total in Serum or Plasma |
| 6031 | ks-viabil |  |  | 220 | 190 | 100% | name | 100 |  |  | N[77] |  |  |  |  |  | Viable cells/Cells.total in Specimen |
| 6032 | mb-o2-vol | % | % | 375 | 151 | 100% | name+unit+values | 0 | [5.5, 7, 8.2, 8.8, 9.4, 10, 10.7, 11.3, 12.3] |  | N[338] |  |  |  |  |  | Oxygen [Volume/volume] in Mixed venous blood |
| 6033 | oma-audio |  |  | 157 | 142 | 100% | name | 100 |  |  |  |  |  |  |  |  | Audiometry panel |
| 6034 | p-pbmcbio |  |  | 448 | 445 | 100% | name | 100 |  |  | N[367] |  |  |  | Plasma |  | Peripheral blood mononuclear cells in Plasma |
| 6035 | pt-esopais |  |  | 157 | 155 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Esophageal manometry study |
| 6036 | pt-esozmot |  |  | 499 | 487 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Esophageal motility and impedance study |
| 6037 | pt-hembio |  |  | 138 | 111 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Hemodynamic bioimpedance study |
| 6038 | puheaudio |  |  | 156 | 154 | 100% | name | 100 |  |  |  |  |  |  |  |  | Speech audiometry panel |
| 6039 | s-e2 | nmol/l | nmol/l | 11047 | 7538 | 80% | name+unit+values | 2.52 | [0.07, 0.1, 0.13, 0.155, 0.2, 0.26, 0.37, 0.54, 0.97] | AM[,0.16] | N[2740];A[111];H[386] |  | S -Estradioli |  | Serum |  | Estradiol [Moles/volume] in Serum or Plasma |
| 6040 | s-e2 |  |  | 2738 | 2197 | 20% | name+values | 85.35 | [0.068, 0.095, 0.114, 0.14, 0.17, 0.2, 0.264, 0.37, 0.6] | AM[,0.13] | N[362];A[32] | BELOW 74% | S -Estradioli |  | Serum |  | Estradiol [Moles/volume] in Serum or Plasma |
| 6041 | s-estdio | nmol/l | nmol/l | 344 | 302 | 70% | name+unit+values | 0 | [0.08, 0.09, 0.12, 0.15, 0.18, 0.21, 0.3, 0.44, 0.63] | AM[,0.13] | N[15];A[16];H[22] |  |  |  | Serum |  | Estradiol [Moles/volume] in Serum or Plasma |
| 6042 | s-estdio |  |  | 146 | 143 | 30% | name+values | 43.84 | [0.1, 0.11, 0.13, 0.15, 0.17, 0.19, 0.24, 0.31, 0.5] |  |  | BELOW 41% |  |  | Serum |  | Estradiol [Moles/volume] in Serum or Plasma |
| 6043 | s-estdiol | nmol/l | nmol/l | 720 | 375 | 71% | name+unit+values | 0.97 | [0.013, 0.021, 0.04, 0.07, 0.09, 0.116, 0.15, 0.2, 0.37] |  | N[358] |  |  |  | Serum |  | Estradiol [Moles/volume] in Serum or Plasma |
| 6044 | s-estdiol |  |  | 297 | 193 | 29% | name | 87.21 |  |  | N[156] | ABOVE 2%, BELOW 81% |  |  | Serum |  | Estradiol [Moles/volume] in Serum or Plasma |
| 6045 | s-prlbio | mu/l | mu/l | 2635 | 1850 | 94% | name+unit+values | 0 | [126, 173, 214, 264, 328, 422, 544, 727, 1284] |  | N[617] |  |  |  | Serum |  | Prolactin.monomeric [Units/volume] in Serum or Plasma |
| 6046 | s-prlbio |  |  | 119 | 113 | 4% | name+values | 26.89 | [113, 142, 195, 248, 306, 397, 526, 694, 996] |  | N[7] |  |  |  | Serum |  | Prolactin.monomeric [Units/volume] in Serum or Plasma |
| 6047 | ts-em-valu |  |  | 373 | 363 | 100% | name | 100 |  |  | N[6] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Electron microscopy |
| 6048 | ts-vgh-ml |  |  | 309 | 293 | 100% | name | 100 |  |  | N[75] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue |
| 6049 | u.-bil-o |  |  | 189 | 185 | 100% | name | 100 |  |  |  | POS 21%, NEG 79% |  |  |  | Qualitative test (also semi-quantitative) | Bilirubin [Presence] in Urine |
| 6050 | vb-o2-vol | % | % | 17383 | 5626 | 100% | name+unit+values | 0.01 | [7, 8.4, 9.3, 10.1, 10.8, 11.5, 12.4, 13.6, 15.7] | AF[13,18] AM[13,18] MM[13,18] | N[3442];A[252];L[12847];H[636] |  |  |  | Venous blood |  | Oxygen [Volume/volume] in Venous blood |
| 6051 | vi | form | form | 101 | 85 | 29% | name+unit | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Unspecified specimen by Culture |
| 6052 | vi |  |  | 251 | 217 | 71% | name | 100 |  |  |  |  |  |  |  |  | Bacteria identified in Unspecified specimen by Culture |
| 6053 | zb-o2-vol | % | % | 4877 | 736 | 80% | name+unit+values | 0 | [7.3, 8.3, 9, 9.6, 10.2, 10.9, 11.5, 12.4, 13.5] | AF[13,18] AM[13,18] | N[73];A[3771];L[80] |  |  |  | Central blood |  | Oxygen [Volume/volume] in Central venous blood |
| 6054 | zb-o2-vol | vol% | vol% | 142 | 16 | 2% | name+unit | 0 |  |  | A[50] |  |  |  | Central blood |  | Oxygen [Volume/volume] in Central venous blood |
| 6055 | zb-o2-vol |  |  | 1067 | 145 | 18% | name | 100 |  |  |  |  |  |  | Central blood |  | Oxygen [Volume/volume] in Central venous blood |
| 6056 | äänesaudio |  |  | 2795 | 2573 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pure tone audiometry panel |
| 6057 | äänesaudiometria |  |  | 266 | 255 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pure tone audiometry panel |

