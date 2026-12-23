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
Here is group 39.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3003694 | ABO and Rh group [Type] in Blood | LOINC | TRUE |  | 1.000 | 22,778,540 |
| 3002529 | ABO group [Type] in Blood | LOINC | TRUE |  | 1.000 | 5,546,280 |
| 3000764 | Benzodiazepines [Presence] in Urine | LOINC | TRUE |  | 1.000 | 3,467,410 |
| 3006140 | Bilirubin.total [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 4,943,730 |
| 3025159 | Blasts/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 1092452 | Blood [Presence] in Urine | LOINC | TRUE |  | 1.000 | 0 |
| 46235782 | Bilirubin.total [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.970 | 0 |
| 3028479 | European tick borne encephalitis virus Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.952 | 0 |
| 3029945 | B IgM Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.947 | 14,340 |
| 3030447 | B IgG Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.946 | 13,450 |
| 3029429 | A IgG Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.945 | 14,210 |
| 3030746 | A IgM Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.940 | 15,400 |
| 44786921 | Mycobacterium tuberculosis stimulated gamma interferon ESAT-6 Ag spot count [#] in Blood | LOINC | TRUE | 1 | 0.928 | 83,520 |
| 3017889 | European tick borne encephalitis virus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 0 |
| 36659777 | Mycobacterial stain and culture panel - Specimen | LOINC | TRUE |  | 0.924 | 0 |
| 3026596 | Blasts/Leukocytes in Body fluid | LOINC | TRUE | % | 0.919 | 1,060 |
| 3004721 | European tick borne encephalitis virus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.918 | 0 |
| 3045942 | Benzodiazepines [Presence] in Specimen | LOINC | TRUE |  | 0.918 | 55,450 |
| 44786920 | Mycobacterium tuberculosis stimulated gamma interferon CFP10 Ag spot count [#] in Blood | LOINC | TRUE | 1 | 0.917 | 105,200 |
| 40757494 | Bilirubin.total [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.915 | 494,300 |
| 3006806 | B Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.915 | 5,010 |
| 3023643 | Blasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.912 | 903,970 |
| 647106 | Designer benzodiazepines [Presence] in Urine | LOINC | FALSE |  | 0.908 | 0 |
| 3023661 | A Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.905 | 5,010 |
| 3024128 | Bilirubin.total [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 239,247,560 |
| 3017588 | European tick borne encephalitis virus Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.904 | 0 |
| 3005739 | European tick borne encephalitis virus IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.904 | 0 |
| 3051227 | Blood [Presence] in Urine by Visual | LOINC | TRUE |  | 0.903 | 772,800 |
| 3036768 | Bilirubin.total [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.902 | 381,120 |
| 3017047 | European tick borne encephalitis virus IgM Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.900 | 0 |
| 3044630 | ABO and Rh group panel - Blood | LOINC | TRUE |  | 0.900 | 519,720 |
| 3007682 | Benzodiazepines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.898 | 22,087,550 |
| 3035732 | Benzodiazepines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.897 | 645,360 |
| 649588 | European tick borne encephalitis virus Ab [Measurement] in Serum | LOINC | FALSE |  | 0.896 | 0 |
| 3031951 | Benzodiazepines [Presence] in Blood | LOINC | TRUE |  | 0.889 | 35,930 |
| 3030837 | M Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.887 | 0 |
| 3012728 | Benzodiazepines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.886 | 192,410 |
| 3001499 | ABO and Rh group [Type] in Capillary blood | LOINC | TRUE |  | 0.885 | 0 |
| 3031458 | I Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.884 | 0 |
| 3005772 | Bilirubin.conjugated [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.879 | 14,420 |
| 647235 | Benzodiazepines [Measurement] in Urine | LOINC | FALSE |  | 0.875 | 0 |
| 3044338 | C Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.874 | 0 |
| 1616780 | Bilirubin.total [Moles/volume] in Capillary blood | LOINC | TRUE | umol/L | 0.873 | 0 |
| 3020768 | Bilirubin.delta [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.873 | 0 |
| 1469824 | Tick borne encephalitis virus Ab [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.873 | 0 |
| 649466 | Bilirubin.total [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.872 | 0 |
| 3044905 | B Ab [Titer] in Serum or Plasma by Antihuman globulin | LOINC | TRUE | 1 | 0.872 | 0 |
| 3028638 | Bilirubin.direct [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.868 | 334,670 |
| 3045765 | ABO and Rh group [Type] in Cord blood | LOINC | TRUE |  | 0.868 | 1,708,890 |
| 3043094 | A2 Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.867 | 3,120 |
| 3013221 | ABO and Rh group [Type] in Blood from Newborn | LOINC | TRUE |  | 0.865 | 5,180 |
| 43054991 | Microscopic observation [Presence] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.865 | 39,460 |
| 1001641 | Benzodiazepines panel [Presence] - Urine by Screen method | LOINC | TRUE |  | 0.863 | 0 |
| 3004607 | ABO and Rh group [Type] in Blood from Donor | LOINC | TRUE |  | 0.860 | 255,940 |
| 645110 | European tick borne encephalitis virus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.859 | 0 |
| 3047194 | A1 Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.859 | 0 |
| 3038735 | ABO group [Type] in Cord blood | LOINC | TRUE |  | 0.858 | 41,070 |
| 3015271 | Benzodiazepines [Presence] in Stool | LOINC | TRUE |  | 0.857 | 0 |
| 3029448 | S Ab [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.856 | 0 |
| 3009992 | Blasts/cells in Bone marrow | LOINC | TRUE | % | 0.855 | 79,400 |
| 21493399 | B IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.855 | 0 |
| 3007708 | Blasts/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.854 | 25,430 |
| 42868419 | European tick borne encephalitis virus IgG Ab index [Units/volume] in Serum and CSF by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.853 | 0 |
| 3000437 | ABO and Rh group [Type] in Blood from Blood product unit | LOINC | TRUE |  | 0.852 | 11,700 |
| 3040373 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon in Blood | LOINC | TRUE |  | 0.847 | 34,800 |
| 3010652 | ABO group [Type] in Blood from Newborn | LOINC | TRUE |  | 0.845 | 0 |
| 3003238 | ABO group [Type] in Blood from Donor | LOINC | TRUE |  | 0.843 | 2,670 |
| 3051607 | IgM Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.842 | 0 |
| 3050388 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.842 | 1,001,130 |
| 44787098 | Blasts/Leukocytes in Cord blood | LOINC | TRUE | % | 0.842 | 0 |
| 3004333 | ABO group [Type] in Blood from Blood product unit | LOINC | TRUE |  | 0.840 | 2,520 |
| 44787103 | Blasts/Leukocytes in Blood from Fetus | LOINC | TRUE | % | 0.839 | 0 |
| 40757548 | ABO and Rh group [Type] in Blood from Fetus | LOINC | TRUE |  | 0.837 | 0 |
| 36304997 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.837 | 66,300 |
| 44786924 | Mycobacterium tuberculosis stimulated gamma interferon and spot count panel - Blood | LOINC | TRUE |  | 0.835 | 34,900 |
| 37168531 | Presence of blood in urine | SNOMED | TRUE |  | 0.834 | 0 |
| 3034361 | Cryptosporidium sp [Presence] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.833 | 0 |
| 3016608 | B Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.832 | 0 |
| 3010451 | Benzodiazepines [Presence] in Gastric fluid | LOINC | TRUE |  | 0.831 | 0 |
| 3028880 | Blasts/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.827 | 0 |
| 3042976 | IgA IgM Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.826 | 0 |
| 21493397 | A IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.824 | 0 |
| 3013055 | A Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.819 | 0 |
| 3044649 | Blood type and Indirect antibody screen panel - Blood | LOINC | TRUE |  | 0.819 | 591,100 |
| 3044222 | Benzodiazepines [Presence] in Meconium | LOINC | TRUE |  | 0.817 | 7,880 |
| 1617039 | Mycobacterium tuberculosis stimulated gamma interferon release by T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.815 | 0 |
| 3046425 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon [Presence] in Blood | LOINC | TRUE |  | 0.815 | 929,350 |
| 36305335 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.813 | 935,450 |
| 1002240 | ABO and Rh group [Type] in Blood--during infancy | LOINC | TRUE |  | 0.812 | 0 |
| 3045424 | Erythrocytes [Presence] in Urine | LOINC | TRUE |  | 0.811 | 10,082,680 |
| 3045865 | IgA IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.811 | 0 |
| 40766800 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.811 | 1,258,310 |
| 46236098 | ABO and Rh group [Type] in Blood by Confirmatory method | LOINC | TRUE |  | 0.811 | 221,070 |
| 1001534 | ABO group [Type] in Blood--during infancy | LOINC | TRUE |  | 0.805 | 0 |
| 3000339 | Benzodiazepines [Presence] in Vitreous fluid | LOINC | TRUE |  | 0.804 | 0 |
| 43055450 | Benzodiazepines [Presence] in Saliva (oral fluid) | LOINC | TRUE |  | 0.802 | 0 |
| 42869530 | Mycobacterium tuberculosis stimulated gamma interferon panel - Blood | LOINC | TRUE |  | 0.802 | 38,320 |
| 1001763 | ABO and Rh group panel - Cord blood | LOINC | TRUE |  | 0.797 | 0 |
| 3026128 | IgM IgM Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.796 | 1,150 |
| 42869528 | Mycobacterium tuberculosis stimulated gamma interferon [Interpretation] in Blood Qualitative | LOINC | TRUE |  | 0.795 | 754,360 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.795 | 11,072,790 |
| 3044169 | IgA Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.794 | 1,000 |
| 1001606 | ABO and Rh group post transfusion reaction panel - Blood | LOINC | TRUE |  | 0.793 | 0 |
| 36304271 | Microscopic observation [Presence] in Lower respiratory specimen by Acid fast stain.Kinyoun | LOINC | TRUE |  | 0.789 | 0 |
| 3030526 | Mycobacterium sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.789 | 162,980 |
| 1002448 | ABO and Rh group panel - Blood from Blood product unit | LOINC | TRUE |  | 0.787 | 0 |
| 1002387 | ABO and Rh group during infancy panel - Blood | LOINC | TRUE |  | 0.786 | 0 |
| 36660725 | Microscopic observation [Presence] in Sputum by Acid fast stain --3rd specimen | LOINC | TRUE |  | 0.786 | 0 |
| 3027744 | Microscopic observation [Identifier] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.786 | 123,230 |
| 4307445 | Acid fast bacilli culture | SNOMED | TRUE |  | 0.786 | 101,000 |
| 3016597 | I Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.786 | 0 |
| 3005910 | Mycobacterium avium ss paratuberculosis [Presence] in Stool by Acid fast stain.Ziehl-Neelsen | LOINC | TRUE |  | 0.783 | 0 |
| 36303760 | Microscopic observation [Presence] in Pleural fluid by Acid fast stain | LOINC | TRUE |  | 0.782 | 0 |
| 36659990 | Microscopic observation [Presence] in Sputum by Acid fast stain --2nd specimen | LOINC | TRUE |  | 0.781 | 0 |
| 36304858 | Microscopic observation [Presence] in Isolate by Acid fast stain | LOINC | TRUE |  | 0.780 | 0 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.774 | 45,060 |
| 1091059 | Erythrocytes [Presence] in Urine sediment | LOINC | TRUE |  | 0.773 | 0 |
| 1001526 | Blood group antigens panel - Red Blood Cells | LOINC | TRUE |  | 0.768 | 0 |
| 4015191 | Sputum culture for mycobacterium | SNOMED | TRUE |  | 0.764 | 0 |
| 21492788 | Serial sputum smears for diagnosing pulmonary tuberculosis panel - by Acid fast stain | LOINC | TRUE |  | 0.764 | 0 |
| 1002100 | ABO and Rh group post hematopoietic stem cell transplant panel - Blood | LOINC | TRUE |  | 0.753 | 0 |
| 3010213 | Para aminosalicylate [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.752 | 0 |
| 443363 | Acid-fast bacilli in sputum | SNOMED | TRUE |  | 0.749 | 0 |
| 3045142 | Bone marrow Pathology biopsy report | LOINC | TRUE |  | 0.747 | 10,470 |
| 1001651 | Rh antigens and K Ag panel - Blood | LOINC | TRUE |  | 0.744 | 0 |
| 4098070 | Blood group antibody screening | SNOMED | TRUE |  | 0.743 | 0 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.741 | 1,355,120 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 0.740 | 38,093,470 |
| 3003862 | Trimethoprim+Sulfamethoxazole [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.739 | 0 |
| 3015950 | Clofazimine [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.737 | 0 |
| 3029356 | Cefotaxime [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.737 | 0 |
| 4065776 | Urine culture - acid-fast bacilli | SNOMED | TRUE |  | 0.735 | 0 |
| 4264337 | Mycobacteria culture | SNOMED | TRUE |  | 0.735 | 451,430 |
| 1077392 | Presence of erythrocytes in urine | SNOMED | TRUE |  | 0.734 | 0 |
| 3007039 | Tobramycin [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.734 | 0 |
| 3011071 | Ethambutol [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.732 | 3,840 |
| 3005863 | Doxycycline [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.732 | 0 |
| 4016362 | Culture, acid-fast bacilli, concentration and isolation | SNOMED | TRUE |  | 0.729 | 6,179,430 |
| 4270018 | Mycobacteria microscopy, culture and sensitivities | SNOMED | TRUE |  | 0.727 | 0 |
| 3022242 | Isoniazid [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.725 | 3,840 |
| 3021883 | Trimethoprim [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.723 | 0 |
| 46235166 | Rifapentine [Susceptibility] by Method for Slow-growing mycobacteria | LOINC | TRUE |  | 0.723 | 0 |
| 4015189 | Microbial culture of sputum | SNOMED | TRUE |  | 0.723 | 8,660 |
| 40768802 | Bone marrow Pathology biopsy report Narrative | LOINC | TRUE |  | 0.717 | 0 |
| 36659890 | Mycobacterial identification panel - Specimen by Molecular genetics method | LOINC | TRUE |  | 0.712 | 0 |
| 4192429 | Bone marrow trephine examination | SNOMED | TRUE |  | 0.706 | 0 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.685 | 17,650 |
| 37392887 | Acid fast bacilli microscopy | SNOMED | TRUE |  | 0.680 | 0 |
| 40760874 | Microscopic exam [Interpretation] of Bone marrow by Cytology | LOINC | TRUE |  | 0.680 | 2,770 |
| 3042631 | Mycobacterium sp identified in Specimen | LOINC | TRUE |  | 0.676 | 2,450 |
| 4043761 | Bone marrow examination | SNOMED | TRUE |  | 0.668 | 803,960 |
| 3048879 | Bone marrow aspiration report | LOINC | TRUE |  | 0.667 | 6,490 |
| 44786882 | Other observations in Bone marrow Narrative | LOINC | TRUE |  | 0.664 | 0 |
| 40768791 | Bone Pathology biopsy report | LOINC | TRUE |  | 0.663 | 0 |
| 44786878 | Immunohistochemical stains in Bone marrow Narrative | LOINC | TRUE |  | 0.657 | 0 |
| 4094377 | Bone marrow laboratory procedure | SNOMED | TRUE |  | 0.651 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.651 | 0 |
| 40756845 | Macroscopic examination, dissection, and preparation of tissue for non-microscopic analytical studies (eg, nucleic acid-based molecular studies); in conjunction with a touch imprint, intraoperative consultation, or frozen section, each tis... (Deprecated) | CPT4 | TRUE |  | 0.640 | 2,720 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.638 | 57,870 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.638 | 0 |
| 2213280 | Level I - Surgical pathology, gross examination only | CPT4 | TRUE |  | 0.628 | 5,702,030 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.624 | 2,719,960 |
| 42869893 | Pathology report.section heading | LOINC | TRUE |  | 0.612 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.612 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1791 | -lab-läh |  |  | 167 | 153 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1792 | -tb-lh |  |  | 292 | 144 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mycobacterium tuberculosis [Susceptibility] in Specimen |
| 1793 | -tbpvr |  |  | 395 | 161 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mycobacterium [Presence] in Specimen by Acid fast stain |
| 1794 | -tbvivr |  |  | 131 | 86 | 100% | name | 100 |  |  |  |  |  |  |  |  | Acid fast stain and Mycobacteria culture panel - Specimen |
| 1795 | -tbvrvi |  |  | 10031 | 6360 | 100% | name | 100 |  |  | N[2634];A[44] |  |  |  |  |  | Acid fast stain and Mycobacteria culture panel - Specimen |
| 1796 | ab-bio-0 |  |  | 688 | 632 | 100% | name | 100 |  |  | N[162] |  |  |  | Arterial blood |  |  |
| 1797 | b-bio |  |  | 4573 | 3641 | 100% | name | 100 |  |  | N[1426] |  |  |  | Blood |  |  |
| 1798 | b-bio-0 |  |  | 86377 | 81951 | 100% | name | 100 |  |  | N[15092] |  |  |  | Blood |  |  |
| 1799 | b-biodna |  |  | 1564 | 1544 | 100% | name | 100 |  |  | N[662] |  |  |  | Blood |  |  |
| 1800 | b-biomam |  |  | 1562 | 1489 | 100% | name | 100 |  |  | N[75] |  |  |  | Blood |  |  |
| 1801 | b-biomamd |  |  | 1560 | 1486 | 100% | name | 100 |  |  | N[72] |  |  |  | Blood |  |  |
| 1802 | bio-nla-b |  |  | 2708 | 2632 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1803 | bio-nla-p |  |  | 2699 | 2625 | 100% | name | 100 |  |  |  |  |  |  |  | Upright (standing) |  |
| 1804 | bio-nla-s |  |  | 2694 | 2622 | 100% | name | 100 |  |  |  |  |  |  |  | Stimulation, stimulated |  |
| 1805 | bioctdna |  |  | 257 | 247 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1806 | biopctdna |  |  | 486 | 470 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1807 | biopdna |  |  | 3205 | 3197 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1808 | biopplasma |  |  | 111 | 110 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1809 | bla | % | % | 4769 | 1742 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0] AM[,0] MF[,0] | N[6];A[390] |  |  |  |  |  | Blasts/100 leukocytes in Blood |
| 1810 | bm-biopsia |  |  | 848 | 657 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow |  | Surgical pathology study in Bone marrow |
| 1811 | bzd |  |  | 146 | 56 | 100% | name | 100 |  |  |  | POS 30%, NEG 70% |  |  |  |  | Benzodiazepines [Presence] |
| 1812 | e-abo-rh |  |  | 19039 | 17822 | 100% | name | 100 |  |  |  | NEG 1% |  |  | Erythrocyte | Releasing hormone | ABO and Rh group [Type] in Blood |
| 1813 | e-aborh-t |  |  | 803 | 415 | 100% | name | 100 |  |  |  |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 1814 | e-aborhab |  |  | 140 | 140 | 100% | name | 100 |  |  |  |  |  |  | Erythrocyte |  | ABO and Rh group and Antibody screen panel - Blood |
| 1815 | e-aborhne |  |  | 374 | 273 | 100% | name | 100 |  |  |  |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 1816 | e-aborhsp |  |  | 12802 | 6254 | 100% | name | 100 |  |  |  |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 1817 | e-aborht |  |  | 132 | 71 | 100% | name | 100 |  |  |  |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 1818 | e-aborhvp |  |  | 2061 | 1465 | 100% | name | 100 |  |  | N[554] |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 1819 | e-abotark |  |  | 1658 | 1021 | 100% | name | 100 |  |  | N[70] |  |  |  | Erythrocyte |  | ABO group [Type] in Blood |
| 1820 | e-abovarm |  |  | 10069 | 4686 | 100% | name | 100 |  |  | N[613] |  |  |  | Erythrocyte |  | ABO group [Type] in Blood |
| 1821 | ex-tbvivr |  |  | 808 | 250 | 100% | name | 100 |  |  |  |  |  |  | Expectorate (sputum) |  | Acid fast stain and Mycobacteria culture panel - Sputum |
| 1822 | ex-tbvrvi |  |  | 16995 | 4296 | 100% | name | 100 |  |  | N[5169];A[586] |  |  |  | Expectorate (sputum) |  | Acid fast stain and Mycobacteria culture panel - Sputum |
| 1823 | l-bla | % | % | 10971 | 3261 | 100% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0, 0] | AF[,0] AM[,0] MF[,0] | A[899] |  |  |  | Leukocyte |  | Blasts/100 leukocytes in Blood |
| 1824 | l:e-abo-rh |  |  | 670 | 634 | 100% | name | 100 |  |  | N[46] |  |  |  |  | Releasing hormone | ABO and Rh group [Type] in Blood |
| 1825 | li-bio |  |  | 199 | 188 | 100% | name | 100 |  |  | N[39] |  |  |  | Cerebrospinal fluid |  |  |
| 1826 | ly-tbspota | spot/e6lymfos | spot/e6lymfos | 701 | 660 | 58% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 3, 10] |  | N[260];A[17];H[18] |  |  |  | Lymphocyte |  | Mycobacterium tuberculosis ESAT-6 stimulated gamma interferon spot forming cells [#/10^6 cells] in Blood |
| 1827 | ly-tbspota |  |  | 401 | 363 | 33% | name | 95.51 |  | AF[,25] AM[,25] | N[221] | BELOW 2% |  |  | Lymphocyte |  | Mycobacterium tuberculosis ESAT-6 stimulated gamma interferon spot forming cells in Blood |
| 1828 | ly-tbspotb | spot/e6lymfos | spot/e6lymfos | 701 | 660 | 60% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 2, 3, 16] |  | N[252];A[28];H[26] |  |  |  | Lymphocyte |  | Mycobacterium tuberculosis CFP-10 stimulated gamma interferon spot forming cells [#/10^6 cells] in Blood |
| 1829 | ly-tbspotb |  |  | 361 | 325 | 31% | name | 95.01 |  | AF[,25] AM[,25] | N[219];H[8] | BELOW 2% |  |  | Lymphocyte |  | Mycobacterium tuberculosis CFP-10 stimulated gamma interferon spot forming cells in Blood |
| 1830 | ly-tbspppd | spot/e6lymfos | spot/e6lymfos | 453 | 427 | 39% | name+unit+values | 0 | [0, 9, 23, 36, 66, 107, 161, 270, 531] |  | N[273] |  |  |  | Lymphocyte |  | Mycobacterium tuberculosis PPD stimulated gamma interferon spot forming cells [#/10^6 cells] in Blood |
| 1831 | ly-tbspppd |  |  | 607 | 558 | 52% | name+values | 57 | [0, 9, 19, 32, 59, 96, 132, 198, 330] |  | N[145];H[83] |  |  |  | Lymphocyte |  | Mycobacterium tuberculosis PPD stimulated gamma interferon spot forming cells [#/10^6 cells] in Blood |
| 1832 | p-aboabag | titre | titre | 366 | 38 | 76% | name+unit | 0 |  |  | N[166] |  |  |  | Plasma |  | A Ab.IgG [Titer] in Serum or Plasma |
| 1833 | p-aboabag |  |  | 114 | 23 | 24% | name | 100 |  |  | N[68] |  |  |  | Plasma |  | A Ab.IgG in Serum or Plasma |
| 1834 | p-aboabam | titre | titre | 565 | 214 | 83% | name+unit+values | 0 | [0, 0, 0, 1, 2, 4, 4, 16, 32] |  | N[218] |  |  |  | Plasma |  | A Ab.IgM [Titer] in Serum or Plasma |
| 1835 | p-aboabam |  |  | 116 | 24 | 17% | name | 100 |  |  | N[69] |  |  |  | Plasma |  | A Ab.IgM in Serum or Plasma |
| 1836 | p-aboabbg | titre | titre | 234 | 48 | 53% | name+unit | 0 |  |  | N[148] |  |  |  | Plasma |  | B Ab.IgG [Titer] in Serum or Plasma |
| 1837 | p-aboabbg |  |  | 211 | 21 | 47% | name | 100 |  |  | N[86] |  |  |  | Plasma |  | B Ab.IgG in Serum or Plasma |
| 1838 | p-aboabbm | titre | titre | 437 | 225 | 67% | name+unit+values | 0 | [0, 0, 0, 2, 4, 8, 8, 16, 32] |  | N[201] |  |  |  | Plasma |  | B Ab.IgM [Titer] in Serum or Plasma |
| 1839 | p-aboabbm |  |  | 213 | 22 | 33% | name | 100 |  |  | N[87] |  |  |  | Plasma |  | B Ab.IgM in Serum or Plasma |
| 1840 | p-bil-lap | umol/l | umol/l | 1420 | 378 | 36% | name+unit+values | 0 | [6, 13, 43, 67, 93, 127, 164, 200, 241] |  | N[857] |  |  |  | Plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 1841 | p-bil-lap |  |  | 2488 | 159 | 64% | name | 100 |  |  | N[2446] | BELOW 99% |  |  | Plasma |  | Bilirubin.total [Moles/volume] in Serum or Plasma |
| 1842 | p-hbcfdn |  |  | 3484 | 2816 | 100% | name | 100 |  |  | N[2732] |  |  |  | Plasma |  |  |
| 1843 | p-hbcfdna |  |  | 340 | 244 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |  |
| 1844 | p-laboratorio |  |  | 601 | 496 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  |  |
| 1845 | pt-biomam |  |  | 1496 | 1406 | 100% | name | 100 |  |  | N[211] |  |  |  | Patient |  |  |
| 1846 | pt-biop |  |  | 10293 | 9942 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Surgical pathology study in Tissue |
| 1847 | s-bio |  |  | 11747 | 10248 | 100% | name | 100 |  |  | N[3355] |  |  |  | Serum |  |  |
| 1848 | s-biol |  |  | 511 | 507 | 100% | name | 100 |  |  | N[190] |  |  |  | Serum |  |  |
| 1849 | s-biomam |  |  | 1563 | 1486 | 100% | name | 100 |  |  | N[78] |  |  |  | Serum |  |  |
| 1850 | s-tbetot |  |  | 604 | 547 | 87% | name | 100 |  |  | N[53] | POS 3%, NEG 19%, BELOW 71% |  |  | Serum |  | Tick borne encephalitis virus Ab [Units/volume] in Serum |
| 1851 | tbvrvi |  |  | 174 | 135 | 100% | name | 100 |  |  |  |  |  |  |  |  | Acid fast stain and Mycobacteria culture panel - Specimen |
| 1852 | u-bio |  |  | 2748 | 1792 | 100% | name | 100 |  |  | N[841] |  |  |  | Urine |  |  |
| 1853 | u-bld-o |  |  | 209 | 147 | 100% | name+values | 30.14 | [0, 0, 0, 0, 0, 0, 1, 2, 3] |  | N[176] | POS 22%, NEG 13% |  |  | Urine | Qualitative test (also semi-quantitative) | Blood [Presence] in Urine |
| 1854 | u-blod-0 |  |  | 1793 | 437 | 100% | name+values | 91.41 | [1, 1, 1, 2, 2, 2, 3, 3, 3] |  | N[1793] | POS 10%, NEG 4% |  |  | Urine |  | Blood [Presence] in Urine |
| 1855 | u-bzd |  |  | 143 | 10 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Benzodiazepines [Presence] in Urine |

