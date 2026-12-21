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
Here is group 216.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3006923 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 246,945,240 |
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,139,390 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3026910 | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 38,093,470 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,504,690 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3025839 | Triglyceride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,225,460 |
| 46236949 | Alanine aminotransferase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.975 | 12,980 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.972 | 3,110,520 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.969 | 3,073,020 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.949 | 1,655,540 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.936 | 207,270 |
| 1259853 | Infliximab and Infliximab Ab Panel - Serum or Plasma | LOINC | TRUE |  | 0.934 | 0 |
| 46235106 | Alanine aminotransferase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.933 | 3,050,320 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 3022192 | Triglyceride [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 122,062,100 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.925 | 0 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.922 | 0 |
| 3027114 | Cholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 125,403,880 |
| 40770918 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.913 | 6,870 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.913 | 2,660 |
| 3020189 | Cholesterol in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.909 | 9,530 |
| 3013094 | Hepatic function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.909 | 275,740 |
| 3052018 | Alanine aminotransferase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.908 | 0 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3005755 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by With P-5'-P | LOINC | TRUE | U/L | 0.907 | 5,494,120 |
| 1175998 | Cholesterol in LDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.907 | 0 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3004501 | Glucose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 740,310,710 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.904 | 919,580 |
| 3005561 | Cholesterol in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.904 | 0 |
| 1175889 | Cholesterol in LDL 1 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.903 | 0 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.903 | 30,130 |
| 3013721 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.903 | 244,847,400 |
| 44787075 | Cholestanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.902 | 0 |
| 1175571 | Cholesterol in LDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.901 | 0 |
| 1989156 | Adalimumab and Adalimumab Ab panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.900 | 0 |
| 1175617 | Cholesterol in LDL 5 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 483,130 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 28,650 |
| 3038920 | Triglyceride in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 1,410 |
| 40757504 | Cholesterol.non-esterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 0 |
| 3028437 | Cholesterol in LDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.898 | 124,476,490 |
| 3026023 | Comprehensive metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.897 | 2,101,220 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3019038 | Triglyceride [Moles/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mmol/L | 0.894 | 0 |
| 1175794 | Cholesterol in LDL 7 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.894 | 0 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.894 | 192,550 |
| 44816700 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay --immediately after 1:1 addition of normal plasma | LOINC | TRUE | % | 0.893 | 0 |
| 44817191 | Cholesterol sulfate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.893 | 0 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 3038988 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.892 | 298,720 |
| 42868692 | Triglyceride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.892 | 54,410 |
| 44816701 | von Willebrand factor (vWf).activity actual/normal in Control Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.891 | 0 |
| 3025200 | Comprehensive metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.890 | 159,590 |
| 3019056 | Alanine aminotransferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.890 | 20,710 |
| 3028465 | Gamma glutamyl transferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.888 | 12,653,490 |
| 3015548 | Cholesterol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.888 | 17,040 |
| 3012789 | Triglyceride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.887 | 7,410 |
| 3007070 | Cholesterol in HDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.885 | 120,196,300 |
| 3000784 | Alanine aminotransferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.884 | 6,111,260 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 3050630 | Triglyceride in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.883 | 0 |
| 645672 | Alanine aminotransferase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.883 | 0 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.880 | 0 |
| 3028515 | Gamma glutamyl transferase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.879 | 0 |
| 3027388 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by No addition of P-5'-P | LOINC | TRUE | U/L | 0.878 | 3,425,910 |
| 40762876 | Glucose [Moles/volume] in Serum or Plasma --3 PM specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 40759253 | Cholesterol in HDL 2a [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.877 | 1,620 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.876 | 880,220 |
| 3045291 | Glucose [Moles/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.874 | 622,780 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.873 | 3,902,940 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.873 | 0 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 40758528 | Diabetes tracking panel | LOINC | TRUE |  | 0.869 | 6,700 |
| 3036035 | von Willebrand factor (vWf) Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.869 | 49,160 |
| 3026863 | Hepatic function 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.868 | 131,830 |
| 40759254 | Cholesterol in HDL 2b [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.865 | 0 |
| 3030792 | Cholesterol in HDL [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.865 | 0 |
| 3010307 | Gamma glutamyl transferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE |  | 0.864 | 0 |
| 3019250 | Coagulation factor VIII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.863 | 358,790 |
| 3005757 | Coagulation factor V activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.861 | 14,530 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.861 | 3,770 |
| 3026101 | Triglyceride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.859 | 11,160 |
| 3040324 | Triglyceride in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.858 | 0 |
| 1469953 | von Willebrand factor activity.ristocetin cofactor (GPIbR) actual/normal in Platelet poor plasma by Turbidimetry | LOINC | TRUE | % | 0.854 | 0 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.849 | 0 |
| 3011547 | Coagulation factor VII activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.848 | 8,740 |
| 3029847 | von Willebrand factor (vWf).collagen binding activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.847 | 4,520 |
| 3041849 | Gas panel - Venous cord blood | LOINC | TRUE |  | 0.846 | 4,140 |
| 3005353 | Prothrombin activity actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | % | 0.836 | 359,320 |
| 37208636 | Gamma-glutamyl transferase enzyme activity in plasma | SNOMED | TRUE |  | 0.834 | 0 |
| 3022979 | Gamma glutamyl cysteine synthetase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.833 | 0 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.831 | 0 |
| 3022035 | Basic metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.829 | 4,632,130 |
| 37208637 | Gamma-glutamyl transferase enzyme activity in serum | SNOMED | TRUE |  | 0.828 | 0 |
| 3026365 | Gamma glutamyl transferase [Enzymatic activity/volume] in Semen | LOINC | TRUE | U/L | 0.821 | 0 |
| 36032012 | Gamma glutamyl transferase [Enzymatic activity/volume] in DBS | LOINC | TRUE | U/L | 0.821 | 0 |
| 36304718 | Metabolic panel.dialysis patient - Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 3005833 | Gas panel - Blood | LOINC | TRUE |  | 0.815 | 404,120 |
| 3006343 | Basic metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.810 | 20,170 |
| 3966315 | Systemic lupus Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.810 | 0 |
| 1091931 | Rheumatoid Factor IgM and IgA antibody panel - Serum or Plasma | LOINC | TRUE |  | 0.802 | 0 |
| 36031200 | Hepatocellular carcinoma risk panel - Serum or Plasma | LOINC | TRUE |  | 0.802 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 649422 | Adalimumab Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.791 | 0 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 136,230 |
| 36659953 | Connective tissue autoimmune IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 871,840 |
| 40757363 | Metabolic panel.large animal - Serum or Plasma | LOINC | TRUE |  | 0.789 | 0 |
| 3016750 | Collection duration of Urine | LOINC | TRUE | h | 0.789 | 1,005,460 |
| 40757364 | Metabolic panel.small animal - Serum or Plasma | LOINC | TRUE |  | 0.788 | 0 |
| 647280 | Myositis specific Ab panel - Serum or Plasma | LOINC | FALSE |  | 0.787 | 0 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.785 | 655,680 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 0.784 | 554,540 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 36031370 | Dermatology autoimmune Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.781 | 0 |
| 3031705 | Inflammatory bowel disease Ab panel - Serum | LOINC | TRUE |  | 0.780 | 1,120 |
| 46235366 | Rheumatoid arthritis disease activity panel - Serum or Plasma by VectraDA | LOINC | TRUE |  | 0.780 | 0 |
| 4098135 | Hepatic function panel | SNOMED | TRUE |  | 0.777 | 7,504,200 |
| 36659896 | Hepatitis C virus Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.773 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.768 | 0 |
| 42529420 | Cytokines panel - Serum or Plasma | LOINC | TRUE |  | 0.764 | 0 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.764 | 76,920 |
| 3965476 | Ustekinumab and Ustekinumab Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.764 | 0 |
| 3048564 | Hepatitis C virus FibroSURE panel - Serum or Plasma | LOINC | TRUE |  | 0.761 | 7,290 |
| 3011090 | Gas panel - Body fluid | LOINC | TRUE |  | 0.759 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.759 | 48,240 |
| 3049683 | HLA Ab panel - Serum | LOINC | TRUE |  | 0.757 | 18,220 |
| 40762152 | Inflammatory bowel disease Ab 7 panel - Serum | LOINC | TRUE |  | 0.755 | 0 |
| 1175452 | Monoclonal gammopathy panel - Serum or Plasma | LOINC | TRUE |  | 0.752 | 0 |
| 36659957 | Axonal autoimmune Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.749 | 0 |
| 36304052 | Adalimumab Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.749 | 0 |
| 1175645 | Adalimumab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.748 | 2,360 |
| 1091638 | Risankizumab Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.743 | 0 |
| 3004775 | Volume in Urine collected for unspecified duration | LOINC | TRUE | mL | 0.743 | 540,620 |
| 3027997 | Triglyceride [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | mg/L | 0.740 | 2,326,960 |
| 36304805 | Adalimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.738 | 0 |
| 21494138 | Phytanate and pristanate panel - Serum or Plasma | LOINC | TRUE |  | 0.738 | 0 |
| 37395370 | Serum infliximab antibody concentration | SNOMED | TRUE |  | 0.737 | 0 |
| 36304486 | inFLIXimab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.732 | 0 |
| 3965382 | Torch Ab.IgG panel - Serum | LOINC | TRUE |  | 0.728 | 0 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.728 | 0 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.727 | 0 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.726 | 10,660 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.720 | 0 |
| 4101715 | General health panel | SNOMED | TRUE |  | 0.712 | 61,285,320 |
| 4182854 | Kidney panel | SNOMED | TRUE |  | 0.693 | 0 |
| 3026893 | Collection duration of Specimen | LOINC | TRUE | h | 0.680 | 47,710 |
| 3037052 | Creatinine [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.677 | 299,840 |
| 40758546 | Short blood pressure panel | LOINC | TRUE |  | 0.676 | 0 |
| 1989216 | Peritoneal dialysis panel | LOINC | TRUE |  | 0.675 | 0 |
| 3017817 | Protein [Mass] in Urine collected for unspecified duration | LOINC | TRUE | g | 0.674 | 7,700 |
| 3029340 | Insulin XXX challenge panel - Serum | LOINC | TRUE |  | 0.674 | 0 |
| 3027455 | Urate [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.672 | 0 |
| 4064918 | Diabetes mellitus screening | SNOMED | TRUE |  | 0.672 | 5,901,020 |
| 3052350 | Collection duration of Dialysis fluid | LOINC | TRUE | h | 0.671 | 0 |
| 3050449 | Albumin [Mass/time] in Urine collected for unspecified duration | LOINC | TRUE |  | 0.671 | 108,160 |
| 3015872 | Creatinine [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.670 | 4,320 |
| 1091078 | Diabetes mellitus type 1 autoimmune panel - Serum or Plasma | LOINC | TRUE |  | 0.670 | 0 |
| 4261836 | Thyroid panel | SNOMED | TRUE |  | 0.669 | 3,008,070 |
| 21492887 | Urine collection associated observations panel - 24 hour Urine | LOINC | TRUE |  | 0.667 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9611 | ab-verikaasupaketti |  |  | 237 | 164 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Gas panel - Arterial |
| 9612 | diabetespaketti |  |  | 442 | 384 | 100% | name | 100 |  |  |  |  |  |  |  |  | Diabetes panel |
| 9613 | fp-kol-paketti |  |  | 1281 | 1078 | 100% | name | 100 |  |  | N[1281] |  |  |  | Fasting plasma |  | Lipid panel - Serum or Plasma --fasting |
| 9614 | fs-työterveyshuollonperuspaketti |  |  | 211 | 192 | 100% | name | 100 |  |  | N[86] |  |  |  | Fasting serum |  |  |
| 9615 | keräyksenkesto | min | min | 457 | 276 | 92% | name+unit+values | 0 | [406, 446, 468, 485, 505, 524, 545, 580, 621] |  | N[68] |  |  |  |  |  | Collection duration [Time] of Urine |
| 9616 | laajatutkimuspaketti,mies |  |  | 5536 | 3990 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9617 | laajatutkimuspaketti,nainen |  |  | 2800 | 2293 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9618 | lipidipaketti |  |  | 672 | 574 | 100% | name | 100 |  |  | N[631] |  |  |  |  |  | Lipid panel - Serum or Plasma |
| 9619 | maksapaketti |  |  | 135 | 111 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hepatic function panel - Serum or Plasma |
| 9620 | mbo-paketti |  |  | 301 | 268 | 100% | name | 100 |  |  |  |  |  |  |  |  | Comprehensive metabolic panel - Serum or Plasma |
| 9621 | metaboliapaketti |  |  | 2990 | 2400 | 100% | name | 100 |  |  |  |  |  |  |  |  | Comprehensive metabolic panel - Serum or Plasma |
| 9622 | miehenterveyspaketti |  |  | 169 | 152 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9623 | naisenterveysasiakaspaketti |  |  | 166 | 155 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9624 | naistenterveystarkastuspaketti,laaja |  |  | 146 | 124 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9625 | neuvolapaketti1 |  |  | 214 | 195 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9626 | p-vwf-aktt | % | % | 211 | 130 | 88% | name+unit+values | 0 | [37, 51, 67, 86, 114, 128, 143, 168, 218] |  | A[66] |  |  |  | Plasma |  | von Willebrand factor activity actual/normal in Platelet poor plasma |
| 9627 | perusterveyspakettialat | u/l | u/l | 259 | 218 | 100% | name+unit+values | 0 | [16, 20, 23, 26, 30, 34, 40, 46, 54] |  | N[259] |  |  |  |  |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 9628 | perusterveyspakettigluk | mmol/l | mmol/l | 258 | 217 | 100% | name+unit+values | 0 | [5, 5.2, 5.4, 5.5, 5.7, 5.9, 6.2, 6.4, 6.8] |  | N[258] |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma |
| 9629 | perusterveyspakettigt | u/l | u/l | 258 | 218 | 100% | name+unit+values | 0 | [14, 17, 19, 22, 25, 29, 35, 41, 63] |  | N[258] |  |  |  |  |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 9630 | perusterveyspakettihdl-kol | mmol/l | mmol/l | 259 | 218 | 100% | name+unit+values | 0 | [1.06, 1.23, 1.38, 1.53, 1.65, 1.73, 1.89, 2.01, 2.29] |  | N[259] |  |  |  |  |  | Cholesterol.in HDL [Moles/volume] in Serum or Plasma |
| 9631 | perusterveyspakettikol | mmol/l | mmol/l | 259 | 218 | 100% | name+unit+values | 0 | [4.4, 4.8, 5.1, 5.3, 5.6, 5.8, 6.2, 6.6, 7.2] |  | N[259] |  |  |  |  |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 9632 | perusterveyspakettikrea | umol/l | umol/l | 258 | 217 | 100% | name+unit+values | 0 | [66, 72, 76, 78, 82, 86, 88, 92, 100] |  | N[258] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 9633 | perusterveyspakettilowdensitylipoprot | mmol/l | mmol/l | 256 | 216 | 100% | name+unit+values | 0 | [2.2, 2.6, 2.9, 3.1, 3.4, 3.7, 3.9, 4.3, 4.8] |  | N[256] |  |  |  |  |  | Cholesterol.in LDL [Moles/volume] in Serum or Plasma |
| 9634 | perusterveyspakettitrigly | mmol/l | mmol/l | 260 | 218 | 100% | name+unit+values | 0 | [0.58, 0.71, 0.83, 0.97, 1.07, 1.23, 1.45, 1.81, 2.42] |  | N[260] |  |  |  |  |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 9635 | pt-terveystarkastus |  |  | 122 | 117 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 9636 | reumapaketti |  |  | 296 | 292 | 100% | name | 100 |  |  | N[187] |  |  |  |  |  | Arthritis panel - Serum or Plasma |
| 9637 | s-adalimumabi,paketti |  |  | 103 | 82 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Adalimumab and Adalimumab Ab panel - Serum |
| 9638 | s-infliksimabi,paketti |  |  | 123 | 84 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Infliximab and Infliximab Ab panel - Serum |
| 9639 | tarkastuspaketti |  |  | 158 | 125 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9640 | tarkastuspaketti1 |  |  | 1122 | 971 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9641 | tarkastuspaketti3 |  |  | 559 | 464 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9642 | tarkastuspaketti4 |  |  | 402 | 381 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9643 | terveystarkeipaastoa |  |  | 139 | 133 | 100% | name | 100 |  |  | N[139] |  |  |  |  |  |  |
| 9644 | tth-paketti |  |  | 208 | 149 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9645 | tth-pakettia |  |  | 2221 | 2070 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9646 | työterveyshuollonpaketti |  |  | 173 | 169 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 9647 | vb-verikaasupaketti |  |  | 1512 | 776 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Gas panel - Venous |

