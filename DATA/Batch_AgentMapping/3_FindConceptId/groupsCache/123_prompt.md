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
Here is group 123.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3003694 | ABO and Rh group [Type] in Blood | LOINC | TRUE |  | 1.000 | 22,778,540 |
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 10,020 |
| 3013867 | Bacteria identified in Specimen by Aerobe culture | LOINC | TRUE |  | 1.000 | 1,859,200 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 252,239,060 |
| 3033427 | Fungus identified in Specimen | LOINC | TRUE |  | 1.000 | 3,560 |
| 3007286 | Helminth identified in Specimen | LOINC | TRUE |  | 1.000 | 304,920 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 267,765,170 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 263,055,230 |
| 3042552 | Rheumatoid factor [Units/volume] in Pleural fluid | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 0 |
| 3021614 | Rheumatoid factor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 3,621,630 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.962 | 7,420 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.944 | 0 |
| 3030625 | Rheumatoid factor IgG [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 37,100 |
| 3016901 | Lambda lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.936 | 0 |
| 3003129 | Base excess in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.933 | 420,320 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.931 | 0 |
| 3022632 | Rheumatoid factor IgM [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.931 | 53,760 |
| 3026031 | Bacteria identified in Urethra by Aerobe culture | LOINC | TRUE |  | 0.927 | 1,720 |
| 3024447 | Bacteria identified in Specimen by Anaerobe+Aerobe culture | LOINC | TRUE |  | 0.927 | 125,120 |
| 36304805 | Adalimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3015688 | Rheumatoid factor [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.924 | 38,810 |
| 3013429 | Basophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.921 | 140,363,950 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.920 | 1,178,870 |
| 3024763 | Rheumatoid factor [Units/volume] in Serum by Nephelometry | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 199,410 |
| 1091917 | Rheumatoid factor [Units/volume] in Specimen | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 0 |
| 3003396 | Base excess in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.917 | 25,185,360 |
| 36304052 | Adalimumab Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 0 |
| 3010133 | Helminth identified in Specimen by Macro/micro identification | LOINC | TRUE |  | 0.915 | 3,990 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.915 | 137,788,160 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.914 | 19,578,100 |
| 649422 | Adalimumab Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.913 | 0 |
| 3053009 | Bacteria # 3 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.911 | 0 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.911 | 0 |
| 3002529 | ABO group [Type] in Blood | LOINC | TRUE |  | 0.910 | 5,546,280 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.909 | 220,360 |
| 3027651 | Basophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.909 | 5,629,740 |
| 3012501 | Base excess in Blood by calculation | LOINC | TRUE | mmol/L | 0.909 | 2,510,070 |
| 3048895 | Bacteria # 8 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.908 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.906 | 164,060 |
| 3049818 | Bacteria # 7 identified in Specimen by Aerobe culture | LOINC | TRUE |  | 0.906 | 0 |
| 3000494 | Fungus identified in Specimen by Culture | LOINC | TRUE |  | 0.906 | 543,550 |
| 3026613 | Base excess standard in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.904 | 34,070 |
| 3030548 | Basophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.903 | 1,330,220 |
| 1617227 | Adalimumab [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.903 | 0 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.903 | 158,057,640 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 2,504,440 |
| 3030930 | Rheumatoid factor IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.900 | 43,860 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.899 | 24,690 |
| 3015532 | Bacteria identified in Bronchial specimen by Aerobe culture | LOINC | TRUE |  | 0.897 | 7,490 |
| 3004559 | Base deficit in Venous blood | LOINC | TRUE | mmol/L | 0.897 | 232,970 |
| 3021421 | Base excess standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.897 | 142,410 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.897 | 0 |
| 4030916 | Base excess | SNOMED | TRUE |  | 0.896 | 0 |
| 1616922 | Base excess in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 0.895 | 12,736,890 |
| 3018069 | Bacteria identified in Genital specimen by Aerobe culture | LOINC | TRUE |  | 0.894 | 957,190 |
| 3003095 | Rheumatoid factor [Units/volume] in Synovial fluid | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 3019199 | Base deficit in Capillary blood | LOINC | TRUE | mmol/L | 0.894 | 216,190 |
| 3016102 | Rheumatoid factor IgM [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.893 | 58,790 |
| 3027293 | Helminth identified in Specimen by Permanent mount | LOINC | TRUE |  | 0.893 | 0 |
| 3003467 | Lymphocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 2,008,570 |
| 3005745 | Bacteria identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.891 | 69,300 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.890 | 2,422,920 |
| 3003215 | Lymphocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.890 | 1,990,990 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.890 | 0 |
| 3023800 | Rheumatoid factor [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[iU]/L | 0.890 | 3,200 |
| 37020691 | Bacteria identified in Upper respiratory specimen by Aerobe culture | LOINC | TRUE |  | 0.888 | 0 |
| 3026008 | Bacteria identified in Urine by Culture | LOINC | TRUE |  | 0.888 | 49,285,820 |
| 3031141 | Monocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 1,329,820 |
| 3000060 | B lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.885 | 412,020 |
| 1091665 | Lymphocytes [#/volume] in Specimen | LOINC | TRUE | 10*9/L | 0.885 | 0 |
| 3001499 | ABO and Rh group [Type] in Capillary blood | LOINC | TRUE |  | 0.885 | 0 |
| 3031781 | Immature monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 3006108 | Helminth+Arthropod identified in Specimen | LOINC | TRUE |  | 0.881 | 1,340 |
| 44787042 | Monocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3023548 | Base deficit in Arterial blood | LOINC | TRUE | mmol/L | 0.881 | 3,191,980 |
| 3032946 | Lymphoblasts [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3031729 | Lymphocytes Immunoblastic [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 3013607 | Fungus # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.880 | 152,390 |
| 44787049 | Basophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 1175363 | Bacteria identified in Semen by Aerobe culture | LOINC | TRUE |  | 0.877 | 0 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3046138 | Fungus # 5 identified in Specimen by Culture | LOINC | TRUE |  | 0.873 | 0 |
| 3014948 | Fungus # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.873 | 151,960 |
| 3049736 | Fungus # 7 identified in Specimen by Culture | LOINC | TRUE |  | 0.873 | 0 |
| 3026870 | Bacteria identified in Penis by Aerobe culture | LOINC | TRUE |  | 0.872 | 0 |
| 3011033 | Fungus # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.871 | 151,950 |
| 3029977 | Fungus # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.871 | 0 |
| 37166968 | Adalimumab mass concentration in serum | SNOMED | TRUE |  | 0.869 | 0 |
| 3021800 | Base deficit in Blood | LOINC | TRUE | mmol/L | 0.868 | 391,650 |
| 3045765 | ABO and Rh group [Type] in Cord blood | LOINC | TRUE |  | 0.868 | 1,708,890 |
| 44813260 | Base excess measurement | SNOMED | TRUE |  | 0.867 | 136,570 |
| 3052845 | Fungus # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.867 | 0 |
| 3008193 | Fungus identified in Specimen by Fungus stain | LOINC | TRUE |  | 0.866 | 72,430 |
| 43055554 | Base excess.100% oxygenated [Moles/volume] standard in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 3013221 | ABO and Rh group [Type] in Blood from Newborn | LOINC | TRUE |  | 0.865 | 5,180 |
| 3028269 | Bacteria identified in Vaginal fluid by Aerobe culture | LOINC | TRUE |  | 0.865 | 115,580 |
| 43055555 | Base excess.100% oxygenated [Moles/volume] standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 3026260 | Monocytes Abnormal [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.865 | 7,850 |
| 43055557 | Base excess.100% oxygenated [Moles/volume] standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.864 | 0 |
| 3016114 | Bacteria identified in Body fluid by Aerobe culture | LOINC | TRUE |  | 0.863 | 63,050 |
| 3004607 | ABO and Rh group [Type] in Blood from Donor | LOINC | TRUE |  | 0.860 | 255,940 |
| 3032890 | Immature basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 1616423 | Base deficit in Central venous blood | LOINC | TRUE | % | 0.860 | 0 |
| 3031805 | Promonocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.858 | 66,730 |
| 4007816 | Helminth identification | SNOMED | TRUE |  | 0.854 | 0 |
| 3000437 | ABO and Rh group [Type] in Blood from Blood product unit | LOINC | TRUE |  | 0.852 | 11,700 |
| 3025602 | Rheumatoid factor [Units/volume] in Synovial fluid by Nephelometry | LOINC | TRUE | 10*3.[iU]/L | 0.852 | 0 |
| 1175645 | Adalimumab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.848 | 2,360 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.848 | 255,264,390 |
| 3041717 | Basophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.846 | 211,920 |
| 3030537 | Base excess in Capillary blood from Fetus by calculation | LOINC | TRUE | mmol/L | 0.846 | 0 |
| 3030902 | Basophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.846 | 0 |
| 40768825 | Basophils [#/volume] in Blood from Fetus by Manual count | LOINC | TRUE | 10*9/L | 0.845 | 0 |
| 3004959 | Base excess in Arterial cord blood by calculation | LOINC | TRUE | mmol/L | 0.843 | 378,200 |
| 3011259 | Rheumatoid factor [Units/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 0 |
| 3027452 | Rheumatoid factor [Units/volume] in Body fluid by Nephelometry | LOINC | TRUE | 10*3.[iU]/L | 0.841 | 11,970 |
| 1176221 | Bacteria identified in Catheter tip by Aerobe culture | LOINC | TRUE |  | 0.841 | 0 |
| 3023001 | Base excess in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.840 | 275,340 |
| 3007435 | Base excess in Venous cord blood by calculation | LOINC | TRUE | mmol/L | 0.840 | 114,250 |
| 40757548 | ABO and Rh group [Type] in Blood from Fetus | LOINC | TRUE |  | 0.837 | 0 |
| 1989156 | Adalimumab and Adalimumab Ab panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.836 | 0 |
| 646959 | Rheumatoid factor [Measurement] in Serum | LOINC | FALSE |  | 0.835 | 0 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.832 | 14,130 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.829 | 0 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.827 | 0 |
| 3010329 | Base excess standard in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.827 | 0 |
| 1616880 | Base excess standard in Arterial cord blood by calculation | LOINC | TRUE | mmol/L | 0.823 | 0 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.822 | 6,953,000 |
| 1175944 | Helminth identified in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.820 | 0 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |
| 1002240 | ABO and Rh group [Type] in Blood--during infancy | LOINC | TRUE |  | 0.812 | 0 |
| 46236098 | ABO and Rh group [Type] in Blood by Confirmatory method | LOINC | TRUE |  | 0.811 | 221,070 |
| 43055556 | Base excess.100% oxygenated [Moles/volume] standard in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.805 | 0 |
| 1091149 | Ova and parasites identified in Specimen | LOINC | TRUE |  | 0.801 | 0 |
| 3009597 | Helminth+Arthropod identified in Specimen by Rearing/Culture | LOINC | TRUE |  | 0.785 | 0 |
| 4264419 | Parity | SNOMED | TRUE |  | 0.782 | 0 |
| 3020039 | Parasite identified in Specimen by Inspection | LOINC | TRUE |  | 0.779 | 0 |
| 4036360 | Helminth OR arthropod identification | SNOMED | TRUE |  | 0.761 | 0 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 0.733 | 116,475,150 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.728 | 1,518,890 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.727 | 192,170 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.722 | 72,776,170 |
| 646570 | Warfarin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.665 | 0 |
| 1469676 | Birth plurality Pregnancy | LOINC | TRUE |  | 0.665 | 0 |
| 3002252 | Warfarin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.664 | 7,750 |
| 4078008 | Number of previous pregnancies | SNOMED | TRUE |  | 0.660 | 0 |
| 3040344 | Warfarin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.660 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.658 | 0 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.651 | 0 |
| 37170592 | Warfarin mass concentration in plasma | SNOMED | TRUE |  | 0.644 | 0 |
| 4091279 | Number of lost pregnancies | SNOMED | TRUE |  | 0.644 | 0 |
| 4120298 | Capillary blood glucose measurement | SNOMED | TRUE |  | 0.640 | 2,073,500 |
| 3039326 | INR in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | 1 | 0.639 | 0 |
| 40760833 | Birth plurality of Pregnancy | LOINC | TRUE |  | 0.638 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.629 | 682,320 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.626 | 0 |
| 4077859 | Number of fetuses | SNOMED | TRUE |  | 0.601 | 0 |
| 4095945 | Number of miscarriages | SNOMED | TRUE |  | 0.592 | 0 |
| 21492335 | Maternal pregnancy information Narrative | LOINC | TRUE |  | 0.592 | 0 |
| 4086147 | Number of fetuses started with | SNOMED | TRUE |  | 0.589 | 0 |
| 36203529 | Number of children under the age of 18 living in mother's household during the pregnancy | LOINC | TRUE |  | 0.558 | 0 |
| 4090055 | Number of miscarriages or induced terminations of pregnancy | SNOMED | TRUE |  | 0.554 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5598 | -matolm |  |  | 166 | 136 | 100% | name | 100 |  |  | N[28];A[8] | NEG 14% | -Mato, lajimääritys |  |  |  | Helminth identified in Specimen |
| 5599 | -sienlm |  |  | 200 | 162 | 100% | name | 100 |  |  | N[37] |  | -Sieni, lajimääritys |  |  |  | Fungus identified in Specimen |
| 5600 | ab-be | mmol/l | mmol/l | 412646 | 49343 | 98% | name+unit+values | 0 | [-5.1, -2.9, -1.6, -0.6, 0.4, 1.3, 2.4, 3.7, 5.8] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-3,2] MM[-3,2] | N[135778];A[76456];L[52005];LL[8];H[78847];HH[137] |  | aBE-emäsylimäärä |  | Arterial blood |  | Base excess [Moles/volume] in Arterial blood |
| 5601 | ab-be |  |  | 6985 | 2241 | 2% | name | 100 |  | AF[-2.5,2.5] AM[-2.5,2.5] | N[49];A[3389] |  | aBE-emäsylimäärä |  | Arterial blood |  | Base excess in Arterial blood |
| 5602 | ab-emäsylimäärä | mmol/l | mmol/l | 19174 | 6270 | 100% | name+unit+values | 0 | [-5.9, -3.3, -1.9, -0.8, 0.3, 1.3, 2.4, 4, 6.6] | AF[-2.5,2.5] AM[-2.5,2.5] | N[3429];A[7360];L[1462];H[1701] |  |  |  | Arterial blood |  | Base excess [Moles/volume] in Arterial blood |
| 5603 | baktlm |  |  | 897 | 357 | 100% | name | 100 |  |  |  |  |  | -Bakteeri, aerobinen lajimääritys |  |  | Bacteria identified in Specimen by Aerobe culture |
| 5604 | basofiilienabs.määrä | e9/l | e9/l | 178 | 80 | 100% | name+unit+values | 0 | [0.02, 0.02, 0.03, 0.03, 0.04, 0.04, 0.05, 0.05, 0.06] |  | N[178] |  |  |  |  |  | Basophils [#/volume] in Blood |
| 5605 | cb-be | mmol/l | mmol/l | 101016 | 25864 | 99% | name+unit+values | 0 | [-4.8, -2.7, -1.3, -0.3, 0.6, 1.5, 2.6, 4, 6.5] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-3,2] MM[-3,2] | N[3342];A[45865];L[1783];H[2997] |  | cBE-emäsylimäärä |  | Capillary blood |  | Base excess [Moles/volume] in Capillary blood |
| 5606 | cb-be |  |  | 1262 | 1032 | 1% | name | 100 |  | AF[-3,3] AM[-3,3] MF[-2.5,2.5] MM[-2.5,2.5] | N[12];A[74] |  | cBE-emäsylimäärä |  | Capillary blood |  | Base excess in Capillary blood |
| 5607 | cb-emäsylimäärä | mmol/l | mmol/l | 15666 | 6549 | 95% | name+unit+values | 0 | [-5, -2.4, -1, 0, 0.8, 1.6, 2.7, 4.2, 6.8] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-2.5,2.5] | N[7482];A[7760];H[152] |  |  |  | Capillary blood |  | Base excess [Moles/volume] in Capillary blood |
| 5608 | cb-emäsylimäärä |  |  | 749 | 436 | 5% | name+values | 12.82 | [-7.3, -5.4, -3.8, -3, -2.3, -1.7, -1.2, -0.7, -0.2] | AF[-2.5,2.5] AM[-2.5,2.5] | N[91];A[325] |  |  |  | Capillary blood |  | Base excess [Moles/volume] in Capillary blood |
| 5609 | cb-inr,pikamääritys |  |  | 201 | 198 | 100% | name+values | 0.5 | [1, 1, 1, 1, 1, 1.1, 1.1, 1.1, 1.2] |  | N[181];A[20] |  |  |  | Capillary blood |  | INR in Capillary blood |
| 5610 | crp-pikamääritys | mg/l | mg/l | 670 | 289 | 86% | name+unit+values | 0 | [2, 6, 10, 17, 27, 40, 54, 80, 107] | AF[0,8] AM[0,8] | N[185];H[485] |  |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 5611 | crp-pikamääritys |  |  | 106 | 95 | 14% | name | 100 |  | AF[0,8] AM[0,8] | N[87];H[19] | ABOVE 16%, BELOW 84% |  |  |  |  | C reactive protein [Mass/volume] in Blood |
| 5612 | e-abo-jarh-veriryhmämääritys |  |  | 294 | 253 | 100% | name | 100 |  |  | N[252] |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 5613 | e-abo-jarh-veriryhmämääritys,neuvolanäyte |  |  | 273 | 219 | 100% | name | 100 |  |  |  |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 5614 | emäsylimäärä,kapillaariveri | mmol/l | mmol/l | 7701 | 2922 | 97% | name+unit+values | 0 | [-6.4, -4, -2.2, -0.9, 0.2, 1.5, 2.9, 4.8, 7.8] | AF[3,3] AM[3,3] MF[-3,3] MM[-3,3] | N[2076];A[1660];L[1106];H[1684] |  |  |  |  |  | Base excess [Moles/volume] in Capillary blood |
| 5615 | emäsylimäärä,kapillaariveri |  |  | 263 | 235 | 3% | name | 100 |  | AF[-3,3] AM[-3,3] |  |  |  |  |  |  | Base excess in Capillary blood |
| 5616 | emäsylimäärä,koneveri | mmol/l | mmol/l | 221 | 31 | 44% | name+unit | 0 |  |  |  |  |  |  |  |  | Base excess [Moles/volume] in Blood |
| 5617 | emäsylimäärä,koneveri |  |  | 285 | 26 | 56% | name | 1.05 |  |  |  |  |  |  |  |  | Base excess in Blood |
| 5618 | emäsylimäärä,laskimoveri | mmol/l | mmol/l | 5321 | 3216 | 63% | name+unit+values | 0 | [0.5, 1.2, 1.7, 2.3, 2.9, 3.5, 4.2, 5.3, 6.9] | AF[-3,3] AM[-3,3] MM[3,3] | N[121];A[2600];L[21];H[45] |  |  |  |  |  | Base excess [Moles/volume] in Venous blood |
| 5619 | emäsylimäärä,laskimoveri |  |  | 3118 | 1613 | 37% | name+values | 13.44 | [-8, -5.5, -4.1, -3.2, -2.5, -1.8, -1.2, -0.8, -0.4] | AF[-3,3] AM[-3,3] MF[-3,3] MM[-3,3] | A[1130] |  |  |  |  |  | Base excess [Moles/volume] in Venous blood |
| 5620 | emäsylimäärä,valtimoveri | mmol/l | mmol/l | 1740 | 766 | 74% | name+unit+values | 0 | [-1.9, 0, 0.9, 1.7, 2.4, 3.4, 4.4, 6, 8.2] | AF[3,3] AM[3,3] | N[232];A[854];L[38];H[308] |  |  |  |  |  | Base excess [Moles/volume] in Arterial blood |
| 5621 | emäsylimäärä,valtimoveri |  |  | 606 | 408 | 26% | name+values | 29.54 | [-10.5, -6.5, -4.6, -3.6, -2.8, -2.2, -1.7, -1.1, -0.6] | AF[-3,3] AM[-3,3] | A[194] |  |  |  |  |  | Base excess [Moles/volume] in Arterial blood |
| 5622 | fp-rf |  |  | 130 | 119 | 79% | name | 95.38 |  |  | A[6] | BELOW 95% |  | Reumafaktori, määritys | Fasting plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma --fasting |
| 5623 | fs-reumafaktori |  |  | 228 | 215 | 83% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Rheumatoid factor [Units/volume] in Serum or Plasma --fasting |
| 5624 | fs-rf | iu/ml | iu/ml | 1088 | 966 | 21% | name+unit+values | 0 | [7, 9, 10, 12, 15, 18, 25.2, 41, 107.9] | AF[0,14] AM[,14] | A[527];H[41] |  |  | Reumafaktori, määritys | Fasting serum |  | Rheumatoid factor [Units/volume] in Serum or Plasma --fasting |
| 5625 | fs-rf |  |  | 3875 | 3364 | 77% | name+values | 91.02 | [6, 7, 8, 9, 9, 10, 12, 17, 29] | AF[,14] AM[,14] MF[,14] MM[,14] | A[88] | BELOW 90% |  | Reumafaktori, määritys | Fasting serum |  | Rheumatoid factor [Units/volume] in Serum or Plasma --fasting |
| 5626 | lymfosyyttienabsol.määrä | e9/l | e9/l | 178 | 80 | 100% | name+unit+values | 0 | [0.86, 1.1, 1.33, 1.48, 1.73, 1.93, 2.11, 2.38, 2.93] |  | N[178] |  |  |  |  |  | Lymphocytes [#/volume] in Blood |
| 5627 | monosyyttienabs.määrä | e9/l | e9/l | 178 | 80 | 100% | name+unit+values | 0 | [0.42, 0.48, 0.53, 0.59, 0.64, 0.69, 0.78, 0.89, 1.02] |  | N[178] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 5628 | p-inr(pikamittari) |  |  | 481 | 69 | 100% | name+values | 0.42 | [1.7, 1.9, 2.1, 2.3, 2.4, 2.6, 2.7, 3, 3.3] |  |  |  |  |  | Plasma |  | INR in Plasma |
| 5629 | p-reumafaktori | iu/ml | iu/ml | 1616 | 1459 | 29% | name+unit+values | 0 | [5, 6, 8, 10, 10.8, 12.1, 15, 22, 47.4] | AF[0,14] AM[0,14] | N[853];A[385];H[128] |  |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5630 | p-reumafaktori |  |  | 3823 | 3355 | 69% | name | 99.48 |  | AF[0,14] AM[0,14] | N[3206];H[7] | BELOW 76% |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5631 | p-reumafaktori,määritys | iu/ml | iu/ml | 696 | 641 | 28% | name+unit+values | 0 | [6, 10, 11, 12, 13, 14, 16, 23, 50] | AF[0,15] AM[0,15] | N[307];A[228];H[7] |  |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5632 | p-reumafaktori,määritys |  |  | 1763 | 1613 | 72% | name | 96.65 |  | AF[0,14] AM[0,14] | N[1397];A[33] | BELOW 85% |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5633 | p-reumafaktori,rf | iu/ml | iu/ml | 441 | 367 | 42% | name+unit+values | 0 | [10.3, 10.9, 11.6, 12.6, 14.5, 17.3, 24.7, 38.7, 85.8] | AF[0,14] AM[0,14] | H[231] |  |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5634 | p-reumafaktori,rf |  |  | 615 | 555 | 58% | name | 100 |  | AF[0,14] AM[0,14] |  |  |  |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5635 | p-rf | iu/ml | iu/ml | 18603 | 15479 | 31% | name+unit+values | 4.26 | [6, 8, 10, 11.2, 13.4, 17, 24, 43, 99] | AF[0,14] AM[0,14] MF[0,14] MM[0,14] | N[3500];A[5095];H[3276] |  | P -Reumafaktori, määritys |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5636 | p-rf | u/ml | u/ml | 823 | 727 | 1% | name+unit+values | 0 | [10, 11, 13, 15, 20, 27, 42, 75, 145] | AF[,14] AM[,14] | N[42];A[513] |  | P -Reumafaktori, määritys |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5637 | p-rf |  |  | 40266 | 33643 | 67% | name | 100 |  | AF[0,14] AM[0,14] MF[0,14] MM[0,14] | N[9928];A[46];H[22] | ABOVE <1%, BELOW 99% | P -Reumafaktori, määritys |  | Plasma |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5638 | pf-rf | iu/ml | iu/ml | 127 | 117 | 37% | name+unit+values | 19.69 | [0, 0, 3, 5, 7, 9, 16, 27, 57] |  | A[18] |  |  | Reumafaktori, määritys | Pleural fluid |  | Rheumatoid factor [Units/volume] in Pleural fluid |
| 5639 | pf-rf |  |  | 218 | 210 | 63% | name | 100 |  |  |  | BELOW 37% |  | Reumafaktori, määritys | Pleural fluid |  | Rheumatoid factor [Units/volume] in Pleural fluid |
| 5640 | raskauksienmäärä,g |  |  | 8015 | 4395 | 100% | name+values | 0.05 | [1, 1, 1, 2, 2, 2, 3, 3, 4] |  |  |  |  |  |  |  | [#] Pregnancies |
| 5641 | reumafaktori | iu/ml | iu/ml | 126 | 113 | 22% | name+unit+values | 0 | [11, 13, 14, 17, 21, 27, 37, 57, 104] |  | A[87] |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5642 | reumafaktori |  |  | 451 | 433 | 78% | name | 100 |  | AF[0,] AM[0,] | N[34] | BELOW 97% |  |  |  |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5643 | reumafaktori,määritys,seerumista | kiu/l | kiu/l | 148 | 140 | 52% | name+unit+values | 0 | [4, 5, 5, 6, 7, 9, 13, 20, 42] |  | A[33];H[10] |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5644 | reumafaktori,määritys,seerumista |  |  | 134 | 127 | 48% | name | 100 |  |  |  |  |  |  |  |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5645 | s-adalimumabipitoisuusmääritys | mg/l | mg/l | 126 | 74 | 100% | name+unit+values | 0 | [5.3, 7.4, 8.9, 9.8, 11.2, 12.3, 13.5, 15.1, 17.3] |  |  |  |  |  | Serum |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 5646 | s-adalimumabivasta-ainemääritys |  |  | 119 | 75 | 84% | name | 100 |  |  | N[38] |  |  |  | Serum |  | Adalimumab Ab in Serum or Plasma |
| 5647 | s-reumafaktori,määritys | kiu/l | kiu/l | 249 | 236 | 39% | name+unit+values | 0 | [4, 5, 5, 6, 7, 8, 9, 16, 41] |  | N[10];A[56] |  |  |  | Serum |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5648 | s-reumafaktori,määritys |  |  | 352 | 343 | 56% | name | 100 |  | AF[0,14] AM[0,14] | N[104] | BELOW 82% |  |  | Serum |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5649 | s-rf | iu/ml | iu/ml | 12892 | 11581 | 28% | name+unit+values | 0 | [7, 8.8, 9.6, 10.3, 11, 12, 14, 21, 52.8] | AF[0,14] AM[0,14] MF[0,14] MM[,14] | N[2060];A[1259];H[2112] |  | S -Reumafaktori, määritys |  | Serum |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5650 | s-rf | kiu/l | kiu/l | 6015 | 5299 | 13% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 12, 16, 34] | AF[,14] AM[,14] MF[,14] | N[724];A[1076];H[243] |  | S -Reumafaktori, määritys |  | Serum |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5651 | s-rf | u/ml | u/ml | 275 | 261 | 1% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 11, 15.8, 36] | AF[0,14] | N[26];A[47] |  | S -Reumafaktori, määritys |  | Serum |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5652 | s-rf |  |  | 26737 | 23619 | 58% | name | 100 |  | AF[0,14] AM[0,14] MF[0,14] MM[0,14] | N[8175];A[61] | ABOVE <1%, BELOW 95% | S -Reumafaktori, määritys |  | Serum |  | Rheumatoid factor [Units/volume] in Serum or Plasma |
| 5653 | synnytystenmäärä,p |  |  | 6910 | 4104 | 100% | name+values | 0.06 | [0, 0, 0, 0, 1, 1, 1, 1, 2] |  |  |  |  |  |  |  | [#] Parity |
| 5654 | u-baktlm |  |  | 1437 | 559 | 100% | name | 100 |  |  |  |  |  | -Bakteeri, aerobinen lajimääritys | Urine |  | Bacteria identified in Urine by Aerobe culture |
| 5655 | vb-be | mmol/l | mmol/l | 181353 | 41795 | 99% | name+unit+values | 0 | [-5.1, -2.9, -1.5, -0.4, 0.5, 1.4, 2.3, 3.4, 5.2] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-3,2] MM[-3,2] | N[33676];A[48058];L[16113];LL[58];H[24022];HH[153] |  | vBE-emäsylimäärä |  | Venous blood |  | Base excess [Moles/volume] in Venous blood |
| 5656 | vb-be |  |  | 1969 | 1417 | 1% | name | 100 |  | AF[-3,3] AM[-3,3] MM[-3,3] | N[123];A[292] |  | vBE-emäsylimäärä |  | Venous blood |  | Base excess in Venous blood |
| 5657 | vb-emäsylimäärä | mmol/l | mmol/l | 23825 | 8817 | 99% | name+unit+values | 0 | [-4.8, -2.3, -0.8, 0.3, 1.2, 2.1, 3, 4.1, 6] | AF[-2.5,2.5] AM[-2.5,2.5] MF[-2.5,2.5] MM[-2.5,2.5] | N[5911];A[8611];L[1169];H[2404] |  |  |  | Venous blood |  | Base excess [Moles/volume] in Venous blood |
| 5658 | vb-emäsylimäärä |  |  | 120 | 98 | 1% | name | 100 |  | AF[-2.5,2.5] AM[-2.5,2.5] | N[29] |  |  |  | Venous blood |  | Base excess in Venous blood |
| 5659 | zb-emäsylimäärä | mmol/l | mmol/l | 230 | 90 | 46% | name+unit+values | 0 | [0.1, 0.5, 0.9, 1.2, 1.6, 2.3, 3.2, 4.3, 6.2] |  | N[40];A[68];H[27] |  |  |  | Central blood |  | Base excess [Moles/volume] in Central venous blood |
| 5660 | zb-emäsylimäärä |  |  | 270 | 120 | 54% | name+values | 0.37 | [-5.5, -4.4, -3.6, -3, -2.6, -2.2, -1.6, -1.2, -0.6] |  | N[46];A[88];L[49] |  |  |  | Central blood |  | Base excess [Moles/volume] in Central venous blood |

