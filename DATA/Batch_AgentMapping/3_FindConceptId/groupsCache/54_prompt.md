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
Here is group 54.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3047181 | Lactate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 2,402,890 |
| 3035999 | Lactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | mmol/L | 1.000 | 16,790 |
| 3023383 | Lactate [Moles/volume] in Pleural fluid | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 3005715 | Vancomycin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 2,198,530 |
| 3010935 | Vancomycin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.936 | 0 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 3018920 | Vancomycin [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.923 | 3,716,970 |
| 3025022 | Lactate [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.917 | 4,620 |
| 3005886 | Vancomycin Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.913 | 0 |
| 4086522 | Weight change | SNOMED | TRUE |  | 0.909 | 7,919,630 |
| 44816931 | D-Lactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.909 | 0 |
| 3028271 | Lactate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.907 | 102,780 |
| 3011461 | Vancomycin [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.904 | 138,710 |
| 3008037 | Lactate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 836,870 |
| 3018405 | Lactate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.902 | 4,651,140 |
| 1616334 | Vancomycin [Mass/volume] in Serum or Plasma --2 hours post dose | LOINC | TRUE | mg/L | 0.901 | 0 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 3004825 | Lactate [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.894 | 7,220 |
| 3028269 | Bacteria identified in Vaginal fluid by Aerobe culture | LOINC | TRUE |  | 0.893 | 115,580 |
| 40762125 | Lactate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.893 | 489,350 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 3014111 | Lactate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.890 | 28,332,170 |
| 3038697 | Lupus anticoagulant neutralization platelet [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.888 | 2,790 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3030979 | ABCB4 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.884 | 0 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 44786662 | ABCB1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.882 | 0 |
| 3045330 | Bacteria identified in Cervix by Culture | LOINC | TRUE |  | 0.878 | 77,980 |
| 3027184 | Lupus anticoagulant [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.878 | 113,720 |
| 3020410 | Lactate [Moles/volume] in Arterial plasma | LOINC | TRUE | mmol/L | 0.877 | 197,850 |
| 40759053 | Lactate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 4152369 | Hematology interpretation | SNOMED | TRUE |  | 0.874 | 0 |
| 3017427 | Lupus anticoagulant neutralization dilute phospholipid [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.872 | 16,880 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 3009179 | Lactate [Moles/volume] in Peritoneal fluid | LOINC | TRUE | mmol/L | 0.872 | 0 |
| 3039257 | Vancomycin [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.871 | 3,100 |
| 3040390 | ABCC8 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.870 | 3,950 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 37151752 | Vancomycin mass concentration in serum | SNOMED | TRUE |  | 0.868 | 0 |
| 3005491 | Lactate [Moles/volume] in Plasma venous | LOINC | TRUE | mmol/L | 0.868 | 144,830 |
| 40762472 | Vancomycin [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.867 | 0 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3016906 | Vancomycin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.862 | 0 |
| 37169118 | Lactate molar concentration in CSF | SNOMED | TRUE |  | 0.853 | 0 |
| 21491192 | ABCD1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.848 | 0 |
| 1469798 | Fungus identified in Vaginal fluid by Culture | LOINC | TRUE |  | 0.847 | 0 |
| 3009299 | Lupus anticoagulant neutralization platelet [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.846 | 58,100 |
| 1259870 | ABCG2 gene.p.Q141K [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.843 | 0 |
| 40760300 | Lupus anticoagulant neutralization dilute phospholipid/Lupus anticoagulant neutralization.high phospholipid [Ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.840 | 28,260 |
| 3009015 | Lactate [Moles/volume] in Synovial fluid | LOINC | TRUE | mmol/L | 0.837 | 0 |
| 3033295 | Lupus anticoagulant neutralization dilute phospholipid actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.837 | 0 |
| 3038590 | Bacteria identified in Semen by Culture | LOINC | TRUE |  | 0.835 | 0 |
| 3051560 | Endocrine newborn screening panel | LOINC | TRUE |  | 0.835 | 0 |
| 4324051 | Newborn blood spot screening | SNOMED | TRUE |  | 0.830 | 4,260 |
| 3045592 | Acute leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.830 | 1,250 |
| 46237025 | Bacteria identified in Uterus by Culture | LOINC | TRUE |  | 0.829 | 0 |
| 3001745 | CBS gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.828 | 3,440 |
| 43534055 | UGT2B15 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.827 | 0 |
| 3043932 | GPC3 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.826 | 0 |
| 3966204 | Leukemia and lymphoma immunophenotyping in Specimen Document by Flow cytometry (FC) | LOINC | TRUE |  | 0.825 | 0 |
| 3014320 | Bacteria identified in Urethra by Culture | LOINC | TRUE |  | 0.824 | 45,780 |
| 1469731 | Bacteria identified in Penis by Culture | LOINC | TRUE |  | 0.823 | 0 |
| 3041019 | GBA gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.822 | 3,480 |
| 40760904 | Newborn screening test results panel - DBS | LOINC | TRUE |  | 0.821 | 134,990 |
| 3047142 | Chronic leukemia panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.821 | 0 |
| 1988594 | MET gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.821 | 0 |
| 1259791 | Lupus anticoagulant aPTT screening panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.820 | 0 |
| 3020915 | Virus identified in Vaginal fluid by Culture | LOINC | TRUE |  | 0.820 | 0 |
| 40757440 | Lactate/Pyruvate [Molar ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.818 | 3,820 |
| 40757581 | CYP2C9 and VKORC1 panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.815 | 0 |
| 4016516 | Russell viper venom time | SNOMED | TRUE |  | 0.813 | 85,240 |
| 3039049 | Pharmacogenetic DNA analysis panel | LOINC | TRUE |  | 0.813 | 1,650 |
| 3027627 | Lupus anticoagulant neutralization high phospholipid [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.813 | 2,440 |
| 40757360 | Lymphoma - T-cell screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.812 | 0 |
| 3026005 | Bacteria identified in Cervix by Anaerobe culture | LOINC | TRUE |  | 0.812 | 0 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 0.811 | 598,290 |
| 3039189 | Lupus anticoagulant neutralization dilute phospholipid [Time] in Platelet poor plasma | LOINC | TRUE |  | 0.809 | 28,000 |
| 42870522 | Lymphocyte proliferation antigen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.809 | 0 |
| 43533762 | Newborn screening test results panel - Point of Care | LOINC | TRUE |  | 0.808 | 0 |
| 43055060 | 4-Hydroxyphenyllactate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.808 | 0 |
| 40766830 | Hemoglobin observations newborn screening panel | LOINC | TRUE |  | 0.807 | 41,820 |
| 40757357 | Lymphoma panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.806 | 66,260 |
| 3042131 | Prothrombin time (PT) PIVKA sensitive actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.804 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.803 | 72,776,170 |
| 3012113 | Leucine [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.802 | 0 |
| 36306194 | Prothrombin time (PT) PIVKA sensitive in Platelet poor plasma | LOINC | TRUE | s | 0.801 | 0 |
| 43534060 | CYP2D6 gene and CYP2C19 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.800 | 0 |
| 43533828 | CCHD newborn screening panel | LOINC | TRUE |  | 0.799 | 0 |
| 3050953 | Thyroid newborn screening panel | LOINC | TRUE |  | 0.799 | 3,260 |
| 3039709 | Prothrombin time (PT) PIVKA insensitive actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.798 | 0 |
| 3003019 | Prothrombin time (PT) factor substitution in Platelet poor plasma by Coagulation assay --20M post incubation with normal plasma | LOINC | TRUE | s | 0.798 | 0 |
| 3051572 | Hemoglobinopathies newborn screening panel | LOINC | TRUE |  | 0.797 | 40,110 |
| 3023055 | Clot Lysis [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | min | 0.797 | 25,530 |
| 3027112 | dRVVT actual/normal [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.795 | 20,130 |
| 3043725 | Clot Lysis [Time] in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | h | 0.792 | 0 |
| 3002348 | Coagulation factor XII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.792 | 6,310 |
| 3001911 | Prothrombin time (PT) factor substitution in Control Platelet poor plasma by Coagulation assay --20M post incubation with normal plasma | LOINC | TRUE | s | 0.792 | 0 |
| 1091063 | Prothrombin time (PT) factor substitution in Platelet poor plasma by Coagulation assay --immediately after 1:1 addition of normal plasma/control | LOINC | TRUE | 1 | 0.789 | 0 |
| 40757359 | Lymphoma - CLL screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.789 | 2,190 |
| 3004409 | Coagulation factor X activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.789 | 7,810 |
| 3041652 | Amino acid newborn screen panel | LOINC | TRUE |  | 0.788 | 25,440 |
| 3032338 | Prothrombin time (PT) factor substitution in Platelet poor plasma by Coagulation assay --immediately after addition of factor II depleted plasma | LOINC | TRUE | s | 0.788 | 0 |
| 21493868 | CYP3A4 and CYP3A5 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.788 | 0 |
| 3046082 | Antithrombin Ag [Presence] in Platelet poor plasma by Immunoassay | LOINC | TRUE |  | 0.785 | 1,190 |
| 3047091 | Lupus anticoagulant neutralization buffer [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.785 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.784 | 1,518,890 |
| 36031978 | Prothrombin time (PT) factor substitution in Platelet poor plasma by Coagulation assay --immediately after 1:1 addition of normal plasma | LOINC | TRUE | s | 0.783 | 0 |
| 40757358 | Lymphoma - acute screen panel - Specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.783 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.782 | 2,250 |
| 3001036 | Coagulation factor VII+Coagulation factor X actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.781 | 0 |
| 40763297 | Ecarin clotting time (ECT) in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.780 | 0 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.780 | 14,530 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.779 | 8,740 |
| 3050944 | Newborn screening panel American Health Information Community (AHIC) | LOINC | TRUE |  | 0.777 | 108,140 |
| 1002327 | Warfarin response genotype panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.777 | 0 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.776 | 358,790 |
| 3020065 | Endoscopy procedure Study observation | LOINC | TRUE |  | 0.774 | 0 |
| 1988597 | Helicobacter pylori Ab panel - Serum | LOINC | TRUE |  | 0.774 | 0 |
| 3026785 | Coagulation factor VII activity actual/normal [Molar ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.773 | 0 |
| 3051704 | Genechip kit panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.772 | 0 |
| 42528941 | Spontaneous clot formation [Time] in Platelet poor plasma | LOINC | TRUE | min | 0.771 | 0 |
| 3035969 | Recalcification time in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.769 | 1,840 |
| 4093979 | Weight trend | SNOMED | TRUE |  | 0.767 | 0 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.767 | 0 |
| 44810401 | Lupus anticoagulant positive | SNOMED | TRUE |  | 0.766 | 0 |
| 21492686 | Pharmacogenomic analysis basic associated observations panel - Blood or Tissue | LOINC | TRUE |  | 0.766 | 0 |
| 3001850 | Coagulation factor XI activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.765 | 10,350 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.764 | 359,320 |
| 3049172 | Sequence variation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.764 | 0 |
| 3044481 | Immunodeficiency panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.762 | 0 |
| 36659869 | Psychotropic medication pharmacogenomic analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.762 | 0 |
| 4289228 | Dilute Russell viper venom time | SNOMED | TRUE |  | 0.762 | 1,406,830 |
| 3965374 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.761 | 0 |
| 42870519 | Lymphocyte proliferation mitogen panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.760 | 0 |
| 648335 | Histopathological diagnosis Stomach Endoscopy | LOINC | FALSE |  | 0.760 | 0 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.760 | 0 |
| 46235717 | Delta dRVVT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.757 | 0 |
| 3036957 | EGD Study | LOINC | TRUE |  | 0.755 | 0 |
| 3019174 | dRVVT (LA screen) | LOINC | TRUE | s | 0.754 | 330,650 |
| 648638 | Scope of observation Gastrointestinal tract upper Endoscopy | LOINC | FALSE |  | 0.754 | 0 |
| 1616714 | Lymphocyte T-cell and B-cell and Natural killer subsets panel - Lower respiratory specimen by Flow cytometry (FC) | LOINC | TRUE |  | 0.753 | 0 |
| 40768797 | Stomach Pathology biopsy report | LOINC | TRUE |  | 0.751 | 0 |
| 3002083 | Esophagoscopy study | LOINC | TRUE |  | 0.750 | 0 |
| 3025315 | Body weight | LOINC | TRUE |  | 0.746 | 2,198,610,450 |
| 3012123 | Enteroscopy study | LOINC | TRUE |  | 0.743 | 0 |
| 646641 | Purpose of examination Gastrointestinal tract upper Endoscopy | LOINC | FALSE |  | 0.735 | 0 |
| 3015382 | Enteroscopy Study observation | LOINC | TRUE |  | 0.734 | 0 |
| 4306273 | Dilute Russell viper venom ratio measurement | SNOMED | TRUE |  | 0.731 | 0 |
| 4017223 | Pepsinogen I measurement | SNOMED | TRUE |  | 0.729 | 0 |
| 3035542 | Esophagoscopy Study observation | LOINC | TRUE |  | 0.728 | 0 |
| 3016381 | Pulse wave form Carotid artery - right by US.doppler | LOINC | TRUE |  | 0.727 | 0 |
| 4106906 | Warfarin measurement | SNOMED | TRUE |  | 0.725 | 0 |
| 4020557 | Pepsinogen II measurement | SNOMED | TRUE |  | 0.723 | 0 |
| 40762529 | Hematologist review of results | LOINC | TRUE |  | 0.719 | 47,820 |
| 42536495 | Current body weight | SNOMED | TRUE |  | 0.717 | 0 |
| 4178502 | Body weight measure | SNOMED | TRUE |  | 0.717 | 0 |
| 3023991 | Procedure monitoring parameters Endoscopy study | LOINC | TRUE |  | 0.716 | 0 |
| 3015851 | Pulse wave form Carotid artery - left by US.doppler | LOINC | TRUE |  | 0.716 | 0 |
| 646919 | Warfarin [Measurement] in Urine | LOINC | FALSE |  | 0.714 | 0 |
| 646570 | Warfarin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.713 | 0 |
| 3036037 | Endoscopy procedure Study observation Narrative | LOINC | TRUE |  | 0.712 | 0 |
| 3039790 | Warfarin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.712 | 0 |
| 3013762 | Body weight Measured | LOINC | TRUE |  | 0.707 | 8,206,560 |
| 3010511 | Cerebral artery anterior Systolic flow/Diastolic flow US.doppler | LOINC | TRUE |  | 0.707 | 0 |
| 4093980 | Percentage change in weight | SNOMED | TRUE |  | 0.706 | 2,714,230 |
| 3011893 | Reptilase time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.706 | 0 |
| 4021127 | Pepsinogen measurement | SNOMED | TRUE |  | 0.704 | 0 |
| 4263595 | Special hematology procedure, explain by report | SNOMED | TRUE |  | 0.703 | 0 |
| 3026605 | Warfarin [Presence] in Urine | LOINC | TRUE |  | 0.701 | 0 |
| 3000276 | Heart rate Peripheral artery by US.doppler | LOINC | TRUE |  | 0.696 | 0 |
| 4090979 | Hematology test | SNOMED | TRUE |  | 0.696 | 1,692,360 |
| 4268890 | Weight loss from baseline weight | SNOMED | TRUE |  | 0.695 | 5,260 |
| 3016525 | Cerebral artery middle Systolic flow/Diastolic flow US.doppler | LOINC | TRUE |  | 0.694 | 0 |
| 3023871 | Helicobacter pylori IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.694 | 105,650 |
| 1259807 | Pepsinogen I/Pepsinogen II [Mass Ratio] in Serum | LOINC | TRUE | % | 0.689 | 0 |
| 3008561 | Activated protein C resistance [Time Ratio] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.688 | 29,200 |
| 40763393 | Warfarin [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.685 | 0 |
| 40763039 | Warfarin [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.684 | 0 |
| 3033888 | Pepsinogen I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.683 | 22,490 |
| 3040973 | Helicobacter pylori IgA and IgG and IgM [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.682 | 0 |
| 3027243 | Cerebral artery anterior Pulsatility index US.doppler | LOINC | TRUE |  | 0.680 | 0 |
| 3013364 | Pepsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.679 | 14,780 |
| 3022426 | Pepsinogen II [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.679 | 22,490 |
| 4313003 | Autopsy review for teaching | SNOMED | TRUE |  | 0.678 | 0 |
| 3024105 | Warfarin [Mass] of Dose | LOINC | TRUE | mg | 0.677 | 0 |
| 37311268 | Weight gain | SNOMED | TRUE |  | 0.677 | 0 |
| 37397797 | Haematology test | SNOMED | TRUE |  | 0.676 | 0 |
| 3040344 | Warfarin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.676 | 0 |
| 3006378 | Cerebral artery anterior Peak systolic flow velocity US.doppler | LOINC | TRUE |  | 0.675 | 0 |
| 3021708 | Cerebral artery middle Peak systolic flow velocity US.doppler | LOINC | TRUE |  | 0.674 | 0 |
| 3026207 | Warfarin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.674 | 0 |
| 3020623 | Galactose [Mass/time] in 5 hour Urine --post 40 g dose PO | LOINC | TRUE | g/(24.h) | 0.668 | 0 |
| 37311267 | Weight loss | SNOMED | TRUE |  | 0.667 | 20,206,620 |
| 4141733 | Hematology procedure | SNOMED | TRUE |  | 0.667 | 964,210 |
| 3010023 | Pathologist interpretation of Blood tests | LOINC | TRUE |  | 0.666 | 89,070 |
| 3039363 | dRVVT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.664 | 0 |
| 3005080 | Thrombin time in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.664 | 1,570 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.662 | 3,020 |
| 3021665 | Cerebral artery middle Pulsatility index US.doppler | LOINC | TRUE |  | 0.660 | 0 |
| 649534 | Histopathological diagnosis Duodenum Endoscopy | LOINC | FALSE |  | 0.660 | 0 |
| 3006811 | Peak blood flow 2 by US.doppler | LOINC | TRUE |  | 0.659 | 0 |
| 3032453 | Leukemia markers [Interpretation] in Blood Narrative | LOINC | TRUE |  | 0.656 | 33,850 |
| 37160150 | Surgical margin involved by primary malignant neoplasm of stomach in gastrectomy specimen | SNOMED | TRUE |  | 0.654 | 0 |
| 1091858 | Prothrombin time (PT) factor substitution [Time Ratio] in Control Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE |  | 0.654 | 0 |
| 3012946 | Galactose [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.654 | 0 |
| 4131365 | Hematology battery test | SNOMED | TRUE |  | 0.653 | 0 |
| 646375 | Histopathological diagnosis Esophagus Endoscopy | LOINC | FALSE |  | 0.648 | 0 |
| 648434 | Endoscopic findings Stomach Endoscopy | LOINC | FALSE |  | 0.647 | 0 |
| 21494722 | Surgical resection Stomach cancer | LOINC | TRUE |  | 0.647 | 0 |
| 3008111 | Hemolytic disease of newborn screen [Interpretation] in Blood | LOINC | TRUE |  | 0.644 | 0 |
| 4263852 | Autopsy review for conference | SNOMED | TRUE |  | 0.642 | 0 |
| 21494730 | Tumor type in Stomach cancer by Macroscopy | LOINC | TRUE |  | 0.640 | 0 |
| 647384 | Histopathological diagnosis Small bowel Endoscopy | LOINC | FALSE |  | 0.639 | 0 |
| 37160265 | Presence of primary malignant neoplasm of stomach at proximal surgical margin in gastrectomy specimen | SNOMED | TRUE |  | 0.638 | 0 |
| 4012546 | Galactose renal clearance | SNOMED | TRUE |  | 0.634 | 0 |
| 4239190 | Autopsy review, consultation and report | SNOMED | TRUE |  | 0.621 | 0 |
| 4109367 | Biochemistry interpretation 1 | SNOMED | TRUE |  | 0.621 | 0 |
| 4020975 | Galactose renal clearance measurement | SNOMED | TRUE |  | 0.618 | 0 |
| 3018502 | Galactose renal clearance in 24 hour Urine and Serum or Plasma | LOINC | TRUE | mL/min | 0.616 | 0 |
| 4189516 | Galactose measurement | SNOMED | TRUE |  | 0.612 | 2,159,780 |
| 4107658 | Biochemistry interpretation 2 | SNOMED | TRUE |  | 0.610 | 0 |
| 647340 | Galactose [Measurement] in Urine | LOINC | FALSE |  | 0.606 | 0 |
| 3001158 | Galactose [Mass/volume] in Blood --30 minutes post 40 g galactose PO | LOINC | TRUE | mg/L | 0.606 | 0 |
| 3036259 | Galactose [Mass/volume] in Blood --1.5 hours post 40 g galactose PO | LOINC | TRUE | mg/L | 0.605 | 0 |
| 3004684 | Galactose [Presence] in Blood | LOINC | TRUE |  | 0.597 | 0 |
| 647602 | Craniocaudal length by Autopsy | LOINC | FALSE |  | 0.595 | 0 |
| 4156046 | Biochemistry test interpretation | SNOMED | TRUE |  | 0.592 | 0 |
| 3020855 | Comparison study [Interpretation] by EKG | LOINC | TRUE |  | 0.579 | 0 |
| 3966481 | Cancer staging during autopsy | LOINC | TRUE |  | 0.567 | 0 |
| 3021725 | Central cardiovascular Study observation by US | LOINC | TRUE |  | 0.560 | 0 |
| 3031335 | Mixing studies [Interpretation] in Platelet poor plasma Narrative | LOINC | TRUE |  | 0.558 | 32,660 |
| 3026936 | Central cardiovascular Study observation Narrative by US | LOINC | TRUE |  | 0.555 | 0 |
| 4276675 | Physiologic measurement | SNOMED | TRUE |  | 0.554 | 0 |
| 46235180 | Neurology study | LOINC | TRUE |  | 0.552 | 0 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.549 | 0 |
| 40762528 | Pathologist review of results | LOINC | TRUE |  | 0.547 | 430,610 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2481 | -abcg2 |  |  | 3128 | 3023 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | ABCG2 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method |
| 2482 | -labkulj |  |  | 106 | 95 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2483 | -labtutk |  |  | 236 | 203 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2484 | b-farma-d |  |  | 594 | 584 | 100% | name | 100 |  |  |  |  |  |  | Blood | DNA test | Pharmacogenetics panel - Blood by Molecular genetics method |
| 2485 | b-farml-d |  |  | 214 | 210 | 100% | name | 100 |  |  | N[25] |  |  |  | Blood | DNA test | Pharmacogenetics panel - Blood by Molecular genetics method |
| 2486 | b-lakteh | mmol/l | mmol/l | 345 | 103 | 100% | name+unit+values | 0 | [0.9, 1, 1.2, 1.4, 1.5, 1.7, 1.9, 2.1, 2.8] |  | A[122] |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 2487 | b-laktteh | mmol/l | mmol/l | 60136 | 10083 | 86% | name+unit+values | 0 | [0.7, 0.8, 0.9, 1, 1.2, 1.4, 1.6, 1.9, 2.5] | AF[0.5,1.7] AM[0.5,1.7] MF[0.5,1.7] MM[0.5,1.7] | A[14905] |  |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 2488 | b-laktteh |  |  | 9391 | 1948 | 14% | name | 100 |  | AF[0.5,1.6] AM[0.5,1.6] MF[0.5,1.6] MM[0.5,1.6] | A[2389] | ABOVE <1% |  |  | Blood |  | Lactate [Moles/volume] in Blood |
| 2489 | b-talt.kn |  |  | 1142 | 792 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 2490 | b-talt.kt |  |  | 1083 | 763 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 2491 | b-vara |  |  | 256 | 195 | 100% | name | 100 |  |  | N[87] |  |  |  | Blood |  |  |
| 2492 | b-varaspr |  |  | 331 | 157 | 100% | name | 100 |  |  |  |  |  |  | Blood |  |  |
| 2493 | b-vasseu2 |  |  | 348 | 346 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Newborn screening panel - Blood |
| 2494 | bm-lmark-h |  |  | 584 | 459 | 100% | name | 100 |  |  | N[256] |  |  |  | Bone marrow |  | Leukemia lymphoma immunophenotyping panel - Bone marrow by Flow cytometry (FC) |
| 2495 | fp-gastpan |  |  | 306 | 292 | 100% | name | 100 |  |  | N[60] |  |  |  | Fasting plasma |  | Pepsinogen I and Pepsinogen II and Gastrin-17 and Helicobacter pylori Ab panel - Serum or Plasma --fasting |
| 2496 | gastro |  |  | 466 | 400 | 100% | name | 100 |  |  |  |  |  |  |  |  | Upper gastrointestinal endoscopy study |
| 2497 | laimtsh |  |  | 140 | 132 | 100% | name | 100 |  |  |  |  |  |  |  |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 2498 | laushetr |  |  | 866 | 734 | 100% | name | 100 |  |  | N[50] |  |  |  |  |  | Hematology study [Interpretation] |
| 2499 | li-laktteh | mmol/l | mmol/l | 300 | 196 | 82% | name+unit+values | 0 | [1.4, 1.5, 1.7, 1.9, 2.1, 2.5, 2.8, 3.1, 4] |  | A[78] |  |  |  | Cerebrospinal fluid |  | Lactate [Moles/volume] in Cerebral spinal fluid |
| 2500 | li-lmark-h |  |  | 675 | 301 | 100% | name | 100 |  |  | N[268] |  |  |  | Cerebrospinal fluid |  | Leukemia lymphoma immunophenotyping panel - Cerebral spinal fluid by Flow cytometry (FC) |
| 2501 | li-talt.kn |  |  | 415 | 345 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |  |
| 2502 | li-talteen |  |  | 255 | 235 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |  |
| 2503 | li-vara |  |  | 2916 | 2349 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |  |
| 2504 | p-la1 | s | s | 1064 | 917 | 94% | name+unit+values | 0 | [30, 32, 33, 35, 36, 38, 40, 45, 55] |  | N[9] |  |  |  | Plasma |  | Russell viper venom time.screen [Time] in Platelet poor plasma by Coagulation assay |
| 2505 | p-la1/la2 |  |  | 1903 | 1514 | 100% | name+values | 73.46 | [1.11, 1.17, 1.22, 1.27, 1.31, 1.35, 1.42, 1.52, 1.74] |  | N[33] |  |  |  | Plasma |  | Russell viper venom time.screen/Russell viper venom time.confirm [Ratio] in Platelet poor plasma by Coagulation assay |
| 2506 | p-la2 | s | s | 498 | 404 | 26% | name+unit+values | 0 | [32, 34, 35, 37, 39, 41, 43, 47, 54] |  |  |  |  |  | Plasma |  | Russell viper venom time.confirm [Time] in Platelet poor plasma by Coagulation assay |
| 2507 | p-la2 |  |  | 1421 | 1205 | 74% | name | 99.44 |  |  | N[31] |  |  |  | Plasma |  | Russell viper venom time.confirm [Time] in Platelet poor plasma by Coagulation assay |
| 2508 | p-laaptva |  |  | 508 | 425 | 100% | name | 100 |  |  |  | POS 7%, NEG 13% |  |  | Plasma |  | Lupus anticoagulant [Presence] in Platelet poor plasma by APTT |
| 2509 | p-lam/m |  |  | 1897 | 1510 | 100% | name+values | 95.99 | [1.02, 1.07, 1.11, 1.14, 1.16, 1.19, 1.21, 1.24, 1.28] |  | N[33] |  |  |  | Plasma |  | Lupus anticoagulant [Ratio] in Platelet poor plasma by Coagulation assay |
| 2510 | p-larvvva |  |  | 486 | 409 | 100% | name | 100 |  |  |  | POS 7%, NEG 12% |  |  | Plasma |  | Lupus anticoagulant [Presence] in Platelet poor plasma by dRVVT |
| 2511 | p-talt.kn |  |  | 2008 | 1175 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |  |
| 2512 | p-talt.kt |  |  | 1025 | 488 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |  |
| 2513 | p-varainr |  |  | 8333 | 4533 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Coagulation tissue factor induced.INR in Platelet poor plasma |
| 2514 | p-varmtr | s | s | 1488 | 1152 | 93% | name+unit+values | 0 | [17, 18, 19, 19, 20, 20, 21, 22, 23] |  | N[948] |  |  |  | Plasma |  | Coagulation tissue factor induced [Time] in Platelet poor plasma by Coagulation assay |
| 2515 | p-varmtr |  |  | 111 | 107 | 7% | name | 100 |  |  | N[65] | ABOVE 13% |  |  | Plasma |  | Coagulation tissue factor induced [Time] in Platelet poor plasma by Coagulation assay |
| 2516 | p-varmtt | % | % | 1494 | 1154 | 93% | name+unit+values | 0 | [41, 74, 84, 92, 99, 104, 111, 119, 131] |  | N[955] |  |  |  | Plasma |  | Coagulation tissue factor induced/Coagulation tissue factor induced.standard [Relative activity] in Platelet poor plasma by Coagulation assay |
| 2517 | p-varmtt |  |  | 105 | 103 | 7% | name | 100 |  |  | N[58] | ABOVE 11% |  |  | Plasma |  | Coagulation tissue factor induced/Coagulation tissue factor induced.standard [Relative activity] in Platelet poor plasma by Coagulation assay |
| 2518 | pf-laktteh | mmol/l | mmol/l | 364 | 277 | 83% | name+unit+values | 0 | [1.1, 1.3, 1.5, 1.8, 2.1, 2.4, 2.9, 3.9, 5.9] |  | A[31] |  |  |  | Pleural fluid |  | Lactate [Moles/volume] in Pleural fluid |
| 2519 | pt-galt1/2 | min | min | 184 | 156 | 100% | name+unit+values | 0 | [9, 10, 12, 13, 15, 17.5, 23.5, 33, 46] |  |  |  |  |  | Patient |  | Galactose elimination half-time [Time] |
| 2520 | pt-kauvduä |  |  | 312 | 298 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | US.doppler of Carotid artery |
| 2521 | pt-laihdu |  |  | 149 | 125 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Body weight change |
| 2522 | pt-lausklf |  |  | 697 | 617 | 100% | name | 100 |  |  | N[42] |  |  |  | Patient |  | Clinical physiology study [Interpretation] |
| 2523 | pt-vai-tk |  |  | 397 | 396 | 100% | name | 100 |  |  | N[7] |  |  |  | Patient |  | Autopsy study |
| 2524 | pt-warm |  |  | 282 | 121 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Warfarin [Interpretation] |
| 2525 | s-talt.kn |  |  | 1751 | 1038 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2526 | s-talt.kt |  |  | 1152 | 509 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2527 | s-talteen |  |  | 627 | 568 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2528 | s-vancom | mg/l | mg/l | 138 | 37 | 100% | name+unit | 0 |  |  | A[54] |  |  |  | Serum |  | Vancomycin [Mass/volume] in Serum or Plasma |
| 2529 | s-vara |  |  | 469 | 358 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2530 | s-varah |  |  | 257 | 76 | 100% | name | 100 |  |  | N[7] |  |  |  | Serum |  |  |
| 2531 | s-varseer |  |  | 101 | 92 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2532 | tark1 |  |  | 1833 | 1538 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2533 | tark2 |  |  | 4298 | 3638 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2534 | tark2b |  |  | 16335 | 14114 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2535 | tark4 |  |  | 427 | 387 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2536 | ts-gas1-tk |  |  | 202 | 198 | 100% | name | 100 |  |  | N[108] |  |  |  | Tissue |  | Surgical pathology study of Stomach |
| 2537 | ts-gasttk |  |  | 173 | 167 | 100% | name | 100 |  |  | N[82] |  |  |  | Tissue |  | Surgical pathology study of Stomach |
| 2538 | ts-lmarkfc |  |  | 980 | 776 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Leukemia lymphoma immunophenotyping panel - Tissue by Flow cytometry (FC) |
| 2539 | u-talt.kt |  |  | 120 | 91 | 100% | name | 100 |  |  |  |  |  |  | Urine |  |  |
| 2540 | vagicul |  |  | 122 | 78 | 100% | name | 100 |  |  | N[122] |  |  |  |  |  | Bacteria identified in Vaginal fluid by Culture |

