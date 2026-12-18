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
Here is group 48.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3024561 | Albumin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 246,772,240 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,355,120 |
| 3027953 | Aldolase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 427,700 |
| 3016771 | Amylase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 7,957,750 |
| 42870305 | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 0 |
| 42870306 | Alkaline phosphatase.intestinal 3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 0 |
| 3035062 | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 2,690 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 16,160 |
| 3036185 | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 44,200 |
| 1091762 | Alpha 1 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 1092292 | Alpha 2 globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 1.000 | 0 |
| 3012133 | Amylase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 1.000 | 141,670 |
| 3017315 | Amylase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 1.000 | 26,340 |
| 3015401 | Amylase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 1.000 | 49,570 |
| 3011912 | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 42,660 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 1.000 | 30,113,660 |
| 43533860 | Galactose-alpha-1,3-galactose (Alpha-Gal) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 24,840 |
| 3045209 | Lutropin/Follitropin [Ratio] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3034485 | Albumin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.972 | 18,042,310 |
| 3028348 | Apolipoprotein A-I/Apolipoprotein B [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.968 | 15,930 |
| 3044947 | aPTT.lupus sensitive in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.968 | 11,420 |
| 46236951 | Amylase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.965 | 25,350 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.964 | 11,270 |
| 42868742 | Amylase.pancreatic [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.954 | 0 |
| 3005685 | Amylase.salivary [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.949 | 6,430 |
| 3002812 | Albumin/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*3 | 0.945 | 77,890 |
| 3037884 | Follitropin/Lutropin [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.940 | 0 |
| 3016417 | Amylase.pancreatic [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.939 | 13,270 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.937 | 0 |
| 3014729 | Amylase.P1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.935 | 0 |
| 3019396 | Amylase.pancreatic [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.935 | 0 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.933 | 702,620 |
| 3016625 | Amylase S1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.933 | 0 |
| 3048601 | Amylase.pancreatic [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.932 | 6,020 |
| 3038606 | aPTT.lupus insensitive in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.932 | 0 |
| 3000819 | Albumin/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.931 | 137,720 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.930 | 233,686,740 |
| 3020682 | Albumin/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.929 | 547,330 |
| 3004155 | Amylase S2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.924 | 0 |
| 3015322 | Alpha 1 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.922 | 2,246,980 |
| 3001415 | Amylase [Enzymatic activity/volume] in 24 hour Urine | LOINC | TRUE | U/L | 0.921 | 0 |
| 649500 | Albumin/Creatinine [Measurement] in Urine | LOINC | FALSE |  | 0.920 | 0 |
| 3005229 | Alpha 2 globulin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.919 | 2,244,770 |
| 3000570 | Elastase.pancreatic [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 0.919 | 119,170 |
| 37173201 | Albumin/creatinine mass concentration ratio in urine | SNOMED | TRUE |  | 0.917 | 0 |
| 3009039 | Amylase.P2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.916 | 0 |
| 40771878 | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting | LOINC | TRUE | U/L | 0.915 | 0 |
| 40759157 | Apolipoprotein B/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.914 | 0 |
| 3037597 | Macroamylase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.910 | 1,180 |
| 3007783 | Galactose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.908 | 0 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.907 | 0 |
| 3040995 | Amylase [Enzymatic activity/volume] in 12 hour Urine | LOINC | TRUE | U/L | 0.904 | 0 |
| 3036705 | Amylase [Enzymatic activity/volume] in 2 hour Urine | LOINC | TRUE | U/L | 0.904 | 0 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.903 | 64,100 |
| 1002269 | aPTT.lupus sensitive in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | s | 0.898 | 61,100 |
| 40757478 | Albumin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.898 | 613,550 |
| 46235718 | Delta aPTT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.898 | 0 |
| 3028622 | Alkaline phosphatase.lung [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.897 | 0 |
| 3010316 | Galactose [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.897 | 0 |
| 46235897 | Albumin/Creatinine [Ratio] in 24 hour Urine | LOINC | TRUE | g/mol | 0.896 | 0 |
| 3029937 | Albumin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.896 | 535,060 |
| 3042436 | aPTT in Platelet poor plasma by Coagulation assay --baseline | LOINC | TRUE | s | 0.894 | 0 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.894 | 71,900 |
| 3965752 | Albumin [Mass/volume] in Serum or Plasma by Nephelometry | LOINC | TRUE | g/L | 0.893 | 0 |
| 3032449 | Aldolase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.891 | 0 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.891 | 3,020 |
| 42870307 | Alkaline phosphatase.placental 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.890 | 0 |
| 3002000 | Albumin [Mass/volume] in Specimen | LOINC | TRUE | g/L | 0.889 | 20,960 |
| 40766287 | aPTT actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.889 | 0 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.888 | 17,390 |
| 3045498 | Galactose [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.888 | 0 |
| 646542 | Albumin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.888 | 0 |
| 3003279 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma by Heat stability | LOINC | TRUE | U/L | 0.885 | 0 |
| 3030968 | Amylase [Enzymatic activity/volume] in Urine collected for unspecified duration | LOINC | TRUE | U/L | 0.884 | 0 |
| 3046055 | Albumin [Presence] in Body fluid | LOINC | TRUE |  | 0.884 | 0 |
| 3008691 | Amylase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.883 | 110,530 |
| 1260115 | Albumin [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | g/L | 0.882 | 0 |
| 3021162 | Amylase [Enzymatic activity/volume] in Specimen | LOINC | TRUE | U/L | 0.882 | 11,860 |
| 3039730 | Alkaline phosphatase.intestinal 3/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.882 | 0 |
| 3009827 | Alpha-2-Macroglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.882 | 117,980 |
| 3045509 | PT and aPTT panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.882 | 160,480 |
| 3043739 | Amylase [Enzymatic activity/volume] in Pericardial fluid | LOINC | TRUE | U/L | 0.881 | 0 |
| 36031617 | aPTT.lupus sensitive.factor substitution in Platelet poor plasma by Coagulation assay --1H post incubation with 1:1 normal plasma | LOINC | TRUE | s | 0.880 | 0 |
| 3045368 | Cholesterol in LDL/Apolipoprotein B [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.880 | 0 |
| 3039488 | Alkaline phosphatase.intestinal 2/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.880 | 0 |
| 40759156 | Apolipoprotein A-I/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.879 | 0 |
| 36032410 | aPTT.lupus sensitive.factor substitution in Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE | s | 0.878 | 0 |
| 36305571 | Albumin goal [Mass/volume] Serum or Plasma | LOINC | TRUE |  | 0.877 | 0 |
| 46235169 | Amylase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.876 | 59,400 |
| 1450376 | Amylase enzyme activity in urine | SNOMED | TRUE |  | 0.876 | 0 |
| 3005166 | Alpha 1 globulin [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.875 | 55,930 |
| 3026285 | Alpha 1 antitrypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.873 | 522,450 |
| 3049125 | Alpha-1-Microglobulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.873 | 0 |
| 3038812 | Alkaline phosphatase.liver 1 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.872 | 0 |
| 3010541 | Alpha 2 globulin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.871 | 55,520 |
| 3000837 | Albumin/Creatinine [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.871 | 19,700 |
| 645998 | Albumin [Measurement] in Urine | LOINC | FALSE |  | 0.871 | 0 |
| 3052968 | aPTT in Platelet poor plasma by Coagulation assay --after addition of APC | LOINC | TRUE | s | 0.870 | 10,610 |
| 37170103 | Amylase arbitrary concentration in pleural fluid | SNOMED | TRUE |  | 0.870 | 0 |
| 3028286 | Albumin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | g/L | 0.869 | 1,860,420 |
| 3043798 | Albumin [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.869 | 15,160 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.869 | 0 |
| 3040652 | Amylase [Units/volume] in 24 hour Urine | LOINC | TRUE | [dye'U] | 0.869 | 0 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.868 | 0 |
| 3042572 | Alkaline phosphatase.liver 2 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 0 |
| 37171037 | Aldolase enzyme activity in serum | SNOMED | TRUE |  | 0.865 | 0 |
| 3026942 | Alkaline phosphatase.liver 2/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.865 | 2,620 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.865 | 72,776,170 |
| 3021434 | Alkaline phosphatase.liver 1/Alkaline phosphatase.total in Serum or Plasma | LOINC | TRUE | % | 0.864 | 2,710 |
| 3001802 | Microalbumin/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.864 | 17,752,190 |
| 3043024 | Amylase [Presence] in Body fluid | LOINC | TRUE |  | 0.862 | 0 |
| 3018519 | Aldolase [Enzymatic activity/volume] in Red Blood Cells | LOINC | TRUE | 10*3.U/L | 0.862 | 0 |
| 3025313 | Albumin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.861 | 529,700 |
| 4166837 | Amylase measurement, pleural fluid | SNOMED | TRUE |  | 0.861 | 0 |
| 44816883 | Amylase [Enzymatic activity/volume] in Saliva (oral fluid) | LOINC | TRUE | U/L | 0.860 | 0 |
| 3004142 | Amylase [Enzymatic activity/volume] in Synovial fluid | LOINC | TRUE | U/L | 0.860 | 0 |
| 3008877 | Alpha-1-acid glycoprotein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.859 | 0 |
| 3048752 | Lipase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.859 | 1,500 |
| 40763956 | Albumin [Mass/volume] in Serum or Plasma from Fetus | LOINC | TRUE | g/L | 0.859 | 5,520 |
| 3046505 | Aldolase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.858 | 0 |
| 1002443 | aPTT.lupus sensitive.excess phospholipid in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | s | 0.855 | 0 |
| 3016436 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 11,396,950 |
| 3011288 | Drugs identified in Urine by Screen method Nominal | LOINC | TRUE |  | 0.854 | 817,190 |
| 3045800 | Lipoprotein.beta/Lipoprotein.alpha [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 13,400 |
| 3000235 | Alkaline phosphatase.placental [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.853 | 11,240 |
| 3050954 | Galactose [Moles/volume] in DBS | LOINC | TRUE | mmol/L | 0.853 | 0 |
| 1002376 | aPTT.lupus sensitive.excess phospholipid actual/normal in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | % | 0.852 | 0 |
| 3012516 | Albumin [Mass/volume] in Urine | LOINC | TRUE | g/L | 0.851 | 18,841,060 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.851 | 3,902,940 |
| 3009214 | Lutropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.851 | 2,042,340 |
| 4019563 | Follitropin/lutropin ratio measurement | SNOMED | TRUE |  | 0.851 | 0 |
| 647582 | Lutropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.851 | 0 |
| 3012326 | Beta galactosidase IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.850 | 0 |
| 1469937 | Drugs tested for in Urine by Screen method | LOINC | TRUE |  | 0.849 | 0 |
| 3026848 | Alpha subunit [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.848 | 10,230 |
| 3023878 | aPTT.inhibitor sensitive in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.848 | 231,700 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.848 | 13,290 |
| 1091804 | Beta globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.847 | 0 |
| 3044002 | Follitropin and Lutropin panel [Units/volume] - Serum or Plasma | LOINC | TRUE |  | 0.846 | 1,700 |
| 3017341 | Amylase [Enzymatic activity/volume] in Amniotic fluid | LOINC | TRUE | U/L | 0.844 | 0 |
| 1175184 | Apolipoprotein CIII-0/Apolipoprotein CIII-2 [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.842 | 0 |
| 3045490 | Galactose [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.840 | 0 |
| 3052634 | Cholesterol/Apolipoprotein B [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.840 | 0 |
| 3023596 | Amphetamines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.839 | 8,191,070 |
| 1176197 | Apolipoprotein CIII-1/Apolipoprotein CIII-2 [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.839 | 0 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.839 | 295,160 |
| 3018060 | Cocaine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.837 | 5,203,540 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.837 | 25,430,930 |
| 3039375 | aPTT.factor sensitive in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.836 | 0 |
| 3005783 | Lactate dehydrogenase 1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.835 | 1,060 |
| 3010582 | Lutropin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE |  | 0.834 | 0 |
| 3036634 | Albumin [Presence] in 24 hour Urine by Electrophoresis | LOINC | TRUE |  | 0.833 | 29,280 |
| 3010043 | Alpha 2 globulin [Mass/volume] in Body fluid by Electrophoresis | LOINC | TRUE | g/L | 0.833 | 146,640 |
| 3965135 | Galactose-alpha-1,3-galactose (Alpha-Gal) IgE Ab [Presence] in Serum by Radioallergosorbent test (RAST) | LOINC | TRUE |  | 0.833 | 0 |
| 3011402 | Methamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.832 | 246,110 |
| 4108431 | Albumin/creatinine ratio measurement | SNOMED | TRUE |  | 0.832 | 2,174,500 |
| 3017861 | Lactate dehydrogenase 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.832 | 21,760 |
| 3014791 | Apolipoprotein B [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.831 | 559,670 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.831 | 0 |
| 1259791 | Lupus anticoagulant aPTT screening panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.831 | 0 |
| 3036078 | Lutropin [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.830 | 150,640 |
| 3019460 | Gelatin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.830 | 2,260 |
| 3009059 | Enolase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.829 | 0 |
| 42529220 | Lutropin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.827 | 25,920 |
| 3023323 | Follitropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.827 | 2,568,390 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.827 | 0 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.824 | 0 |
| 3006769 | Lactate dehydrogenase 3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.823 | 0 |
| 3033893 | Apple IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.823 | 68,200 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.822 | 0 |
| 3008227 | Lactalbumin alpha IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.822 | 29,340 |
| 3014599 | Egg white IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.821 | 414,710 |
| 3028471 | Vanilla IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.819 | 6,330 |
| 3018352 | Whole Egg IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.818 | 112,440 |
| 37173294 | nGal-alpha-1,3-Gal (alpha-Gal) thyroglobulin, bovine specific IgE antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.817 | 0 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.815 | 1,655,540 |
| 3006687 | Galactose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.815 | 48,070 |
| 1616462 | Apolipoprotein E and beta amyloid Alzheimer's risk panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.812 | 0 |
| 37169940 | Galactose molar concentration in serum | SNOMED | TRUE |  | 0.812 | 0 |
| 3004684 | Galactose [Presence] in Blood | LOINC | TRUE |  | 0.812 | 0 |
| 46235692 | aPTT.lupus sensitive/aPTT.lupus sensitive W excess phospholipid (screen to confirm ratio) | LOINC | TRUE | 1 | 0.811 | 14,260 |
| 1091801 | Beta-Amyloid 1-42 and 1-40 panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.810 | 0 |
| 46235122 | aPTT.lupus sensitive with 1:1 PNP actual/Normal (normalized LA mix) | LOINC | TRUE | % | 0.809 | 2,050 |
| 3034965 | Elastase.pancreatic [Presence] in Stool | LOINC | TRUE |  | 0.808 | 202,760 |
| 46235123 | aPTT.lupus sensitive with 1:1 PNP (LA mix) | LOINC | TRUE | s | 0.802 | 90,980 |
| 1617702 | Prion disease biomarker panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.801 | 0 |
| 3000374 | Elastase.pancreatic [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.799 | 7,030 |
| 3008960 | Albumin [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.798 | 25,290 |
| 37162425 | Elastase mass content in faeces | SNOMED | TRUE |  | 0.797 | 0 |
| 3024291 | Alpha 1 globulin [Presence] in Urine | LOINC | TRUE |  | 0.796 | 24,700 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.795 | 0 |
| 37173623 | Albumin mass concentration in urine | SNOMED | TRUE |  | 0.784 | 0 |
| 36659857 | Dementia autoimmune Ab panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.782 | 0 |
| 3048518 | aPTT.lupus sensitive actual/normal (normalized LA screen) | LOINC | TRUE |  | 0.780 | 9,210 |
| 1260014 | Dementia evaluation panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.775 | 0 |
| 3003101 | Alpha 1 antitrypsin [Mass/mass] in Stool | LOINC | TRUE | /10*3 | 0.775 | 1,950 |
| 3001667 | Chymotrypsin [Mass/mass] in Stool | LOINC | TRUE | /10*9 | 0.775 | 0 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.774 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.766 | 48,240 |
| 3003815 | Chymotrypsin [Enzymatic activity/mass] in Stool | LOINC | TRUE | 10*3.U/kg | 0.764 | 0 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.762 | 5,934,010 |
| 3004775 | Volume in Urine collected for unspecified duration | LOINC | TRUE | mL | 0.758 | 540,620 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.757 | 2,300,850 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.750 | 3,770 |
| 3014717 | Alpha 1 antitrypsin [Mass/volume] in Stool | LOINC | TRUE | mg/L | 0.749 | 1,080 |
| 3020535 | Elastase.pancreatic [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.739 | 14,260 |
| 3048689 | Calprotectin [Mass/mass] in Stool | LOINC | TRUE | /10*6 | 0.737 | 327,940 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.734 | 1,095,870 |
| 1617401 | Alzheimer's disease risk [Score] in Cerebral spinal fluid by calculation | LOINC | TRUE | 1 | 0.709 | 0 |
| 3016750 | Collection duration of Urine | LOINC | TRUE | h | 0.708 | 1,005,460 |
| 3015749 | Type of Urine collection method | LOINC | TRUE |  | 0.704 | 153,390 |
| 36660602 | Encephalopathy autoimmune Ab panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.704 | 0 |
| 21492887 | Urine collection associated observations panel - 24 hour Urine | LOINC | TRUE |  | 0.689 | 0 |
| 3004268 | Protein electrophoresis panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.678 | 1,280 |
| 745491 | -amyloid (Abeta42) and total tau (tTau), electrochemiluminescent immunoassay (ECLIA), cerebral spinal fluid, ratio reported as positive or negative for amyloid pathology | CPT4 | TRUE |  | 0.675 | 0 |
| 3017817 | Protein [Mass] in Urine collected for unspecified duration | LOINC | TRUE | g | 0.673 | 7,700 |
| 745535 | Neurology (Alzheimer disease), beta amyloid (A40, A42, A42/40 ratio) and tau-protein (ptau217, np-tau217, ptau217/np-tau217 ratio), blood, immunoprecipitation with quantitation by liquid chromatography with tandem mass spectrometry (LC-MS/MS), algor... | CPT4 | TRUE |  | 0.672 | 0 |
| 3037052 | Creatinine [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.667 | 299,840 |
| 3015872 | Creatinine [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.662 | 4,320 |
| 3035511 | Protein [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.661 | 154,850 |
| 4065542 | Measurement of urine volume over 6 hours | SNOMED | TRUE |  | 0.657 | 0 |
| 3024240 | Urea [Molar amount] in Urine collected for unspecified duration | LOINC | TRUE | mmol | 0.656 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2174 | -amyl | u/l | u/l | 4453 | 805 | 92% | name+unit+values | 0.02 | [41, 91, 165, 271, 442, 758, 1320, 2643, 7634] |  | N[1649] |  |  |  |  |  | Amylase [Enzymatic activity/volume] in Body fluid |
| 2175 | ab-artkaas |  |  | 698 | 421 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas panel - Arterial blood |
| 2176 | afosmaksa1 | u/l | u/l | 673 | 589 | 75% | name+unit+values | 0 | [31, 42, 53, 61, 69, 78, 93, 112, 156] | AF[0,68] | N[27] |  |  |  |  |  | Alkaline phosphatase.liver 1 [Enzymatic activity/volume] in Serum or Plasma |
| 2177 | afosmaksa2 | u/l | u/l | 604 | 532 | 74% | name+unit+values | 0.17 | [4, 5, 7, 8, 10, 13, 21, 32, 65] | AF[0,12] | N[28] |  |  |  |  |  | Alkaline phosphatase.liver 2 [Enzymatic activity/volume] in Serum or Plasma |
| 2178 | alfa-1 | g/l | g/l | 1630 | 744 | 100% | name+unit+values | 0 | [1.5, 2, 2.3, 2.5, 2.7, 2.8, 3, 3.3, 3.8] |  | A[59] |  |  |  |  |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma |
| 2179 | alfa-2 | g/l | g/l | 1634 | 745 | 100% | name+unit+values | 0 | [5.2, 5.8, 6.2, 6.5, 6.8, 7.1, 7.5, 8, 8.8] |  | A[177] |  |  |  |  |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma |
| 2180 | amylaasi | u/l | u/l | 2491 | 2032 | 99% | name+unit+values | 0 | [30, 38, 43, 49, 56, 62, 70, 80, 97] | AF[25,120] AM[25,120] | N[2259];L[118] |  |  |  |  |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 2181 | b-gal | mmol/l | mmol/l | 1067 | 126 | 99% | name+unit+values | 2.16 | [0.48, 0.87, 1.32, 1.91, 2.55, 3.13, 3.7, 4.44, 5.25] |  |  |  | B -Galaktoosi |  | Blood |  | Galactose [Moles/volume] in Blood |
| 2182 | cu-aika(s) | s | s | 1457 | 669 | 93% | name+unit+values | 0 | [25080, 27060, 28320, 29460, 30420, 31440, 32490, 33780, 36000] |  |  |  |  |  | Collected urine |  | Collection duration of Urine |
| 2183 | f-elast1 | ug/g | ug/g | 13968 | 9810 | 67% | name+unit+values | 1.45 | [48, 96, 145, 197, 248, 304, 359, 415, 474] | AF[200,] AM[200,] MF[200,] MM[200,] | N[1625];A[3689];L[1389];H[282] |  | F -Elastaasi 1 |  | Feces |  | Pancreatic elastase 1 [Mass/mass] in Stool |
| 2184 | f-elast1 |  |  | 6995 | 5851 | 33% | name | 100 |  | AF[200,] AM[200,] MF[200,] MM[200,] | N[1223];A[1389];L[395] | ABOVE 69%, BELOW 22% | F -Elastaasi 1 |  | Feces |  | Pancreatic elastase 1 [Mass/mass] in Stool |
| 2185 | li-alzheim |  |  | 552 | 538 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Alzheimer disease biomarkers panel - Cerebral spinal fluid |
| 2186 | nu-albkrea | mg/mmol | mg/mmol | 20992 | 10617 | 44% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.8, 1.2, 1.9, 3.3, 7.2, 23] | AF[,3.5] AM[,2.5] MF[,3.5] MM[,2.5] | N[3565];A[967];H[5751] |  |  |  | Night (morning) urine |  | Albumin/Creatinine [Mass/moles] in Urine |
| 2187 | nu-albkrea |  |  | 26250 | 10809 | 56% | name | 100 |  | AF[,3.5] AM[,2.5] MM[,3] | N[4701];A[12];H[55] | BELOW 50% |  |  | Night (morning) urine |  | Albumin/Creatinine [Mass/moles] in Urine |
| 2188 | p-amyl | u/l | u/l | 393532 | 142269 | 98% | name+unit+values | 0.02 | [26, 34, 41, 47, 53, 59, 68, 80, 104] | AF[25,120] AM[25,120] MF[25,120] MM[25,120] | N[59270];A[48781];L[4841];H[6469] |  | P -Amylaasi |  | Plasma |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 2189 | p-amyl |  |  | 6138 | 4243 | 2% | name | 100 |  | AF[25,120] AM[25,120] MF[25,120] MM[25,120] | N[108];A[826];L[792] | ABOVE <1%, BELOW 17% | P -Amylaasi |  | Plasma |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 2190 | p-amylaasi | u/l | u/l | 3263 | 1952 | 98% | name+unit+values | 0.09 | [25, 34, 40, 46, 52, 59, 67, 79, 103] | AF[25,120] AM[25,120] | N[498];A[528] |  |  |  | Plasma |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 2191 | p-fs |  |  | 1596 | 1324 | 83% | name | 100 |  |  | N[32] |  |  |  | Plasma |  | aPTT in Platelet poor plasma by Coagulation assay |
| 2192 | p-fsl | s | s | 1808 | 1477 | 95% | name+unit+values | 0 | [24, 25, 26, 26, 27, 28, 29, 31, 34] |  | N[9] |  |  |  | Plasma |  | aPTT.lupus sensitive in Platelet poor plasma by Coagulation assay |
| 2193 | p-fsl/fs |  |  | 1900 | 1514 | 100% | name+values | 83.42 | [0.93, 0.98, 1.01, 1.03, 1.06, 1.1, 1.14, 1.19, 1.27] |  | N[33] |  |  |  | Plasma |  | aPTT.lupus sensitive/aPTT [Ratio] in Platelet poor plasma |
| 2194 | p-lh/fsh |  |  | 906 | 761 | 100% | name+values | 0.55 | [0.5, 0.7, 0.9, 1, 1.2, 1.4, 1.7, 2.1, 2.8] |  | N[51] |  |  |  | Plasma |  | Lutropin/Follitropin [Ratio] in Serum or Plasma |
| 2195 | pf-amyl | u/l | u/l | 557 | 446 | 69% | name+unit+values | 0 | [12, 16, 20, 24, 28, 33, 39, 48, 64] |  |  |  | Pf-Amylaasi |  | Pleural fluid |  | Amylase [Enzymatic activity/volume] in Pleural fluid |
| 2196 | s-afmakro | u/l | u/l | 2960 | 2368 | 83% | name+unit+values | 0 | [4, 5, 6, 8, 10, 14, 22, 34, 65] | AF[,13] AM[,13] | N[634];A[504];H[754] |  |  |  | Serum |  | Alkaline phosphatase.macromolecular [Enzymatic activity/volume] in Serum or Plasma |
| 2197 | s-afmakro |  |  | 588 | 551 | 17% | name+values | 64.12 | [4, 5, 6, 8, 10, 15, 22, 31, 48] | AF[,13] AM[,13] | N[138];A[32];H[58] |  |  |  | Serum |  | Alkaline phosphatase.macromolecular [Enzymatic activity/volume] in Serum or Plasma |
| 2198 | s-afmaksa | u/l | u/l | 3077 | 2464 | 83% | name+unit+values | 0 | [25, 38, 47, 57, 68, 81, 96, 128, 204] | AF[,71] AM[,71] | N[608];A[621];H[841] |  |  |  | Serum |  | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma |
| 2199 | s-afmaksa |  |  | 553 | 522 | 15% | name+values | 69.44 | [33, 46, 58, 72, 80, 84, 95, 123, 240] | AF[,71] AM[,71] | N[130];A[41];H[63] |  |  |  | Serum |  | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma |
| 2200 | s-afsuol1 | u/l | u/l | 1064 | 914 | 87% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 2, 5, 11] | AF[,13] AM[,13] | N[12];A[78];H[19] |  |  |  | Serum |  | Alkaline phosphatase.intestinal 1 [Enzymatic activity/volume] in Serum or Plasma |
| 2201 | s-afsuol2 | u/l | u/l | 1070 | 918 | 87% | name+unit+values | 0 | [0, 0, 0, 0, 0, 1, 2, 4, 9] | AF[,13] AM[,13] | N[12];A[44];H[12] |  |  |  | Serum |  | Alkaline phosphatase.intestinal 2 [Enzymatic activity/volume] in Serum or Plasma |
| 2202 | s-afsuol3 | u/l | u/l | 1075 | 923 | 87% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 1, 2] | AF[,13] AM[,13] | N[12];A[9] |  |  |  | Serum |  | Alkaline phosphatase.intestinal 3 [Enzymatic activity/volume] in Serum or Plasma |
| 2203 | s-albu | g/l | g/l | 617 | 171 | 98% | name+unit+values | 0 | [35, 36.9, 38.5, 39.9, 40.8, 41.9, 43.2, 44.8, 46.8] | AF[39,46] AM[39,46] | N[26];A[312] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 2204 | s-album | g/l | g/l | 30234 | 13147 | 100% | name+unit+values | 0 | [31.1, 34.4, 36.3, 37.7, 38.9, 40, 41.1, 42.3, 44] | AF[31,46.5] AM[31,46.5] MF[31,46.5] | N[13715];A[2052];L[1701];H[307] |  |  |  | Serum |  | Albumin [Mass/volume] in Serum or Plasma |
| 2205 | s-aldol | u/l | u/l | 3521 | 2409 | 85% | name+unit+values | 0.09 | [3, 3.9, 4, 4.9, 5, 6, 6.1, 7, 10] | AF[1.5,7.5] AM[1.5,7.6] | N[752];A[697];H[194] |  | S -Aldolaasi |  | Serum |  | Aldolase [Enzymatic activity/volume] in Serum or Plasma |
| 2206 | s-aldol |  |  | 618 | 526 | 15% | name+values | 76.21 | [2.9, 3.6, 4.1, 4.4, 5.3, 5.7, 6.1, 7.2, 9.7] | AF[,6] AM[,8] | N[22];A[101] | BELOW 57% | S -Aldolaasi |  | Serum |  | Aldolase [Enzymatic activity/volume] in Serum or Plasma |
| 2207 | s-alfa-1 | g/l | g/l | 32809 | 14291 | 100% | name+unit+values | 0 | [2.1, 2.4, 2.6, 2.7, 2.9, 3, 3.2, 3.5, 4.1] | AF[2.1,5] AM[2.1,5] MF[2.1,5] | N[14715];A[1297];L[404];H[629] |  |  |  | Serum |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma |
| 2208 | s-alfa-2 | g/l | g/l | 32747 | 14235 | 100% | name+unit+values | 0 | [5.5, 6, 6.3, 6.7, 7, 7.4, 7.8, 8.4, 9.3] | AF[4.7,10.5] AM[4.7,10.5] MF[4.7,10.5] | N[14567];A[1348];L[381];H[730] |  |  |  | Serum |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma |
| 2209 | s-alfa1 | g/l | g/l | 1779 | 978 | 95% | name+unit+values | 0 | [1.5, 1.6, 1.7, 1.8, 2, 2.2, 2.4, 2.7, 3.1] | AF[1,3] AM[1,3] | N[291];A[168] |  |  |  | Serum |  | Alpha 1 globulin [Mass/volume] in Serum or Plasma |
| 2210 | s-alfa2 | g/l | g/l | 1839 | 1023 | 95% | name+unit+values | 0 | [5.7, 6.3, 6.7, 7, 7.3, 7.6, 8.1, 8.6, 9.4] | AF[2,8] AM[2,8] | N[216];A[644] |  |  |  | Serum |  | Alpha 2 globulin [Mass/volume] in Serum or Plasma |
| 2211 | s-alfgale | u/ml | u/ml | 583 | 557 | 68% | name+unit+values | 11.49 | [0, 0, 0, 0, 0, 0, 0.01, 0.01, 0.07] |  | N[249];A[14];H[16] |  |  |  | Serum |  | Galactose-alpha-1,3-galactose (alpha-gal) IgE Ab [Units/volume] in Serum |
| 2212 | s-amyl | u/l | u/l | 11796 | 10044 | 99% | name+unit+values | 0.03 | [33, 40, 45, 50, 54, 60, 66, 75, 91] | AF[25,120] AM[25,120] MF[25,120] | N[4376];A[160];L[252];H[313] |  | S -Amylaasi |  | Serum |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 2213 | s-apob/a1 |  | ratio | 2607 | 2051 | 100% | name+unit+values | 0.08 | [0.39, 0.44, 0.5, 0.55, 0.6, 0.65, 0.71, 0.79, 0.92] | AF[,0.6] | H[957] |  |  |  | Serum |  | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma |
| 2214 | s-apob/a1-suhde |  |  | 841 | 729 | 100% | name+values | 0 | [0.38, 0.43, 0.49, 0.53, 0.58, 0.63, 0.69, 0.77, 0.89] |  | N[180];H[61] |  |  |  | Serum |  | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma |
| 2215 | s-apob/apoa1-suhde |  | ratio | 23390 | 21072 | 100% | name+unit+values | 0.58 | [0.38, 0.43, 0.48, 0.52, 0.57, 0.61, 0.67, 0.74, 0.84] |  | H[2853] |  |  |  | Serum |  | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma |
| 2216 | se-amyl | u/l | u/l | 1785 | 667 | 87% | name+unit+values | 0.78 | [8, 15, 24, 42, 80, 197, 551, 1620, 8901] |  | N[23] |  | Se-Amylaasi |  | Secretion |  | Amylase [Enzymatic activity/volume] in Body fluid |
| 2217 | u-alb-0 |  |  | 992 | 423 | 100% | name | 100 |  |  | A[100] | POS 10%, NEG 90% |  |  | Urine |  | Albumin [Presence] in Urine |
| 2218 | u-alb/kre | mg/mmol | mg/mmol | 2590 | 1380 | 50% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.8, 1.2, 2, 4, 8.9, 29.1] | AF[0,3] AM[,3] | N[261];A[906];L[10] |  |  |  | Urine |  | Albumin/Creatinine [Mass/moles] in Urine |
| 2219 | u-alb/kre |  |  | 2487 | 1352 | 48% | name | 96.82 |  | AF[,3] AM[,3] | N[131];A[29] | BELOW 78% |  |  | Urine |  | Albumin/Creatinine [Mass/moles] in Urine |
| 2220 | u-alb/krea | mg/mmol | mg/mmol | 879 | 488 | 51% | name+unit+values | 0 | [0.3, 0.4, 0.5, 0.7, 1.1, 1.9, 2.8, 5.6, 14.8] | AM[0,2.5] | N[16];A[265] |  |  |  | Urine |  | Albumin/Creatinine [Mass/moles] in Urine |
| 2221 | u-alb/krea |  |  | 812 | 522 | 47% | name | 100 |  | AF[0,3.5] AM[0,2.5] | N[21] | BELOW 27% |  |  | Urine |  | Albumin/Creatinine [Mass/moles] in Urine |
| 2222 | u-albkrea | mg/mmol | mg/mmol | 10666 | 5842 | 41% | name+unit+values | 0 | [0.3, 0.4, 0.6, 0.7, 1, 1.3, 1.8, 3, 9.1] | AF[,3.5] AM[,2.5] MF[,3.5] MM[,2.5] | N[89];A[1759];H[349] |  |  |  | Urine |  | Albumin/Creatinine [Mass/moles] in Urine |
| 2223 | u-albkrea |  |  | 15520 | 7699 | 59% | name+values | 73.85 | [0.4, 0.7, 1.1, 2, 3.5, 5, 7.9, 14.5, 37.6] | AF[,3.5] AM[,2.5] | N[290];A[1698];H[628] | BELOW 55% |  |  | Urine |  | Albumin/Creatinine [Mass/moles] in Urine |
| 2224 | u-alvhu4a |  |  | 760 | 672 | 100% | name | 100 |  |  |  | NEG 74% |  |  | Urine |  | Drugs of abuse [Presence] in Urine by Screen method |
| 2225 | u-alvhu5b |  |  | 912 | 833 | 100% | name | 100 |  |  |  | NEG 58% |  |  | Urine |  | Drugs of abuse [Presence] in Urine by Screen method |
| 2226 | u-alvhu6a |  |  | 1275 | 1199 | 100% | name | 100 |  |  | N[7] | POS <1%, NEG 45% |  |  | Urine |  | Drugs of abuse [Presence] in Urine by Screen method |
| 2227 | u-amyl | u/l | u/l | 2813 | 2261 | 94% | name+unit+values | 0.04 | [40, 61, 85, 111, 143, 184, 245, 330, 543] | AF[17,580] AM[17,580] | N[121];A[105];L[40];H[128];HH[34] |  | U -Amylaasi |  | Urine |  | Amylase [Enzymatic activity/volume] in Urine |

