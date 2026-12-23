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
Here is group 86.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3024390 | 25-hydroxyvitamin D3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 14,300 |
| 3051659 | 25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 40771025 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 340,880 |
| 3009172 | Alanine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 36,790 |
| 3036152 | Amikacin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 28,680 |
| 3011391 | Calcitriol [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 423,790 |
| 3009035 | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 175,910 |
| 40764997 | Pyridoxal phosphate [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 28,890 |
| 3007430 | Valine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 30,650 |
| 44816932 | Pyridoxal [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.968 | 0 |
| 40765040 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.949 | 12,297,920 |
| 3000208 | Alpha tocopherol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.939 | 1,000 |
| 3013005 | Retinol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.938 | 13,370 |
| 42529188 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.937 | 0 |
| 3027163 | Valine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.937 | 0 |
| 44787085 | Pyridoxal phosphate [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.936 | 0 |
| 3008884 | Ascorbate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.934 | 1,050 |
| 3033504 | Pyridoxal phosphate [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.934 | 27,790 |
| 1469740 | 24,25-dihydroxyvitamin D3+24,25-dihydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.931 | 0 |
| 3014173 | Calcitriol [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.931 | 775,070 |
| 3028717 | Thiamine [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.928 | 107,930 |
| 3049536 | 25-hydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.927 | 446,260 |
| 3020149 | 25-hydroxyvitamin D3 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.924 | 36,451,450 |
| 3037123 | Amikacin [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.923 | 249,460 |
| 3006653 | Thiamine [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.922 | 261,650 |
| 3000593 | Cobalamin (Vitamin B12) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 25,971,160 |
| 40759747 | Amikacin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.920 | 0 |
| 3025348 | Alanine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.917 | 0 |
| 646074 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.915 | 0 |
| 36660461 | Valine [Moles/volume] in Serum or Plasma --post therapeutic diet | LOINC | TRUE | umol/L | 0.912 | 0 |
| 40760580 | Calcitriol [Moles/volume] in Serum or Plasma --pre dose calcium | LOINC | TRUE | pmol/L | 0.911 | 0 |
| 3008819 | Pyridoxal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.906 | 2,330 |
| 3042585 | Pyridoxine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.905 | 2,970 |
| 40763547 | Calcidiol+Calciferol [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 40760678 | 25-hydroxyvitamin D3 [Moles/volume] in Serum or Plasma --pre dose calcium | LOINC | TRUE | nmol/L | 0.900 | 0 |
| 3008977 | Amikacin [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.899 | 12,650 |
| 3010028 | Valine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.898 | 0 |
| 21494227 | Amikacin free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.898 | 0 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.896 | 252,300 |
| 3039550 | Methamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.895 | 26,740 |
| 40760581 | Calcitriol [Moles/volume] in Serum or Plasma --2 hours post dose calcium | LOINC | TRUE | pmol/L | 0.895 | 0 |
| 3051595 | Calciferol (Vit D2) [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.894 | 1,960 |
| 3019381 | Alanine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 0 |
| 3046609 | Cholecalciferol (Vit D3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.893 | 0 |
| 3051863 | Ascorbate [Moles/volume] in Serum or Plasma --post dose | LOINC | TRUE | umol/L | 0.892 | 0 |
| 40760585 | Calcitriol [Moles/volume] in Serum or Plasma --1 hour post dose calcium | LOINC | TRUE | pmol/L | 0.892 | 0 |
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 0.890 | 0 |
| 649454 | 25-hydroxyvitamin D3 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.890 | 0 |
| 3022338 | Retinol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.887 | 154,780 |
| 3049118 | Thiamine.free [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.887 | 12,430 |
| 3035423 | Riboflavin [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.885 | 12,960 |
| 3024865 | Alpha tocopherol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.885 | 107,400 |
| 36659751 | 24,25-dihydroxyvitamin D3+24,25-dihydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.885 | 0 |
| 40760583 | Calcitriol [Moles/volume] in Serum or Plasma --3 hours post dose calcium | LOINC | TRUE | pmol/L | 0.883 | 0 |
| 40760679 | 25-hydroxyvitamin D3 [Moles/volume] in Serum or Plasma --2 hours post dose calcium | LOINC | TRUE | nmol/L | 0.881 | 0 |
| 3028101 | Alanine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.881 | 1,990 |
| 3027476 | Ascorbate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.879 | 491,880 |
| 3005574 | Amikacin [Mass/volume] in Serum or Plasma --trough post extended interval dosing | LOINC | TRUE | mg/L | 0.879 | 0 |
| 3006398 | Tocopherols [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.878 | 11,050 |
| 3019258 | Amikacin [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.877 | 0 |
| 3035510 | Gentamicin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.876 | 148,440 |
| 40760681 | 25-hydroxyvitamin D3 [Moles/volume] in Serum or Plasma --1 hour post dose calcium | LOINC | TRUE | nmol/L | 0.874 | 0 |
| 3052507 | Netilmicin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.874 | 0 |
| 3007201 | Alanine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.873 | 0 |
| 40757507 | Cobalamin (Vitamin B12) [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.873 | 0 |
| 40762469 | Amikacin [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.873 | 0 |
| 3003570 | Valine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.872 | 0 |
| 40757481 | Ascorbate+Dehydroascorbate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.871 | 0 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.866 | 9,018,420 |
| 3007771 | Amphetamines [Presence] in Specimen | LOINC | TRUE |  | 0.866 | 51,190 |
| 3026328 | Valine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.864 | 0 |
| 647520 | Thiamine [Measurement] in Blood | LOINC | FALSE |  | 0.864 | 0 |
| 3024120 | Thiamine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.864 | 103,840 |
| 44787087 | Thiamine pyrophosphate [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.863 | 21,500 |
| 3015063 | Valine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.862 | 0 |
| 3001293 | Alanine [Moles/volume] in Vitreous fluid | LOINC | TRUE | umol/L | 0.857 | 0 |
| 3052614 | Alanine [Moles/volume] in DBS | LOINC | TRUE | umol/L | 0.857 | 0 |
| 3023669 | Thiamine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.856 | 92,560 |
| 37169868 | Alanine molar concentration in serum | SNOMED | TRUE |  | 0.856 | 0 |
| 37172204 | Valine molar concentration in serum | SNOMED | TRUE |  | 0.856 | 0 |
| 40762296 | Gamma tocopherol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.856 | 1,520 |
| 40759002 | Hydroxocobalamin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.854 | 0 |
| 40757509 | Cobalamin (Vitamin B12) [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.851 | 0 |
| 40763341 | Ascorbate [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.851 | 0 |
| 37160125 | Alanine molar concentration in plasma | SNOMED | TRUE |  | 0.850 | 0 |
| 3008862 | Alanine [Moles/volume] in Amniotic fluid | LOINC | TRUE | umol/L | 0.849 | 0 |
| 3008524 | Methamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.849 | 5,360 |
| 3013348 | Retinol [Mass/volume] in Serum or Plasma --3 hours post dose | LOINC | TRUE | mg/L | 0.847 | 0 |
| 3000930 | Valine [Moles/volume] in Vitreous fluid | LOINC | TRUE | umol/L | 0.847 | 0 |
| 37168949 | Valine molar concentration in plasma | SNOMED | TRUE |  | 0.846 | 0 |
| 3001088 | Ascorbate [Mass/volume] in Serum or Plasma --post dose | LOINC | TRUE | mg/L | 0.844 | 0 |
| 3013990 | Amphetamines [Presence] in Unknown substance | LOINC | TRUE |  | 0.843 | 0 |
| 3012235 | Retinol [Mass/volume] in Serum or Plasma --6 hours post dose | LOINC | TRUE | mg/L | 0.842 | 0 |
| 3002080 | Retinol [Mass/volume] in Serum or Plasma --pre 5000 units | LOINC | TRUE | mg/L | 0.842 | 0 |
| 3037701 | Pyridoxine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.840 | 217,850 |
| 3025198 | Riboflavin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.840 | 12,270 |
| 3027515 | Transcobalamin II [Moles/volume] in Serum | LOINC | TRUE | pmol/L | 0.839 | 0 |
| 44816947 | Pyridoxal phosphate [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.839 | 0 |
| 40757517 | Dehydroascorbate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.838 | 0 |
| 43055127 | Homocyst(e)ine [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | umol/L | 0.834 | 0 |
| 3011152 | Cobalamin (Vitamin B12) [Mass/volume] in Blood | LOINC | TRUE | ng/L | 0.833 | 96,780 |
| 37473909 | Pyridoxal 5 phosphate molar concentration in plasma | SNOMED | FALSE |  | 0.832 | 0 |
| 3022781 | Retinol Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.828 | 11,220 |
| 3023022 | Amphetaminil [Presence] in Urine | LOINC | TRUE |  | 0.824 | 0 |
| 3015850 | Thiamine [Presence] in Blood | LOINC | TRUE |  | 0.823 | 16,370 |
| 40757482 | Ascorbate+Dehydroascorbate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.823 | 0 |
| 3049793 | Tocopherols [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.821 | 3,200 |
| 3013120 | Amphetamines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.820 | 44,050 |
| 3021311 | Cobalt [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.820 | 0 |
| 3041440 | Amphetamine+Methamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.819 | 13,700 |
| 3034711 | Retinyl esters [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.818 | 0 |
| 3040922 | Methamphetamine [Presence] in Hair | LOINC | TRUE |  | 0.818 | 0 |
| 3016773 | Delta tocopherol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.817 | 0 |
| 3006352 | Retinol [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.817 | 10,560 |
| 1247087 | Thiamine in whole blood | SNOMED | TRUE |  | 0.817 | 0 |
| 3022648 | Aquacobalamin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.816 | 0 |
| 3005213 | Thiamine pyrophosphate [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.816 | 1,270 |
| 646487 | Riboflavin [Measurement] in Blood | LOINC | FALSE |  | 0.815 | 0 |
| 3017901 | Methamphetamine [Presence] in Meconium | LOINC | TRUE |  | 0.814 | 3,620 |
| 44816933 | Pyridoxal [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.814 | 0 |
| 3045782 | Ascorbate [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.810 | 0 |
| 3051447 | Retinyl palmitate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.810 | 62,880 |
| 37208943 | Pyridoxal phosphate substance concentration in blood | SNOMED | TRUE |  | 0.809 | 0 |
| 3016724 | Homocysteine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.809 | 1,050,440 |
| 43533748 | Riboflavin [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.807 | 0 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.807 | 634,720 |
| 3004278 | Retinol [Mass/volume] in Serum or Plasma --3 hours post 5000 units | LOINC | TRUE | mg/L | 0.801 | 0 |
| 3009303 | Riboflavin [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.801 | 0 |
| 3038163 | Amphetamines [Presence] in Meconium | LOINC | TRUE |  | 0.799 | 7,180 |
| 3014028 | Methamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.799 | 155,360 |
| 3017233 | Pyridoxine [Moles/volume] in Serum or Plasma --post 250 mg pyridoxine PO | LOINC | TRUE | nmol/L | 0.799 | 0 |
| 40766102 | Gamma tocopherol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.798 | 26,490 |
| 3026641 | Ascorbate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.798 | 0 |
| 40763810 | Methylenedioxyamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.797 | 2,340 |
| 3041060 | Methylenedioxymethamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.794 | 25,560 |
| 3005244 | Beta+gamma tocopherol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.793 | 51,260 |
| 3016700 | Pyridoxine [Moles/volume] in Serum or Plasma --pre 250 mg pyridoxine PO | LOINC | TRUE | nmol/L | 0.793 | 0 |
| 3042190 | Amphetamines [Presence] in Hair | LOINC | TRUE |  | 0.790 | 0 |
| 3012491 | Riboflavin [Presence] in Blood | LOINC | TRUE |  | 0.776 | 0 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.771 | 0 |
| 3048234 | Riboflavin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.770 | 22,930 |
| 3006096 | Cobalamin (Vitamin B12).unsaturated Binding Capacity [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.764 | 2,550 |
| 4308989 | Red cell vitamin B2 level | SNOMED | TRUE |  | 0.762 | 0 |
| 3035569 | Folate [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.747 | 903,400 |
| 37473924 | Vitamin B2 molar concentration in red blood cell | SNOMED | FALSE |  | 0.744 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3830 | amfetamiini |  |  | 127 | 74 | 100% | name | 100 |  |  | N[8] |  |  |  |  |  | Amphetamine [Presence] |
| 3831 | b12-vitamiini | pmol/l | pmol/l | 245 | 231 | 97% | name+unit+values | 0 | [278, 327, 385, 422, 460, 501, 574, 655, 812] | AF[145,570] AM[145,570] | N[169];A[76] |  |  |  |  |  | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma |
| 3832 | d-vitamiini-25-oh | nmol/l | nmol/l | 3477 | 2710 | 98% | name+unit+values | 0 | [49, 58, 65, 72, 79, 85, 93, 103, 119] | AF[50,] AM[50,] | N[467];A[394] |  |  |  |  |  | 25-hydroxyvitamin D [Moles/volume] in Serum or Plasma |
| 3833 | d-vitamiini-25-oh,d3-jad2-muodot | nmol/l | nmol/l | 219 | 200 | 100% | name+unit+values | 0 | [48, 56, 62, 69, 74, 79, 84, 90, 107] | AF[50,] | N[194];A[25] |  |  |  |  |  | 25-hydroxyvitamin D3+25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma |
| 3834 | d-vitamiini-25-oh,plasmasta | nmol/l | nmol/l | 694 | 485 | 100% | name+unit+values | 0 | [45, 53, 59, 65, 70, 76, 82, 92, 105] |  | N[592];A[102] |  |  |  |  |  | 25-hydroxyvitamin D [Moles/volume] in Serum or Plasma |
| 3835 | fb-b1-vit | nmol/l | nmol/l | 3260 | 2578 | 72% | name+unit+values | 0.06 | [94, 106, 115, 125, 132, 141, 150, 165, 186] | AF[60,230] AM[60,230] MF[60,230] MM[60,230] | N[764];A[118];L[9];H[26] |  | B1-vitamiini |  | Fasting blood; Foreign body / implant | Vitamin | Thiamine [Moles/volume] in Blood --fasting |
| 3836 | fb-b1-vit | ug/l | ug/l | 862 | 721 | 19% | name+unit+values | 0 | [44, 50, 54, 57, 59, 63, 67, 74, 82] | AF[28,85] AM[28,85] | N[221];A[52];H[10] |  | B1-vitamiini |  | Fasting blood; Foreign body / implant | Vitamin | Thiamine [Mass/volume] in Blood --fasting |
| 3837 | fb-b1-vit |  |  | 397 | 353 | 9% | name+values | 47.1 | [50, 65, 85, 101, 113, 129, 143, 155, 174] | AF[60,230] AM[60,230] | N[41];H[6] |  | B1-vitamiini |  | Fasting blood; Foreign body / implant | Vitamin | Thiamine [Moles/volume] in Blood --fasting |
| 3838 | fb-b1-vitamiini | nmol/l | nmol/l | 138 | 121 | 67% | name+unit+values | 0 | [99, 113, 122, 127, 134, 141, 148, 157, 176] | AF[60,230] | N[37] |  |  |  | Fasting blood; Foreign body / implant |  | Thiamine [Moles/volume] in Blood --fasting |
| 3839 | fb-b6-vit | nmol/l | nmol/l | 832 | 640 | 76% | name+unit+values | 0 | [66, 80, 91, 101, 112, 126, 144, 170, 233] | AF[35,110] AM[35,110] | N[9];A[258];H[76] |  |  | B6-vitamiini | Fasting blood; Foreign body / implant | Vitamin | Pyridoxal phosphate [Moles/volume] in Blood --fasting |
| 3840 | fb-b6-vit |  |  | 264 | 226 | 24% | name+values | 11.74 | [69, 83, 92, 106, 118, 135, 170, 207, 350] | AF[35,110] AM[35,110] | N[14];A[90];H[10] | ABOVE 5% |  | B6-vitamiini | Fasting blood; Foreign body / implant | Vitamin | Pyridoxal phosphate [Moles/volume] in Blood --fasting |
| 3841 | fb-b6-vitamiini | nmol/l | nmol/l | 155 | 125 | 90% | name+unit+values | 0 | [72, 83, 96, 106, 120, 127, 150, 195, 321] | AF[51,183] | N[102];A[29];H[9] |  |  |  | Fasting blood; Foreign body / implant |  | Pyridoxal phosphate [Moles/volume] in Blood --fasting |
| 3842 | fe-b2-vit | ug/l | ug/l | 144 | 127 | 100% | name+unit+values | 0 | [158, 169, 175, 182, 186, 199, 204, 213, 230] | AF[136,370] AM[136,370] |  |  | fE-B2-vitamiini |  | Fasting erythrocyte | Vitamin | Riboflavin [Mass/volume] in Red Blood Cells --fasting |
| 3843 | fp-a-vit | umol/l | umol/l | 548 | 272 | 91% | name+unit+values | 0 | [0.9, 1.2, 1.3, 1.5, 1.6, 1.8, 2, 2.2, 2.6] |  | N[23];A[92] |  | fP-A-vitamiini |  | Fasting plasma | Vitamin | Retinol [Moles/volume] in Serum or Plasma --fasting |
| 3844 | fp-b6-vit | nmol/l | nmol/l | 829 | 684 | 61% | name+unit+values | 0.72 | [28, 39, 50, 60, 77, 96, 130, 178, 347] | AF[20,120] AM[20,120] | N[223];A[135];L[13];H[117] |  | fP-B6-vitamiini |  | Fasting plasma | Vitamin | Pyridoxal phosphate [Moles/volume] in Serum or Plasma --fasting |
| 3845 | fp-b6-vit |  |  | 539 | 416 | 39% | name+values | 16.51 | [53, 73, 89, 100, 111, 128, 149, 195, 342] | AF[20,120] | N[281];A[91];L[27];H[64] | ABOVE 2%, BELOW 4% | fP-B6-vitamiini |  | Fasting plasma | Vitamin | Pyridoxal phosphate [Moles/volume] in Serum or Plasma --fasting |
| 3846 | fp-c-vit |  |  | 132 | 67 | 100% | name | 71.97 |  |  |  | BELOW 67% | fP-C-vitamiini |  | Fasting plasma | Vitamin | Ascorbate [Moles/volume] in Serum or Plasma --fasting |
| 3847 | fp-e-vit | umol/l | umol/l | 236 | 122 | 90% | name+unit+values | 0 | [16.8, 19.6, 20.7, 22.5, 23.6, 25.3, 27.9, 30.9, 35.6] |  | A[15] |  |  | E-Vitamiini | Fasting plasma | Vitamin | Alpha tocopherol [Moles/volume] in Serum or Plasma --fasting |
| 3848 | fs-a-vit | umol/l | umol/l | 4959 | 2424 | 96% | name+unit+values | 0.06 | [1, 1.2, 1.4, 1.6, 1.76, 1.9, 2.17, 2.4, 2.9] | AF[0.7,4.2] AM[0.7,4.2] | N[2142];A[342];L[49];H[112] |  | fS-A-vitamiini |  | Fasting serum | Vitamin | Retinol [Moles/volume] in Serum or Plasma --fasting |
| 3849 | fs-a-vit |  |  | 215 | 175 | 4% | name+values | 9.77 | [1, 1.3, 1.5, 1.6, 1.8, 2, 2, 2.3, 2.9] | AF[0.7,4.2] AM[0.7,4.2] | N[10];A[17] |  | fS-A-vitamiini |  | Fasting serum | Vitamin | Retinol [Moles/volume] in Serum or Plasma --fasting |
| 3850 | fs-b12-vit | pmol/l | pmol/l | 159 | 143 | 100% | name+unit+values | 0 | [219, 270, 317, 351, 378, 408, 477, 565, 684] |  | A[18] |  |  | B12-vitamiini; B-12-Vitamiini | Fasting serum | Vitamin | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma --fasting |
| 3851 | fs-e-vit | umol/l | umol/l | 4694 | 2299 | 98% | name+unit+values | 0.06 | [15, 19, 22, 24, 26, 28.79, 31, 34, 40] | AF[12,37] AM[12,37] | N[1561];A[884];L[39];H[367] |  | fS-E-Vitamiini |  | Fasting serum | Vitamin | Alpha tocopherol [Moles/volume] in Serum or Plasma --fasting |
| 3852 | fs-e-vit |  |  | 103 | 70 | 2% | name | 29.13 |  | AF[12,37] AM[12,37] | A[27] |  | fS-E-Vitamiini |  | Fasting serum | Vitamin | Alpha tocopherol [Moles/volume] in Serum or Plasma --fasting |
| 3853 | metamfetamiini |  |  | 116 | 53 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Methamphetamine [Presence] |
| 3854 | p-b-12-vitamiini | pmol/l | pmol/l | 594 | 561 | 100% | name+unit+values | 0 | [230, 277, 339, 381, 445, 516, 587, 697, 968] | AF[145,570] AM[145,570] | N[389];L[10];H[195] |  |  |  | Plasma |  | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma |
| 3855 | p-b12-vit | pmol/l | pmol/l | 46783 | 30755 | 98% | name+unit+values | 0 | [205, 256, 296, 337, 379, 428, 490, 577, 744] | AF[145,570] AM[145,570] MF[145,570] MM[145,570] | N[7319];A[8604];L[179];H[2197];HH[450] |  | P -B-12-Vitamiini |  | Plasma | Vitamin | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma |
| 3856 | p-b12-vit |  |  | 1135 | 1012 | 2% | name | 100 |  | AF[145,570] AM[145,570] | N[23];A[619];L[8];H[12];HH[25] | ABOVE 53%, BELOW 5% | P -B-12-Vitamiini |  | Plasma | Vitamin | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma |
| 3857 | p-d-25 | nmol/l | nmol/l | 110291 | 59484 | 99% | name+unit+values | 0 | [48, 58, 65, 72, 79, 86, 94, 105, 122] | AF[50,] AM[50,] MF[50,] MM[50,] | N[18855];A[9963];L[1018];H[1889] |  | P -D-vitamiini-25-OH |  | Plasma |  | 25-hydroxyvitamin D [Moles/volume] in Serum or Plasma |
| 3858 | p-d-25 |  |  | 1219 | 1140 | 1% | name | 100 |  | AF[50,12] AM[50,12] | N[24];A[85];H[8] | BELOW 9% | P -D-vitamiini-25-OH |  | Plasma |  | 25-hydroxyvitamin D [Moles/volume] in Serum or Plasma |
| 3859 | p-d-vitamiini-25-oh | nmol/l | nmol/l | 1647 | 1524 | 100% | name+unit+values | 0.06 | [51, 59, 66, 71, 77, 84, 91, 100, 114] | AF[50,] AM[50,] | N[1177];A[150] |  |  |  | Plasma |  | 25-hydroxyvitamin D [Moles/volume] in Serum or Plasma |
| 3860 | pt-v |  |  | 910 | 909 | 100% | name | 100 |  |  |  |  |  | Vanadiini | Patient | Free or unconjugated |  |
| 3861 | s-alaniini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.279, 0.309, 0.331, 0.345, 0.365, 0.387, 0.412, 0.454, 0.496] | AF[0.2,0.58] AM[0.2,0.58] | N[261] |  |  |  | Serum |  | Alanine [Moles/volume] in Serum or Plasma |
| 3862 | s-ami | mg/l | mg/l | 323 | 87 | 50% | name+unit+values | 0 | [1.3, 1.5, 1.7, 2.3, 2.9, 3.7, 5.6, 8, 14.8] |  | N[50] |  | S -Amikasiini |  | Serum |  | Amikacin [Mass/volume] in Serum or Plasma |
| 3863 | s-ami |  |  | 326 | 56 | 50% | name | 100 |  |  | N[49] |  | S -Amikasiini |  | Serum |  | Amikacin [Mass/volume] in Serum or Plasma |
| 3864 | s-b12-vit | pmol/l | pmol/l | 101930 | 59920 | 97% | name+unit+values | 0.07 | [231, 281, 322, 362, 406, 456, 520, 611, 782] | AF[145,570] AM[145,570] MF[140,652] MM[138,652] | N[19733];A[16489];AA[30];L[353];H[6530] |  | S -B12-vitamiini |  | Serum | Vitamin | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma |
| 3865 | s-b12-vit |  |  | 3375 | 2962 | 3% | name | 100 |  | AF[145,652] AM[145,652] | N[61];A[772];L[169];H[92] | ABOVE 23%, BELOW 8% | S -B12-vitamiini |  | Serum | Vitamin | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma |
| 3866 | s-b12-vitamiini | pmol/l | pmol/l | 1030 | 946 | 96% | name+unit+values | 0.39 | [231, 289, 329, 371, 424, 490, 565, 681, 862] | AF[180,700] AM[145,570] | N[115];A[291];H[20] |  |  |  | Serum |  | Cobalamin (Vitamin B12) [Moles/volume] in Serum or Plasma |
| 3867 | s-b6-vit | nmol/l | nmol/l | 623 | 550 | 95% | name+unit+values | 0 | [39, 61, 76, 88, 102, 119, 148, 202, 338] | AF[51,183] AM[51,183] | N[86];A[190];H[39] |  | S -B6-vitamiini |  | Serum | Vitamin | Pyridoxal phosphate [Moles/volume] in Serum or Plasma |
| 3868 | s-d-1,25 | pmol/l | pmol/l | 5788 | 4851 | 87% | name+unit+values | 0.03 | [55, 72, 86, 96, 107, 118, 130, 146, 170] | AF[48,190] AM[48,190] MF[48,190] MM[48,190] | N[1703];A[500];L[93];H[75] |  | S -D-vitamiini-1,25-OH |  | Serum |  | Calcitriol [Moles/volume] in Serum or Plasma |
| 3869 | s-d-1,25 |  |  | 846 | 751 | 13% | name+values | 14.3 | [54, 70, 82, 94, 103, 114, 125, 142, 168] | AF[48,190] AM[48,190] | N[46];A[106];L[15] | BELOW 3% | S -D-vitamiini-1,25-OH |  | Serum |  | Calcitriol [Moles/volume] in Serum or Plasma |
| 3870 | s-d-25 | nmol/l | nmol/l | 441144 | 183517 | 99% | name+unit+values | 0.01 | [47, 56, 63, 70, 76, 83, 90, 101, 117] | AF[50,] AM[50,] MF[50,] MM[50,] | N[156653];A[27932];L[32700];H[906] |  | S -D-vitamiini-25-OH |  | Serum |  | 25-hydroxyvitamin D [Moles/volume] in Serum or Plasma |
| 3871 | s-d-25 |  |  | 5601 | 4920 | 1% | name | 100 |  | AF[50,] AM[50,] MF[50,] MM[50,] | N[98];A[408];L[105] | ABOVE <1%, BELOW 4% | S -D-vitamiini-25-OH |  | Serum |  | 25-hydroxyvitamin D [Moles/volume] in Serum or Plasma |
| 3872 | s-d-vitamiini-25-oh | nmol/l | nmol/l | 10069 | 6741 | 99% | name+unit+values | 0.02 | [49, 59, 67, 73, 79, 85, 93, 103, 120] | AF[50,] AM[50,] MF[50,] MM[50,] | N[2204];A[897];L[159] |  |  |  | Serum |  | 25-hydroxyvitamin D [Moles/volume] in Serum or Plasma |
| 3873 | s-d-vitamiini-oh | nmol/l | nmol/l | 337 | 317 | 100% | name+unit+values | 0 | [43, 56, 64, 72, 78, 88, 94, 103, 126] |  | N[286];L[51] |  |  |  | Serum |  | 25-hydroxyvitamin D [Moles/volume] in Serum or Plasma |
| 3874 | s-d2-25 | nmol/l | nmol/l | 143 | 104 | 23% | name+unit+values | 0 | [10, 11, 12, 14, 16, 18, 21, 26, 34] |  | N[34] |  | S -D2-vitamiini-25-OH |  | Serum |  | 25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma |
| 3875 | s-d2-25 |  |  | 478 | 342 | 77% | name | 100 |  |  | N[136] | BELOW 77% | S -D2-vitamiini-25-OH |  | Serum |  | 25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma |
| 3876 | s-d3-25 | nmol/l | nmol/l | 2314 | 1510 | 93% | name+unit+values | 0 | [41, 52, 59, 66, 72, 78, 85, 93, 108] |  | N[494] |  | S -D3-vitamiini-25-OH |  | Serum |  | 25-hydroxyvitamin D3 [Moles/volume] in Serum or Plasma |
| 3877 | s-d3-25 |  |  | 184 | 167 | 7% | name+values | 53.26 | [44, 51, 58, 64, 70, 76, 85, 91, 101] | AF[20,100] AM[20,100] |  |  | S -D3-vitamiini-25-OH |  | Serum |  | 25-hydroxyvitamin D3 [Moles/volume] in Serum or Plasma |
| 3878 | s-valiini | mmol/l | mmol/l | 267 | 245 | 100% | name+unit+values | 0 | [0.189, 0.204, 0.214, 0.224, 0.233, 0.245, 0.254, 0.278, 0.31] | AF[0.13,0.31] AM[0.13,0.31] | N[245];H[22] |  |  |  | Serum |  | Valine [Moles/volume] in Serum or Plasma |

