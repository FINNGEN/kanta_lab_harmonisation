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
Here is group 1140.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 40761570 | Nucleated cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 1.000 | 40,800 |
| 3041230 | Basic metabolic panel - Blood | LOINC | TRUE |  | 1.000 | 938,260 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 64,780 |
| 3027475 | Erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 1.000 | 91,870 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3000919 | Neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 79,580 |
| 3035880 | pH of Pleural fluid | LOINC | TRUE | [pH] | 1.000 | 82,250 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 7,525,580 |
| 3019473 | Protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 1.000 | 750,640 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 15,852,820 |
| 3052931 | Troponin T.cardiac [Presence] in Blood | LOINC | TRUE |  | 1.000 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 1.000 | 20,300 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 3,649,880 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 174,950 |
| 46235781 | Urea [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.968 | 0 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.964 | 52,460 |
| 3014792 | Clue cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.957 | 12,060 |
| 647478 | Clue cells [Presence] in Vaginal fluid by Gram stain | LOINC | FALSE |  | 0.955 | 0 |
| 3024641 | Urea nitrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.953 | 1,499,880 |
| 3010034 | Eosinophils/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.948 | 34,500 |
| 3022340 | Neutrophils/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.942 | 19,950 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.940 | 2,410 |
| 3040145 | Nucleated cells [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.939 | 28,940 |
| 46234826 | Other cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.938 | 88,370 |
| 3050238 | Crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.938 | 29,520 |
| 46234832 | Other cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.938 | 0 |
| 3042837 | Troponin T.cardiac [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.937 | 218,840 |
| 3041372 | Nucleated cells [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.935 | 108,960 |
| 3039497 | Nucleated cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.935 | 6,030 |
| 40761998 | Nucleated cells [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.934 | 22,960 |
| 3034204 | Urea [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.933 | 2,687,660 |
| 40762000 | Nucleated cells [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.931 | 4,430 |
| 1988206 | Nucleated cells [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*9/L | 0.930 | 0 |
| 3041408 | Nucleated cells [#/volume] in Peritoneal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.930 | 5,360 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.930 | 40,030 |
| 3012986 | Erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*9/L | 0.927 | 21,630 |
| 3041079 | Nucleated cells [#/volume] in Pleural fluid by Automated count | LOINC | TRUE | 10*9/L | 0.926 | 73,890 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.920 | 35,200 |
| 3010409 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.920 | 14,509,840 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.920 | 1,178,870 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.920 | 58,800 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.919 | 3,040,140 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.914 | 23,920 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.914 | 2,453,870 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.912 | 17,080 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.911 | 118,510 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.909 | 4,817,960 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.907 | 880,220 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.906 | 11,465,700 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.906 | 4,832,210 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 0.904 | 993,040 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.902 | 1,803,510 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.902 | 38,655,570 |
| 3015637 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 0.901 | 0 |
| 3047152 | Clue cells [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.901 | 85,900 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.900 | 48,290 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.899 | 24,690 |
| 3019298 | Eosinophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.899 | 89,410 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.898 | 0 |
| 43534077 | Urea [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.897 | 1,086,630 |
| 3004559 | Base deficit in Venous blood | LOINC | TRUE | mmol/L | 0.897 | 232,970 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.895 | 544,340 |
| 44786796 | Mononuclear cells [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.895 | 0 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.894 | 6,797,280 |
| 3022810 | Sodium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.893 | 1,226,520 |
| 3039815 | Urea [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.893 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 1,900 |
| 46234960 | Protein [Mass/volume] in Cerebral spinal fluid --3rd tube | LOINC | TRUE | kg/L | 0.892 | 0 |
| 3008855 | Leukocytes other/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.891 | 68,100 |
| 3031154 | Granulocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.891 | 40,790 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.890 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 46234959 | Protein [Mass/volume] in Cerebral spinal fluid --2nd tube | LOINC | TRUE | kg/L | 0.887 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3005207 | Neutrophils/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.886 | 1,400 |
| 3035611 | Eosinophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.886 | 31,280 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.885 | 421,865,550 |
| 3004437 | Lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.884 | 61,580 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 40758914 | Nucleated cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.883 | 85,350 |
| 3005124 | Urea [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.882 | 0 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3013682 | Urea nitrogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.881 | 237,270,300 |
| 3036243 | Potassium [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 9,793,470 |
| 3031178 | Nonhematic cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 645941 | Urea [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 46235202 | Protein [Mass/volume] in Cerebral spinal fluid --4th tube | LOINC | TRUE | kg/L | 0.880 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3023487 | Leukocytes [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.880 | 32,990 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.879 | 0 |
| 3016543 | Leukocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*6/L | 0.879 | 149,180 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 3033463 | Neutrophils [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.879 | 59,040 |
| 3032882 | Unidentified cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.879 | 0 |
| 3031467 | Mononuclear cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.879 | 0 |
| 3012720 | Neutrophils [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.878 | 0 |
| 46234958 | Protein [Mass/volume] in Cerebral spinal fluid --1st tube | LOINC | TRUE | g/L | 0.878 | 0 |
| 3030872 | Granulocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.878 | 2,800 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.878 | 410,617,930 |
| 3020853 | Mononuclear cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.877 | 48,480 |
| 3021855 | Mononuclear cells [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.877 | 4,680 |
| 3040893 | Potassium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.877 | 544,310 |
| 42868524 | Mononuclear cells/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.876 | 0 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.876 | 4,280 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.876 | 17,660 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.876 | 36,630 |
| 3028029 | Mesothelial cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.875 | 18,630 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.875 | 88,370 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.874 | 27,380 |
| 3029856 | Leukocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.873 | 6,270 |
| 3030884 | Polymorphonuclear cells [#/volume] in Cerebral spinal fluid | LOINC | FALSE |  | 0.872 | 53,660 |
| 3015094 | Leukocytes other/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.871 | 44,820 |
| 43534101 | Urea [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.871 | 0 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.871 | 107,300,520 |
| 3031142 | Granulocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.871 | 6,450 |
| 3017906 | Streptococcus pyogenes Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.871 | 5,070 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 46235833 | Other cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.869 | 4,090 |
| 3016487 | Eosinophils/Leukocytes in Pericardial fluid by Manual count | LOINC | TRUE | % | 0.869 | 2,760 |
| 3012610 | Eosinophils/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.868 | 0 |
| 3032893 | Mononuclear cells [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.868 | 172,770 |
| 3032894 | Unidentified cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.868 | 0 |
| 40765174 | Nucleated erythrocytes [#/volume] in Cerebral spinal fluid by Automated count | LOINC | TRUE | 10*6/L | 0.868 | 0 |
| 3023199 | Leukocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.867 | 73,380 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.867 | 9,610 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.867 | 20,710 |
| 3000541 | Mononuclear cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.865 | 6,570 |
| 3024271 | Mesothelial cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.865 | 21,010 |
| 3044364 | Nucleated erythrocytes [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.864 | 0 |
| 3014502 | Neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.863 | 2,658,390 |
| 44816705 | Nucleated cells [#/volume] in Dialysis fluid by Manual count | LOINC | TRUE | 10*6/L | 0.863 | 0 |
| 3021538 | Neutrophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.863 | 4,140 |
| 1761382 | Granulocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.863 | 0 |
| 3015187 | Cells [#/volume] in Synovial fluid by Manual count | LOINC | TRUE | 10*9/L | 0.861 | 12,520 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3008109 | Cells [#/volume] in Peritoneal fluid by Manual count | LOINC | TRUE | 10*9/L | 0.861 | 0 |
| 40765175 | Nucleated erythrocytes [#/volume] in Synovial fluid by Automated count | LOINC | TRUE | 10*6/L | 0.861 | 0 |
| 3020057 | Protein [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.861 | 1,940 |
| 3026514 | Neutrophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.861 | 36,630 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.860 | 0 |
| 1989222 | Leukocytes [#/volume] in Bronchoalveolar lavage by Automated count | LOINC | TRUE | 10*9/L | 0.860 | 0 |
| 21490733 | Potassium [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.860 | 365,070 |
| 3008359 | Neutrophils [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.860 | 9,840 |
| 3041071 | Nucleated cells [#/volume] in Dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.859 | 0 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.859 | 36,910 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3047130 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --3rd tube | LOINC | TRUE | 10*6/L | 0.859 | 0 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3046003 | Blasts/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.858 | 0 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.858 | 0 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 42868544 | Hantavirus puumala IgM Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.857 | 0 |
| 3010144 | Erythrocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.857 | 24,580 |
| 1989460 | Leukocytes [#/volume] in Bronchoalveolar lavage by Manual count | LOINC | TRUE | 10*9/L | 0.857 | 0 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.857 | 2,507,330 |
| 3018425 | Cells [#/volume] in Pleural fluid by Manual count | LOINC | TRUE | 10*9/L | 0.857 | 0 |
| 44786797 | Granulocytes [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.857 | 0 |
| 37169147 | Protein, total mass concentration in CSF | SNOMED | TRUE |  | 0.856 | 0 |
| 3040477 | Monocytes/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.856 | 0 |
| 3030251 | pH of Pleural fluid by Test strip | LOINC | TRUE | [pH] | 0.855 | 0 |
| 3043031 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --4th tube | LOINC | TRUE | 10*6/L | 0.855 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.855 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.854 | 562,590 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.854 | 16,821,960 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.854 | 127,870 |
| 3032916 | Mesothelial cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.853 | 1,700 |
| 46235775 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --1st tube | LOINC | TRUE | 10*6/L | 0.853 | 0 |
| 3001838 | Sodium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.853 | 32,160 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3032928 | Mesothelial cells [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.852 | 2,590 |
| 645971 | Hantavirus puumala IgM Ab [Measurement] in Serum | LOINC | FALSE |  | 0.852 | 0 |
| 1616922 | Base excess in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.851 | 0 |
| 3003181 | Sodium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.851 | 2,477,530 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.851 | 16,525,740 |
| 42868545 | Hantavirus puumala IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.851 | 0 |
| 3046467 | Erythrocytes [#/volume] in Cerebral spinal fluid by Manual count --2nd tube | LOINC | TRUE | 10*6/L | 0.849 | 0 |
| 3005532 | Lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.848 | 80,160 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.846 | 2,680 |
| 3038692 | Leukocytes other/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.846 | 22,950 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3022683 | Crystals [type] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.846 | 158,900 |
| 3000242 | Tau protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.845 | 0 |
| 46234828 | Other cells/Leukocytes in Pericardial fluid by Manual count | LOINC | TRUE | % | 0.845 | 0 |
| 37021492 | Other cells/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.845 | 0 |
| 3013823 | Potassium [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.845 | 2,130 |
| 3045768 | Protein and Glucose panel [Mass/volume] - Cerebral spinal fluid | LOINC | TRUE |  | 0.844 | 0 |
| 3028296 | Leukocytes other/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.844 | 6,970 |
| 3016038 | Potassium [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 589,080 |
| 1988100 | Leukocytes [#/volume] in Peritoneal dialysis fluid by Automated count | LOINC | TRUE | 10*9/L | 0.844 | 0 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.843 | 34,440 |
| 3040562 | Leukocytes [#/volume] in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | 10*9/L | 0.843 | 0 |
| 3005184 | Globulin [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | g/L | 0.843 | 0 |
| 3028880 | Blasts/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.842 | 0 |
| 3028949 | Nucleated cells [#/volume] in Bronchial specimen by Manual count | LOINC | TRUE | 10*6/L | 0.842 | 6,880 |
| 46235895 | Troponin I.cardiac [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.841 | 0 |
| 3023001 | Base excess in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.840 | 275,340 |
| 3007435 | Base excess in Venous cord blood by calculation | LOINC | TRUE | mmol/L | 0.840 | 114,250 |
| 1988274 | Cells Counted Total [#] in Bronchoalveolar lavage | LOINC | TRUE | 1 | 0.839 | 0 |
| 37173653 | Puumala virus IgG antibody in serum immunoassay qualitative result | SNOMED | TRUE |  | 0.838 | 0 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.834 | 0 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.834 | 6,710 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 0.833 | 116,475,150 |
| 649469 | Hantavirus puumala IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.833 | 0 |
| 3008051 | Streptococcus pyogenes Ag [Presence] in Specimen | LOINC | TRUE |  | 0.832 | 33,370 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.832 | 124,890 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.832 | 0 |
| 3041780 | Neutrophils/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.831 | 6,270 |
| 37174432 | Clue cells in high vaginal swab microscopy qualitative result | SNOMED | TRUE |  | 0.831 | 0 |
| 1259598 | Other cells/Leukocytes in Bronchoalveolar lavage by Manual count | LOINC | TRUE | % | 0.830 | 0 |
| 3010329 | Base excess standard in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.827 | 0 |
| 36661377 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by Sequencing | LOINC | TRUE |  | 0.826 | 101,230 |
| 706160 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.826 | 220,570 |
| 37172919 | Troponin T mass concentration in plasma | SNOMED | TRUE |  | 0.825 | 0 |
| 3006454 | Hantavirus puumala IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.824 | 0 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.821 | 0 |
| 37172285 | Troponin T mass concentration in serum | SNOMED | TRUE |  | 0.821 | 0 |
| 3043112 | pH of Pericardial fluid | LOINC | TRUE | [pH] | 0.820 | 3,100 |
| 3964760 | Hantavirus puumala IgM Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.820 | 0 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.818 | 242,730 |
| 3002949 | Streptococcus pyogenes Ag [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.818 | 0 |
| 4030799 | Blood gases, capillary measurement | SNOMED | TRUE |  | 0.817 | 7,160 |
| 4136739 | Pleural fluid pH measurement | SNOMED | TRUE |  | 0.817 | 0 |
| 3021990 | Hantavirus puumala IgG+IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.816 | 0 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.816 | 0 |
| 1989461 | Erythrocytes [#/volume] in Bronchoalveolar lavage by Manual count | LOINC | TRUE | 10*12/L | 0.816 | 0 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.816 | 295,160 |
| 1988099 | Erythrocytes [#/volume] in Bronchoalveolar lavage by Automated count | LOINC | TRUE | 10*12/L | 0.813 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.813 | 0 |
| 40763543 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.812 | 1,129,550 |
| 3964796 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.811 | 0 |
| 645624 | Troponin T.cardiac [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.811 | 0 |
| 3966530 | Hantavirus puumala IgG Ab [Presence] in Serum or Plasma by Line blot | LOINC | TRUE |  | 0.810 | 0 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.810 | 1,516,890 |
| 3016012 | Hantavirus puumala IgM Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.809 | 0 |
| 36303858 | Crystals [Presence] in Urine | LOINC | TRUE |  | 0.809 | 1,940 |
| 1469835 | Neutrophils/cells in Bronchoalveolar lavage | LOINC | TRUE | % | 0.809 | 0 |
| 3018121 | Streptococcus pyogenes Ag [Presence] in Serum | LOINC | TRUE |  | 0.808 | 0 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.807 | 3,919,530 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 0.805 | 554,540 |
| 3005020 | Calcium carbonate crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.800 | 0 |
| 3040711 | Drugs identified in Urine | LOINC | TRUE |  | 0.797 | 700,180 |
| 42869631 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.794 | 0 |
| 3036363 | Urate crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.792 | 24,490 |
| 3964676 | Basic metabolic and hematocrit panel - Blood | LOINC | TRUE |  | 0.790 | 0 |
| 3023037 | pH of Peritoneal fluid | LOINC | TRUE | [pH] | 0.789 | 68,040 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 0.789 | 1,972,810 |
| 3000430 | Pyrophosphate crystals [Presence] in Synovial fluid by Light microscopy | LOINC | TRUE |  | 0.788 | 11,990 |
| 3034639 | Hemoglobin A1c [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.787 | 212,050 |
| 4326400 | Crystal identification of synovial fluid | SNOMED | TRUE |  | 0.787 | 10,540 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.787 | 0 |
| 3016879 | Cocaine [Presence] in Urine | LOINC | TRUE |  | 0.786 | 14,571,980 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.784 | 765,260 |
| 3045918 | Clue cells [#/area] in Vaginal fluid by Microscopy low power field | LOINC | TRUE | /[LPF] | 0.784 | 18,510 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 0.783 | 9,018,420 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.781 | 83,690 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.780 | 0 |
| 42869632 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.779 | 0 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.778 | 71,900 |
| 3031587 | Crystals [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.772 | 76,000 |
| 36304662 | Troponin T.cardiac [Interpretation] in Serum or Plasma Qualitative by High sensitivity method | LOINC | TRUE |  | 0.768 | 303,020 |
| 646786 | Synthetic opioids [Presence] in Urine | LOINC | FALSE |  | 0.767 | 0 |
| 42869627 | Hemoglobin A2/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.767 | 0 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.766 | 252,300 |
| 3661627 | Serum metabolic panel | SNOMED | TRUE |  | 0.757 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.752 | 1,655,540 |
| 3019347 | Crystals [type] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.749 | 58,630 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.748 | 1,095,870 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.747 | 2,300,850 |
| 37398307 | Sample microscopy - clue cells | SNOMED | TRUE |  | 0.747 | 13,860 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.745 | 0 |
| 3011241 | Epithelial cells [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.742 | 3,590 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.741 | 0 |
| 2212090 | Basic metabolic panel (Calcium, total) This panel must include the following: Calcium, total (82310) Carbon dioxide (bicarbonate) (82374) Chloride (82435) Creatinine (82565) Glucose (82947) Potassium (84132) Sodium (84295) Urea nitrogen (BUN) (84520) | CPT4 | TRUE |  | 0.741 | 475,502,670 |
| 3051445 | Crystals [type] in Peritoneal fluid by Light microscopy | LOINC | TRUE |  | 0.738 | 0 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.737 | 207,270 |
| 21493904 | pH of Lower respiratory specimen | LOINC | TRUE | [pH] | 0.736 | 0 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.735 | 0 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.733 | 0 |
| 3008065 | pH of Synovial fluid | LOINC | TRUE | [pH] | 0.732 | 8,110 |
| 3022035 | Basic metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.731 | 4,632,130 |
| 3006343 | Basic metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.730 | 20,170 |
| 40770970 | pH of Pericardial fluid by Test strip | LOINC | TRUE | [pH] | 0.729 | 0 |
| 1260092 | Basic metabolic with hemoglobin and hematocrit panel - Blood | LOINC | TRUE |  | 0.724 | 0 |
| 3016098 | Osmolality of Pleural fluid | LOINC | TRUE | mmol/kg | 0.723 | 0 |
| 2212089 | Basic metabolic panel (Calcium, ionized) This panel must include the following: Calcium, ionized (82330) Carbon dioxide (bicarbonate) (82374) Chloride (82435) Creatinine (82565) Glucose (82947) Potassium (84132) Sodium (84295) Urea Nitrogen (BUN) (84520) | CPT4 | TRUE |  | 0.717 | 17,103,930 |
| 3661905 | Comprehensive metabolic panel | SNOMED | TRUE |  | 0.714 | 204,470,460 |
| 3017758 | pH of Cerebral spinal fluid | LOINC | TRUE | [pH] | 0.706 | 70,670 |
| 3029735 | Chlamydia sp Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.699 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.693 | 15,520 |
| 3047074 | Bacteria [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.693 | 14,770 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.686 | 220,360 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.659 | 1,518,890 |
| 4306239 | International normalized ratio | SNOMED | TRUE |  | 0.617 | 3,956,220 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.605 | 72,776,170 |
| 4261078 | Calculation of international normalized ratio | SNOMED | TRUE |  | 0.596 | 92,593,680 |
| 4306576 | International normalized ratio within reference range | SNOMED | TRUE |  | 0.590 | 34,900 |
| 21491379 | Acenocoumarol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.588 | 0 |
| 3034698 | Nitrate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.581 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.571 | 7,019,740 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6300 | -crppikatesti |  |  | 314 | 150 | 100% | name+values | 17.52 | [1.2, 2.1, 3.5, 6.4, 10, 16, 26, 41, 85] |  |  | BELOW 16% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 6301 | b-kalium,pikatesti,veri | mmol/l | mmol/l | 371 | 299 | 100% | name+unit+values | 0 | [3.5, 3.7, 3.8, 4, 4, 4.1, 4.2, 4.3, 4.6] |  | A[28] |  |  |  | Blood |  | Potassium [Moles/volume] in Blood |
| 6302 | b-kreatiniini,pikatesti,veri | umol/l | umol/l | 379 | 308 | 100% | name+unit+values | 0 | [67, 74, 80, 86, 93, 100, 114, 127, 161] |  | A[161] |  |  |  | Blood |  | Creatinine [Moles/volume] in Blood |
| 6303 | b-natrium,pikatesti,veri | mmol/l | mmol/l | 370 | 297 | 100% | name+unit+values | 0 | [135, 137, 138, 139, 140, 140, 141, 142, 143] |  | A[76] |  |  |  | Blood |  | Sodium [Moles/volume] in Blood |
| 6304 | clue-solut,vaginaeritteestä |  |  | 112 | 90 | 100% | name | 100 |  |  | A[41] | POS 34%, NEG 61% |  |  |  |  | Clue cells [Presence] in Vaginal fluid |
| 6305 | covid-19,vieritesti |  |  | 266 | 238 | 100% | name | 100 |  |  |  | POS 17%, NEG 80% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay |
| 6306 | crp-pikatesti | mg/l | mg/l | 363 | 232 | 85% | name+unit+values | 0 | [5, 5, 5, 7, 8, 12, 17, 26, 42] | AF[0,10] | N[295];A[61];H[7] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 6307 | emäsylimäärä,laskimoverestä,pikatesti | mmol/l | mmol/l | 528 | 386 | 53% | name+unit+values | 0 | [0, 1, 1, 2, 2, 3, 4, 5, 8] |  | A[251] |  |  |  |  |  | Base excess in Venous blood |
| 6308 | emäsylimäärä,laskimoverestä,pikatesti |  |  | 471 | 342 | 47% | name+values | 21.02 | [-10, -8, -6, -5, -4, -3, -3, -2, -2] |  | A[287] |  |  |  |  |  | Base excess in Venous blood |
| 6309 | eosinofiilit,pleuraneste | % | % | 335 | 243 | 78% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 2, 3, 6] |  |  |  |  |  |  |  | Eosinophils/100 leukocytes in Pleural fluid |
| 6310 | erytrosyytit,selkäydinneste | e6/l | e6/l | 105 | 102 | 83% | name+unit+values | 0 | [0, 0, 0, 0, 1, 3, 10, 62, 330] |  | A[48] |  |  |  |  |  | Erythrocytes [#/volume] in Cerebral spinal fluid |
| 6311 | happamuusaste,pleuraneste |  |  | 231 | 155 | 90% | name+values | 16.02 | [7.11, 7.27, 7.32, 7.36, 7.39, 7.42, 7.44, 7.47, 7.5] |  |  |  |  |  |  |  | pH of Pleural fluid |
| 6312 | happoemästasejahappi,kapillaariverestä,pikatesti |  |  | 115 | 101 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas panel - Capillary blood |
| 6313 | hba1cpikatesti |  |  | 315 | 236 | 82% | name+values | 0.95 | [41, 44, 46, 49, 52, 56, 60, 65, 72] |  | N[191] |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood |
| 6314 | hemoglobiini,pikatesti,veri | g/l | g/l | 402 | 365 | 79% | name+unit+values | 0 | [113, 121, 128, 133, 136, 141, 144, 149, 156] |  | A[84];L[20] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 6315 | hemoglobiini,pikatesti,veri |  |  | 106 | 73 | 21% | name+values | 2.83 | [87, 98, 107, 115, 119, 123, 129, 137, 143] |  | N[14] |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 6316 | inrvieritesti | inr | inr | 244 | 23 | 92% | name+unit | 1.23 |  |  |  |  |  |  |  |  | INR in Blood |
| 6317 | itsetehtävätnt-pikatesti |  |  | 321 | 278 | 100% | name | 100 |  |  | N[321] | NEG 51%, BELOW 23% |  |  |  |  | Troponin T.cardiac [Presence] in Blood |
| 6318 | kalium,pikatesti,veri | mmol/l | mmol/l | 211 | 195 | 94% | name+unit+values | 0 | [3.6, 3.7, 3.8, 3.9, 4, 4.1, 4.2, 4.3, 4.5] |  | N[6];H[6] |  |  |  |  |  | Potassium [Moles/volume] in Blood |
| 6319 | kemianperustutkimukset,pikatesti |  |  | 258 | 177 | 100% | name | 100 |  |  |  |  |  |  |  |  | Basic metabolic panel - Blood |
| 6320 | kiteet(kval),nivelnesteestä |  |  | 222 | 163 | 100% | name | 100 |  |  |  | POS 9%, NEG 77% |  |  |  |  | Crystals [Presence] in Synovial fluid |
| 6321 | kiteet(kval)nivelneste |  |  | 235 | 162 | 100% | name | 100 |  |  |  | NEG 16% |  |  |  |  | Crystals [Presence] in Synovial fluid |
| 6322 | kreatiniini,pikatesti,veri | umol/l | umol/l | 226 | 206 | 100% | name+unit+values | 0 | [54, 60, 66, 70, 75, 79, 87, 99, 127] |  | A[13];L[13];H[37] |  |  |  |  |  | Creatinine [Moles/volume] in Blood |
| 6323 | mononukleaarisetsolut,peritoneaalidialyysineste | % | % | 147 | 17 | 61% | name+unit | 0 |  |  |  |  |  |  |  |  | Mononuclear cells/100 leukocytes in Peritoneal dialysis fluid |
| 6324 | muutsolut,askitesneste |  |  | 174 | 79 | 69% | name | 100 |  |  |  |  |  |  |  |  | Other cells/100 leukocytes in Peritoneal fluid |
| 6325 | muutsolut,peritoneaalidialyysineste |  |  | 215 | 29 | 100% | name | 100 |  |  |  |  |  |  |  |  | Other cells/100 leukocytes in Peritoneal dialysis fluid |
| 6326 | muutsolut,pleuraneste |  |  | 226 | 152 | 70% | name | 100 |  |  |  |  |  |  |  |  | Other cells/100 leukocytes in Pleural fluid |
| 6327 | natrium,pikatesti,veri | mmol/l | mmol/l | 198 | 183 | 94% | name+unit+values | 0 | [133, 136, 138, 139, 140, 140, 141, 141, 142] |  | A[10];L[31] |  |  |  |  |  | Sodium [Moles/volume] in Blood |
| 6328 | neutrofiilit,pleuraneste | % | % | 348 | 252 | 80% | name+unit+values | 0 | [2, 4, 6, 10, 15, 24, 36, 59, 82] |  |  |  |  |  |  |  | Neutrophils/100 leukocytes in Pleural fluid |
| 6329 | proteiini,selkäydinnesteestä | g/l | g/l | 126 | 113 | 100% | name+unit+values | 0 | [0.27, 0.33, 0.36, 0.4, 0.44, 0.48, 0.58, 0.73, 1.26] |  | A[57] |  |  |  |  |  | Protein [Mass/volume] in Cerebral spinal fluid |
| 6330 | s-puumalavirus,igmpikatesti |  |  | 275 | 252 | 100% | name | 100 |  |  | N[51];A[42] | POS 15%, NEG 65% |  |  | Serum |  | Puumala virus IgM Ab [Presence] in Serum |
| 6331 | s-puumalavirus,igmpikatesti,myyräkuume |  |  | 163 | 127 | 100% | name | 100 |  |  | A[27] | POS 17%, NEG 67% |  |  | Serum |  | Puumala virus IgM Ab [Presence] in Serum |
| 6332 | solut,askitesneste | e6/l | e6/l | 132 | 79 | 93% | name+unit+values | 0 | [113, 140, 184, 229, 337, 457, 786, 1463, 3864] |  |  |  |  |  |  |  | Nucleated cells [#/volume] in Peritoneal fluid |
| 6333 | solut,bronkoalveolaarineste | e6/l | e6/l | 236 | 225 | 98% | name+unit+values | 0 | [106, 149, 199, 249, 312, 410, 501, 637, 804] |  |  |  |  |  |  |  | Nucleated cells [#/volume] in Bronchoalveolar lavage |
| 6334 | solut,nivelneste | e6/l | e6/l | 891 | 596 | 82% | name+unit+values | 0 | [120, 251, 508, 1215, 3074, 5952, 10180, 19260, 40100] |  | A[566] |  |  |  |  |  | Nucleated cells [#/volume] in Synovial fluid |
| 6335 | solut,nivelneste |  |  | 199 | 167 | 18% | name | 100 |  |  |  |  |  |  |  |  | Nucleated cells [#/volume] in Synovial fluid |
| 6336 | solut,nivelnesteestä |  |  | 173 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  | Nucleated cells [#/volume] in Synovial fluid |
| 6337 | solut,peritoneaalidialyysineste | e6/l | e6/l | 181 | 19 | 85% | name+unit | 0 |  |  |  |  |  |  |  |  | Nucleated cells [#/volume] in Peritoneal dialysis fluid |
| 6338 | solut,pleuraneste | e6/l | e6/l | 235 | 173 | 81% | name+unit+values | 0 | [162, 261, 408, 597, 870, 1171, 1683, 2433, 4080] |  |  |  |  |  |  |  | Nucleated cells [#/volume] in Pleural fluid |
| 6339 | solut,selkäydinneste |  |  | 461 | 397 | 100% | name | 100 |  |  | N[12] |  |  |  |  |  | Nucleated cells [#/volume] in Cerebral spinal fluid |
| 6340 | sterpapikatesti |  |  | 213 | 190 | 100% | name | 100 |  |  | N[153] | NEG 92% |  |  |  |  | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay |
| 6341 | strepa-pikatesti,tth |  |  | 164 | 119 | 100% | name | 100 |  |  | N[132];NEG[25] | POS 13%, NEG 73% |  |  |  |  | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay |
| 6342 | troponiini,pikatesti,veri |  |  | 421 | 352 | 91% | name | 100 |  |  |  | BELOW 98% |  |  |  |  | Troponin [Mass/volume] in Blood |
| 6343 | u-huume,vieritesti |  |  | 102 | 51 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Drugs of abuse [Presence] in Urine |
| 6344 | urea,pikatesti | mmol/l | mmol/l | 259 | 176 | 100% | name+unit+values | 0 | [3.5, 4.5, 5, 5.6, 6.2, 6.7, 7.1, 7.9, 9.7] |  | A[67] |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma |

