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
Here is group 44.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3027018 | Heart rate | LOINC | TRUE |  | 1.000 | 821,913,490 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 1.000 | 52,179,580 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 1.000 | 3,100,570 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3001894 | Volume of Semen | LOINC | TRUE | mL | 1.000 | 73,370 |
| 3047671 | Spermatozoa [#/volume] in Semen --post washing | LOINC | TRUE | 10*9/L | 0.986 | 0 |
| 3001784 | Prostate Specific Ag Free/Prostate specific Ag.total in Serum or Plasma | LOINC | TRUE | % | 0.970 | 2,174,130 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3048015 | Spermatozoa [#/volume] in Semen --pre washing | LOINC | TRUE | 10*9/L | 0.959 | 0 |
| 3042721 | Spermatozoa Motile [#/volume] in Semen --post washing | LOINC | TRUE | 10*9/L | 0.932 | 0 |
| 3026029 | Penicillin V IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.924 | 74,360 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 3037297 | Penicillin G IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.918 | 99,370 |
| 3013101 | Penicillium notatum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.908 | 463,240 |
| 40762499 | Oxygen saturation in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.907 | 430,503,000 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.897 | 0 |
| 3046856 | Respiratory syncytial virus Ag [Presence] in Nose | LOINC | TRUE |  | 0.897 | 13,490 |
| 43055410 | Prostate Specific Ag Free/Prostate specific Ag.total [Pure mass fraction] in Serum or Plasma | LOINC | TRUE |  | 0.896 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 40771500 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.887 | 1,320 |
| 3026868 | Penicillium brevicompactum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.886 | 0 |
| 46236091 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.885 | 0 |
| 3013004 | Penicillium sp IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.885 | 0 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 43534059 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Rapid immunoassay | LOINC | TRUE |  | 0.884 | 1,340 |
| 3040432 | Spermatozoa [#/volume] in Semen --post concentration | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.883 | 13,580 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.883 | 3,940 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.881 | 0 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.878 | 1,080,290 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.878 | 15,852,820 |
| 37020181 | Influenza virus types A and B panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3021508 | Respiratory syncytial virus Ag [Presence] in Throat | LOINC | TRUE |  | 0.875 | 0 |
| 3015666 | Penicillium notatum IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 1,920 |
| 3020833 | Penicillium frequentans IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.870 | 1,380 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.869 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 21492987 | Influenza virus A and B Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.867 | 1,550 |
| 37171537 | Penicilloyl V IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.866 | 0 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.865 | 2,069,150 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.864 | 0 |
| 46235794 | Respiratory syncytial virus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.864 | 314,410 |
| 46234982 | Respiratory syncytial virus A RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.863 | 57,090 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 37173119 | Penicilloyl G IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.863 | 0 |
| 40762329 | Prostate Specific Ag Free/Prostate specific Ag.total in Body fluid | LOINC | TRUE | % | 0.861 | 3,770 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.858 | 118,510 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.857 | 2,160 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.856 | 15,420 |
| 1175657 | Influenza virus types A and B panel - Tissue by NAA with probe detection | LOINC | TRUE |  | 0.854 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 1616615 | Piperacillin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.853 | 0 |
| 37170581 | Penicilloyl V specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.853 | 0 |
| 37155644 | Penicilloyl G specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.853 | 0 |
| 646314 | Respiratory syncytial virus Ag [Measurement] in Nasopharynx | LOINC | FALSE |  | 0.853 | 0 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.852 | 1,397,470 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 649172 | Prostate Specific Ag Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.852 | 0 |
| 46234983 | Respiratory syncytial virus B RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.850 | 24,090 |
| 3000606 | Spermatozoa [#/volume] in Semen | LOINC | TRUE | 10*9/L | 0.850 | 52,490 |
| 36304096 | Influenza virus types A and B panel - Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.849 | 0 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 1616373 | Oxygen saturation in Central venous blood | LOINC | TRUE | % | 0.847 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.847 | 544,340 |
| 1616450 | Penicillamine IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.845 | 0 |
| 3029458 | Influenza virus A+B Ag [Presence] in Nasopharynx | LOINC | TRUE |  | 0.845 | 76,800 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.844 | 2,453,870 |
| 3038990 | Spermatozoa Motile [#/volume] in Semen --post concentration | LOINC | TRUE | 10*9/L | 0.844 | 0 |
| 3019448 | Volume of Seminal plasma | LOINC | TRUE | mL | 0.843 | 0 |
| 36304167 | Respiratory pathogens panel - Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.843 | 0 |
| 3001138 | Prostate Specific Ag Free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.842 | 109,040 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.842 | 0 |
| 3014204 | Oxygen saturation in Venous cord blood | LOINC | TRUE | % | 0.839 | 104,540 |
| 3018465 | Oxygen saturation in Mixed venous blood | LOINC | TRUE |  | 0.839 | 2,218,670 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.836 | 2,836,020,740 |
| 40483108 | Venous oxygen saturation | SNOMED | TRUE |  | 0.836 | 0 |
| 40483579 | Arterial oxygen saturation | SNOMED | TRUE |  | 0.835 | 140,470 |
| 1469891 | Influenza virus A+B RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.834 | 0 |
| 40762328 | Prostate Specific Ag Free/Prostate specific Ag.total in Pleural fluid | LOINC | TRUE | % | 0.834 | 0 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.833 | 32,190 |
| 3049318 | Spermatozoa Motile/Spermatozoa in Semen --post washing | LOINC | TRUE | % | 0.831 | 0 |
| 4301868 | Pulse rate | SNOMED | TRUE |  | 0.830 | 402,059,520 |
| 3966513 | Influenza virus A and Influenza virus B and SARS coronavirus 2 RNA panel - Nose by NAA with non-probe detection | LOINC | TRUE |  | 0.827 | 0 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.825 | 0 |
| 3039557 | Volume of Semen--post washing | LOINC | TRUE | mL | 0.823 | 0 |
| 4268541 | Semen volume - finding | SNOMED | TRUE |  | 0.822 | 0 |
| 3046524 | Influenza virus A Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.822 | 59,320 |
| 3044141 | Influenza virus A Ag [Presence] in Nasopharynx | LOINC | TRUE |  | 0.821 | 403,980 |
| 3041553 | Spermatozoa [#/volume] in Semen --post vasectomy | LOINC | TRUE | 10*6/L | 0.821 | 4,410 |
| 3036349 | Prostate Specific Ag Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.821 | 7,430 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.820 | 73,930 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.820 | 0 |
| 3017718 | Erythrocyte Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.818 | 57,950 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.815 | 3,880,820 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.813 | 417,580 |
| 3016608 | B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.812 | 0 |
| 46236055 | Erythropoietin (EPO) Ab [Presence] in Serum | LOINC | TRUE |  | 0.809 | 0 |
| 4055560 | Semen volume measurement | SNOMED | TRUE |  | 0.809 | 0 |
| 3014295 | Oxygen saturation in Arterial cord blood | LOINC | TRUE | % | 0.807 | 248,660 |
| 21491816 | Respiratory pathogens DNA and RNA panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.806 | 1,550 |
| 3964669 | Hr^s Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.806 | 0 |
| 3018291 | Platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.804 | 12,370 |
| 3965130 | Hr^B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.803 | 0 |
| 3016598 | A1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.802 | 0 |
| 46236739 | Respiratory pathogens DNA and RNA 14 panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.802 | 1,260 |
| 46235796 | Respiratory pathogens DNA and RNA 4 panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.801 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 3003351 | S Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.797 | 2,280 |
| 21493328 | Respiratory pathogens DNA and RNA panel - Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.797 | 0 |
| 3026986 | P1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.796 | 2,420 |
| 40481601 | Resting heart rate | SNOMED | TRUE |  | 0.792 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 36032352 | SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.790 | 0 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.788 | 55,160 |
| 3966282 | SARS coronavirus 2 and Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.786 | 0 |
| 36303977 | Respiratory pathogens panel - Throat by Immunofluorescence | LOINC | TRUE |  | 0.786 | 0 |
| 3019230 | Fractional oxyhemoglobin in Venous blood | LOINC | TRUE | % | 0.783 | 855,820 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 40760554 | Volume of Semen--post concentration | LOINC | TRUE | mL | 0.778 | 0 |
| 40762508 | Oxygen saturation in Arterial blood by Pulse oximetry --resting | LOINC | TRUE |  | 0.774 | 0 |
| 3041348 | Volume of Semen--pre washing | LOINC | TRUE | mL | 0.774 | 0 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.773 | 30,240,600 |
| 4178181 | Heart rate response | SNOMED | TRUE |  | 0.769 | 0 |
| 40762501 | Oxygen saturation in Arterial blood by Pulse oximetry --on room air | LOINC | TRUE |  | 0.769 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 21493693 | Estimated Non-liquefied volume [Volume Fraction] in Semen | LOINC | TRUE | % | 0.757 | 0 |
| 43055243 | Volume of Prostatic fluid | LOINC | TRUE | mL | 0.755 | 0 |
| 3013901 | Heart rate 1 hour | LOINC | TRUE |  | 0.755 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3040891 | Heart rate --resting | LOINC | TRUE |  | 0.754 | 0 |
| 3000996 | Heart rate method | LOINC | TRUE |  | 0.746 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3022318 | Heart rate rhythm | LOINC | TRUE |  | 0.734 | 2,673,820 |
| 3015006 | Heart rate 10 hour | LOINC | TRUE |  | 0.732 | 0 |
| 3015149 | Testosterone [Mass/volume] in Semen | LOINC | TRUE | ng/L | 0.732 | 0 |
| 645983 | Clonal frequency in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.730 | 0 |
| 3966397 | Mean heart rate | LOINC | TRUE |  | 0.726 | 0 |
| 3051038 | Chromosome [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.700 | 20,870 |
| 3017312 | HC gene rearrangements [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.694 | 2,600 |
| 648776 | Combined humoral and cell-mediated immunodeficiency multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.693 | 0 |
| 3964788 | Bone marrow transplant chimerism panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.686 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 645338 | Gene mutations present/reference genome sequence in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.680 | 0 |
| 3050645 | TCRB and HC gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.680 | 0 |
| 1091656 | Hereditary multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.679 | 0 |
| 3029298 | HC gene rearrangements in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.678 | 47,490 |
| 3037009 | MLL gene rearrangements in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.670 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2010 | -pes.jäl | e6/ml | e6/ml | 1487 | 716 | 91% | name+unit+values | 0 | [0.9, 1.8, 2.5, 3.1, 3.9, 4.6, 6.5, 14, 26] |  | N[754] |  |  |  |  |  | Spermatozoa [#/volume] in Semen --post wash |
| 2011 | -pes.jäl |  |  | 141 | 106 | 9% | name | 100 |  |  | N[70] | BELOW 50% |  |  |  |  | Spermatozoa [#/volume] in Semen --post wash |
| 2012 | -pes.til | ml | ml | 1411 | 688 | 100% | name+unit+values | 0 | [1, 1.5, 2, 2, 2.5, 3, 3, 3.5, 4.5] |  | N[796] |  |  |  |  |  | Volume of Semen |
| 2013 | -psvs |  |  | 161 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Erythrocyte Ab [Presence] in Serum or Plasma |
| 2014 | -punavs2 |  |  | 348 | 149 | 100% | name | 100 |  |  |  |  |  |  |  |  | Erythrocyte Ab [Presence] in Serum or Plasma |
| 2015 | ab-vka-o2s |  |  | 153 | 97 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 2016 | b-pcr-kim |  |  | 378 | 102 | 100% | name | 100 |  |  | N[233] |  |  |  | Blood |  | Chimerism in Blood by Molecular genetics method |
| 2017 | bpdna-os |  |  | 292 | 281 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2018 | bpplasm-os |  |  | 288 | 279 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2019 | bpserum-os |  |  | 289 | 280 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2020 | crppäiv.aikana | mg/l | mg/l | 169 | 99 | 74% | name+unit+values | 0 | [4, 7, 8, 14, 20, 26, 43, 64, 126] |  |  |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 2021 | np-pinfrsv |  |  | 4505 | 3272 | 100% | name | 100 |  |  | A[515] |  |  |  |  |  | Influenza virus A and B and Respiratory syncytial virus panel - Nasopharynx |
| 2022 | np-pkorsi |  |  | 11509 | 7315 | 100% | name | 100 |  |  | A[1483] |  |  |  |  |  | Influenza virus A and B and SARS-CoV-2 and Respiratory syncytial virus panel - Nasopharynx |
| 2023 | np-päivinf |  |  | 1290 | 1025 | 100% | name | 100 |  |  | A[207] |  |  |  |  |  | Influenza virus A and B panel - Nasopharynx |
| 2024 | np-päivrsv |  |  | 131 | 119 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory syncytial virus [Presence] in Nasopharynx |
| 2025 | np-respiag |  |  | 123 | 117 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory virus Ag panel - Nasopharynx |
| 2026 | np-resplaajasiscv19ag |  |  | 125 | 122 | 100% | name | 100 |  |  |  |  |  |  |  |  | Respiratory virus and SARS-CoV-2 Ag panel - Nasopharynx |
| 2027 | p-k-ses | mmol/l | mmol/l | 571 | 149 | 97% | name+unit+values | 0 | [3.5, 3.7, 3.9, 4, 4.2, 4.3, 4.5, 4.7, 5.26] |  | A[136] |  |  |  | Plasma |  | Potassium [Moles/volume] in Serum or Plasma |
| 2028 | p-na-ses | mmol/l | mmol/l | 454 | 141 | 97% | name+unit+values | 0 | [134, 135.3, 137, 138, 139, 140, 141, 143, 144] |  | A[155] |  |  |  | Plasma |  | Sodium [Moles/volume] in Serum or Plasma |
| 2029 | penicilg |  |  | 184 | 181 | 100% | name | 100 |  |  |  | BELOW 100% |  |  |  |  | Penicilloyl G IgE Ab [Units/volume] in Serum |
| 2030 | penicilv |  |  | 182 | 179 | 100% | name | 100 |  |  |  | BELOW 100% |  |  |  |  | Penicilloyl V IgE Ab [Units/volume] in Serum |
| 2031 | psa-v/psa | % | % | 39227 | 10627 | 81% | name+unit+values | 0 | [8.8, 11.5, 13.9, 16.2, 18.4, 20.8, 23.6, 27.1, 32.7] | AM[15,] | N[245];L[829] |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 2032 | psa-v/psa |  |  | 9357 | 6400 | 19% | name | 100 |  | AM[15,] | N[6];A[95];L[9192] |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 2033 | psa-v/psa-suhde | % | % | 4077 | 2481 | 45% | name+unit+values | 0 | [10, 13, 15.1, 18, 20, 23, 25.2, 29, 35] | AM[15,] | N[1461];L[324] |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 2034 | psa-v/psa-suhde |  |  | 5032 | 3949 | 55% | name | 100 |  |  |  |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 2035 | pt-pha-avs |  |  | 122 | 111 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2036 | pt-pol-as |  |  | 1168 | 1120 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 2037 | pt-pol-eil |  |  | 1312 | 1235 | 100% | name | 100 |  |  | N[258] |  |  |  | Patient |  |  |
| 2038 | pt-pulssi | times/min | times/min | 114 | 104 | 80% | name+unit+values | 0 | [56, 62, 65, 69, 70, 73, 75, 78, 88] |  |  |  |  |  | Patient |  | Heart rate |
| 2039 | pulssi | form | form | 1324 | 1181 | 86% | name+unit+values | 0 | [56, 60, 63, 66, 69, 73, 76, 81, 88] |  |  |  |  |  |  |  | Heart rate |
| 2040 | pulssi |  |  | 212 | 210 | 14% | name | 73.58 |  |  |  |  |  |  |  |  | Heart rate |
| 2041 | pvlisäm |  |  | 1267 | 500 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 2042 | s-prkäsit |  |  | 767 | 217 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 2043 | u-seul-os |  |  | 186 | 120 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 2044 | vb-vka-o2s |  |  | 718 | 85 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Oxygen saturation in Venous blood |

