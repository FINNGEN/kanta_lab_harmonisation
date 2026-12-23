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
Here is group 259.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3004269 | Kappa light chains [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 1.000 | 3,360 |
| 3034860 | Kappa light chains.free [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 705,000 |
| 3053209 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum | LOINC | TRUE | 1 | 1.000 | 651,890 |
| 3035082 | Kappa light chains [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 170,960 |
| 3002067 | Lambda light chains [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 1.000 | 3,060 |
| 3007778 | Kappa light chains/Lambda light chains [Mass Ratio] in Serum | LOINC | TRUE | 1 | 1.000 | 325,930 |
| 3006969 | Lambda light chains [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 27,060 |
| 1091281 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.986 | 0 |
| 1091621 | Kappa light chains.free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.986 | 0 |
| 3047169 | Lambda light chains.free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.983 | 745,680 |
| 3004640 | Lambda light chains [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.983 | 184,340 |
| 3019812 | Kappa light chains [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.983 | 189,920 |
| 3017831 | Lambda light chains [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.971 | 12,920 |
| 3004677 | Kappa light chains [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.971 | 13,080 |
| 21493215 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum by Nephelometry | LOINC | TRUE | 1 | 0.968 | 6,660 |
| 21493214 | Lambda light chains.free [Mass/volume] in Serum by Nephelometry | LOINC | TRUE | mg/L | 0.960 | 37,830 |
| 21493213 | Kappa light chains.free [Mass/volume] in Serum by Nephelometry | LOINC | TRUE | mg/L | 0.959 | 3,420 |
| 3036727 | Kappa light chains.free [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.959 | 5,020 |
| 3034597 | Kappa light chains.free [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.952 | 53,540 |
| 3017855 | Kappa light chains/Lambda light chains [Mass Ratio] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.950 | 111,330 |
| 3037010 | Lambda light chains.free [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.948 | 10,590 |
| 648652 | Kappa light chains [Measurement] in Urine | LOINC | FALSE |  | 0.942 | 0 |
| 3046475 | Kappa light chains.free [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.939 | 1,000 |
| 648002 | Kappa light chains [Measurement] in Serum | LOINC | FALSE |  | 0.937 | 0 |
| 3037043 | Lambda light chains.free [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.937 | 76,090 |
| 3031501 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Urine | LOINC | TRUE |  | 0.932 | 32,790 |
| 3040323 | Lambda light chains.free [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.931 | 0 |
| 646723 | Lambda light chains [Measurement] in Urine | LOINC | FALSE |  | 0.930 | 0 |
| 37160008 | Kappa light chain/lambda light chain mass concentration ratio in serum | SNOMED | TRUE |  | 0.930 | 0 |
| 3032480 | Kappa light chains/Lambda light chains [Mass Ratio] in 24 hour Urine | LOINC | TRUE | 1 | 0.921 | 0 |
| 3032461 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in 24 hour Urine | LOINC | TRUE |  | 0.920 | 3,390 |
| 3048227 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.919 | 0 |
| 3047175 | Kappa light chains/Lambda light chains [Mass Ratio] in Urine | LOINC | TRUE | 1 | 0.919 | 26,160 |
| 646666 | Lambda light chains [Measurement] in Serum | LOINC | FALSE |  | 0.918 | 0 |
| 37172908 | Kappa free light chains mass concentration in serum | SNOMED | TRUE |  | 0.915 | 0 |
| 3048569 | Kappa light chains.free [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.910 | 0 |
| 40760888 | Immunoglobulin light chains.free panel - Serum | LOINC | TRUE |  | 0.907 | 39,850 |
| 3053300 | Lambda light chains.free [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.906 | 0 |
| 3028829 | Immunoglobulin light chains panel - 24 hour Urine | LOINC | TRUE |  | 0.906 | 0 |
| 37172759 | Kappa free light chains mass concentration in urine | SNOMED | TRUE |  | 0.905 | 0 |
| 647948 | Kappa light chains.free [Measurement] in Urine | LOINC | FALSE |  | 0.903 | 0 |
| 3049500 | Kappa light chains/Lambda light chains [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.901 | 0 |
| 3050117 | Kappa light chains [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.901 | 0 |
| 3053022 | Lambda light chains [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.901 | 0 |
| 3045582 | Kappa light chains [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.900 | 0 |
| 37172937 | Free kappa/lambda light chain ratio in serum | SNOMED | TRUE |  | 0.899 | 0 |
| 3042702 | Immunoglobulin light chains [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.892 | 0 |
| 3047220 | Lambda light chains [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.886 | 0 |
| 37173136 | Lambda free light chains mass concentration in urine | SNOMED | TRUE |  | 0.885 | 0 |
| 645975 | Lambda light chains.free [Measurement] in Urine | LOINC | FALSE |  | 0.883 | 0 |
| 3048864 | Kappa light chains.free/Albumin in Serum and CSF | LOINC | TRUE | 1 | 0.883 | 0 |
| 1091698 | Immunoglobulin light chains.free panel - Serum or Plasma | LOINC | TRUE |  | 0.879 | 0 |
| 37172973 | Lambda free light chains mass concentration in serum | SNOMED | TRUE |  | 0.878 | 0 |
| 4136733 | Kappa/lambda light chain ratio | SNOMED | TRUE |  | 0.874 | 1,957,740 |
| 21493862 | Immunoglobulin light chains.free panel - Serum by Nephelometry | LOINC | TRUE |  | 0.863 | 0 |
| 37173033 | Kappa/Lambda free light chain ratio in serum | SNOMED | TRUE |  | 0.857 | 0 |
| 3045091 | Immunoglobulin light chains panel - Urine | LOINC | TRUE |  | 0.856 | 0 |
| 3047350 | Kappa light chains.free [Presence] in Serum by Immunofixation | LOINC | TRUE |  | 0.848 | 0 |
| 36031555 | Immunoglobulin light chains.free panel - Urine | LOINC | TRUE |  | 0.837 | 0 |
| 36304086 | Kappa light chains [Presence] in 24 hour Urine by Immunofixation | LOINC | TRUE |  | 0.829 | 0 |
| 3017024 | Kappa light chains [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.816 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11136 | du-iglc |  |  | 752 | 295 | 100% | name | 100 |  |  |  |  | dU-Immunoglobuliini, kevyet ketjut |  | 24-hour urine |  | Kappa and Lambda light chains panel - 24 hour Urine |
| 11137 | du-iglck | g | g | 149 | 101 | 6% | name+unit+values | 0 | [0.012, 0.018, 0.026, 0.039, 0.069, 0.12, 0.203, 0.326, 1.235] | AF[0,0.01] AM[0,0.01] | A[112];H[29] |  | dU-Immunoglobuliini, kevyet ketjut, Kappa |  | 24-hour urine |  | Kappa light chains [Mass/time] in 24 hour Urine |
| 11138 | du-iglck | mg | mg | 500 | 221 | 21% | name+unit+values | 0 | [17, 22, 29, 39, 52, 81, 182, 492, 1334] |  | N[27] |  | dU-Immunoglobuliini, kevyet ketjut, Kappa |  | 24-hour urine |  | Kappa light chains [Mass/time] in 24 hour Urine |
| 11139 | du-iglck |  |  | 1773 | 565 | 73% | name+values | 83.47 | [0.017, 0.025, 0.03, 0.04, 0.053, 0.079, 0.132, 0.258, 0.989] |  | N[16];A[617] | BELOW 39% | dU-Immunoglobuliini, kevyet ketjut, Kappa |  | 24-hour urine |  | Kappa light chains [Mass/time] in 24 hour Urine |
| 11140 | du-iglcl | g | g | 116 | 80 | 5% | name+unit+values | 0 | [0.007, 0.013, 0.02, 0.036, 0.049, 0.076, 0.113, 0.25, 0.829] | AF[0,0] AM[0,0] | A[81];H[27] |  | dU-Immunoglobuliini, kevyet ketjut, Lambda |  | 24-hour urine |  | Lambda light chains [Mass/time] in 24 hour Urine |
| 11141 | du-iglcl | mg | mg | 375 | 139 | 16% | name+unit+values | 0 | [10, 15, 22, 36, 69, 136, 294, 673, 1232] |  | N[13] |  | dU-Immunoglobuliini, kevyet ketjut, Lambda |  | 24-hour urine |  | Lambda light chains [Mass/time] in 24 hour Urine |
| 11142 | du-iglcl |  |  | 1921 | 649 | 80% | name+values | 90.63 | [0.009, 0.014, 0.021, 0.028, 0.036, 0.051, 0.067, 0.107, 0.484] |  | N[28];A[645] | BELOW 48% | dU-Immunoglobuliini, kevyet ketjut, Lambda |  | 24-hour urine |  | Lambda light chains [Mass/time] in 24 hour Urine |
| 11143 | immunoglobuliini,kevyetketjut,kappa-lambda-suhde,osatutk. |  |  | 204 | 54 | 100% | name | 1.96 |  |  | A[8];H[93] |  |  |  |  |  | Kappa light chains/Lambda light chains [Mass Ratio] |
| 11144 | immunoglobuliini,kevyetketjut,vapaat,seerumi |  |  | 229 | 102 | 100% | name | 100 |  |  |  |  |  |  |  |  | Kappa and Lambda light chains.free panel - Serum |
| 11145 | immunoglobuliini,kevyetketjut,vapaat,seerumista |  |  | 981 | 286 | 100% | name | 100 |  |  |  |  |  |  |  |  | Kappa and Lambda light chains.free panel - Serum |
| 11146 | li-iglck-i |  |  | 122 | 118 | 100% | name | 61.48 |  |  |  |  | Li-Immunoglobuliini, kevytketjut, Kappa-indeksi |  | Cerebrospinal fluid |  | Kappa light chains.free index [Ratio] in Cerebral spinal fluid and Serum |
| 11147 | s-iglc-v |  |  | 33523 | 9790 | 100% | name | 99.9 |  |  | N[111] |  | S -Immunoglobuliini, kevytketjut, vapaat |  | Serum | Free or unconjugated | Kappa and Lambda light chains.free panel - Serum |
| 11148 | s-iglck-v | mg/l | mg/l | 52345 | 15736 | 98% | name+unit+values | 0 | [8, 12.3, 16.6, 21.4, 27.5, 36.1, 50.7, 80.3, 172] | AF[6.9,25.6] AM[6.9,25.6] | N[6745];A[22591];L[1128];H[9072] |  | S -Immunoglobuliini, kevytketjut, Kappa, vapaat |  | Serum | Free or unconjugated | Kappa light chains.free [Mass/volume] in Serum |
| 11149 | s-iglck-v |  |  | 1011 | 294 | 2% | name | 100 |  | AF[6.7,22] AM[6.9,25.6] | N[10];A[633];L[126] | BELOW 52% | S -Immunoglobuliini, kevytketjut, Kappa, vapaat |  | Serum | Free or unconjugated | Kappa light chains.free [Mass/volume] in Serum |
| 11150 | s-iglcl-v | mg/l | mg/l | 51893 | 15708 | 97% | name+unit+values | 0 | [6.1, 9.3, 12.3, 15.5, 19.3, 24.4, 32.4, 48.9, 117] | AF[8.6,26.5] AM[8.6,26.5] | N[8183];A[18379];L[2349];H[6233] |  | S -Immunoglobuliini, kevytketjut, Lambda, vapaat |  | Serum | Free or unconjugated | Lambda light chains.free [Mass/volume] in Serum |
| 11151 | s-iglcl-v |  |  | 1332 | 351 | 3% | name | 100 |  | AF[8.6,26.5] AM[8.6,26.5] | N[7];A[846];L[180] | BELOW 61% | S -Immunoglobuliini, kevytketjut, Lambda, vapaat |  | Serum | Free or unconjugated | Lambda light chains.free [Mass/volume] in Serum |
| 11152 | s-immunoglobuliini,kev.ketjut,vapaat,kappa | mg/l | mg/l | 319 | 174 | 91% | name+unit+values | 0 | [7.8, 11.7, 16.2, 20.1, 27.6, 36.3, 45.1, 58.3, 80.4] |  | A[196] |  |  |  | Serum |  | Kappa light chains.free [Mass/volume] in Serum |
| 11153 | s-immunoglobuliini,kev.ketjut,vapaat,lambda | mg/l | mg/l | 325 | 174 | 93% | name+unit+values | 0 | [5.8, 14.3, 20.2, 29.7, 36.6, 44.5, 62.9, 99.5, 433] |  | A[253] |  |  |  | Serum |  | Lambda light chains.free [Mass/volume] in Serum |
| 11154 | s-immunoglobuliini,kev.ketjutvap.kappa/lambda | ratio | ratio | 381 | 203 | 92% | name+unit+values | 0 | [0.04, 0.48, 0.66, 0.76, 0.87, 0.96, 1.06, 1.54, 6.24] |  | A[114];H[20] |  |  |  | Serum |  | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum |
| 11155 | s-immunoglobuliini,kevyetketjut,k | mg/l | mg/l | 124 | 50 | 100% | name+unit | 0 |  |  | H[86] |  |  |  | Serum |  | Kappa light chains [Mass/volume] in Serum |
| 11156 | s-immunoglobuliini,kevyetketjut,k/l |  |  | 124 | 50 | 100% | name | 0 |  |  | H[49] |  |  |  | Serum |  | Kappa light chains/Lambda light chains [Mass Ratio] in Serum |
| 11157 | s-immunoglobuliini,kevyetketjut,kappa-lambda-suhde |  |  | 1164 | 356 | 100% | name+values | 66.15 | [0.42, 0.81, 0.97, 1.08, 1.2, 1.35, 1.67, 2.59, 6.39] |  | N[196];A[475];L[48];H[149] |  |  |  | Serum |  | Kappa light chains/Lambda light chains [Mass Ratio] in Serum |
| 11158 | s-immunoglobuliini,kevyetketjut,l | mg/l | mg/l | 124 | 50 | 100% | name+unit | 0 |  |  | L[14];H[51] |  |  |  | Serum |  | Lambda light chains [Mass/volume] in Serum |
| 11159 | s-immunoglobuliini,kevyetketjut,vapaat |  |  | 658 | 339 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Kappa and Lambda light chains.free panel - Serum |
| 11160 | s-immunoglobuliini,kevyetketjut,vapaat,kappa- | ratio | ratio | 292 | 54 | 100% | name+unit | 0 |  |  | A[194] |  |  |  | Serum |  | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum |
| 11161 | s-immunoglobuliini,kevyetketjut,vapaat,kappa-lambda-suhde | 1 | 1 | 4033 | 1434 | 98% | name+unit+values | 0 | [0.23, 0.65, 0.79, 0.9, 1.04, 1.2, 1.46, 2.25, 9.41] | AF[0.31,1.56] AM[0.31,1.56] | N[2143];A[1468];L[85];H[131] |  |  |  | Serum |  | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum |
| 11162 | s-immunoglobuliini,kevyetketjut,vapaat,seerumista |  |  | 137 | 118 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Kappa and Lambda light chains.free panel - Serum |
| 11163 | s-immunoglobuliini,kevytketjut,kappa,vapaat | mg/l | mg/l | 867 | 274 | 100% | name+unit+values | 0 | [5.4, 10.7, 15, 18.8, 23, 29.7, 39.8, 72.5, 120] |  | A[511] |  |  |  | Serum |  | Kappa light chains.free [Mass/volume] in Serum |
| 11164 | s-immunoglobuliini,kevytketjut,kappa-lambdasu |  |  | 872 | 273 | 100% | name+values | 1.26 | [0.25, 0.81, 1.02, 1.18, 1.35, 1.51, 1.75, 2.66, 9.74] |  | A[531] |  |  |  | Serum |  | Kappa light chains/Lambda light chains [Mass Ratio] in Serum |
| 11165 | s-immunoglobuliini,kevytketjut,lambda,vapaat | mg/l | mg/l | 869 | 275 | 100% | name+unit+values | 0 | [4.8, 7.3, 11.2, 15.7, 19.5, 22.8, 28.7, 40.3, 87.3] |  | A[487] |  |  |  | Serum |  | Lambda light chains.free [Mass/volume] in Serum |
| 11166 | s-immunoglobuliini,kevytketjut,vapaat |  |  | 2106 | 706 | 100% | name | 100 |  |  | N[8] |  |  |  | Serum |  | Kappa and Lambda light chains.free panel - Serum |
| 11167 | s-immunoglobuliinit,kevyetketjut,vapaat,seerumista |  |  | 145 | 47 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Kappa and Lambda light chains.free panel - Serum |
| 11168 | u-iglck |  |  | 130 | 107 | 62% | name | 80 |  |  |  | BELOW 68% | U-Immunoglobuliini, kevyet ketjut, Kappa |  | Urine |  | Kappa light chains [Mass/volume] in Urine |
| 11169 | u-iglcl |  |  | 106 | 85 | 53% | name | 100 |  |  |  | BELOW 89% | U-Immunoglobuliini, kevyet ketjut, Lambda |  | Urine |  | Lambda light chains [Mass/volume] in Urine |

