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
Here is group 201.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3037551 | Cancer Ag 125 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 1.000 | 1,562,240 |
| 3006588 | Cancer Ag 15-3 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 1.000 | 422,700 |
| 3022914 | Cancer Ag 19-9 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U] | 1.000 | 1,531,330 |
| 3004762 | Giardia lamblia Ag [Presence] in Stool | LOINC | TRUE |  | 1.000 | 75,500 |
| 3002395 | Porphobilinogen [Moles/volume] in Urine | LOINC | TRUE | umol/L | 1.000 | 4,200 |
| 3034719 | Porphobilinogen [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3016360 | Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 1.000 | 7,868,940 |
| 42529200 | Cancer Ag 15-3 [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U] | 0.964 | 67,130 |
| 42529199 | Cancer Ag 125 [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U] | 0.963 | 177,910 |
| 3023763 | Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 0 |
| 42529201 | Cancer Ag 19-9 [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [arb'U] | 0.953 | 415,740 |
| 3018479 | Urobilinogen [Presence] in Stool | LOINC | TRUE |  | 0.952 | 0 |
| 3002368 | Cancer Ag 125 [Units/volume] in Serum or Plasma by Dilution | LOINC | TRUE | [arb'U] | 0.949 | 0 |
| 3014008 | Giardia sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.947 | 64,840 |
| 3033888 | Pepsinogen I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.946 | 22,490 |
| 645470 | Cancer Ag 125 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.945 | 0 |
| 3022426 | Pepsinogen II [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.944 | 22,490 |
| 3006264 | Giardia lamblia Ag [Presence] in Specimen | LOINC | TRUE |  | 0.943 | 0 |
| 3044592 | Porphobilinogen [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.943 | 0 |
| 645908 | Cancer Ag 15-3 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.940 | 0 |
| 3027089 | Cancer Ag 15-3 [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 38,870 |
| 3008140 | Giardia lamblia Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.932 | 326,060 |
| 3024183 | Urobilinogen [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.930 | 12,470 |
| 3009672 | Porphobilinogen [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.929 | 0 |
| 3002384 | Cancer Ag 125 [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.927 | 144,830 |
| 3008769 | Porphobilinogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.925 | 0 |
| 3013364 | Pepsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.924 | 14,780 |
| 3020472 | Cancer Ag 19-9 [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.924 | 39,160 |
| 3017396 | Urobilin [Presence] in Urine | LOINC | TRUE |  | 0.923 | 0 |
| 647002 | Cancer Ag 19-9 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.922 | 0 |
| 3000304 | Giardia lamblia Ag [Presence] in Stool by Immunofluorescence | LOINC | TRUE |  | 0.919 | 8,670 |
| 37020366 | Giardia lamblia Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.916 | 0 |
| 3017750 | Porphobilinogen [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.914 | 2,060 |
| 3023093 | Urobilinogen [Presence] in Body fluid | LOINC | TRUE |  | 0.912 | 0 |
| 3021925 | Trypsin+Trypsinogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.910 | 0 |
| 3007835 | Cancer Ag 125 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 19,940 |
| 3002815 | Trypsinogen [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.904 | 0 |
| 3000337 | Cancer Ag 15-3 [Units/volume] in Pleural fluid | LOINC | TRUE | [arb'U]/L | 0.903 | 0 |
| 3020207 | Porphobilinogen [Moles/time] in 24 hour Urine | LOINC | TRUE | umol/(24.h) | 0.902 | 0 |
| 1989343 | Cancer Ag 242 [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 0 |
| 3007979 | Giardia lamblia 65 Ag [Presence] in Stool | LOINC | TRUE |  | 0.900 | 0 |
| 1616400 | Cancer Ag 15-3 [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[arb'U]/L | 0.897 | 0 |
| 3031327 | Cancer Ag 15-3 [Units/volume] in Peritoneal fluid | LOINC | TRUE | [arb'U]/L | 0.897 | 0 |
| 3044042 | Cancer Ag 50 [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.895 | 0 |
| 3000275 | Trypsinogen I Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.895 | 0 |
| 3027160 | Cancer Ag 125 [Units/volume] in Pleural fluid | LOINC | TRUE | [arb'U]/L | 0.893 | 0 |
| 36203839 | Methicillin resistance mecA+mecC genes [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 3001090 | Cancer Ag 549 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.889 | 0 |
| 3051042 | Giardia lamblia+Cryptosporidium parvum Ag [Presence] in Stool | LOINC | TRUE |  | 0.887 | 0 |
| 3052347 | Giardia lamblia+Cryptosporidium sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.885 | 0 |
| 3015211 | Giardia lamblia Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.883 | 0 |
| 3009878 | Urobilin [Presence] in Stool | LOINC | TRUE |  | 0.883 | 0 |
| 3032226 | Cancer Ag 19-9 [Units/volume] in Peritoneal fluid | LOINC | TRUE | [arb'U]/L | 0.883 | 0 |
| 645629 | Porphobilinogen [Measurement] in Urine | LOINC | FALSE |  | 0.882 | 0 |
| 3032467 | Bilirubin+Urobilinogen [Presence] in Urine | LOINC | TRUE |  | 0.882 | 6,010 |
| 3006742 | Cancer Ag 15-3 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 9,160 |
| 3024552 | Cancer Ag 19-9 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.879 | 90,820 |
| 3030073 | Trypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.878 | 3,520 |
| 3031930 | Cancer Ag 15-3 [Units/volume] in Pericardial fluid | LOINC | TRUE | [arb'U]/L | 0.877 | 0 |
| 645991 | Trypsinogen [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.876 | 0 |
| 3037426 | Urobilinogen [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.875 | 8,153,690 |
| 3025483 | Cancer Ag 19-9 [Units/volume] in Pleural fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 0 |
| 3015021 | Porphobilinogen [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.873 | 0 |
| 37169005 | Porphobilinogen molar concentration in urine | SNOMED | TRUE |  | 0.870 | 0 |
| 3038198 | Pepsinogen [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.870 | 0 |
| 37208754 | Fibrinogen mass concentration in plasma | SNOMED | TRUE |  | 0.868 | 0 |
| 1617235 | Cancer Ag 19-9 [Units/volume] in Aspirate | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 0 |
| 3034423 | Pepsinogen I [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.862 | 0 |
| 3050432 | Vancomycin resistance vanA gene [Presence] by Molecular method | LOINC | TRUE |  | 0.861 | 2,350 |
| 36203847 | Colistin resistance mcr-1 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.858 | 5,810 |
| 40765022 | Vancomycin resistance vanA + vanB genes [Presence] by Molecular method | LOINC | TRUE |  | 0.856 | 24,230 |
| 4077657 | Porphobilinogen in urine - finding | SNOMED | TRUE |  | 0.855 | 0 |
| 43055052 | Vancomycin resistance vanB gene [Presence] by Molecular method | LOINC | TRUE |  | 0.854 | 1,260 |
| 1091797 | Vancomycin resistance vanB gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.851 | 0 |
| 1001994 | Colistin resistance mcr-2 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.850 | 0 |
| 1091139 | Vancomycin resistance vanA gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.850 | 0 |
| 3028484 | HLA-B27 related Ag [Presence] | LOINC | TRUE |  | 0.849 | 5,120 |
| 3023245 | Trypsinogen [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.849 | 0 |
| 40765224 | Urobilinogen [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.847 | 3,678,370 |
| 3024028 | Trypsin [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.847 | 0 |
| 1259807 | Pepsinogen I/Pepsinogen II [Mass Ratio] in Serum | LOINC | TRUE | % | 0.844 | 0 |
| 42868507 | Staphylococcus haemolyticus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.843 | 0 |
| 1616312 | Fibrinogen [Mass/volume] in Blood by calculation | LOINC | TRUE | mg/L | 0.843 | 3,430,800 |
| 37169875 | Porphobilinogen molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.836 | 0 |
| 37020591 | Staphylococcus aureus DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.835 | 1,280 |
| 37021439 | Staphylococcus sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.833 | 2,910 |
| 3027408 | Cryofibrinogen [Mass/volume] in Blood | LOINC | TRUE |  | 0.833 | 2,690 |
| 46235561 | Vancomycin resistance vanD gene [Presence] by Molecular method | LOINC | TRUE |  | 0.830 | 0 |
| 649125 | Urobilinogen [Measurement] in Urine | LOINC | FALSE |  | 0.830 | 0 |
| 3004313 | Fibronectin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.830 | 0 |
| 42868505 | Staphylococcus sp.coagulase negative DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.829 | 0 |
| 43534010 | Vancomycin resistance vanC1 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.826 | 0 |
| 1616689 | Colistin resistance mcr-3+mcr-4+mcr-5 genes [Presence] by Molecular method | LOINC | TRUE |  | 0.825 | 0 |
| 42868504 | Streptococcus sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.825 | 17,280 |
| 43534061 | Staphylococcus aureus methicillin resistance SCCmec [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.824 | 51,210 |
| 36203840 | Methicillin resistance mecC gene [Presence] by Molecular method | LOINC | TRUE |  | 0.822 | 18,120 |
| 43534009 | Vancomycin resistance vanC2+vanC3 genes [Presence] by Molecular method | LOINC | TRUE |  | 0.821 | 0 |
| 3050167 | Methicillin resistance mecA gene [Presence] by Molecular method | LOINC | TRUE |  | 0.821 | 15,810 |
| 36203568 | Staphylococcus aureus DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.821 | 8,740 |
| 3008898 | HLA-B27 [Presence] | LOINC | TRUE |  | 0.820 | 218,980 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.819 | 7,649,810 |
| 1617568 | Beta-lactam resistance ESBL blaCTX-M-15 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.813 | 0 |
| 36203667 | Beta-lactam resistance ESBL blaCTX-M-1 Group gene [Presence] by Molecular method | LOINC | TRUE |  | 0.808 | 0 |
| 1091993 | Cephalosporin resistance blaCTX-M gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.806 | 0 |
| 36304378 | Cephalosporin resistance blaCTX-M gene [Presence] by Molecular method | LOINC | TRUE |  | 0.806 | 6,570 |
| 37021132 | Enterococcus faecium DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.803 | 1,690 |
| 3009482 | Gastrin [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.803 | 0 |
| 3025311 | HLA-B [Type] | LOINC | TRUE |  | 0.802 | 35,120 |
| 3052964 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation.derived | LOINC | TRUE | g/L | 0.797 | 243,480 |
| 3037202 | Fibrin+Fibrinogen fragments [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.796 | 66,690 |
| 36203669 | Beta-lactam resistance ESBL blaCTX-M-9 Group gene [Presence] by Molecular method | LOINC | TRUE |  | 0.795 | 0 |
| 36204469 | Beta-lactam resistance ESBL blaCTX-M-2 Group gene [Presence] by Molecular method | LOINC | TRUE |  | 0.795 | 0 |
| 4020557 | Pepsinogen II measurement | SNOMED | TRUE |  | 0.795 | 0 |
| 1617329 | Beta-lactam resistance ESBL blaCTX-M-14 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.794 | 0 |
| 3010568 | Globulin [Mass/volume] in Plasma | LOINC | TRUE | g/L | 0.794 | 5,787,200 |
| 36031423 | Enterococcus faecium DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.794 | 5,810 |
| 3024471 | HLA-A [Type] | LOINC | TRUE |  | 0.794 | 34,740 |
| 36203670 | Beta-lactam resistance ESBL blaCTX-M-8+blaCTX-M-25 Group genes [Presence] by Molecular method | LOINC | TRUE |  | 0.792 | 0 |
| 3035364 | C peptide [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ug/L | 0.791 | 15,970 |
| 3028765 | HLA-DR [Type] | LOINC | TRUE |  | 0.787 | 39,060 |
| 1091971 | Bacterial beta-lactam resistance AmpC blaCMY+blaLAT+blaDHA+blaFOX gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.787 | 0 |
| 3049406 | HLA-B*51 [Type] in Leukocytes | LOINC | TRUE |  | 0.781 | 0 |
| 42868508 | Klebsiella oxytoca DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.781 | 17,460 |
| 3026777 | HLA-C [Type] | LOINC | TRUE |  | 0.778 | 33,690 |
| 37174108 | Fibrinogen mass concentration in plasma by Clauss technique | SNOMED | TRUE |  | 0.775 | 0 |
| 3004923 | Protein C [Mass/volume] in Plasma | LOINC | TRUE |  | 0.774 | 58,160 |
| 3033347 | HLA-B27 [Presence] by Flow cytometry (FC) | LOINC | TRUE |  | 0.770 | 94,310 |
| 3038340 | HLA-B w4+w6 [Type] in Leukocytes | LOINC | TRUE |  | 0.770 | 0 |
| 3031230 | HLA-DR Ag [Type] in Tissue | LOINC | TRUE |  | 0.767 | 0 |
| 3037564 | HLA-B67 [Presence] | LOINC | TRUE |  | 0.766 | 0 |
| 3007245 | HLA-A+B [Type] | LOINC | TRUE |  | 0.763 | 0 |
| 3042515 | Neisseria meningitidis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.761 | 6,820 |
| 3025553 | HLA-B37 [Presence] | LOINC | TRUE |  | 0.758 | 0 |
| 3003887 | HLA-B17 [Presence] | LOINC | TRUE |  | 0.757 | 0 |
| 3006389 | HLA-B47 [Presence] | LOINC | TRUE |  | 0.755 | 0 |
| 42868509 | Bacteroides fragilis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.755 | 0 |
| 3034672 | Mycoplasma hominis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.749 | 34,810 |
| 3024932 | HLA-DR beta [Type] | LOINC | TRUE |  | 0.749 | 9,850 |
| 3029285 | HLA Ab [Type] in Serum | LOINC | TRUE |  | 0.748 | 9,140 |
| 3025210 | HLA-B21 [Presence] | LOINC | TRUE |  | 0.746 | 0 |
| 1001957 | Morganella morganii DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.745 | 0 |
| 3004983 | HLA-B22 [Presence] | LOINC | TRUE |  | 0.743 | 0 |
| 3012051 | HLA-B7 [Presence] | LOINC | TRUE |  | 0.743 | 4,870 |
| 36305353 | Listeria monocytogenes DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.740 | 0 |
| 649362 | Genetic determinants of antimicrobial resistance [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.739 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8856 | b-ctx-m-geeni |  |  | 376 | 313 | 100% | name | 100 |  |  | N[8];A[12] | NEG 96% |  |  | Blood |  | Beta-lactamase.CTX-M gene [Presence] in Blood by NAA with probe detection |
| 8857 | b-mcr-1-geeni |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Colistin resistance mcr-1 gene [Presence] in Blood by NAA with probe detection |
| 8858 | b-meca/c-geeni |  |  | 368 | 309 | 100% | name | 100 |  |  | A[9] | NEG 97% |  |  | Blood |  | Staphylococcus mecA+mecC gene [Presence] in Blood by NAA with probe detection |
| 8859 | b-vana/b-geeni |  |  | 369 | 310 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Vancomycin resistance vanA+vanB gene [Presence] in Blood by NAA with probe detection |
| 8860 | ca12-5antigeeni | u/ml | u/ml | 560 | 296 | 98% | name+unit+values | 0 | [6.5, 9, 11, 12.2, 15.2, 19.9, 26, 36.9, 118.2] | AF[0,35] | N[26];A[56];H[61] |  |  |  |  |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 8861 | ca15-3antigeeni | u/ml | u/ml | 201 | 117 | 100% | name+unit+values | 0 | [11, 15, 22, 24, 29, 33, 43, 122, 345] |  | A[105];H[11] |  |  |  |  |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 8862 | ca19-9antigeeni | u/ml | u/ml | 509 | 298 | 88% | name+unit+values | 0 | [6, 8, 11, 15.7, 24, 39, 84, 216, 1140] |  | A[139];H[94] |  |  |  |  |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 8863 | f-giarag |  |  | 220 | 179 | 100% | name | 100 |  |  | N[8] | POS 4%, NEG 90% | F -Giardia, antigeeni |  | Feces |  | Giardia lamblia Ag [Presence] in Stool |
| 8864 | fp-pepsin1 | ug/l | ug/l | 130 | 128 | 94% | name+unit+values | 0 | [39.9, 45.6, 51.8, 57.8, 65.7, 72.3, 77.5, 87.5, 113.4] |  | N[101] |  |  | Pepsinogeeni I | Fasting plasma |  | Pepsinogen I [Mass/volume] in Serum or Plasma --fasting |
| 8865 | fs-pepsin1 | ug/l | ug/l | 628 | 609 | 86% | name+unit+values | 0 | [43.1, 52.2, 60, 67.3, 75.5, 84.9, 95.4, 112, 134.7] | AF[30,160] AM[30,160] | N[191];A[19];L[19];H[20] |  | fS-Pepsinogeeni I |  | Fasting serum |  | Pepsinogen I [Mass/volume] in Serum or Plasma --fasting |
| 8866 | fs-pepsin1 |  |  | 103 | 96 | 14% | name | 77.67 |  |  | A[48];L[13];H[12] | ABOVE 59%, BELOW 12% | fS-Pepsinogeeni I |  | Fasting serum |  | Pepsinogen I [Mass/volume] in Serum or Plasma --fasting |
| 8867 | fs-pepsin2 | ug/l | ug/l | 329 | 323 | 100% | name+unit+values | 0 | [5.5, 6.7, 7.7, 8.5, 9.4, 10.3, 11.5, 13.9, 18.3] | AF[3,15] AM[3,15] | N[99];H[50] |  | fS-Pepsinogeeni II |  | Fasting serum |  | Pepsinogen II [Mass/volume] in Serum or Plasma --fasting |
| 8868 | ly-hla |  |  | 137 | 112 | 100% | name | 100 |  |  | N[9] |  | Ly-Kudosantigeeni |  | Lymphocyte |  | HLA [Type] in Lymphocytes |
| 8869 | ly-hlab27 |  |  | 19452 | 18139 | 100% | name | 100 |  |  | N[3770];A[660] | POS 21%, NEG 76% | Ly-Kudosantigeeni B27 |  | Lymphocyte |  | HLA-B27 Ag [Presence] in Lymphocytes |
| 8870 | ly-kudosantigeenib27 |  |  | 528 | 520 | 100% | name | 100 |  |  | N[88];A[19] | NEG 77% |  |  | Lymphocyte |  | HLA-B27 Ag [Presence] in Lymphocytes |
| 8871 | p-ca12-5 | u/ml | u/ml | 30971 | 10013 | 98% | name+unit+values | 0.02 | [8, 11, 13, 17, 22, 31, 52, 110, 319] | AF[0,35] AM[0,35] MF[0,35] | N[1619];A[9982];H[1376];HH[186] |  | P -CA 12-5 antigeeni |  | Plasma |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 8872 | p-ca12-5 |  |  | 614 | 429 | 2% | name+values | 40.72 | [7, 9, 10, 12, 13, 16, 20, 30, 52] | AF[,35] | N[33];A[60] | ABOVE 1%, BELOW 27% | P -CA 12-5 antigeeni |  | Plasma |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 8873 | p-ca12-5antigeeni | u/ml | u/ml | 953 | 403 | 99% | name+unit+values | 0 | [7.7, 9.2, 10.7, 13.1, 16, 21.3, 33, 54, 109] | AF[0,35] | N[562];A[266] |  |  |  | Plasma |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 8874 | p-ca15-3 | u/ml | u/ml | 17779 | 4082 | 99% | name+unit+values | 0.01 | [10, 13, 17, 20, 24.7, 30, 39, 63, 168] | AF[0,26] AM[0,25] | N[824];A[7756];H[546] |  | P -CA 15-3 antigeeni |  | Plasma |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 8875 | p-ca15-3 |  |  | 148 | 103 | 1% | name | 44.59 |  | AF[0,26] | A[65] | ABOVE 16% | P -CA 15-3 antigeeni |  | Plasma |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 8876 | p-ca15-3antigeeni | u/ml | u/ml | 648 | 194 | 100% | name+unit+values | 0 | [10.6, 14.7, 19.1, 22.4, 27.1, 34.5, 48.6, 99.6, 297] |  | N[265];A[348] |  |  |  | Plasma |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 8877 | p-ca19-9 | u/ml | u/ml | 29661 | 8435 | 92% | name+unit+values | 1.17 | [5, 7, 9, 12, 18, 27, 46, 109, 488] | AF[0,27] AM[0,27] | N[2429];A[9353];H[2126];HH[27] |  | P -CA 19-9 antigeeni |  | Plasma |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 8878 | p-ca19-9 |  |  | 2472 | 1132 | 8% | name+values | 94.13 | [4, 7, 9, 11, 15, 20, 27, 39, 108] | AF[0,27] AM[0,27] | N[328];A[244] | ABOVE 8%, BELOW 82% | P -CA 19-9 antigeeni |  | Plasma |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 8879 | p-ca19-9antigeeni | u/ml | u/ml | 958 | 435 | 89% | name+unit+values | 0 | [5.5, 7.4, 10.4, 14.5, 22.5, 46.1, 112, 313, 1148] |  | N[458];A[444] |  |  |  | Plasma |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 8880 | p-ca19-9antigeeni |  |  | 117 | 57 | 11% | name | 100 |  |  | N[91] | BELOW 89% |  |  | Plasma |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 8881 | p-fibr | g/l | g/l | 42173 | 15172 | 98% | name+unit+values | 0.04 | [1.7, 2.2, 2.5, 2.8, 3.2, 3.5, 4, 4.5, 5.5] | AF[2,4] AM[2,4] MF[2,4] MM[2,4] | N[10707];A[9880];L[2659];LL[171];H[6023] |  | P -Fibrinogeeni |  | Plasma |  | Fibrinogen [Mass/volume] in Plasma |
| 8882 | p-fibr |  |  | 747 | 398 | 2% | name | 100 |  | AF[2,4] AM[2,4] MF[2,4] MM[1.7,4] | N[59];A[337];L[14];LL[9];H[32] | ABOVE 7%, BELOW 25% | P -Fibrinogeeni |  | Plasma |  | Fibrinogen [Mass/volume] in Plasma |
| 8883 | p-fibrinogeeni | g/l | g/l | 186 | 140 | 95% | name+unit+values | 0 | [2.2, 2.8, 3.3, 3.7, 3.9, 4.3, 4.5, 5.2, 6.1] |  | A[99] |  |  |  | Plasma |  | Fibrinogen [Mass/volume] in Plasma |
| 8884 | s-ca12-5 | u/ml | u/ml | 45637 | 13527 | 95% | name+unit+values | 0 | [7, 9.8, 12, 15, 19, 26, 41, 83, 238] | AF[,35] AM[,35] MF[,35] MM[,35] | N[13344];A[7853];H[7244] |  | S -CA 12-5 antigeeni |  | Serum |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 8885 | s-ca12-5 |  |  | 2289 | 1070 | 5% | name+values | 83.36 | [8, 10, 12, 14, 17, 21, 30, 61, 100] | AF[,35] | N[1066];A[262];H[35] | ABOVE 1%, BELOW 55% | S -CA 12-5 antigeeni |  | Serum |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 8886 | s-ca12-5antigeeni | u/ml | u/ml | 570 | 224 | 96% | name+unit+values | 0 | [7, 9, 11, 14, 19, 27, 52, 95, 281] |  | A[205] |  |  |  | Serum |  | Cancer Ag 125 [Units/volume] in Serum or Plasma |
| 8887 | s-ca15-3 | u/ml | u/ml | 24432 | 6347 | 97% | name+unit+values | 0 | [8, 11, 13, 16, 19, 23, 31, 51, 132] | AF[,35] AM[,35] | N[6885];A[4259];H[2441] |  | S -CA 15-3 antigeeni |  | Serum |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 8888 | s-ca15-3 |  |  | 850 | 507 | 3% | name | 92.47 |  | AF[,35] | N[269];A[82];H[34] | ABOVE 7%, BELOW 67% | S -CA 15-3 antigeeni |  | Serum |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 8889 | s-ca15-3antigeeni | u/ml | u/ml | 998 | 419 | 96% | name+unit+values | 0 | [7, 8, 10, 12, 14, 16, 20, 25, 45] |  | A[135] |  |  |  | Serum |  | Cancer Ag 15-3 [Units/volume] in Serum or Plasma |
| 8890 | s-ca19-9 | u/ml | u/ml | 47105 | 13156 | 85% | name+unit+values | 0 | [4, 6, 8, 10, 14, 20, 30, 60, 335] | AF[,26] AM[,26] MF[,26] MM[,26] | N[14723];A[7842];H[5991] |  | S -CA 19-9 antigeeni |  | Serum |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 8891 | s-ca19-9 |  |  | 8440 | 3819 | 15% | name+values | 96.03 | [3, 4, 5, 7, 9, 13, 18, 27, 53] | AF[,26] AM[,26] MF[,26] MM[,26] | N[3076];A[242];H[74] | ABOVE 2%, BELOW 89% | S -CA 19-9 antigeeni |  | Serum |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 8892 | s-ca19-9antigeeni | u/ml | u/ml | 853 | 324 | 86% | name+unit+values | 0 | [5, 8, 11, 15, 21, 31, 50, 121, 571] |  | A[302] |  |  |  | Serum |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 8893 | s-ca19-9antigeeni |  |  | 144 | 101 | 14% | name | 100 |  |  |  | BELOW 20% |  |  | Serum |  | Cancer Ag 19-9 [Units/volume] in Serum or Plasma |
| 8894 | s-trypg2 | ug/l | ug/l | 459 | 104 | 94% | name+unit+values | 0 | [12.7, 30, 52.1, 74.6, 99.7, 136, 179.2, 296.2, 544.5] |  | A[364];H[39] |  | S -Trypsinogeeni 2 |  | Serum |  | Trypsinogen 2 [Mass/volume] in Serum or Plasma |
| 8895 | u-pbg | umol/l | umol/l | 252 | 214 | 85% | name+unit+values | 1.59 | [1, 2, 2, 3, 4, 4, 5, 6, 9] | AF[0,9] | N[29];A[17] |  | U -Porfobilinogeeni |  | Urine |  | Porphobilinogen [Moles/volume] in Urine |
| 8896 | u-pbg-o |  |  | 227 | 194 | 100% | name | 100 |  |  | N[67] | NEG 90% | U -Porfobilinogeeni (kval) |  | Urine | Qualitative test (also semi-quantitative) | Porphobilinogen [Presence] in Urine |
| 8897 | u-ubg |  |  | 441 | 198 | 100% | name | 100 |  |  |  | POS 3%, NEG 97% |  | Urobilinogeeni | Urine |  | Urobilinogen [Presence] in Urine |
| 8898 | u-ubg-o |  |  | 716 | 234 | 100% | name | 100 |  |  | N[110] | POS 4%, NEG 56% | U -Urobilinogeeni (kval) |  | Urine | Qualitative test (also semi-quantitative) | Urobilinogen [Presence] in Urine |

