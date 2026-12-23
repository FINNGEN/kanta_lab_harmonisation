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
Here is group 41.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3033942 | Copper [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 1.000 | 0 |
| 3001186 | Copper [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 10,320 |
| 3048863 | Creatine kinase.MB/Creatine kinase.total [Ratio] in Serum or Plasma | LOINC | TRUE | % | 1.000 | 91,670 |
| 3035715 | Granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 2,932,900 |
| 3042847 | Granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 1.000 | 4,810 |
| 3035933 | Granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 1,185,480 |
| 40763480 | Human metapneumovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 7,830 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3966146 | Soluble urokinase plasminogen activator receptor [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 0 |
| 36303326 | Yeast [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 1.000 | 15,520 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.983 | 0 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.964 | 48,290 |
| 3026738 | Copper [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.963 | 0 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.963 | 88,370 |
| 3965350 | Soluble urokinase plasminogen activator receptor [Mass/volume] in Plasma | LOINC | TRUE | ug/L | 0.962 | 0 |
| 36660011 | Hepatitis B virus surface Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.952 | 0 |
| 3052347 | Giardia lamblia+Cryptosporidium sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.950 | 0 |
| 1091434 | Yeast [Presence] in Urine sediment | LOINC | TRUE |  | 0.943 | 0 |
| 36660732 | Hepatitis B virus DNA panel - Serum or Plasma | LOINC | TRUE |  | 0.941 | 0 |
| 36660589 | Hepatitis B virus core Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.941 | 0 |
| 36660717 | Hepatitis B virus surface Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.939 | 0 |
| 36303746 | Microscopic observation [Identifier] in Bone marrow by Giemsa stain | LOINC | TRUE |  | 0.936 | 0 |
| 3006044 | Creatine kinase.total/Creatine kinase.MB [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.934 | 268,020 |
| 43054914 | Glucose tolerance 2 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.934 | 0 |
| 3039848 | Human metapneumovirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.934 | 5,330 |
| 3027126 | Copper [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.932 | 302,810 |
| 3030737 | Glucose tolerance 5 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.928 | 0 |
| 3009648 | Yeast [Presence] in Cervix by Wet preparation | LOINC | TRUE |  | 0.927 | 1,480 |
| 3023851 | Copper [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.924 | 15,780 |
| 40758442 | Yeast [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.924 | 7,100 |
| 3040167 | Schistocytes/1000 erythrocytes in Blood by Light microscopy | LOINC | TRUE | % | 0.924 | 0 |
| 3051042 | Giardia lamblia+Cryptosporidium parvum Ag [Presence] in Stool | LOINC | TRUE |  | 0.923 | 0 |
| 3030997 | Glucose tolerance 3 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.923 | 0 |
| 3014837 | Microscopic observation [Identifier] in Bone marrow by Wright Giemsa stain | LOINC | TRUE |  | 0.923 | 46,710 |
| 3016311 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.921 | 829,190 |
| 36660489 | Hepatitis B virus core IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.921 | 0 |
| 3006433 | Cryptosporidium sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.918 | 75,450 |
| 3029335 | Glucose tolerance 4 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.918 | 0 |
| 3011185 | Granulocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.916 | 19,828,660 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.913 | 0 |
| 3047178 | Yeast [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.912 | 93,320 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.912 | 0 |
| 44786800 | Granulocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.909 | 186,000 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.909 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3018562 | Neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.909 | 68,730 |
| 37021263 | Human metapneumovirus Ag [Presence] in Upper respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.908 | 0 |
| 3029596 | Glucose tolerance 6 hours panel - Serum or Plasma | LOINC | TRUE |  | 0.908 | 0 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.907 | 358,790 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.907 | 27,380 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 3004849 | Copper [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.906 | 3,370 |
| 3034531 | Granulocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.905 | 26,001,190 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.903 | 0 |
| 3025093 | Yeast [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.903 | 24,710 |
| 1002388 | Glucose tolerance and insulin sensitivity 2 hour panel - Serum or Plasma | LOINC | TRUE |  | 0.902 | 0 |
| 3051730 | Giardia lamblia+Cryptosporidium sp Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.901 | 4,190 |
| 3020030 | Yeast [Presence] in Urethra by Wet preparation | LOINC | TRUE |  | 0.901 | 0 |
| 21493421 | Microscopic observation [Identifier] in Bone marrow by Toluidine blue O stain | LOINC | TRUE |  | 0.901 | 0 |
| 3001019 | Free T4 and TSH panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 926,070 |
| 3038784 | Granulocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.899 | 5,830 |
| 37021514 | Human metapneumovirus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.898 | 0 |
| 3030862 | Granulocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.898 | 0 |
| 3031154 | Granulocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.897 | 40,790 |
| 36304954 | Microscopic observation [Identifier] in Bone marrow by Gram stain | LOINC | TRUE |  | 0.896 | 0 |
| 3044640 | Blood type and Crossmatch panel - Blood | LOINC | TRUE |  | 0.896 | 318,400 |
| 36031874 | Copper free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.894 | 0 |
| 36660125 | Hepatitis B virus surface Ag and Hepatitis B virus e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 3030872 | Granulocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.893 | 2,800 |
| 3030282 | Creatine kinase.total/Creatine kinase.MB [Enzymatic activity ratio] in Blood | LOINC | TRUE | 1 | 0.893 | 0 |
| 3034456 | Yeast [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.892 | 14,660 |
| 43055192 | Yeast [Presence] in Urine by Automated | LOINC | TRUE |  | 0.892 | 16,020 |
| 40771531 | Immature granulocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.890 | 1,560 |
| 21492888 | Glucose tolerance 2 hours gestational panel - Serum or Plasma | LOINC | TRUE |  | 0.890 | 0 |
| 3000919 | Neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.890 | 79,580 |
| 3051274 | Microscopic observation [Identifier] in Bone marrow by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.888 | 0 |
| 3053225 | Giardia lamblia+Cryptosporidium sp Ag [Presence] in Stool by Immunofluorescence | LOINC | TRUE |  | 0.888 | 5,600 |
| 3051339 | Copper [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.887 | 0 |
| 3030753 | Glucose tolerance 3 hours gestational panel - Serum or Plasma | LOINC | TRUE |  | 0.886 | 7,100 |
| 647359 | Yeast [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.886 | 0 |
| 40771542 | Immature granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.885 | 0 |
| 3011668 | Microscopic observation [Identifier] in Bone marrow by Myeloperoxidase stain | LOINC | TRUE |  | 0.885 | 2,850 |
| 36303378 | Microscopic observation [Identifier] in Bone marrow by Acid fast stain | LOINC | TRUE |  | 0.884 | 0 |
| 3034171 | Yeast [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.884 | 2,560,900 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.883 | 20,710 |
| 3045177 | Copper [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.882 | 0 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 36659896 | Hepatitis C virus Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.881 | 0 |
| 21493422 | Microscopic observation [Identifier] in Bone marrow by Oil red O stain | LOINC | TRUE |  | 0.880 | 0 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.880 | 0 |
| 3032768 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE |  | 0.879 | 0 |
| 3014008 | Giardia sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.879 | 64,840 |
| 37169314 | Copper molar concentration in 24 hr urine | SNOMED | TRUE |  | 0.879 | 0 |
| 3017732 | Neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 278,180,760 |
| 3019580 | Neutrophils/Leukocytes in Cerebral spinal fluid by Microscopy | LOINC | TRUE | % | 0.877 | 0 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 36305650 | Human metapneumovirus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.877 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 44786799 | Granulocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.875 | 2,320 |
| 3025909 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma by calculation | LOINC | TRUE | % | 0.875 | 2,001,260 |
| 3042194 | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.875 | 330,480 |
| 46236980 | Schistocytes/cells in Cord blood | LOINC | TRUE | % | 0.875 | 0 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.874 | 102,610 |
| 3035848 | Granulocytes/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.873 | 53,320 |
| 3051390 | Giardia lamblia+Cryptosporidium parvum Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.873 | 0 |
| 3030783 | Glucose tolerance gestational panel - Urine and Serum or Plasma | LOINC | TRUE |  | 0.872 | 0 |
| 3017900 | Segmented neutrophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.872 | 6,520 |
| 40770421 | Human metapneumovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.872 | 0 |
| 3031142 | Granulocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.870 | 6,450 |
| 3046989 | Yeast [#/area] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.870 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3005785 | Creatine kinase.MB [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.869 | 8,158,990 |
| 3000259 | Yeast [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.869 | 4,188,940 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3036468 | Granulocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.869 | 19,520 |
| 36304718 | Metabolic panel.dialysis patient - Serum or Plasma | LOINC | TRUE |  | 0.868 | 0 |
| 3023099 | Granulocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.867 | 28,640 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.866 | 0 |
| 3030345 | Segmented neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.866 | 0 |
| 37208942 | Schistocytes per thousand erythrocytes count in blood by light microscopy | SNOMED | TRUE |  | 0.866 | 0 |
| 3036523 | Granulocytes/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.865 | 0 |
| 37020480 | Glucose post glucagon stimulation panel - Serum or Plasma | LOINC | TRUE |  | 0.865 | 0 |
| 3013242 | Cryptosporidium sp Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.865 | 52,660 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.863 | 8,120 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 1175464 | Levothyroxine absorption panel - Serum or Plasma | LOINC | TRUE |  | 0.862 | 0 |
| 3015040 | Creatine kinase.BB/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.862 | 8,830 |
| 3049481 | Giardia lamblia+Cryptosporidium parvum Ag [Presence] in Stool by Immunofluorescence | LOINC | TRUE |  | 0.862 | 0 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 282,512,310 |
| 3004762 | Giardia lamblia Ag [Presence] in Stool | LOINC | TRUE |  | 0.861 | 75,500 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3009794 | Granulocytes [Presence] in Peritoneal fluid by Wright stain | LOINC | TRUE |  | 0.860 | 0 |
| 42868525 | Granulocytes/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.859 | 0 |
| 42868550 | Granulocytes/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.859 | 0 |
| 3026136 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation.2 stage | LOINC | TRUE | % | 0.859 | 1,060 |
| 43055320 | Granulocytes/Leukocytes [Pure number fraction] in Peritoneal fluid by Manual count | LOINC | TRUE |  | 0.857 | 0 |
| 21493420 | Microscopic observation [Identifier] in Bone marrow by Acetate esterase stain | LOINC | TRUE |  | 0.857 | 0 |
| 647029 | Human metapneumovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.857 | 0 |
| 3007458 | Neutrophils/Leukocytes in Cerebral spinal fluid by Manual count | LOINC | TRUE | % | 0.857 | 37,930 |
| 3007150 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.856 | 82,850 |
| 40770422 | Human metapneumovirus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.856 | 0 |
| 36305197 | Thyroglobulin and thyroperoxidase Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 43055301 | Granulocytes/Leukocytes [Pure number fraction] in Pleural fluid by Manual count | LOINC | TRUE |  | 0.855 | 0 |
| 1091752 | Human metapneumovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.855 | 0 |
| 3048718 | Copper [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.854 | 0 |
| 3029790 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.853 | 756,270 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.852 | 25,690 |
| 3026842 | Granulocytes [Presence] in Cerebral spinal fluid by Wright stain | LOINC | TRUE |  | 0.852 | 0 |
| 3017994 | Microscopic observation [Identifier] in Bone marrow by Butyrate esterase stain | LOINC | TRUE |  | 0.852 | 0 |
| 37020905 | Hepatitis B virus core Ab and surface and little e Ab and Ag panel - Serum or Plasma | LOINC | TRUE |  | 0.852 | 0 |
| 3008558 | Creatine kinase.MM/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.851 | 5,890 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.851 | 8,740 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.850 | 14,850 |
| 3037553 | Citrate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.850 | 0 |
| 3021311 | Cobalt [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.850 | 0 |
| 3036347 | Cobalt [Moles/time] in 24 hour Urine | LOINC | TRUE | nmol/(24.h) | 0.849 | 0 |
| 40757364 | Metabolic panel.small animal - Serum or Plasma | LOINC | TRUE |  | 0.849 | 0 |
| 3013877 | Granulocytes [Presence] in Pleural fluid by Wright stain | LOINC | TRUE |  | 0.849 | 0 |
| 40758441 | Yeast.pseudohyphae [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.849 | 0 |
| 37019734 | Chronic hepatitis differentiation between hepatitis B and C virus panel - Serum or Plasma | LOINC | TRUE |  | 0.849 | 0 |
| 3052074 | Coagulation factor VIII Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.849 | 2,770 |
| 3022035 | Basic metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.847 | 4,632,130 |
| 3026023 | Comprehensive metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.847 | 2,101,220 |
| 40760890 | Thyroglobulin and Thyroglobulin Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.846 | 45,150 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.846 | 0 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.845 | 13,580 |
| 1175900 | Thyroxine and Thyroxine.free panel - Serum or Plasma | LOINC | TRUE |  | 0.845 | 0 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.845 | 14,530 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 3005389 | Copper [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.844 | 0 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.842 | 0 |
| 3020830 | Yeast.budding [Presence] in Urine sediment | LOINC | TRUE |  | 0.841 | 1,482,050 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.841 | 3,280 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.841 | 14,770 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.840 | 375,926,800 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.840 | 0 |
| 3038899 | Granulocytes [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.840 | 0 |
| 42869455 | Granulocytes [#/volume] in Body fluid by Automated count | LOINC | TRUE | 10*9/L | 0.839 | 1,400 |
| 1176352 | Trichomonas vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.839 | 0 |
| 36031387 | Copper free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.839 | 2,360 |
| 3024402 | Coagulation factor VII+Acarboxy Ag activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.839 | 0 |
| 3044630 | ABO and Rh group panel - Blood | LOINC | TRUE |  | 0.838 | 519,720 |
| 648684 | Copper [Measurement] in Urine | LOINC | FALSE |  | 0.837 | 0 |
| 1469950 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Bovine factor X substrate + Chromogenic | LOINC | TRUE | % | 0.837 | 0 |
| 3661627 | Serum metabolic panel | SNOMED | TRUE |  | 0.837 | 0 |
| 3041885 | Yeast [Presence] in Stool | LOINC | TRUE |  | 0.836 | 0 |
| 3040168 | Immature granulocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.836 | 22,683,030 |
| 40757363 | Metabolic panel.large animal - Serum or Plasma | LOINC | TRUE |  | 0.835 | 0 |
| 3032363 | Basophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.834 | 65,470 |
| 3006109 | Coagulation factor IX activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.833 | 44,230 |
| 3036035 | von Willebrand factor (vWf) Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.832 | 49,160 |
| 3020829 | Basophils/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.831 | 88,090 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.830 | 0 |
| 37173957 | Granulocytes percent in blood | SNOMED | TRUE |  | 0.830 | 0 |
| 3002348 | Coagulation factor XII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.830 | 6,310 |
| 1091859 | Yeast [Presence] in Urine by Computer assisted method | LOINC | TRUE |  | 0.829 | 0 |
| 37208986 | Schistocyte count in blood by light microscopy | SNOMED | TRUE |  | 0.829 | 0 |
| 3006343 | Basic metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.829 | 20,170 |
| 3007452 | Citrate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.829 | 0 |
| 3008956 | Granulocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.828 | 0 |
| 3030905 | Polymorphonuclear cells [#/volume] in Blood | LOINC | FALSE |  | 0.827 | 474,580 |
| 1176136 | Gardnerella vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.826 | 0 |
| 3966389 | Mitochondrial metabolites panel - Serum or Plasma | LOINC | TRUE |  | 0.826 | 0 |
| 3045783 | Sodium and Potassium panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.826 | 0 |
| 3041899 | Schistocytes [Presence] in Blood by Automated count | LOINC | TRUE |  | 0.824 | 194,330 |
| 46235442 | Granulocytes [#] in Peritoneal fluid by Manual count | LOINC | TRUE | 1 | 0.823 | 0 |
| 40770918 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.823 | 6,870 |
| 37174018 | von Willebrand factor arbitrary concentration in plasma | SNOMED | TRUE |  | 0.823 | 0 |
| 37394397 | von Willebrand factor level | SNOMED | TRUE |  | 0.822 | 1,660 |
| 3050479 | Immature granulocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.821 | 33,833,080 |
| 3042263 | Yeast identified in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.821 | 0 |
| 3003683 | Granulocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.821 | 0 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.820 | 0 |
| 3039936 | Copper/Creatinine [Molar ratio] in 24 hour Urine | LOINC | TRUE | /10*6 | 0.820 | 0 |
| 46234782 | Granulocytes [#] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 1 | 0.820 | 0 |
| 1092217 | Leukocytes [#/area] in Urine sediment | LOINC | TRUE | /[HPF] | 0.818 | 0 |
| 3006425 | Neisseria gonorrhoeae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.818 | 0 |
| 37208985 | Schistocyte count in blood by automated count | SNOMED | TRUE |  | 0.818 | 0 |
| 1091726 | Schistocytes [Presence] in Blood | LOINC | TRUE |  | 0.817 | 0 |
| 3044343 | Cobalt [Moles/volume] in 24 hour Urine | LOINC | TRUE | nmol/L | 0.816 | 0 |
| 3004916 | Granulocytes/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.816 | 0 |
| 3025200 | Comprehensive metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 159,590 |
| 3028208 | Granulocytes/Leukocytes in Vaginal fluid | LOINC | TRUE | % | 0.814 | 0 |
| 46235443 | Granulocytes [#] in Pleural fluid by Manual count | LOINC | TRUE | 1 | 0.814 | 0 |
| 21492987 | Influenza virus A and B Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.814 | 1,550 |
| 44816700 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay --immediately after 1:1 addition of normal plasma | LOINC | TRUE | % | 0.812 | 0 |
| 3030571 | Basophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.812 | 57,750 |
| 37172209 | Factor Vlll/vWF (von Willebrand factor) ratio in plasma | SNOMED | TRUE |  | 0.812 | 0 |
| 44816701 | von Willebrand factor (vWf).activity actual/normal in Control Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.810 | 0 |
| 3020321 | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.808 | 216,800 |
| 3002754 | Copper [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | ug/L | 0.808 | 1,420 |
| 40758528 | Diabetes tracking panel | LOINC | TRUE |  | 0.808 | 6,700 |
| 3033741 | Yeast.hyphae [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.807 | 19,140 |
| 3044023 | Electrolytes 1998 and Venous pH panel - Serum or Plasma + Blood venous | LOINC | TRUE |  | 0.806 | 0 |
| 4296480 | Copper measurement, urine | SNOMED | TRUE |  | 0.806 | 0 |
| 3028506 | Copper [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.805 | 10,190 |
| 37173020 | von Willebrand factor antigen arbitrary concentration in plasma | SNOMED | TRUE |  | 0.805 | 0 |
| 3033104 | Yeast.pseudohyphae [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.803 | 3,770 |
| 3019880 | Schistocytes [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.802 | 1,911,260 |
| 3041432 | Yeast [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.800 | 0 |
| 21494382 | Copper intake 24 hour Measured | LOINC | TRUE |  | 0.798 | 0 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.795 | 0 |
| 3051014 | Leukocytes [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.795 | 1,429,420 |
| 44816685 | Influenza virus B Victoria and Yamagata lineage RNA panel - Specimen | LOINC | TRUE |  | 0.795 | 0 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 0.793 | 0 |
| 44806757 | Blood grouping and crossmatch | SNOMED | TRUE |  | 0.793 | 0 |
| 37392231 | von Willebrand factor activity | SNOMED | TRUE |  | 0.793 | 0 |
| 36304096 | Influenza virus types A and B panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.792 | 0 |
| 3003823 | Parathyrin.intact and Calcium panel - Serum or Plasma | LOINC | TRUE |  | 0.792 | 23,980 |
| 37174131 | von Willebrand factor collagen binding activity arbitrary concentration in plasma | SNOMED | TRUE |  | 0.792 | 0 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.792 | 3,940 |
| 37020181 | Influenza virus types A and B panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.790 | 0 |
| 3035583 | Leukocytes [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.788 | 76,162,200 |
| 4064918 | Diabetes mellitus screening | SNOMED | TRUE |  | 0.787 | 5,901,020 |
| 3027995 | Electrolytes 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.786 | 23,910 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.786 | 0 |
| 3005176 | Neutrophils [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.785 | 0 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.784 | 0 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.781 | 0 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.780 | 0 |
| 4220804 | Citrate measurement | SNOMED | TRUE |  | 0.779 | 521,080 |
| 1002448 | ABO and Rh group panel - Blood from Blood product unit | LOINC | TRUE |  | 0.778 | 0 |
| 3043507 | Leukocytes [#/area] in Urine sediment by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.777 | 29,270 |
| 1091831 | Leukocytes [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.777 | 0 |
| 3040554 | Leukocytes [#/area] in Urethra by Wet preparation | LOINC | TRUE | /[HPF] | 0.775 | 0 |
| 1001606 | ABO and Rh group post transfusion reaction panel - Blood | LOINC | TRUE |  | 0.773 | 0 |
| 3041230 | Basic metabolic panel - Blood | LOINC | TRUE |  | 0.772 | 938,260 |
| 3041765 | Neutrophils [Presence] in Urine by Light microscopy | LOINC | TRUE |  | 0.770 | 2,250 |
| 3031108 | Parainfluenza virus Ag panel - Specimen by Immunofluorescence | LOINC | TRUE |  | 0.769 | 0 |
| 43054946 | Parathyrin.intact intraoperative panel - Serum or Plasma | LOINC | TRUE |  | 0.764 | 13,940 |
| 40757376 | Respiratory virus Ag [Identifier] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.761 | 0 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.760 | 15,420 |
| 1001763 | ABO and Rh group panel - Cord blood | LOINC | TRUE |  | 0.760 | 0 |
| 3039047 | Heavy metals panel - Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 40763620 | Respiratory pathogens DNA and RNA 12b panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.758 | 3,990 |
| 3029826 | Respiratory pathogens DNA and RNA 12a panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.757 | 40,080 |
| 646557 | Potassium [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.756 | 0 |
| 648794 | Citrate [Measurement] in Urine | LOINC | FALSE |  | 0.756 | 0 |
| 44787051 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA panel - Specimen | LOINC | TRUE |  | 0.755 | 0 |
| 46235394 | Respiratory pathogens RNA 8 panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.754 | 0 |
| 3002514 | Citrate [Presence] in Urine | LOINC | TRUE |  | 0.754 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.752 | 1,655,540 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.746 | 0 |
| 3000288 | Sodium/Potassium [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.746 | 0 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.745 | 0 |
| 3033554 | Citrate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.744 | 5,680 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.741 | 655,680 |
| 1002100 | ABO and Rh group post hematopoietic stem cell transplant panel - Blood | LOINC | TRUE |  | 0.738 | 0 |
| 44816654 | Soluble fms-like tyrosine kinase-1 [Mass/volume] in Serum | LOINC | TRUE | ng/L | 0.738 | 0 |
| 1002387 | ABO and Rh group during infancy panel - Blood | LOINC | TRUE |  | 0.732 | 0 |
| 4242700 | Pulmonary ventilation perfusion study | SNOMED | TRUE |  | 0.732 | 23,980 |
| 3015029 | Plasminogen activator urokinase type [Units/volume] in Urine | LOINC | TRUE | 10*3.[arb'U]/L | 0.732 | 0 |
| 3036931 | Citrate [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.730 | 24,320 |
| 3015002 | Electrolytes 3 panel - Urine | LOINC | TRUE |  | 0.729 | 237,680 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.729 | 5,934,010 |
| 3013885 | Electrolytes 3 panel - Body fluid | LOINC | TRUE |  | 0.729 | 0 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.727 | 136,230 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.726 | 0 |
| 1091078 | Diabetes mellitus type 1 autoimmune panel - Serum or Plasma | LOINC | TRUE |  | 0.725 | 0 |
| 3000644 | Citrate [Mass/volume] in Semen | LOINC | TRUE | mg/L | 0.725 | 0 |
| 40760455 | Citrate [Mass/volume] in 12 hour Urine | LOINC | TRUE | mg/L | 0.723 | 0 |
| 1001526 | Blood group antigens panel - Red Blood Cells | LOINC | TRUE |  | 0.723 | 0 |
| 40760456 | Citrate [Mass/volume] in 2 hour Urine | LOINC | TRUE | mg/L | 0.723 | 0 |
| 3009101 | Plasminogen activator urokinase type [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.720 | 0 |
| 4313711 | Ventilation-perfusion ratio | SNOMED | TRUE |  | 0.719 | 0 |
| 4238806 | Distribution of ventilation:perfusion | SNOMED | TRUE |  | 0.715 | 0 |
| 3044649 | Blood type and Indirect antibody screen panel - Blood | LOINC | TRUE |  | 0.713 | 591,100 |
| 3039114 | Acanthocytes/1000 erythrocytes in Blood by Light microscopy | LOINC | TRUE | % | 0.711 | 4,310 |
| 1616827 | Angiopoietin receptor 2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.707 | 0 |
| 46235736 | Interleukin 2 Receptor Soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.707 | 9,460 |
| 46235449 | Electrolytes 3 panel - 24 hour Urine | LOINC | TRUE |  | 0.704 | 0 |
| 3661905 | Comprehensive metabolic panel | SNOMED | TRUE |  | 0.703 | 204,470,460 |
| 1259914 | Soluble triggering receptor expressed on myeloid cells-1 [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.699 | 0 |
| 36031680 | Human epididymis protein 4 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.698 | 0 |
| 46235360 | Tumor necrosis factor receptor superfamily member 1A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.695 | 17,690 |
| 21490869 | Ventilation-perfusion index Respiratory system | LOINC | TRUE |  | 0.692 | 0 |
| 44791512 | Ventilation perfusion quotient scan | SNOMED | TRUE |  | 0.676 | 0 |
| 3029340 | Insulin XXX challenge panel - Serum | LOINC | TRUE |  | 0.659 | 0 |
| 4284253 | Pulmonary ventilation-perfusion study by radioactive nitrogen | SNOMED | TRUE |  | 0.655 | 0 |
| 44816766 | Metabolic disorder therapy monitoring panel - DBS | LOINC | TRUE |  | 0.652 | 0 |
| 4208186 | Adequacy of ventilation and alveolar gas exchange | SNOMED | TRUE |  | 0.652 | 0 |
| 4328895 | Pulmonary ventilation-perfusion study by radioactive oxygen | SNOMED | TRUE |  | 0.651 | 0 |
| 4198220 | Pulmonary ventilation-perfusion study by radioactive carbon | SNOMED | TRUE |  | 0.643 | 0 |
| 4037130 | Lipid panel | SNOMED | TRUE |  | 0.631 | 84,851,320 |
| 4101715 | General health panel | SNOMED | TRUE |  | 0.629 | 61,285,320 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.627 | 0 |
| 2212155 | Insulin-induced C-peptide suppression panel This panel must include the following: Insulin (83525) C-peptide (84681 x 5) Glucose (82947 x 5) | CPT4 | TRUE |  | 0.625 | 1,800 |
| 4229711 | Pulmonary tissue perfusion status | SNOMED | TRUE |  | 0.617 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1875 | -hmpvag |  |  | 296 | 231 | 100% | name | 100 |  |  | N[40] | NEG 94% |  |  |  |  | Human metapneumovirus Ag [Presence] in Specimen |
| 1876 | -hvag |  |  | 676 | 527 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory virus Ag panel - Specimen |
| 1877 | -infrpak |  |  | 1338 | 1096 | 100% | name | 100 |  |  | N[944] |  |  |  |  |  | Influenza virus A and B and Respiratory syncytial virus panel - Specimen |
| 1878 | -mpvag |  |  | 253 | 241 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Human metapneumovirus Ag [Presence] in Specimen |
| 1879 | ab-heräpak |  |  | 333 | 125 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas and electrolyte panel - Arterial blood |
| 1880 | ab-tehopak |  |  | 291 | 185 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas and electrolyte panel - Arterial blood |
| 1881 | as-gran | % | % | 146 | 90 | 45% | name+unit+values | 4.11 | [3, 5, 8, 14, 18, 26, 40, 58, 81] |  | A[14] |  |  |  | Ascitic fluid |  | Granulocytes/100 leukocytes in Peritoneal fluid |
| 1882 | as-gran |  |  | 182 | 69 | 55% | name | 88.46 |  |  |  |  |  |  | Ascitic fluid |  | Granulocytes in Peritoneal fluid |
| 1883 | b-gran | e9/l | e9/l | 160 | 101 | 95% | name+unit+values | 0 | [3, 3, 3, 4, 4, 5, 5, 6, 8] |  |  |  |  |  | Blood |  | Granulocytes [#/volume] in Blood |
| 1884 | b-k-pt | mmol/l | mmol/l | 525 | 425 | 82% | name+unit+values | 0 | [3.5, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.4, 4.6] | AF[3.5,4.8] AM[3.5,4.8] | N[419];A[60] |  |  |  | Blood |  | Potassium [Moles/volume] in Blood |
| 1885 | b-k-pt |  |  | 115 | 96 | 18% | name+values | 2.61 | [3.4, 3.7, 3.8, 3.9, 4, 4, 4.2, 4.4, 4.6] | AF[3.5,4.8] | N[93] |  |  |  | Blood |  | Potassium [Moles/volume] in Blood |
| 1886 | b-mkvan |  |  | 256 | 248 | 100% | name | 100 |  |  | N[150] |  |  |  | Blood |  |  |
| 1887 | bm-bpvalm |  |  | 146 | 87 | 100% | name | 100 |  |  | N[60] |  |  |  | Bone marrow |  | Microscopic observation [Identifier] in Bone marrow |
| 1888 | dmpak |  |  | 141 | 123 | 100% | name | 100 |  |  |  |  |  |  |  |  | Diabetes mellitus panel |
| 1889 | dmvuk |  |  | 109 | 89 | 100% | name | 100 |  |  |  |  |  |  |  |  | Diabetes mellitus panel |
| 1890 | du-cu | umol/24h | umol/24h | 133 | 107 | 34% | name+unit+values | 0.75 | [0.13, 0.16, 0.18, 0.21, 0.27, 0.34, 0.64, 3.09, 8.91] |  | N[13];A[37] |  | dU-Kupari |  | 24-hour urine |  | Copper [Moles/time] in 24 hour Urine |
| 1891 | du-cu |  |  | 167 | 133 | 42% | name | 90.42 |  |  | N[21] |  | dU-Kupari |  | 24-hour urine |  | Copper in 24 hour Urine |
| 1892 | e-abo/xko |  |  | 2216 | 1222 | 100% | name | 100 |  |  | N[234] | NEG 1% |  |  | Erythrocyte |  | ABO group and Crossmatch panel - Blood |
| 1893 | e-fragm | % | % | 1827 | 631 | 97% | name+unit+values | 0.05 | [0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.1, 1.5, 2.4] |  | N[719] |  |  |  | Erythrocyte |  | Schistocytes/100 erythrocytes in Blood |
| 1894 | f-gicrag |  |  | 162 | 119 | 100% | name | 100 |  |  | N[11] |  |  |  | Feces |  | Cryptosporidium sp and Giardia lamblia Ag [Presence] in Stool |
| 1895 | fl-hiiva |  |  | 307 | 90 | 100% | name | 100 |  |  |  | POS 25% |  |  | Vaginal discharge |  | Yeast [Presence] in Vaginal fluid |
| 1896 | fl-hiivana |  |  | 569 | 447 | 100% | name | 100 |  |  | A[21] | POS 14%, NEG 85% |  |  | Vaginal discharge |  | Yeast [Presence] in Vaginal fluid by Wet preparation |
| 1897 | fl-hiivavi |  |  | 7555 | 5549 | 100% | name | 100 |  |  | N[1403];A[1091] |  |  |  | Vaginal discharge |  | Yeast [Presence] in Vaginal fluid by Organism specific culture |
| 1898 | fs-mbopak6 |  |  | 372 | 309 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Metabolic panel - Serum --fasting |
| 1899 | fs-mbopak7 |  |  | 531 | 334 | 100% | name | 100 |  |  | N[391] |  |  |  | Fasting serum |  | Metabolic panel - Serum --fasting |
| 1900 | fs-mbopak9 |  |  | 1196 | 917 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Metabolic panel - Serum --fasting |
| 1901 | glukr1valm |  |  | 333 | 246 | 100% | name | 100 |  |  |  |  |  |  |  |  | Glucose tolerance panel - Serum or Plasma |
| 1902 | glukrvalm |  |  | 2879 | 2044 | 100% | name | 100 |  |  | N[110] |  |  |  |  |  | Glucose tolerance panel - Serum or Plasma |
| 1903 | gra | % | % | 687 | 115 | 50% | name+unit+values | 0 | [45.9, 50.4, 54.3, 58.1, 61.7, 64.7, 67.8, 72.9, 77] |  | A[160] |  |  |  |  |  | Granulocytes/100 leukocytes in Blood |
| 1904 | gra | e9/l | e9/l | 685 | 113 | 50% | name+unit+values | 0 | [2.3, 2.9, 3.3, 3.7, 4.1, 4.5, 4.9, 5.5, 6.4] |  |  |  |  |  |  |  | Granulocytes [#/volume] in Blood |
| 1905 | gran | % | % | 206 | 153 | 100% | name+unit+values | 0 | [26, 33, 42, 46, 51, 56, 61, 67, 74] |  |  |  |  |  |  |  | Granulocytes/100 leukocytes in Blood |
| 1906 | hmpvag |  |  | 301 | 210 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Human metapneumovirus Ag [Presence] in Specimen |
| 1907 | kipa |  |  | 154 | 116 | 100% | name | 100 |  |  | N[36] |  |  |  |  |  | Thyroid panel - Serum or Plasma |
| 1908 | l-gran | % | % | 2190 | 1503 | 100% | name+unit+values | 0 | [49, 54, 57, 60, 62.8, 65, 68, 71, 76] | AF[40,75] AM[40,75] | N[24];A[31];L[32];H[89] |  |  |  | Leukocyte |  | Granulocytes/100 leukocytes in Blood |
| 1909 | li-gran | % | % | 105 | 75 | 30% | name+unit+values | 0 | [0, 0, 1, 3, 4, 10, 24, 52, 78] |  |  |  |  |  | Cerebrospinal fluid |  | Granulocytes/100 leukocytes in Cerebral spinal fluid |
| 1910 | li-gran |  |  | 245 | 230 | 70% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Granulocytes in Cerebral spinal fluid |
| 1911 | mbopak-7 |  |  | 1842 | 1494 | 100% | name | 100 |  |  |  |  |  |  |  |  | Metabolic panel - Serum or Plasma |
| 1912 | mbopak-9 |  |  | 259 | 209 | 100% | name | 100 |  |  |  |  |  |  |  |  | Metabolic panel - Serum or Plasma |
| 1913 | p-citratm |  |  | 1710 | 1119 | 100% | name | 100 |  |  | N[285] |  |  |  | Plasma |  | Citrate in Plasma |
| 1914 | p-cu | umol/l | umol/l | 376 | 339 | 82% | name+unit+values | 0.53 | [11.74, 13.1, 14.14, 15.26, 16.1, 16.71, 17.52, 19, 20.9] | AF[10.7,26.6] | N[65];A[32];L[8] |  | P -Kupari |  | Plasma |  | Copper [Moles/volume] in Serum or Plasma |
| 1915 | p-f8paiv | % | % | 216 | 61 | 95% | name+unit+values | 1.39 | [40, 76, 101, 114, 129, 143, 158, 199, 246] |  | A[121] |  |  |  | Plasma |  | Coagulation factor VIII activity actual/normal in Plasma |
| 1916 | p-k+na |  |  | 69170 | 16951 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Potassium and Sodium panel - Serum or Plasma |
| 1917 | p-k,na |  |  | 2517 | 601 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Potassium and Sodium panel - Serum or Plasma |
| 1918 | p-k-na | mmol/l | mmol/l | 594 | 240 | 76% | name+unit | 100 |  |  |  |  |  |  | Plasma | Native preparation | Potassium and Sodium panel - Serum or Plasma |
| 1919 | p-k-na |  |  | 187 | 121 | 24% | name | 100 |  |  |  |  |  |  | Plasma | Native preparation | Potassium and Sodium panel - Serum or Plasma |
| 1920 | p-k-pa | mmol/l | mmol/l | 197 | 166 | 100% | name+unit+values | 0 | [3.5, 3.8, 3.9, 4, 4, 4.1, 4.3, 4.4, 4.6] | AF[3.4,4.7] AM[3.4,4.7] | L[11];H[7] |  |  |  | Plasma | Long-term / prolonged | Potassium [Moles/volume] in Serum or Plasma |
| 1921 | p-k-pt | mmol/l | mmol/l | 530 | 309 | 100% | name+unit+values | 0 | [3.5, 3.6, 3.7, 3.8, 3.9, 4, 4.1, 4.3, 4.4] |  | A[60] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 1922 | p-k/na |  |  | 321 | 184 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Potassium and Sodium panel - Serum or Plasma |
| 1923 | p-mb/ck |  |  | 180 | 161 | 100% | name+values | 0.56 | [0.06, 0.08, 0.09, 0.12, 0.14, 0.17, 0.22, 0.28, 0.38] | AF[0,0.05] AM[0,0.05] | A[167] |  |  |  | Plasma |  | Creatine kinase.MB/Creatine kinase.total [Ratio] in Serum or Plasma |
| 1924 | p-supar | ug/l | ug/l | 351 | 287 | 96% | name+unit+values | 0 | [2.9, 3.3, 3.6, 3.9, 4.3, 4.7, 5.3, 6.3, 8.3] |  | H[28] |  |  |  | Plasma |  | Soluble urokinase plasminogen activator receptor [Mass/volume] in Serum or Plasma |
| 1925 | p-vwfpaiv | % | % | 169 | 44 | 89% | name+unit | 11.24 |  |  | A[50] |  |  |  | Plasma |  | von Willebrand factor actual/normal in Plasma |
| 1926 | pf-gran | % | % | 443 | 347 | 75% | name+unit+values | 0.9 | [1, 2, 5, 7, 10, 18, 31, 55, 80] |  | A[69] |  |  |  | Pleural fluid |  | Granulocytes/100 leukocytes in Pleural fluid |
| 1927 | pf-gran |  |  | 145 | 123 | 25% | name | 100 |  |  |  |  |  |  | Pleural fluid |  | Granulocytes in Pleural fluid |
| 1928 | pt-keupv-g |  |  | 446 | 412 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | NM Lung Ventilation and Perfusion |
| 1929 | s-cu | umol/l | umol/l | 1718 | 1300 | 92% | name+unit+values | 0 | [11.5, 13, 13.9, 14.9, 15.8, 16.76, 17.9, 19.4, 22] | AF[10.7,26.6] AM[11,24] | N[581];A[173];L[66];H[30] |  | S -Kupari |  | Serum |  | Copper [Moles/volume] in Serum or Plasma |
| 1930 | s-cu |  |  | 155 | 135 | 8% | name+values | 44.52 | [11.8, 13.3, 14.3, 16, 17, 18, 20.7, 22.8, 25.9] | AF[12.6,24.4] | A[22];H[8] |  | S -Kupari |  | Serum |  | Copper [Moles/volume] in Serum or Plasma |
| 1931 | s-hbvpak |  |  | 26061 | 18466 | 100% | name | 100 |  |  | N[10662] |  |  |  | Serum |  | Hepatitis B virus panel - Serum or Plasma |
| 1932 | s-kipa |  |  | 39615 | 24193 | 100% | name | 100 |  |  | N[600] |  |  |  | Serum |  | Thyroid panel - Serum or Plasma |
| 1933 | sy-gran | % | % | 1467 | 1036 | 66% | name+unit+values | 0.89 | [6, 16, 35, 58, 71, 80, 86, 90, 94] |  | N[8];A[532];H[30] |  |  |  | Synovial fluid |  | Granulocytes/100 leukocytes in Synovial fluid |
| 1934 | sy-gran |  |  | 760 | 661 | 34% | name+values | 67.5 | [7, 21, 40, 60, 71, 80, 85, 89, 93] | AF[,25] AM[,25] | N[14];A[82] |  |  |  | Synovial fluid |  | Granulocytes/100 leukocytes in Synovial fluid |
| 1935 | u-gran | u/field | u/field | 518 | 431 | 67% | name+unit+values | 5.21 | [0, 0, 0, 1, 1, 1, 1, 2, 6] |  |  |  |  |  | Urine |  | Granulocytes [#/area] in Urine by Microscopy |
| 1936 | u-gran |  |  | 250 | 226 | 33% | name+values | 24.8 | [0, 0, 0, 1, 1, 1, 1, 2, 5] |  |  | ABOVE 16% |  |  | Urine |  | Granulocytes [#/area] in Urine by Microscopy |
| 1937 | u-hiiva |  |  | 108 | 83 | 100% | name | 100 |  |  | N[20] | POS 73% |  |  | Urine |  | Yeast [Presence] in Urine |
| 1938 | vb-ionpak |  |  | 149 | 126 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Electrolyte panel - Venous blood |

