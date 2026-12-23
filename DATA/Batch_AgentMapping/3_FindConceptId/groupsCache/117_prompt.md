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
Here is group 117.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020485 | Acetaminophen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,340 |
| 3001526 | Acetaminophen [Presence] in Urine | LOINC | TRUE |  | 1.000 | 337,490 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 1.000 | 0 |
| 3025577 | Chromium [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 8,720 |
| 3035256 | Chromium [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3027318 | Ethylene glycol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3002869 | Propylene glycol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3015616 | Isopropanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3045284 | traMADol [Presence] in Urine | LOINC | TRUE |  | 1.000 | 23,580 |
| 3026493 | Urate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 1,228,620 |
| 3050218 | Voriconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,710 |
| 3048733 | Chromium [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.943 | 0 |
| 3039429 | Cortisol [Moles/volume] in Saliva (oral fluid) | LOINC | TRUE | nmol/L | 0.937 | 1,310 |
| 3023078 | Propylene glycol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.933 | 3,180 |
| 43533701 | Voriconazole [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.930 | 0 |
| 3013542 | traMADol [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.930 | 223,770 |
| 3009710 | Isopropanol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.928 | 22,650 |
| 21493536 | Voriconazole N-oxide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.927 | 0 |
| 3020475 | Ethylene glycol [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.926 | 13,640 |
| 3002617 | Acetaminophen [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 3,430,940 |
| 3009272 | traMADol [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.925 | 728,920 |
| 4077508 | Acetaminophen in urine | SNOMED | TRUE |  | 0.922 | 0 |
| 3037556 | Urate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.921 | 38,093,470 |
| 1260020 | traMADol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.920 | 0 |
| 3005962 | Chromium [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.914 | 0 |
| 3007171 | Chromium [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.913 | 0 |
| 42528737 | Food Allergen Mix 75 (Cow milk+Egg white+Cod+Wheat) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.907 | 0 |
| 3024418 | Acetaminophen [Presence] in Specimen | LOINC | TRUE |  | 0.906 | 22,730 |
| 40758546 | Short blood pressure panel | LOINC | TRUE |  | 0.902 | 0 |
| 40758658 | Clopenthixol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 40762475 | Acetaminophen [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.898 | 460,700 |
| 3008076 | Acetaminophen [Presence] in Body fluid | LOINC | TRUE |  | 0.896 | 0 |
| 42868672 | Acetaminophen [Moles/volume] in Serum or Plasma by Screen method | LOINC | TRUE | umol/L | 0.896 | 0 |
| 3040481 | Chromium [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.895 | 0 |
| 3008269 | Chromium [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.893 | 13,290 |
| 3033517 | Chromium [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.892 | 0 |
| 645740 | traMADol [Measurement] in Urine | LOINC | FALSE |  | 0.890 | 0 |
| 1470014 | Isavuconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3028566 | Urate [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.886 | 0 |
| 3020846 | Acetaminophen [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.886 | 0 |
| 3039753 | Posaconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.885 | 10,160 |
| 37169124 | Voriconazole mass concentration in serum | SNOMED | TRUE |  | 0.884 | 0 |
| 3010709 | Ethylene glycol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.881 | 0 |
| 648390 | Acetaminophen [Measurement] in Urine | LOINC | FALSE |  | 0.879 | 0 |
| 21492215 | traMADol [Presence] in Blood by Confirmatory method | LOINC | TRUE |  | 0.879 | 2,480 |
| 645164 | Isopropanol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.878 | 0 |
| 3016306 | Chromium [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.878 | 0 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 8,190 |
| 37169094 | Chromium molar concentration in urine | SNOMED | TRUE |  | 0.877 | 0 |
| 3027874 | Urate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.874 | 27,490 |
| 3002050 | Chromium [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.873 | 0 |
| 44787003 | Cortisone [Moles/volume] in Saliva (oral fluid) | LOINC | TRUE | nmol/L | 0.873 | 0 |
| 3034172 | Ethylene glycol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.873 | 0 |
| 40758667 | Flupenthixol [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.873 | 0 |
| 3000157 | Propranolol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.872 | 0 |
| 645788 | Propylene glycol [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.872 | 0 |
| 3050025 | Chromium [Moles/volume] in Body fluid | LOINC | TRUE | nmol/L | 0.872 | 0 |
| 3019314 | Propylene glycol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.871 | 0 |
| 647936 | Urate [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.870 | 0 |
| 21492216 | traMADol [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.868 | 21,860 |
| 3003709 | Acetaminophen [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.868 | 10,750 |
| 3038463 | Food Allergen Mix 74 (Herring+Cod+Plaice+Mackerel) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 0 |
| 3045225 | Diethylene glycol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.867 | 0 |
| 3019885 | Itraconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.867 | 5,080 |
| 648931 | Acetaminophen [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.866 | 0 |
| 37169328 | Ethylene glycol mass concentration in serum | SNOMED | TRUE |  | 0.865 | 0 |
| 3010366 | Acetaminophen [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.865 | 20,510 |
| 645942 | Chromium [Measurement] in Urine | LOINC | FALSE |  | 0.863 | 0 |
| 40758694 | Phenacetin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.862 | 0 |
| 3030011 | Isopropanol [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.861 | 0 |
| 3009736 | Fluconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.861 | 0 |
| 3017500 | Isopropanol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3008520 | Urate [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.858 | 1,860 |
| 3019273 | Chromium [Mass/volume] in Specimen | LOINC | TRUE | mg/L | 0.858 | 0 |
| 3008896 | Cortisol [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.857 | 2,960 |
| 3034783 | Ethylene glycol [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.857 | 0 |
| 3040624 | Acetaminophen [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.857 | 0 |
| 37151755 | Ethylene glycol mass concentration in plasma | SNOMED | TRUE |  | 0.857 | 0 |
| 3037781 | Chromium [Mass/volume] in Water | LOINC | TRUE | /10*6 | 0.856 | 0 |
| 37169088 | Voriconazole mass concentration in plasma | SNOMED | TRUE |  | 0.856 | 0 |
| 3036481 | Cortisol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.856 | 59,840 |
| 3021819 | Acetaminophen [Units/volume] in Urine | LOINC | TRUE |  | 0.854 | 0 |
| 1001608 | traMADol [Presence] in Meconium by Screen method | LOINC | TRUE |  | 0.853 | 2,330 |
| 3035845 | Cortisol [Mass/volume] in Saliva (oral fluid) | LOINC | TRUE | ug/L | 0.852 | 26,230 |
| 3004817 | Food Allergen Mix 5 (Peanut+Cow milk+Egg white+Cod+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 3019212 | Propylene glycol [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.850 | 0 |
| 3030225 | Food Allergen Mix 26 (Peanut+Cow milk+Egg white+Mustard) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 42868413 | Food Allergen Mix fx73 (Beef+Chicken+Pork) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 37163369 | Cortisol molar concentration in saliva | SNOMED | TRUE |  | 0.849 | 0 |
| 3009803 | traMADol [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.849 | 630,690 |
| 44786767 | traMADol [Presence] in Saliva (oral fluid) by Screen method | LOINC | TRUE |  | 0.849 | 44,600 |
| 3000321 | Chromium [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.848 | 0 |
| 3005319 | Miconazole [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.848 | 0 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.848 | 42,560 |
| 3018349 | Isopropanol [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3028489 | Clopenthixol [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.847 | 0 |
| 3044175 | Glycerol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.847 | 0 |
| 3039094 | Chromium [Mass/volume] in Air | LOINC | TRUE | ng/L | 0.847 | 0 |
| 3042856 | Acetaminophen+Phenacetin [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.846 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.845 | 0 |
| 3020710 | Acetone [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.844 | 7,400 |
| 3010923 | Cortisol [Units/volume] in Saliva (oral fluid) | LOINC | TRUE |  | 0.844 | 0 |
| 40762959 | Ethylene glycol [Moles/volume] in Gastric fluid | LOINC | TRUE | mmol/L | 0.843 | 0 |
| 3051075 | Chlorprothixene [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.842 | 0 |
| 3036203 | Isopropanol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.842 | 6,080 |
| 21494219 | Acetaminophen free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.841 | 0 |
| 44816894 | Food Allergen Mix 7A (Peanut+Cow milk+Egg white+Soybean+Wheat+Rice) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.840 | 0 |
| 3006619 | Chromium [Mass/volume] in Saliva (oral fluid) | LOINC | TRUE | ug/L | 0.839 | 0 |
| 43533736 | Food Allergen Mix 18 (Peanut+Soybean+Peas) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 3030714 | Food Allergen Mix 27 (Hazelnut+Codfish+Soybean+Wheat) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.839 | 0 |
| 3000596 | Propylene glycol [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.838 | 0 |
| 3030823 | Cortisol [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.836 | 0 |
| 3008402 | Methanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.836 | 0 |
| 3012713 | Urate [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.833 | 0 |
| 40758651 | Acetazolamide [Moles/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.832 | 0 |
| 40761745 | Cortisol [Moles/volume] in Saliva (oral fluid) --12 PM specimen | LOINC | TRUE | nmol/L | 0.830 | 0 |
| 3052052 | Ethanol+Methanol+Isopropyl alcohol+Acetone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 3042301 | Urate [Moles/volume] in Synovial fluid | LOINC | TRUE | umol/L | 0.828 | 0 |
| 21491327 | Allopurinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.828 | 0 |
| 3040232 | Cortisol [Mass/volume] in Saliva (oral fluid) --baseline | LOINC | TRUE | ug/L | 0.827 | 11,250 |
| 3028846 | Blood pressure device panel | LOINC | TRUE |  | 0.826 | 0 |
| 3044016 | Orthostatic blood pressure panel | LOINC | TRUE |  | 0.825 | 0 |
| 3000081 | cloZAPine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.824 | 0 |
| 3041578 | Trifluoperazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.822 | 0 |
| 3051701 | Zopiclone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.822 | 0 |
| 3044887 | Flupenthixol [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.820 | 0 |
| 3000670 | Propranolol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.813 | 0 |
| 21490942 | Phenylpropionylglycine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.813 | 0 |
| 3052355 | Methotrimeprazine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.809 | 0 |
| 3007392 | Haloperidol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.807 | 0 |
| 3015966 | Propanol [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.802 | 0 |
| 1616739 | Blood pressure panel 24 hour mean | LOINC | TRUE |  | 0.799 | 0 |
| 43533953 | Propanol [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.789 | 0 |
| 36203185 | Blood pressure panel with all children optional | LOINC | TRUE |  | 0.787 | 0 |
| 36031928 | Blood pressure panel mean systolic and mean diastolic | LOINC | TRUE |  | 0.775 | 0 |
| 36306151 | Blood pressure with exercise and post exercise panel | LOINC | TRUE |  | 0.749 | 0 |
| 40759010 | 3-Hydroxyanthranilate [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.740 | 0 |
| 36204142 | O-nortramadol [Presence] in Urine | LOINC | TRUE |  | 0.731 | 6,520 |
| 3013643 | Uroporphyrin [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.718 | 0 |
| 3031588 | 3-Methoxy-4-Hydroxyphenylglycol [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.716 | 0 |
| 3017374 | Hydroxyproline [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.714 | 0 |
| 3026316 | Pyrroles [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.712 | 2,070 |
| 1616619 | Hexacarboxylporphyrins [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.711 | 0 |
| 43055059 | 4-Hydroxyphenylpyruvate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.708 | 0 |
| 3045522 | Heptacarboxylporphyrin [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.708 | 0 |
| 3024702 | Uroporphyrin 1 isomer [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.706 | 0 |
| 4326744 | Blood pressure | SNOMED | TRUE |  | 0.705 | 108,936,140 |
| 3032707 | 5-Hydroxytryptophan [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.705 | 0 |
| 1469476 | Anti-hypertensive drug panel - Urine | LOINC | TRUE |  | 0.694 | 0 |
| 1259549 | Tapentadol [Presence] in Meconium | LOINC | TRUE |  | 0.692 | 0 |
| 3016750 | Collection duration of Urine | LOINC | TRUE | h | 0.631 | 1,005,460 |
| 4090343 | Urinary times | SNOMED | TRUE |  | 0.583 | 0 |
| 3012900 | Fluid intake urinary bladder irrigation 1 hour | LOINC | TRUE |  | 0.576 | 0 |
| 3004775 | Volume in Urine collected for unspecified duration | LOINC | TRUE | mL | 0.562 | 540,620 |
| 4088671 | Time since previous micturition | SNOMED | TRUE |  | 0.559 | 0 |
| 3036289 | Fluid intake urinary bladder irrigation 12 hour | LOINC | TRUE |  | 0.558 | 0 |
| 3034620 | Urease [Presence] in Tissue --3 hours post incubation | LOINC | TRUE |  | 0.555 | 0 |
| 3046157 | Urease [Presence] in Tissue --2 hours post incubation | LOINC | TRUE |  | 0.555 | 0 |
| 3037423 | Fluid intake urinary bladder irrigation 24 hour | LOINC | TRUE |  | 0.553 | 0 |
| 3044968 | Urease [Presence] in Tissue --30 minutes post incubation | LOINC | TRUE |  | 0.552 | 0 |
| 3008117 | Fluid intake urinary bladder irrigation 10 hour | LOINC | TRUE |  | 0.550 | 0 |
| 4092644 | Rate of urinary bladder filling | SNOMED | TRUE |  | 0.543 | 0 |
| 3018421 | Fluid intake urinary bladder irrigation 8 hour | LOINC | TRUE |  | 0.542 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5305 | b-cr | ug/l | ug/l | 3879 | 1887 | 79% | name+unit+values | 0.03 | [0.7, 1, 1.2, 1.4, 1.7, 2.1, 2.8, 3.7, 5.6] | AF[,0.8] AM[,0.8] | N[274];A[1806];H[248] |  | B -Kromi |  | Blood |  | Chromium [Mass/volume] in Blood |
| 5306 | b-cr |  |  | 1047 | 746 | 21% | name+values | 91.69 | [1, 1, 1, 1.1, 1.5, 2, 2.1, 2.9, 3.6] | AF[,3.7] AM[,3.7] | N[182];A[57];H[24] | BELOW 84% | B -Kromi |  | Blood |  | Chromium [Mass/volume] in Blood |
| 5307 | b-kromi | ug/l | ug/l | 323 | 270 | 78% | name+unit+values | 0 | [0.7, 1, 1.3, 1.4, 1.7, 2.1, 2.6, 3.6, 5.3] |  | N[36];A[251] |  |  |  | Blood |  | Chromium [Mass/volume] in Blood |
| 5308 | p-etgly | mmol/l | mmol/l | 298 | 227 | 48% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  | Etyleeniglykoli | Plasma |  | Ethylene glycol [Moles/volume] in Serum or Plasma |
| 5309 | p-etgly |  |  | 318 | 250 | 52% | name | 100 |  |  |  |  |  | Etyleeniglykoli | Plasma |  | Ethylene glycol [Moles/volume] in Serum or Plasma |
| 5310 | p-ipro | mmol/l | mmol/l | 297 | 228 | 49% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  | A[22] |  |  | Isopropanoli | Plasma |  | Isopropanol [Moles/volume] in Serum or Plasma |
| 5311 | p-ipro |  |  | 309 | 250 | 51% | name | 100 |  |  |  | BELOW 2% |  | Isopropanoli | Plasma |  | Isopropanol [Moles/volume] in Serum or Plasma |
| 5312 | p-progly | mmol/l | mmol/l | 285 | 220 | 46% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  | Propyleeniglykoli | Plasma |  | Propylene glycol [Moles/volume] in Serum or Plasma |
| 5313 | p-progly |  |  | 330 | 257 | 54% | name | 100 |  |  |  | BELOW 5% |  | Propyleeniglykoli | Plasma |  | Propylene glycol [Moles/volume] in Serum or Plasma |
| 5314 | p-proh |  |  | 243 | 186 | 100% | name | 100 |  |  |  |  |  | Propanoli | Plasma |  | Propanol [Moles/volume] in Serum or Plasma |
| 5315 | p-urat | umol/l | umol/l | 177 | 95 | 100% | name+unit+values | 0 | [244, 291, 326, 349, 389, 411, 451, 504, 589] | AF[155,400] AM[230,480] | N[111];A[66] |  |  |  | Plasma |  | Urate [Moles/volume] in Serum or Plasma |
| 5316 | pt-punktio |  |  | 213 | 139 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 5317 | pt-rrkoti |  |  | 209 | 124 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Blood pressure panel |
| 5318 | rakkoaika | h | h | 61377 | 21514 | 97% | name+unit+values | 0.55 | [2, 3, 4, 4, 4, 5, 6, 7, 8] |  | N[3627] |  |  |  |  |  | Bladder incubation time [Time] |
| 5319 | rakkoaika |  |  | 1603 | 1319 | 3% | name | 98.07 |  |  | N[8] | ABOVE <1% |  |  |  |  | Bladder incubation time [Time] |
| 5320 | s-etgly |  |  | 487 | 402 | 87% | name | 100 |  |  | N[118] | BELOW 97% | S -Etyleeniglykoli |  | Serum |  | Ethylene glycol [Moles/volume] in Serum or Plasma |
| 5321 | s-ipro |  |  | 686 | 530 | 93% | name | 100 |  |  | N[156] | NEG 21%, BELOW 77% | S -Isopropanoli |  | Serum |  | Isopropanol [Moles/volume] in Serum or Plasma |
| 5322 | s-nproh |  |  | 420 | 281 | 100% | name | 100 |  |  | N[152] |  |  | Propanoli-N | Serum |  | Propanol [Moles/volume] in Serum or Plasma |
| 5323 | s-paras | umol/l | umol/l | 2942 | 1337 | 52% | name+unit+values | 2.82 | [16, 28, 44, 66, 102, 159, 269, 485, 858] | AF[65,165] AM[65,165] | N[552];A[344];L[11];H[22] |  | S -Parasetamoli |  | Serum |  | Acetaminophen [Moles/volume] in Serum or Plasma |
| 5324 | s-paras |  |  | 2723 | 1786 | 48% | name | 99.3 |  |  | N[342];A[363];L[71] | BELOW 96% | S -Parasetamoli |  | Serum |  | Acetaminophen [Moles/volume] in Serum or Plasma |
| 5325 | s-ruoat | u/ml | u/ml | 123 | 122 | 36% | name+unit+values | 0 | [0.11, 0.12, 0.13, 0.16, 0.19, 0.24, 0.33, 0.41, 0.75] |  | A[6];H[29] |  |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 5326 | s-ruoat |  |  | 223 | 222 | 64% | name | 100 |  |  |  |  |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 5327 | s-ruokaer | u/ml | u/ml | 1309 | 1256 | 60% | name+unit+values | 0 | [0.03, 0.03, 0.04, 0.06, 0.08, 0.11, 0.17, 0.29, 0.69] | AF[,0.35] AM[0,0.35] MF[,0.35] MM[,0.35] | N[111];A[155];H[80] |  |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 5328 | s-ruokaer |  |  | 870 | 825 | 40% | name+values | 72.87 | [0.02, 0.03, 0.04, 0.07, 0.09, 0.14, 0.2, 0.42, 1.26] | AF[0,0.35] AM[0,0.35] MF[0,0.35] | N[35];A[17];H[47] | ABOVE 1%, BELOW 64% |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 5329 | s-ruokryh | u/ml | u/ml | 102 | 100 | 59% | name+unit+values | 0 | [0.02, 0.03, 0.04, 0.05, 0.07, 0.13, 0.15, 0.23, 0.42] | AF[,0.35] AM[,0.35] | H[8] |  |  |  | Serum |  | Food allergen mix IgE Ab [Units/volume] in Serum |
| 5330 | s-vorikon | mg/l | mg/l | 508 | 109 | 88% | name+unit+values | 0.59 | [0.6, 0.9, 1.3, 1.7, 2.1, 2.6, 3.3, 4.2, 5.5] |  | N[93];A[145];L[70];H[13] |  | S -Vorikonatsoli |  | Serum |  | Voriconazole [Mass/volume] in Serum or Plasma |
| 5331 | s-zuklop | nmol/l | nmol/l | 114 | 57 | 83% | name+unit | 0 |  |  | N[53];A[13] |  | S -Zuklopentiksoli |  | Serum |  | Zuclopenthixol [Moles/volume] in Serum or Plasma |
| 5332 | sa-korsol | nmol/l | nmol/l | 3322 | 2075 | 80% | name+unit+values | 0.72 | [0.5, 0.7, 0.9, 1.1, 1.5, 2, 2.8, 4.4, 8.6] | AF[,3] AM[,3] MF[,3] MM[,3] | N[464];A[690];H[211] |  | Sa-Syljen kortisoli |  | Saliva |  | Cortisol [Moles/volume] in Saliva |
| 5333 | sa-korsol |  |  | 778 | 614 | 19% | name+values | 82.65 | [0.5, 0.7, 0.8, 1, 1.2, 1.5, 2, 2.9, 5.6] | AF[,3] AM[,3] MM[,3] | N[150];A[63] | BELOW 44% | Sa-Syljen kortisoli |  | Saliva |  | Cortisol [Moles/volume] in Saliva |
| 5334 | tramadoli |  |  | 191 | 66 | 100% | name | 100 |  |  |  | NEG 91% |  |  |  |  | Tramadol [Presence] |
| 5335 | u-cr | umol/l | umol/l | 221 | 137 | 39% | name+unit+values | 1.36 | [0.01, 0.01, 0.01, 0.02, 0.02, 0.03, 0.05, 0.06, 0.1] | AM[0,0.01] | N[42];A[15];H[39] |  | U -Kromi |  | Urine |  | Chromium [Moles/volume] in Urine |
| 5336 | u-cr |  |  | 304 | 224 | 53% | name | 95.72 |  |  | N[51] | BELOW 36% | U -Kromi |  | Urine |  | Chromium [Moles/volume] in Urine |
| 5337 | u-paras-o |  |  | 629 | 242 | 100% | name | 100 |  |  |  | POS 8%, NEG 72% | U -Parasetamoli (kval) |  | Urine | Qualitative test (also semi-quantitative) | Acetaminophen [Presence] in Urine |
| 5338 | u-pyr |  |  | 110 | 65 | 91% | name | 100 |  |  | N[18] | BELOW 55% | U -Pyrenoli (1) |  | Urine |  | 1-Hydroxypyrene [Moles/volume] in Urine |
| 5339 | u-rakkoai | h | h | 373 | 242 | 100% | name+unit+values | 0 | [3, 4, 4, 4, 5, 6, 7, 8, 8] |  |  |  |  |  | Urine |  | Bladder incubation time [Time] in Urine |
| 5340 | u-trama-o |  |  | 5275 | 2257 | 100% | name | 100 |  |  | N[1475];A[113] | POS 6%, NEG 91% | U -Tramadoli (kval) |  | Urine | Qualitative test (also semi-quantitative) | Tramadol [Presence] in Urine |

