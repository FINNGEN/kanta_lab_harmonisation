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
Here is group 195.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3003191 | Choriogonadotropin [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 3,894,180 |
| 3018954 | Choriogonadotropin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 18,414,760 |
| 3023511 | Choriogonadotropin [Units/volume] in Urine | LOINC | TRUE | [iU]/L | 1.000 | 54,630 |
| 3018171 | Choriogonadotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 1.000 | 8,059,370 |
| 3038136 | Choriogonadotropin.beta subunit [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 1.000 | 602,210 |
| 3019145 | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 53,260 |
| 3019497 | Choriogonadotropin.beta subunit free [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 2,860 |
| 3011372 | Choriogonadotropin.beta subunit free [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 0 |
| 3011465 | Choriogonadotropin.beta subunit free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.965 | 17,610 |
| 3011996 | Choriogonadotropin.beta subunit [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.956 | 604,090 |
| 40758990 | Choriogonadotropin.beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.955 | 150,100 |
| 40758989 | Choriogonadotropin.beta subunit [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.952 | 12,870 |
| 42529203 | Choriogonadotropin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.949 | 2,180 |
| 645803 | Choriogonadotropin.beta subunit [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.941 | 0 |
| 647911 | Choriogonadotropin.beta subunit free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.939 | 0 |
| 3031166 | Choriogonadotropin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.937 | 12,330 |
| 3036988 | Choriogonadotropin.intact [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.936 | 12,210 |
| 40758988 | Choriogonadotropin.beta subunit free [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.934 | 0 |
| 1989578 | Choriogonadotropin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.931 | 0 |
| 3046071 | Choriogonadotropin.intact+Beta subunit [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.928 | 977,420 |
| 3010164 | Choriogonadotropin.beta subunit [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.925 | 60,790 |
| 3022237 | Choriogonadotropin [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.923 | 0 |
| 3004624 | Choriogonadotropin.intact [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.921 | 115,540 |
| 3002091 | Choriogonadotropin [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.921 | 46,860 |
| 3028232 | Choriogonadotropin.beta subunit [Units/volume] in Body fluid | LOINC | TRUE | 10*-3.[iU]/L | 0.921 | 109,150 |
| 21492990 | Choriogonadotropin [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.907 | 1,240 |
| 1002102 | Choriogonadotropin.intact+Beta subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.905 | 0 |
| 3046743 | Choriogonadotropin [Presence] in Control Serum | LOINC | TRUE |  | 0.904 | 0 |
| 648716 | Choriogonadotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3009417 | Choriogonadotropin.beta subunit [Presence] in Urine | LOINC | TRUE |  | 0.898 | 1,099,750 |
| 3005901 | Choriogonadotropin.beta subunit free [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.896 | 0 |
| 3011149 | Choriogonadotropin.beta subunit [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.896 | 560,590 |
| 648034 | Choriogonadotropin [Measurement] in Urine | LOINC | FALSE |  | 0.895 | 0 |
| 3042983 | Choriogonadotropin.beta subunit free [Multiple of the median] in Amniotic fluid | LOINC | TRUE | 1 | 0.890 | 0 |
| 3004536 | Choriogonadotropin [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.890 | 1,610 |
| 21492991 | Choriogonadotropin [Presence] in Serum by Rapid immunoassay | LOINC | TRUE |  | 0.890 | 0 |
| 3038624 | Choriogonadotropin.tumor marker [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.889 | 33,120 |
| 3037641 | Choriogonadotropin [Units/volume] in Body fluid | LOINC | TRUE | [iU]/L | 0.885 | 134,890 |
| 3023191 | Choriogonadotropin.alpha subunit [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 0 |
| 3004376 | Choriogonadotropin [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.872 | 23,990 |
| 3015760 | Choriogonadotropin [Presence] in Body fluid | LOINC | TRUE |  | 0.871 | 5,250 |
| 3043871 | Choriogonadotropin.intact [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.867 | 0 |
| 3019257 | Choriogonadotropin.beta subunit [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.862 | 35,470 |
| 3045640 | Choriogonadotropin [Units/volume] in Amniotic fluid | LOINC | TRUE | [iU]/L | 0.856 | 0 |
| 3038038 | Choriogonadotropin [Units/volume] in Semen | LOINC | TRUE | [iU]/L | 0.846 | 1,050 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8561 | koriongonadotropiini | u/l | u/l | 593 | 300 | 45% | name+unit+values | 0 | [1.5, 3.4, 16, 65, 183, 391, 1070, 3381, 19820] | AF[0,1] | N[67];A[462] |  |  |  |  |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8562 | koriongonadotropiini |  |  | 732 | 483 | 55% | name | 100 |  | AF[0,1] | N[82] | BELOW 96% |  |  |  |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8563 | koriongonadotropiini,b-alayksikkö,vapaa | ug/l | ug/l | 248 | 217 | 100% | name+unit+values | 0 | [21, 29, 37, 45, 53, 61, 76, 93, 130] |  | N[61] |  |  |  |  |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 8564 | koriongonadotropiini,ihmisen,plasma | u/l | u/l | 296 | 138 | 43% | name+unit+values | 0 | [3, 15, 51, 178, 423, 1336, 5020, 12210, 26520] |  | A[152];H[129] |  |  |  |  |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8565 | koriongonadotropiini,ihmisen,plasma |  |  | 394 | 242 | 57% | name | 100 |  |  |  | BELOW 98% |  |  |  |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8566 | koriongonadotropiini,totaali,plasmasta |  |  | 115 | 76 | 60% | name | 100 |  |  |  | BELOW 100% |  |  |  |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8567 | koriongonadotropiinib-alayks.vapaa | ug/l | ug/l | 269 | 236 | 100% | name+unit+values | 0 | [18, 28, 34, 44, 50, 59, 69, 89, 119] |  |  |  |  |  |  |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 8568 | korionkonadotropiini-beta-alayksikkö,vapaa,(alkuraskaudennäyte) | ug/l | ug/l | 112 | 107 | 85% | name+unit+values | 0 | [20, 27.5, 35.5, 39.6, 45.5, 52.6, 61, 78.1, 105.4] |  |  |  |  |  |  |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 8569 | p-hcg | iu/l | iu/l | 932 | 406 | 3% | name+unit+values | 0 | [3.6, 10.3, 26.6, 65.5, 184.8, 467.6, 1384, 5083, 14820] | AF[,5] | N[21];A[652] |  | P -Koriongonadotropiini |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8570 | p-hcg | u/l | u/l | 13836 | 6252 | 44% | name+unit+values | 11.13 | [0, 1.8, 5.4, 25, 103, 348, 1115, 3737, 18600] | AF[0,5] AM[0,5] MF[,1] | N[374];A[3640];H[2020] |  | P -Koriongonadotropiini |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8571 | p-hcg |  |  | 16479 | 8931 | 53% | name+values | 94.95 | [2, 12, 34, 96, 269, 806, 2791, 7190, 31360] | AF[0,5] AM[0,5] MF[0,5] | N[2063];A[96];H[264] | BELOW 91% | P -Koriongonadotropiini |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8572 | p-hcg-tot | iu/l | iu/l | 9807 | 4263 | 42% | name+unit+values | 0 | [4.1, 10.3, 31.1, 84.5, 207.8, 494.4, 1176, 3478, 15170] | AF[,5] MF[,5] | N[624];A[3177];H[5333] |  | P -Koriongonadotropiini, totaali |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8573 | p-hcg-tot |  |  | 13512 | 8283 | 58% | name | 100 |  | AF[,5] MF[,5] | N[8289];H[12] | ABOVE <1%, BELOW 98% | P -Koriongonadotropiini, totaali |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8574 | p-koriongonadotropiini | u/l | u/l | 374 | 200 | 24% | name+unit+values | 0 | [2, 3, 13, 53, 190, 455, 1652, 6447, 29870] | AF[0,5] | N[73];A[116];H[142] |  |  |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8575 | p-koriongonadotropiini |  |  | 1169 | 729 | 76% | name | 96.75 |  | AF[0,5] | N[924] | BELOW 96% |  |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8576 | p-koriongonadotropiini,ihmisen | u/l | u/l | 355 | 210 | 38% | name+unit+values | 0 | [0, 1, 5, 32, 237, 763, 2720, 10100, 35310] | AF[0,1] | N[18];A[164];H[37] |  |  |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8577 | p-koriongonadotropiini,ihmisen |  |  | 568 | 415 | 62% | name | 100 |  | AF[0,1] | N[165] |  |  |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8578 | p-koriongonadotropiini,totaali | iu/l | iu/l | 183 | 91 | 31% | name+unit+values | 0 | [3.3, 5.9, 16, 62.2, 233.7, 633.9, 1649, 6150, 31050] |  | A[153] |  |  |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8579 | p-koriongonadotropiini,totaali |  |  | 408 | 263 | 69% | name | 100 |  |  |  | BELOW 65% |  |  | Plasma |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8580 | s-hcg | iu/l | iu/l | 2282 | 1179 | 9% | name+unit+values | 0 | [2, 4, 11.1, 40.8, 137, 385, 942, 3009, 13610] | AF[0,5] AM[0,1] | N[168];A[733];H[485] |  | S -Koriongonadotropiini |  | Serum |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8581 | s-hcg | u/l | u/l | 6048 | 2835 | 24% | name+unit+values | 0.08 | [6, 20.6, 67, 173, 360, 659, 1450, 4172, 16210] | AF[,5] | N[72];A[305];H[967] |  | S -Koriongonadotropiini |  | Serum |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8582 | s-hcg |  |  | 17084 | 9468 | 67% | name+values | 96.34 | [8.2, 18.4, 41, 113, 308.3, 899, 3196, 10000, 38880] | AF[0,5] AM[0,1] MF[,5] MM[0,1] | N[2809];A[204];H[11] | ABOVE <1%, BELOW 89% | S -Koriongonadotropiini |  | Serum |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8583 | s-hcg-b |  |  | 134 | 99 | 70% | name | 85.82 |  | AF[,5] | N[26];A[19] | BELOW 82% | S -Koriongonadotropiini-B-alayksikkö |  | Serum |  | Choriogonadotropin.beta subunit [Units/volume] in Serum or Plasma |
| 8584 | s-hcg-b-v | pmol/l | pmol/l | 1175 | 464 | 5% | name+unit+values | 1.45 | [1.1, 1.4, 1.9, 3, 5.5, 18, 51.6, 138, 1485] | AF[,2] AM[,2] | N[245];A[392];H[273] |  | S -Koriongonadotropiini-B-alayksikkö, vapaa |  | Serum | Free or unconjugated | Choriogonadotropin.beta subunit free [Moles/volume] in Serum or Plasma |
| 8585 | s-hcg-b-v | ug/l | ug/l | 18797 | 11787 | 84% | name+unit+values | 0 | [22, 30.4, 38, 45, 53.82, 63.4, 75.84, 93, 123.8] | AF[0,2] AM[0,2] | N[443];A[10] |  | S -Koriongonadotropiini-B-alayksikkö, vapaa |  | Serum | Free or unconjugated | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 8586 | s-hcg-b-v |  |  | 2338 | 655 | 10% | name | 100 |  | AF[,2] AM[,2] | N[674] | BELOW 92% | S -Koriongonadotropiini-B-alayksikkö, vapaa |  | Serum | Free or unconjugated | Choriogonadotropin.beta subunit free [Moles/volume] in Serum or Plasma |
| 8587 | s-hcg-o |  |  | 11307 | 7397 | 100% | name | 100 |  |  | N[1243];A[173] | POS 5%, NEG 72%, BELOW <1% | S -Koriongonadotropiini (kval) |  | Serum | Qualitative test (also semi-quantitative) | Choriogonadotropin [Presence] in Serum or Plasma |
| 8588 | s-hcg-tot | u/l | u/l | 131 | 79 | 30% | name+unit+values | 0 | [2.3, 3.2, 4.6, 13.9, 41.9, 333, 851, 3970, 7550] |  | A[90] |  | S -Koriongonadotropiini, totaali |  | Serum |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8589 | s-hcg-tot |  |  | 235 | 171 | 55% | name | 100 |  |  |  | BELOW 91% | S -Koriongonadotropiini, totaali |  | Serum |  | Choriogonadotropin [Units/volume] in Serum or Plasma |
| 8590 | s-koriongonadotropiini,vapaa-b-ketju | ug/l | ug/l | 183 | 168 | 100% | name+unit+values | 0 | [25.04, 30.97, 37.29, 46.79, 58.45, 68.74, 84.87, 102.6, 134.4] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 8591 | s-koriongonadotropiini-b-alayksikkö,ihm.vap | ug/l | ug/l | 457 | 449 | 90% | name+unit+values | 0 | [22.2, 29.9, 35.7, 43.2, 51.2, 60.7, 68.7, 84.8, 113.8] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 8592 | s-koriongonadotropiini-b-alayksikkö,ihm.vap. | ug/l | ug/l | 194 | 186 | 97% | name+unit+values | 0 | [20, 28.8, 37.1, 46.2, 52.6, 59.2, 69.5, 85.3, 115.8] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 8593 | s-koriongonadotropiini-b-alayksikkö,ihmisen,vapaa | ug/l | ug/l | 630 | 565 | 96% | name+unit+values | 0 | [21, 28, 35, 42, 51, 62, 73, 92, 121] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 8594 | s-koriongonadotropiini-b-alayksikkö,ihmisen,vapaa(kasvainmerkkiaine) | ug/l | ug/l | 172 | 161 | 100% | name+unit+values | 0 | [24, 30, 41, 46, 54, 62, 76, 103, 129] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 8595 | s-koriongonadotropiini-b-alayksikkö,vapaa | ug/l | ug/l | 170 | 162 | 100% | name+unit+values | 0 | [22.1, 34.4, 41, 48.17, 55.6, 66.19, 82.2, 95.3, 123.5] |  | N[85] |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 8596 | s-koriongonadotropiini-b-alayksikkö,vapaa,1.trimesterinseula | ug/l | ug/l | 122 | 114 | 100% | name+unit+values | 0 | [25.7, 31, 35.2, 41.7, 50.8, 63, 74.9, 96.6, 126.3] |  | N[9] |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 8597 | s-koriongonadotropiini-b-alayksikkö,vapaa1.trimesterinseula | ug/l | ug/l | 593 | 563 | 100% | name+unit+values | 0 | [21.6, 29.7, 36.8, 43.6, 51.3, 59, 69.8, 89.8, 119.5] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Mass/volume] in Serum or Plasma |
| 8598 | s-koriongonadotropiini-b-alayksikkö,vapaaxmom,down-seulassa | mom | mom | 526 | 503 | 100% | name+unit+values | 0 | [0.45, 0.56, 0.69, 0.81, 0.97, 1.11, 1.3, 1.53, 2.03] |  |  |  |  |  | Serum |  | Choriogonadotropin.beta subunit free [Multiple of the median] in Serum or Plasma |
| 8599 | u-hcg |  |  | 246 | 217 | 68% | name | 100 |  |  | N[42] | NEG 31%, BELOW 54% | U -Koriongonadotropiini |  | Urine |  | Choriogonadotropin [Units/volume] in Urine |
| 8600 | u-hcg-o |  |  | 15372 | 11258 | 100% | name | 99.95 |  |  | N[2127];A[447] | POS 8%, NEG 83% | U -Koriongonadotropiini (kval) |  | Urine | Qualitative test (also semi-quantitative) | Choriogonadotropin [Presence] in Urine |
| 8601 | u-koriongonadotropiini,ihmisen(kval) |  |  | 172 | 163 | 100% | name | 100 |  |  | N[8] | POS 6%, NEG 90% |  |  | Urine |  | Choriogonadotropin [Presence] in Urine |

