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
Here is group 94.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3035637 | Corticotropin [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 1.000 | 444,180 |
| 3010375 | cycloSPORINE [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 293,940 |
| 3046279 | Procalcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 3,378,780 |
| 42870560 | Thyrotropin [Units/volume] in Cord blood | LOINC | TRUE | 10*-6.[iU]/L | 1.000 | 0 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 16,525,740 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 11,465,700 |
| 3018950 | cycloSPORINE [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.954 | 31,440 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.952 | 38,655,570 |
| 3042505 | cycloSPORINE [Mass/volume] in Blood --trough | LOINC | TRUE | ug/L | 0.946 | 157,500 |
| 3010612 | cycloSPORINE [Mass/volume] in Serum | LOINC | TRUE |  | 0.944 | 7,920 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.942 | 562,590 |
| 3020219 | cycloSPORINE+Metabolites [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.942 | 8,390 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.934 | 1,614,860 |
| 1001790 | Cortisol post CRH stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.934 | 0 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 3018840 | Calcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.933 | 0 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 3040003 | cycloSPORINE [Mass/volume] in Blood --post dose | LOINC | TRUE | ug/L | 0.932 | 0 |
| 3019462 | cycloSPORINE [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.932 | 0 |
| 3966709 | Cortisol and 17-Hydroxyprogesterone post corticotropin stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 44817130 | Procalcitonin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.929 | 412,750 |
| 1988947 | Procalcitonin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.927 | 0 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.925 | 0 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.925 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3013480 | cycloSPORINE [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ug/L | 0.924 | 57,870 |
| 40758926 | cycloSPORINE [Mass/volume] in Blood by LC/MS/MS | LOINC | TRUE | ug/L | 0.923 | 18,700 |
| 648404 | Procalcitonin [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.922 | 0 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 3965511 | Cortisol post arginine stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.918 | 0 |
| 46237011 | cycloSPORINE [Mass/volume] in Blood --1 hour post dose | LOINC | TRUE | ug/L | 0.917 | 0 |
| 3031076 | Corticotropin [Mass/volume] in Plasma --baseline | LOINC | TRUE | ng/L | 0.916 | 19,350 |
| 40766096 | Thyrotropin receptor Ab [Units/volume] in Cord blood | LOINC | TRUE | [iU]/L | 0.915 | 0 |
| 3035963 | Corticotropin [Moles/volume] in Plasma | LOINC | TRUE | pmol/L | 0.914 | 5,670 |
| 649327 | Procalcitonin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.905 | 0 |
| 36659744 | Cortisol.free post corticotropin stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.900 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 3031315 | Corticotropin [Mass/volume] in Plasma --3 PM specimen | LOINC | TRUE | ng/L | 0.897 | 0 |
| 3964981 | Cortisol post dose insulin IV panel - Serum or Plasma | LOINC | TRUE |  | 0.897 | 0 |
| 3032992 | Corticotropin [Mass/volume] in Plasma --6 PM specimen | LOINC | TRUE | ng/L | 0.896 | 0 |
| 40761661 | Corticotropin [Mass/volume] in Plasma --2 PM specimen | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 40759999 | TCRB gene+TCRD gene+TCRG gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.895 | 0 |
| 3027206 | Corticotropin [Mass/volume] in Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | ng/L | 0.894 | 58,370 |
| 3052667 | Corticotropin [Mass/volume] in Plasma --12 PM specimen | LOINC | TRUE | ng/L | 0.893 | 0 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 40761634 | Corticotropin [Mass/volume] in Plasma --10 PM specimen | LOINC | TRUE | ng/L | 0.893 | 0 |
| 3051361 | Corticotropin [Mass/volume] in Plasma --4 PM specimen | LOINC | TRUE | ng/L | 0.893 | 0 |
| 3008423 | TCRB gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.891 | 3,550 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 3017425 | TCRD gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.881 | 0 |
| 3017962 | TCRG gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.876 | 7,120 |
| 37161966 | Procalcitonin mass concentration in serum | SNOMED | TRUE |  | 0.874 | 0 |
| 40761986 | Calcitonin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.873 | 0 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 36305994 | Cortisol AM and PM panel - Serum or Plasma | LOINC | TRUE |  | 0.872 | 0 |
| 40762631 | Calcitonin [Moles/volume] in Serum or Plasma --post XXX challenge | LOINC | TRUE | pmol/L | 0.869 | 0 |
| 3010989 | Calcitonin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.869 | 111,180 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 1761659 | Cortisol free and total panel - Serum or Plasma | LOINC | TRUE |  | 0.868 | 0 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 37168951 | Procalcitonin mass concentration in plasma | SNOMED | TRUE |  | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3966551 | Cortisol, glucose and somatotropin post glucagon stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.861 | 0 |
| 46236276 | Calcitonin [Moles/volume] in Serum or Plasma --1 minute post XXX challenge | LOINC | TRUE | pmol/L | 0.857 | 0 |
| 1616470 | Cortisol, glucose, and somatotropin post arginine stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.855 | 0 |
| 3966140 | 17-Hydroxyprogesterone post corticotropin stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.855 | 0 |
| 46236277 | Calcitonin [Moles/volume] in Serum or Plasma --10 minutes post XXX challenge | LOINC | TRUE | pmol/L | 0.854 | 0 |
| 46236322 | Calcitonin [Moles/volume] in Serum or Plasma --2 minutes post XXX challenge | LOINC | TRUE | pmol/L | 0.853 | 0 |
| 46236365 | Calcitonin [Moles/volume] in Serum or Plasma --30 minutes post XXX challenge | LOINC | TRUE | pmol/L | 0.852 | 0 |
| 40763637 | TCRB gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.848 | 0 |
| 46236364 | Calcitonin [Moles/volume] in Serum or Plasma --5 minutes post XXX challenge | LOINC | TRUE | pmol/L | 0.846 | 0 |
| 3030197 | Calcitonin [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ng/L | 0.844 | 0 |
| 3017312 | HC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.842 | 2,600 |
| 3004674 | Lambda LC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.842 | 0 |
| 3966516 | TCRB gene and TCRG gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.840 | 0 |
| 43533580 | Thyroxine (T4) free [Mass/volume] in Cord blood | LOINC | TRUE | ng/L | 0.835 | 0 |
| 40763635 | TCRB gene rearrangements [Presence] in Body fluid by Molecular genetics method | LOINC | TRUE |  | 0.835 | 0 |
| 40763634 | TCRG gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.834 | 2,390 |
| 40758991 | Choriogonadotropin [Units/volume] in Cord blood | LOINC | TRUE | [iU]/L | 0.829 | 0 |
| 3965517 | TCRB gene and TCRG gene rearrangements in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.826 | 0 |
| 40766095 | Thyrotropin receptor Ab [Units/volume] in Blood from Fetus | LOINC | TRUE | [iU]/L | 0.819 | 0 |
| 1616488 | Thyroxine (T4) free [Moles/volume] in Cord blood | LOINC | TRUE | pmol/L | 0.815 | 0 |
| 40763632 | TCRG gene rearrangements [Presence] in Body fluid by Molecular genetics method | LOINC | TRUE |  | 0.810 | 0 |
| 3037142 | Thyrotropin [Units/volume] in DBS | LOINC | TRUE | 10*-3.[iU]/L | 0.804 | 45,520 |
| 3965143 | Calprotectin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.795 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4279 | b-cya | ug/l | ug/l | 26833 | 1238 | 95% | name+unit+values | 0.15 | [61, 72, 82, 90, 99, 111, 129, 162, 223] |  | N[241] |  | B -Syklosporiini A |  | Blood |  | Cyclosporine [Mass/volume] in Blood |
| 4280 | b-cya |  |  | 1532 | 509 | 5% | name+values | 78.59 | [62, 73, 79, 87, 95, 105, 118, 152, 199] |  |  | BELOW 38% | B -Syklosporiini A |  | Blood |  | Cyclosporine [Mass/volume] in Blood |
| 4281 | b-syklosporiinia | ug/l | ug/l | 108 | 21 | 86% | name+unit | 0 |  |  |  |  |  |  | Blood |  | Cyclosporine [Mass/volume] in Blood |
| 4282 | b-tcr-d |  |  | 187 | 158 | 100% | name | 100 |  |  | N[26] |  | B -T-solureseptorigeenit |  | Blood | DNA test | T-cell receptor gene rearrangement [Presence] in Blood by Molecular genetics method |
| 4283 | b-tnt |  |  | 2359 | 1306 | 96% | name+values | 94.4 | [42, 46, 49, 57, 66, 84, 144, 246, 439] | AF[0,50] AM[0,50] | N[407];A[81] | BELOW 91% |  | Troponiini T | Blood |  | Troponin T.cardiac [Mass/volume] in Blood |
| 4284 | b-tnt-o | ng/l | ng/l | 1257 | 822 | 8% | name+unit+values | 0.4 | [0, 41, 45, 50, 56, 65, 85, 129, 225] | AF[0,50] AM[0,50] | N[75];A[313];H[11] |  |  | Troponiini T (kval) | Blood | Qualitative test (also semi-quantitative) | Troponin T.cardiac [Mass/volume] in Blood |
| 4285 | b-tnt-o |  |  | 14295 | 8892 | 92% | name+values | 97.34 | [40, 40, 40, 42, 50, 56, 70, 106, 161] | AF[0,50] AM[0,50] | N[2468];A[172] | POS <1%, NEG 5%, ABOVE <1%, BELOW 86% |  | Troponiini T (kval) | Blood | Qualitative test (also semi-quantitative) | Troponin T.cardiac [Mass/volume] in Blood |
| 4286 | fs-ct | pmol/l | pmol/l | 660 | 116 | 60% | name+unit+values | 2.42 | [1.5, 3.8, 8.6, 18.8, 38.9, 80, 173.1, 298, 1121] |  | N[16];A[409];H[112] |  | fS-Kalsitoniini |  | Fasting serum | Confirmation, confirmatory test | Calcitonin [Moles/volume] in Serum or Plasma --fasting |
| 4287 | fs-ct |  |  | 444 | 243 | 40% | name | 94.37 |  | AF[,1.5] | N[82];A[24] | BELOW 90% | fS-Kalsitoniini |  | Fasting serum | Confirmation, confirmatory test | Calcitonin [Moles/volume] in Serum or Plasma --fasting |
| 4288 | oma-troponiini |  |  | 213 | 163 | 100% | name | 87.32 |  |  |  | BELOW 86% |  |  |  |  | Troponin [Mass/volume] in Serum or Plasma |
| 4289 | omap-troponiinit |  |  | 866 | 642 | 100% | name+values | 86.03 | [41, 43, 44, 46, 49, 49, 54, 63, 91] |  |  | BELOW 86% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4290 | p-acth | ng/l | ng/l | 10871 | 6800 | 87% | name+unit+values | 0.39 | [8, 11, 14, 17, 21, 25, 31, 40, 66] | AF[7,46] AM[7,46] MF[,46] MM[,46] | N[2706];A[1189];L[14];H[447] |  | P -Adrenokortikotropiini |  | Plasma |  | Corticotropin [Mass/volume] in Plasma |
| 4291 | p-acth |  |  | 1593 | 1219 | 13% | name+values | 78.84 | [9.5, 12.6, 16, 19, 24, 27, 32, 39, 59] | AF[7,46] AM[7,46] MF[,46] MM[,46] | N[292];A[194];L[25];H[21] | ABOVE 1%, BELOW 64% | P -Adrenokortikotropiini |  | Plasma |  | Corticotropin [Mass/volume] in Plasma |
| 4292 | p-adrenokortikotropiini | ng/l | ng/l | 575 | 452 | 87% | name+unit+values | 0 | [9, 12, 14, 18, 21, 25, 31, 40, 59] | AF[0,46] AM[0,46] | N[37];A[72];H[6] |  |  |  | Plasma |  | Corticotropin [Mass/volume] in Plasma |
| 4293 | p-pct | ng/ml | ng/ml | 1499 | 842 | 5% | name+unit+values | 0 | [0.1, 0.1, 0.2, 0.3, 0.4, 0.6, 1.2, 2.7, 9.2] | AF[0,0.5] AM[0,0.5] | A[563] |  | P -Prokalsitoniini |  | Plasma |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 4294 | p-pct | ug/l | ug/l | 27026 | 14028 | 91% | name+unit+values | 0.87 | [0.07, 0.1, 0.13, 0.18, 0.26, 0.39, 0.66, 1.35, 4.91] | AF[0,0.05] AM[0,0.05] MF[0,0.05] MM[,0.05] | N[184];A[16846];H[5003] |  | P -Prokalsitoniini |  | Plasma |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 4295 | p-pct |  |  | 1156 | 925 | 4% | name | 100 |  | AF[0,0.05] AM[0,0.05] | N[100];A[61];H[65] | ABOVE 2%, BELOW 76% | P -Prokalsitoniini |  | Plasma |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 4296 | p-prokalsitoniini | ng/ml | ng/ml | 158 | 112 | 6% | name+unit+values | 0 | [0.09, 0.12, 0.2, 0.3, 0.6, 1.49, 2.93, 9.62, 25.07] |  | A[66];H[16] |  |  |  | Plasma |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 4297 | p-prokalsitoniini | ug/l | ug/l | 2400 | 1480 | 93% | name+unit+values | 0 | [0.07, 0.1, 0.14, 0.19, 0.27, 0.42, 0.68, 1.38, 4.48] | AF[0,0.05] AM[0,0.05] | N[26];A[1470];H[812] |  |  |  | Plasma |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 4298 | p-tni | ng/l | ng/l | 237473 | 59301 | 70% | name+unit+values | 0 | [4, 5, 7, 10, 15, 24, 45, 114, 706] | AF[,45] AM[,45] MF[,45] MM[,45] | N[76977];A[38699];H[37294] |  | P -Troponiini I |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 4299 | p-tni | ug/l | ug/l | 26726 | 8120 | 8% | name+unit+values | 0 | [0.01, 0.013, 0.02, 0.024, 0.031, 0.05, 0.077, 0.156, 0.68] | AF[,0.04] AM[,0.04] | N[239];A[13396] |  | P -Troponiini I |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 4300 | p-tni |  |  | 75603 | 35446 | 22% | name | 100 |  | AF[,25] AM[,0.04] MF[,25] MM[,45] | N[19176];A[2058];H[10] | NEG <1%, ABOVE <1%, BELOW 94% | P -Troponiini I |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 4301 | p-tnt | ng/l | ng/l | 462943 | 114713 | 85% | name+unit+values | 0.91 | [7, 9, 12, 15, 19, 25, 34, 50, 102] | AF[0,15] AM[0,15] MF[0,15] MM[0,15] | N[27048];A[228280];H[40907] |  | P -Troponiini T |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4302 | p-tnt |  |  | 83057 | 50186 | 15% | name | 100 |  | AF[0,15] AM[0,15] MF[0,15] MM[0,15] | N[8716];A[153] | NEG <1%, ABOVE <1%, BELOW 93% | P -Troponiini T |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4303 | p-troponiinii | ng/l | ng/l | 10955 | 4699 | 77% | name+unit+values | 0 | [4, 6, 8, 10, 14, 20, 33, 69, 234] | AF[,45] AM[,45] | A[2917] |  |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 4304 | p-troponiinii |  |  | 3236 | 2151 | 23% | name | 99.38 |  | AF[,45] AM[,34] | N[16];H[8] | BELOW 79% |  |  | Plasma |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 4305 | p-troponiinit | ng/l | ng/l | 13376 | 5980 | 90% | name+unit+values | 0 | [8, 10, 13, 16, 21, 26, 35, 51, 95] | AF[0,14] AM[0,14] | N[568];A[8212];H[163] |  |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4306 | p-troponiinit |  |  | 1544 | 1242 | 10% | name | 100 |  | AF[0,14] AM[0,15] | N[265];A[160] | BELOW 91% |  |  | Plasma |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4307 | p-tsh | miu/l | miu/l | 32583 | 9284 | 2% | name+unit+values | 0 | [0.71, 1.13, 1.46, 1.75, 2.07, 2.43, 2.87, 3.47, 4.56] | AF[0.3,4.2] AM[0.3,4.2] MM[0.5,3.6] | N[15259];A[5448] |  | P -Tyreotropiini |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4308 | p-tsh | mlu/l | miu/l | 4706 | 1285 | 0% | name+unit+values | 0 | [0.58, 1.02, 1.39, 1.7, 2.08, 2.5, 3, 3.67, 4.91] | AF[0.3,4.2] | N[3762];A[944] |  | P -Tyreotropiini |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4309 | p-tsh | mu/l | mu/l | 1802992 | 354755 | 95% | name+unit+values | 0.06 | [0.52, 0.92, 1.21, 1.5, 1.8, 2.11, 2.53, 3.11, 4.23] | AF[0.4,4.2] AM[0.4,4.2] MF[0.5,4.3] MM[0.5,5] | N[438341];A[199756];L[53017];LL[24];H[58583];HH[85] |  | P -Tyreotropiini |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4310 | p-tsh |  |  | 59520 | 29725 | 3% | name | 100 |  | AF[0.4,4.2] AM[0.5,4.2] MF[0.5,4.2] MM[0.4,5] | N[918];A[18199];L[7341];LL[69];H[6] | ABOVE <1%, BELOW 40% | P -Tyreotropiini |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4311 | p-tyreotropiini | miu/l | miu/l | 328 | 189 | 1% | name+unit+values | 0 | [0.62, 0.99, 1.21, 1.46, 1.72, 1.94, 2.33, 2.81, 3.58] | AF[0.3,4.2] AM[0.3,4.2] | N[298];A[30] |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4312 | p-tyreotropiini | mu/l | mu/l | 52250 | 28486 | 98% | name+unit+values | 0 | [0.61, 0.98, 1.27, 1.53, 1.82, 2.16, 2.58, 3.16, 4.3] | AF[0.5,4.4] AM[0.5,4.5] MF[0.5,4] MM[0.5,4] | N[16278];A[5445];L[818];H[1397] |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4313 | p-tyreotropiini |  |  | 940 | 520 | 2% | name+values | 62.98 | [0.069, 0.19, 0.37, 4.4, 4.9, 5.3, 5.9, 6.8, 9.6] | AF[0.4,4.2] AM[0.5,4.2] | A[674];L[99] | BELOW 45% |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4314 | p-tyreotropiini(ko) | mu/l | mu/l | 236 | 172 | 100% | name+unit+values | 0 | [0.48, 0.92, 1.16, 1.41, 1.59, 1.9, 2.21, 2.67, 3.42] | AF[0.3,4.5] AM[0.3,4.5] | N[208];A[28] |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4315 | p-tyreotropiini(pi) | mu/l | mu/l | 170 | 132 | 100% | name+unit+values | 0 | [0.64, 0.98, 1.21, 1.44, 1.73, 1.96, 2.44, 2.89, 3.64] | AF[0.4,4] AM[0.4,4] | N[143];A[27] |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4316 | poliklinikkatroponiinit |  |  | 392 | 262 | 100% | name | 88.27 |  |  |  | BELOW 88% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4317 | pt-acth-r1 |  |  | 741 | 387 | 100% | name | 100 |  |  | N[14] |  | Pt-Adrenokortikotropiini-koe, lyhyt |  | Patient |  | Cortisol post corticotropin panel - Serum or Plasma |
| 4318 | s-pct | ug/l | ug/l | 4513 | 2740 | 77% | name+unit+values | 0 | [0.06, 0.09, 0.12, 0.17, 0.23, 0.34, 0.54, 1, 3.05] | AF[,0.05] AM[,0.05] MF[,0.05] | N[8];A[3267];H[655] |  | S -Prokalsitoniini |  | Serum |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 4319 | s-pct |  |  | 1382 | 588 | 23% | name+values | 91.53 | [1.4, 2, 10.1, 11.9, 16, 23.7, 28.7, 42.9, 69.5] | AF[,0.05] AM[,0.05] | N[42];A[544] | ABOVE 1%, BELOW 25% | S -Prokalsitoniini |  | Serum |  | Procalcitonin [Mass/volume] in Serum or Plasma |
| 4320 | s-tni |  |  | 171 | 164 | 70% | name | 100 |  |  | N[35] | NEG 15%, BELOW 82% | S -Troponiini I |  | Serum |  | Troponin I.cardiac [Mass/volume] in Serum or Plasma |
| 4321 | s-tnt | ng/l | ng/l | 164 | 150 | 2% | name+unit+values | 0 | [40, 42, 46, 52, 67, 91, 131, 206, 383] | AF[0,40] AM[0,40] | N[6];H[148] |  | S -Troponiini T |  | Serum |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4322 | s-tnt |  |  | 8477 | 6963 | 98% | name | 99.46 |  | AF[0,40] AM[0,40] MF[,40] | N[630];H[18] | NEG <1%, BELOW 98% | S -Troponiini T |  | Serum |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4323 | s-tsh | miu/l | miu/l | 95437 | 51397 | 23% | name+unit+values | 0 | [0.57, 0.91, 1.16, 1.38, 1.62, 1.89, 2.23, 2.71, 3.6] | AF[0.4,4] AM[0.4,4] | N[4431];A[1328];L[6343];H[6670] |  | S -Tyreotropiini |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4324 | s-tsh | mu/l | mu/l | 305661 | 151981 | 75% | name+unit+values | 0 | [0.61, 0.91, 1.13, 1.39, 1.6, 1.852, 2.2, 2.66, 3.5] | AF[0.4,4] AM[0.5,4] MF[0.4,4.5] MM[0.4,4.5] | N[114633];A[13834];L[15016];LL[36];H[12739];HH[22] |  | S -Tyreotropiini |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4325 | s-tsh | mlu/l | mu/l | 113 | 87 | 0% | name+unit+values | 0 | [0.33, 0.69, 1, 1.2, 1.4, 1.6, 2, 2.3, 2.9] | AF[0.4,4] AM[0.4,4] | N[51];A[14] |  | S -Tyreotropiini |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4326 | s-tsh | u/l | u/l | 142 | 86 | 0% | name+unit+values | 0 | [0.46, 0.88, 1.18, 1.48, 1.7, 2, 2.2, 2.58, 3.74] |  | N[57] |  | S -Tyreotropiini |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4327 | s-tsh |  |  | 5350 | 3571 | 1% | name | 100 |  | AF[0.4,4] AM[0.4,4] | N[122];A[842];L[2164];LL[85] | ABOVE <1%, BELOW 57% | S -Tyreotropiini |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4328 | s-tyreotropiini | miu/l | miu/l | 403 | 302 | 38% | name+unit+values | 0 | [0.62, 0.97, 1.18, 1.32, 1.59, 1.82, 2.09, 2.5, 3.51] | AF[0.4,4] | N[346] |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4329 | s-tyreotropiini | mu/l | mu/l | 643 | 471 | 61% | name+unit+values | 0.31 | [0.7, 0.97, 1.21, 1.46, 1.7, 2, 2.31, 2.98, 4] | AF[0.4,4] AM[0.4,4] | N[552];A[91] |  |  |  | Serum |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4330 | troponiini | ng/l | ng/l | 2933 | 1961 | 91% | name+unit+values | 0 | [7, 8, 10, 12, 14, 17, 22, 31, 46] | AF[0,15] AM[0,15] | N[1615];H[1318] |  |  |  |  |  | Troponin [Mass/volume] in Serum or Plasma |
| 4331 | troponiini |  |  | 273 | 228 | 9% | name | 100 |  | AF[0,15] AM[0,15] | N[266] |  |  |  |  |  | Troponin [Mass/volume] in Serum or Plasma |
| 4332 | troponiinit | ng/l | ng/l | 7766 | 3544 | 90% | name+unit+values | 0 | [7, 9, 12, 15, 18, 24, 32, 47, 88] | AF[0,14] AM[0,14] | N[33];A[4700] |  |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4333 | troponiinit |  |  | 904 | 667 | 10% | name | 100 |  | AF[0,14] AM[0,14] | N[10] | BELOW 80% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 4334 | ts-tcr-d |  |  | 276 | 223 | 95% | name | 100 |  |  | N[25] |  | Ts-T-solureseptorigeenit |  | Tissue | DNA test | T-cell receptor gene rearrangement [Presence] in Tissue by Molecular genetics method |
| 4335 | tyreotropiini | mu/l | mu/l | 852 | 751 | 54% | name+unit+values | 0 | [0.47, 0.84, 1.2, 1.4, 1.6, 1.9, 2.2, 2.7, 3.4] | AF[0.27,4.2] AM[0.27,4.2] | N[751];A[101] |  |  |  |  |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4336 | tyreotropiini |  |  | 721 | 277 | 46% | name | 100 |  | AF[0.27,4.2] | N[307];A[15] | BELOW 2% |  |  |  |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4337 | tyreotropiini(tsh) | mu/l | mu/l | 614 | 515 | 91% | name+unit+values | 0 | [0.56, 0.95, 1.2, 1.5, 1.7, 1.9, 2.2, 2.7, 3.6] | AF[0.27,4.2] AM[0.27,4.2] | N[536];A[78] |  |  |  |  |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 4338 | us-tsh | mu/l | mu/l | 417 | 417 | 84% | name+unit+values | 0.72 | [3.6, 4.7, 5.5, 6.3, 7.09, 7.9, 9.5, 12, 17] |  | N[66] |  | uS-Tyreotropiini |  | Umbilical (blood) serum |  | Thyrotropin [Units/volume] in Cord blood |

