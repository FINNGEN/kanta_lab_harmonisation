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
Here is group 1151.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 1.000 | 192,550 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 1.000 | 545,330 |
| 3007164 | IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 4,188,400 |
| 43533584 | Insulin-like growth factor-I [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 156,640 |
| 3004248 | Sex hormone binding globulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 843,460 |
| 3009201 | Thyrotropin [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 78,070,970 |
| 3017013 | Tricyclic antidepressants [Presence] in Urine | LOINC | TRUE |  | 1.000 | 292,880 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 42868509 | Bacteroides fragilis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3051296 | Copper [Moles/volume] in Red Blood Cells | LOINC | TRUE | umol/L | 1.000 | 0 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 3,649,880 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.977 | 3,940 |
| 3004282 | Tumor necrosis factor.alpha [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.970 | 10,430 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.964 | 52,460 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.964 | 2,160 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 1,380 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.958 | 0 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.955 | 0 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.948 | 11,465,700 |
| 3050388 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 1,001,130 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.940 | 2,410 |
| 1001735 | Bacteroides fragilis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.939 | 6,430 |
| 3017626 | IgA.secretory [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.936 | 0 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 3025812 | Tricyclic antidepressants [Presence] in Urine by Immunoassay | LOINC | TRUE |  | 0.933 | 10,960 |
| 3023399 | Thyrotropin [Units/volume] in Blood | LOINC | TRUE | 10*-3.[iU]/L | 0.933 | 103,253,800 |
| 1091512 | Bacteroides fragilis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 1001636 | Escherichia coli DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.932 | 0 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.930 | 40,030 |
| 36032352 | SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 36032118 | Bacteroides fragilis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.928 | 5,810 |
| 3002670 | Multiple inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.927 | 42,560 |
| 40764159 | Escherichia coli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.926 | 231,800 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 706158 | SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.923 | 40,630 |
| 46234772 | IgA [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.922 | 0 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 3005710 | Copper [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.920 | 11,370 |
| 3006006 | Tricyclic antidepressants [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.920 | 271,410 |
| 36203576 | Escherichia coli DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.919 | 9,250 |
| 44816756 | IgA.kappa [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.918 | 2,270 |
| 3011099 | Sex hormone binding globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.918 | 151,630 |
| 1470011 | Bacteroides fragilis DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.918 | 562,590 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 36304997 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.917 | 66,300 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 3044003 | Tricyclic antidepressants [Presence] in Specimen | LOINC | TRUE |  | 0.914 | 34,920 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.913 | 38,655,570 |
| 42529524 | Mycobacterium avium tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.912 | 0 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.912 | 17,080 |
| 1989450 | Escherichia coli DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 42528656 | Mycobacterium bovis tuberculin stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 1 | 0.910 | 0 |
| 3964702 | Creatinine [Moles/volume] in Venous blood | LOINC | TRUE | umol/L | 0.910 | 0 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.909 | 220,360 |
| 3025684 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 759,030 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.907 | 880,220 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 3048069 | C3 nephritic factor [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.904 | 1,940 |
| 3028103 | Tricyclic antidepressants [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.904 | 11,570 |
| 1616317 | Hemoglobin [Mass/volume] in Capillary blood by Oximetry | LOINC | TRUE | g/L | 0.903 | 0 |
| 36661375 | Influenza virus A and B and SARS-CoV-2 (COVID-19) identified in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 0 |
| 3048446 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon [Units/volume] in Control Blood | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 686,690 |
| 1617039 | Mycobacterium tuberculosis stimulated gamma interferon release by T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.901 | 0 |
| 44816757 | IgA.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.901 | 2,270 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 42868508 | Klebsiella oxytoca DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.898 | 17,460 |
| 3016735 | Thyrotropin Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 2,990 |
| 3007104 | Heparinoid [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.895 | 8,520 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.894 | 6,797,280 |
| 3030860 | Tumor necrosis factor.alpha [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.894 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.893 | 1,900 |
| 3027700 | Thyrotropin [Units/volume] in Serum or Plasma --baseline | LOINC | TRUE | 10*-3.[iU]/L | 0.893 | 0 |
| 1988875 | Tumor necrosis factor.alpha [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.891 | 0 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.891 | 0 |
| 3045741 | Immune complex IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.890 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 1616993 | Bacteroides fragilis DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 648131 | Tricyclic antidepressants [Measurement] in Urine | LOINC | FALSE |  | 0.888 | 0 |
| 40766800 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 1,258,310 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 21493175 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*6.[iU]/L | 0.886 | 0 |
| 3006792 | LMW Heparin [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.886 | 397,150 |
| 3025478 | Tricyclic antidepressants [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.884 | 76,860 |
| 3051825 | Creatinine [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.884 | 5,017,720 |
| 647250 | Thyrotropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.884 | 13,580 |
| 3019025 | Thyrotropin.long acting [Units/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 0.884 | 0 |
| 1616323 | Hereditary breast and gynecologic cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.884 | 0 |
| 1469612 | Escherichia coli DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3047712 | IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.881 | 9,720 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.879 | 0 |
| 1617150 | Escherichia coli O157 DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 3051339 | Copper [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.878 | 0 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.876 | 17,660 |
| 36305335 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.876 | 935,450 |
| 3029886 | Cobalt [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.876 | 0 |
| 3038351 | Mycobacterium bovis tuberculin stimulated gamma interferon-control stimulated gamma interferon [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.876 | 0 |
| 42869528 | Mycobacterium tuberculosis stimulated gamma interferon [Interpretation] in Blood Qualitative | LOINC | TRUE |  | 0.876 | 754,360 |
| 3040868 | Escherichia coli O157:H7 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.875 | 87,480 |
| 42868507 | Staphylococcus haemolyticus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 42868504 | Streptococcus sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.875 | 17,280 |
| 21491589 | Tricyclic antidepressants [Presence] in Urine by Screen method >300 ng/mL | LOINC | TRUE |  | 0.873 | 0 |
| 706169 | SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.873 | 224,890 |
| 3025467 | IgA.secretory [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.872 | 0 |
| 3029985 | Thyrotropin [Units/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.872 | 0 |
| 3005313 | Copper [Mass/mass] in Red Blood Cells | LOINC | TRUE | /10*6 | 0.872 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 3021479 | IgA [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.869 | 14,020 |
| 3030198 | Thyrotropin [Units/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.869 | 0 |
| 646700 | Copper [Measurement] in Red Blood Cells | LOINC | FALSE |  | 0.868 | 0 |
| 40759242 | IgA [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.867 | 0 |
| 3047203 | Thyrotropin [Units/volume] in Serum or Plasma --1 hour post dose TRH | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 3030538 | Thyrotropin [Units/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | 10*-3.[iU]/L | 0.866 | 0 |
| 1616537 | Hereditary cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.866 | 0 |
| 46235360 | Tumor necrosis factor receptor superfamily member 1A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.865 | 17,690 |
| 647897 | Tumor necrosis factor.alpha [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.865 | 0 |
| 21491434 | Tricyclic antidepressants [Presence] in Urine by Screen method >1000 ng/mL | LOINC | TRUE |  | 0.862 | 0 |
| 21494637 | Tricyclic antidepressants [Presence] in Blood by Screen method | LOINC | TRUE |  | 0.861 | 0 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 404,041,080 |
| 40768055 | Sex hormone binding globulin [Moles/volume] in Serum or Plasma --pre or post XXX challenge | LOINC | TRUE | nmol/L | 0.857 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.855 | 0 |
| 40760155 | Phadiatop inhalant allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 42870315 | Inhalant Allergen Mix 7 (Dermatophagoides pteronyssinus+Cat dander+Cat epithelium+Horse dander+Dog dander+Rabbit epithelium) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.854 | 0 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.854 | 16,821,960 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.854 | 127,870 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.850 | 10,283,980 |
| 21492784 | Miscellaneous allergen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 8,190 |
| 42870314 | Inhalant Allergen Mix 6 (Alternaria tenuis+Mugwort+Silver birch+Cladosporium herbarum+Timothy grass) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 0 |
| 21492987 | Influenza virus A and B Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.848 | 1,550 |
| 3030296 | Molybdenum [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.848 | 0 |
| 37208623 | Complement C3 nephritic factor mass concentration in serum | SNOMED | TRUE |  | 0.847 | 0 |
| 3024856 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.840 | 149,080 |
| 647699 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag [Identifier] in Nose by Rapid immunoassay | LOINC | FALSE |  | 0.840 | 0 |
| 647581 | Insulin-like growth factor-I [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.839 | 0 |
| 42870312 | Inhalant Allergen Mix 8 (Mugwort+Common silver birch+Cat dander+C herbarum+Dermatophagoides pteronyssinus+Dog dander+Timothy grass+Rye) IgE Ab [Units/volume] in Serum by Multidisk | LOINC | TRUE | 10*3.[iU]/L | 0.838 | 0 |
| 1001493 | C4 nephritic factor [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 3965684 | Tumor necrosis factor ligand superfamily member 10 [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | ng/L | 0.836 | 0 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.834 | 6,710 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.833 | 622,250 |
| 3052427 | Insulin-like growth factor-I [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.832 | 4,600 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.832 | 0 |
| 3008771 | Zinc [Moles/volume] in Red Blood Cells | LOINC | TRUE | umol/L | 0.831 | 0 |
| 3029984 | BRCA1+BRCA2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.830 | 3,380 |
| 3042515 | Neisseria meningitidis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.829 | 6,820 |
| 1092116 | Bacteria DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.829 | 0 |
| 3036566 | Thyroxine binding globulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.828 | 0 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.828 | 0 |
| 3007957 | LMW Heparin [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.828 | 39,720 |
| 37208622 | Complement C3 nephritic factor mass concentration in plasma | SNOMED | TRUE |  | 0.827 | 0 |
| 36661377 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by Sequencing | LOINC | TRUE |  | 0.826 | 101,230 |
| 706160 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.826 | 220,570 |
| 42868537 | Multiple inhalant allergen IgE Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.826 | 0 |
| 21494067 | Heparin unfractionated [Units/volume] in Blood by Heparin protamine titration | LOINC | TRUE | 10*3.[arb'U]/L | 0.825 | 204,200 |
| 647778 | C3 nephritic factor [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.823 | 0 |
| 3013273 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.823 | 397,450 |
| 3033284 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.821 | 0 |
| 3014326 | Insulin-like growth factor-I [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.821 | 17,620 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.821 | 10,571,510 |
| 3040783 | Silver [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.819 | 0 |
| 3028005 | Isocyanate IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.819 | 0 |
| 3040040 | HTT gene mutation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.818 | 0 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.814 | 0 |
| 3051989 | Aluminum [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.814 | 0 |
| 3043430 | Interleukin 1 alpha [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.813 | 0 |
| 3965879 | Gastrointestinal stromal tumor multigene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.813 | 0 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.813 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.812 | 18,540 |
| 1469923 | Hereditary pancreatic cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.811 | 0 |
| 40762352 | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol | LOINC | TRUE | % | 0.811 | 2,545,970 |
| 1988486 | Tumor necrosis factor.alpha [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.809 | 0 |
| 36660362 | BRCA1+BRCA2 gene deletion+duplication and full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.808 | 39,790 |
| 40769146 | Heparin unfractionated [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.808 | 168,540 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.807 | 0 |
| 1617530 | von Willebrand factor (vWf) cleaving protease actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.804 | 5,100 |
| 3045452 | LMW Heparin [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.804 | 75,490 |
| 42870513 | Dabigatran [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.803 | 0 |
| 3041041 | Hemoglobin [Mass/volume] in Cord blood | LOINC | TRUE | g/L | 0.802 | 2,080 |
| 3031022 | Hirudin [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.801 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.800 | 8,657,930 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 1091656 | Hereditary multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.799 | 0 |
| 40757296 | Tumor necrosis factor binding protein [Units/volume] in Serum | LOINC | TRUE |  | 0.799 | 0 |
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.797 | 67,010 |
| 3011007 | Insulin-like growth factor-II [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.797 | 42,820 |
| 4195183 | Complement component 3 nephritic factor measurement | SNOMED | TRUE |  | 0.796 | 0 |
| 44816886 | Osteocalcin [Z-score] in Serum or Plasma | LOINC | TRUE | 1 | 0.796 | 0 |
| 1469948 | Hereditary thyroid cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.794 | 0 |
| 1469760 | Hereditary renal cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.794 | 0 |
| 645830 | Hereditary gastrointestinal cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.793 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.792 | 107,300,520 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.791 | 0 |
| 3049668 | Complement C3 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.790 | 10,100 |
| 3009813 | C3 nephritic factor [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.790 | 1,020 |
| 3021993 | C3 nephritic factor [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.789 | 0 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.789 | 3,919,530 |
| 3042272 | von Willebrand factor (vWf) cleaving protease actual/normal in Platelet poor plasma by Chromogenic method | LOINC | TRUE | % | 0.788 | 5,640 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.787 | 0 |
| 3019083 | Insulin-like growth factor [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.787 | 3,940 |
| 3001804 | Interleukin 1 beta [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.786 | 11,060 |
| 42868681 | Estrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.784 | 0 |
| 37174489 | ADAMTS13 (disintegrin and metalloproteinase with thrombospondin type 1 motif 13) enzyme activity in plasma | SNOMED | TRUE |  | 0.784 | 0 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.783 | 242,730 |
| 40765129 | Hemoglobin A1c/Hemoglobin.total in Blood by JDS/JSCC protocol | LOINC | TRUE | % | 0.782 | 0 |
| 3049172 | Sequence variation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.781 | 0 |
| 37473904 | Insulin-like growth factor 1 mass concentration in serum | SNOMED | FALSE |  | 0.781 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 3025283 | Somatotropin binding protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.778 | 0 |
| 21493868 | CYP3A4 and CYP3A5 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.777 | 0 |
| 43534060 | CYP2D6 gene and CYP2C19 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.774 | 0 |
| 37169086 | SHBG (sex hormone binding globulin) molar concentration in serum | SNOMED | TRUE |  | 0.772 | 0 |
| 3020924 | Thyroxine binding globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.771 | 29,680 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 3051704 | Genechip kit panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.761 | 0 |
| 37175322 | SHBG (sex hormone binding globulin) molar concentration in plasma | SNOMED | TRUE |  | 0.761 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 21492877 | Cryoglobulin.complement C3 [Presence] in Serum | LOINC | TRUE |  | 0.756 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 3965999 | Heterophile ACTH Interpretation in Plasma Narrative | LOINC | TRUE |  | 0.755 | 0 |
| 37165677 | Measurement of airway resistance using impulse oscillometry | SNOMED | TRUE |  | 0.753 | 0 |
| 3044624 | von Willebrand factor (vWf) cleaving protease [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.752 | 3,010 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.750 | 124,890 |
| 3036449 | Gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.750 | 19,240 |
| 21493442 | Maximum inspiratory pressure Respiratory system --post bronchodilation | LOINC | TRUE |  | 0.750 | 0 |
| 42869632 | Hemoglobin A/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.750 | 0 |
| 3035792 | Gene XXX targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.749 | 5,740 |
| 3034639 | Hemoglobin A1c [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.746 | 212,050 |
| 44816700 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay --immediately after 1:1 addition of normal plasma | LOINC | TRUE | % | 0.744 | 0 |
| 3036035 | von Willebrand factor (vWf) Ag actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.743 | 49,160 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 0.742 | 0 |
| 40770918 | von Willebrand factor (vWf).activity actual/normal in Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.742 | 6,870 |
| 42869628 | Hemoglobin A2/Hemoglobin.total [Pure mass fraction] in Blood by HPLC | LOINC | TRUE |  | 0.738 | 0 |
| 3045206 | von Willebrand factor (vWf) cleaving protease inhibitor [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.737 | 1,050 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 0.733 | 116,475,150 |
| 3042349 | von Willebrand factor (vWf) cleaving protease inhibitor [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.733 | 1,670 |
| 44816701 | von Willebrand factor (vWf).activity actual/normal in Control Platelet poor plasma by Immunoassay | LOINC | TRUE | % | 0.733 | 0 |
| 21493439 | Airway resistance --post bronchodilation | LOINC | TRUE |  | 0.729 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.727 | 192,170 |
| 3966347 | Thyroglobulin heterophile Ab interference [Interpretation] in Serum Narrative | LOINC | TRUE |  | 0.727 | 0 |
| 21493441 | Maximum inspiratory pressure Respiratory system --pre bronchodilation | LOINC | TRUE |  | 0.726 | 0 |
| 46236306 | HLA class I and II IgG Ab in Serum or Plasma by Immunoassay [interpretation] Narrative | LOINC | TRUE |  | 0.721 | 89,790 |
| 1469476 | Anti-hypertensive drug panel - Urine | LOINC | TRUE |  | 0.720 | 0 |
| 21493444 | Maximum expiratory pressure Respiratory system --post bronchodilation | LOINC | TRUE |  | 0.719 | 0 |
| 36660157 | Sarcoma targeted gene fusion transcript analysis in Tissue by Sequencing | LOINC | TRUE |  | 0.715 | 0 |
| 42868465 | Maximum expiratory gas flow Respiratory system airway --post bronchodilation | LOINC | TRUE |  | 0.709 | 11,080 |
| 43533575 | Drug induced platelet Ab [Interpretation] in Serum or Plasma Narrative | LOINC | TRUE |  | 0.709 | 0 |
| 3966261 | Thyroglobulin heterophile Ab interference [Presence] in Serum | LOINC | TRUE |  | 0.708 | 0 |
| 21493440 | Airway resistance --pre bronchodilation | LOINC | TRUE |  | 0.705 | 0 |
| 40484179 | Targeted analysis for gene mutation | SNOMED | TRUE |  | 0.700 | 0 |
| 37473074 | Post-bronchodilator response evaluation by plethysmography | SNOMED | FALSE |  | 0.700 | 0 |
| 3042661 | HIV 1 [Interpretation] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.698 | 0 |
| 3033014 | Interferon alpha Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.697 | 0 |
| 40758546 | Short blood pressure panel | LOINC | TRUE |  | 0.697 | 0 |
| 3965170 | Lung cancer targeted gene fusion transcript analysis in Tissue by Sequencing | LOINC | TRUE |  | 0.696 | 0 |
| 3032152 | HIV 1 [Interpretation] in Serum or Plasma by Immunoassay Narrative | LOINC | TRUE |  | 0.696 | 0 |
| 1617356 | Specific airway resistance mean by Plethysmograph body box --post bronchodilation | LOINC | TRUE |  | 0.694 | 0 |
| 21490867 | Respiratory rate by Impedance.transthoracic | LOINC | TRUE |  | 0.694 | 0 |
| 21493443 | Maximum expiratory pressure Respiratory system --pre bronchodilation | LOINC | TRUE |  | 0.693 | 3,500 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.691 | 1,518,890 |
| 1989524 | Choriogonadotropin.beta subunit heterophile Ab interference [Presence] in Serum | LOINC | TRUE |  | 0.690 | 0 |
| 4028272 | Respiration impedance waveform | SNOMED | TRUE |  | 0.688 | 0 |
| 3045536 | Immune complex [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.687 | 0 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 927002 | Targeted genomic sequence analysis, solid organ neoplasm, DNA analysis of 324 genes, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, microsatellite instability and tumor mutational burden | CPT4 | TRUE |  | 0.678 | 68,640 |
| 21492679 | HBB gene full mutation analysis [Identifier] in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.674 | 0 |
| 46234908 | INS gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.671 | 0 |
| 36660105 | TTR gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.671 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.668 | 72,776,170 |
| 46236823 | TAT gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.667 | 0 |
| 1002177 | TYMP gene mutations found [Identifier] in Blood or Tissue by Sequencing Nominal | LOINC | TRUE |  | 0.667 | 0 |
| 1092341 | POLE targeted gene mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.667 | 0 |
| 3044016 | Orthostatic blood pressure panel | LOINC | TRUE |  | 0.666 | 0 |
| 4064377 | Depression screening | SNOMED | TRUE |  | 0.659 | 11,627,890 |
| 40768344 | Test challenge type Respiratory system | LOINC | TRUE |  | 0.653 | 0 |
| 21493275 | Clotting time of Capillary blood by Sukharev method | LOINC | TRUE | min | 0.651 | 0 |
| 21494970 | Cardiovascular physiologic assessment panel | LOINC | TRUE |  | 0.649 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.646 | 0 |
| 4120298 | Capillary blood glucose measurement | SNOMED | TRUE |  | 0.640 | 2,073,500 |
| 21490762 | IEEE 11073 Rosetta respiratory panel | LOINC | TRUE |  | 0.634 | 0 |
| 3005470 | Maximum expiratory gas flow Respiratory system airway --post therapy | LOINC | TRUE |  | 0.632 | 0 |
| 21491692 | Cardiovascular disease history panel | LOINC | TRUE |  | 0.631 | 0 |
| 37019516 | Specific airway resistance by Plethysmograph body box | LOINC | TRUE |  | 0.629 | 0 |
| 46235080 | Noninvasive arteriosclerosis studies panel | LOINC | TRUE |  | 0.629 | 0 |
| 3028846 | Blood pressure device panel | LOINC | TRUE |  | 0.629 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.629 | 682,320 |
| 40219428 | Depression assessment scale | OMOP Extension | TRUE |  | 0.626 | 0 |
| 3041830 | Prothrombin time (PT) PIVKA sensitive actual/normal in Capillary blood by Coagulation assay | LOINC | TRUE | % | 0.626 | 0 |
| 4101715 | General health panel | SNOMED | TRUE |  | 0.626 | 61,285,320 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.625 | 0 |
| 21491817 | Comorbid condition panel | LOINC | TRUE |  | 0.606 | 0 |
| 4159564 | Depression anxiety scale | SNOMED | TRUE |  | 0.605 | 0 |
| 606842 | Psychotic Depression Assessment Scale | SNOMED | TRUE |  | 0.599 | 0 |
| 44788755 | Depression screening using questions | SNOMED | TRUE |  | 0.596 | 0 |
| 4169506 | WHO depression scale | SNOMED | TRUE |  | 0.594 | 0 |
| 1002411 | Depression score | LOINC | TRUE |  | 0.582 | 0 |
| 21494982 | Neurological assessment panel | LOINC | TRUE |  | 0.581 | 0 |
| 4164828 | Depression self rating scale | SNOMED | TRUE |  | 0.580 | 0 |
| 3010479 | Ambulatory cardiac rhythm monitor (Holter) study | LOINC | TRUE |  | 0.572 | 19,190 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.547 | 19,566,170 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.537 | 0 |
| 3006054 | Nystagmogram study | LOINC | TRUE |  | 0.521 | 0 |
| 4091874 | Overnight pulse oximetry | SNOMED | TRUE |  | 0.521 | 24,630 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.517 | 0 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.509 | 0 |
| 4211253 | Portable electroencephalogram awake and asleep with stimulation | SNOMED | TRUE |  | 0.501 | 0 |
| 3661433 | Accelerometry | SNOMED | TRUE |  | 0.501 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6664 | -cv19ag2 |  |  | 204 | 179 | 100% | name | 100 |  |  |  | NEG 78% | mariPOC SARS-CoV-2, ArcDia International Ltd |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay |
| 6665 | -cv19ag3 |  |  | 340 | 315 | 100% | name | 100 |  |  |  | NEG 94% | mariPOC Quick Flu+ , ArcDia International Ltd |  |  |  | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Respiratory system specimen by Rapid immunoassay |
| 6666 | -imm-ong |  |  | 190 | 172 | 100% | name | 100 |  |  | N[78] |  | -Immunologisen määrityksen häiriötekijän selvitys |  |  |  | Immunoassay interference [Interpretation] in Serum or Plasma |
| 6667 | b-bacteroidesfragilis |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] | NEG 98% |  |  | Blood |  | Bacteroides fragilis DNA [Presence] in Blood by NAA with probe detection |
| 6668 | b-escherichiacoli |  |  | 380 | 312 | 100% | name | 100 |  |  | A[104] | POS 27%, NEG 71% |  |  | Blood |  | Escherichia coli DNA [Presence] in Blood by NAA with probe detection |
| 6669 | b-mycobacteriumtuberculosis-herkistyneetsolut,gammainterferoni,eritys,igra,b-mycobacteriumtuberculosis-herkistyneetsolutb-mykobacteriumtuberkulosis-herkistyneetsolut | iu/ml | iu/ml | 114 | 106 | 43% | name+unit+values | 0 | [0.01, 0.01, 0.01, 0.01, 0.02, 0.02, 0.04, 0.1, 0.35] |  | H[11] |  |  |  | Blood |  | Mycobacterium tuberculosis stimulated gamma interferon [Units/volume] in Blood |
| 6670 | b-mycobacteriumtuberculosis-herkistyneetsolut,gammainterferoni,eritys,igra,b-mycobacteriumtuberculosis-herkistyneetsolutb-mykobacteriumtuberkulosis-herkistyneetsolut |  |  | 150 | 127 | 57% | name+values | 23.33 | [0, 0, 0, 0, 0, 0, 0, 0, 0] |  |  |  |  |  | Blood |  | Mycobacterium tuberculosis stimulated gamma interferon [Units/volume] in Blood |
| 6671 | cb-hemoglobiini,vieritestihoitoyksikössä | g/l | g/l | 128 | 91 | 100% | name+unit+values | 0 | [85, 94, 104, 114, 121, 128, 133, 139, 148] |  | A[29];L[39] |  |  |  | Capillary blood |  | Hemoglobin [Mass/volume] in Capillary blood |
| 6672 | crp-pitoisuus,hoitoyksikkömittaavieritestilaitteella | mg/l | mg/l | 1055 | 353 | 80% | name+unit+values | 0 | [2.5, 5, 9, 14, 21, 30, 45, 67, 104] |  | A[404] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 6673 | crp-pitoisuus,hoitoyksikkömittaavieritestilaitteella |  |  | 269 | 177 | 20% | name | 86.62 |  |  | N[11] | ABOVE 7%, BELOW 79% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 6674 | ennaltamääritellyngeenineksonienemäsmuutostenjapientenkopiolukumuutostentutkimusngs-menetelmällä |  |  | 271 | 270 | 100% | name | 100 |  |  | N[58] |  |  |  |  |  | Targeted gene variant analysis [Identifier] in Tissue by Sequencing |
| 6675 | hba1cvieritestipoliklinikoille | mmol/mol | mmol/mol | 205 | 129 | 100% | name+unit+values | 0 | [44, 48, 54, 56, 61, 65, 70, 74, 85] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total [Molar ratio] in Blood by IFCC protocol |
| 6676 | igf1-pitoisuudensd-score |  |  | 130 | 109 | 100% | name+values | 0 | [-2, -0.9, -0.6, -0.3, 0.1, 0.6, 1, 1.5, 2.5] |  | N[27];A[30] |  |  |  |  |  | Insulin-like growth factor-I [Z-score] in Serum or Plasma |
| 6677 | kreatiniini,hoitoyksikönvieritesti,veri | mmol/l | mmol/l | 163 | 120 | 100% | name+unit+values | 0 | [61, 69, 75, 79, 85, 94, 102, 111, 147] | AF[50,90] AM[60,100] | N[96] |  |  |  |  |  | Creatinine [Moles/volume] in Blood |
| 6678 | kupari,punasolun | umol/l | umol/l | 312 | 250 | 100% | name+unit+values | 0 | [8.2, 8.6, 8.9, 9.2, 9.5, 9.8, 10, 10.4, 10.9] |  | N[312] |  |  |  |  |  | Copper [Moles/volume] in Red Blood Cells |
| 6679 | marevan-hoidonseur.tatesti,hoitoyksikkötekeesormenpäänäyte |  |  | 208 | 13 | 100% | name | 0 |  |  |  |  |  |  |  |  | INR in Capillary blood |
| 6680 | masennus,erotusdiagnostiikka |  |  | 130 | 129 | 100% | name | 100 |  |  |  |  |  |  |  |  | Depression differential diagnosis panel |
| 6681 | oskhi-r |  |  | 129 | 89 | 100% | name | 100 |  |  |  |  | Oskillometrisen hengityselimistön impedanssi, altistus |  |  | Exercise / functional test | Respiratory system impedance panel by Impulse oscillometry --post challenge |
| 6682 | oskhid |  |  | 128 | 85 | 100% | name | 100 |  |  |  |  | Oskillometrisen hengityselimistön impedanssi ja bronkodilataatiokoe |  |  |  | Respiratory system impedance panel by Impulse oscillometry --pre and post bronchodilation |
| 6683 | p-adam13 | % | % | 325 | 209 | 95% | name+unit+values | 0 | [25, 38, 43, 49, 55, 63, 72, 83, 99] |  | N[98];A[31];L[76] |  | P -ADAMTS13, aktiivisuus, plasmasta |  | Plasma |  | von Willebrand factor cleaving protease (ADAMTS13) actual/normal in Plasma |
| 6684 | p-antifactorix-aktiivisuus(hep.estovaikutusak | iu/ml | iu/ml | 135 | 63 | 79% | name+unit+values | 0 | [0.13, 0.15, 0.17, 0.22, 0.28, 0.34, 0.46, 0.59, 0.78] |  |  |  |  |  | Plasma |  | Heparin [Units/volume] in Plasma by Chromogenic method |
| 6685 | p-sukupuolihormonejasitovaglobuliini | nmol/l | nmol/l | 178 | 152 | 91% | name+unit+values | 0 | [16, 22, 25, 29, 34, 40, 49, 63, 81] | AM[18,54] | N[93];A[56] |  |  |  | Plasma |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 6686 | p-tshmääritykseenvaikuttavienhäiriötekijöidenselvitys | mu/l | mu/l | 106 | 98 | 100% | name+unit+values | 0 | [0.88, 1.63, 3.04, 3.76, 5.31, 5.94, 7.69, 11.27, 21] |  |  |  |  |  | Plasma |  | Thyrotropin [Units/volume] in Serum or Plasma |
| 6687 | perinnöllinenrinta-jaovariosyöpäalttius,perusgeenipaneelings-menetelmällä |  |  | 120 | 118 | 100% | name | 100 |  |  | N[22] |  |  |  |  |  | Hereditary breast and ovarian cancer panel - Blood or Tissue by Molecular genetics method |
| 6688 | pika-crptyöterveysasemalla |  |  | 251 | 116 | 100% | name+values | 41.43 | [8, 8, 8, 11, 15, 19, 24, 33, 57] |  |  | BELOW 41% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 6689 | pt-aktig |  |  | 181 | 176 | 100% | name | 100 |  |  |  |  | Pt-Liikeativiteettirekisteröinti, aktigrafia |  | Patient |  | Actigraphy study |
| 6690 | pt-aktig-2 |  |  | 174 | 164 | 100% | name | 100 |  |  |  |  | Pt-Liikeaktiviteettirekisteröinti, aktigrafia, vaativa |  | Patient |  | Actigraphy study |
| 6691 | s-c3nef |  |  | 172 | 113 | 100% | name | 100 |  |  | N[61] | POS 6%, NEG 63% | S -C3-Nefriittitekijä |  | Serum |  | Complement C3 nephritic factor [Presence] in Serum |
| 6692 | s-pölyer(ent.phadiatop)tykslab | u/ml | u/ml | 154 | 152 | 100% | name+unit+values | 0 | [0.02, 0.03, 0.05, 0.06, 0.09, 0.24, 0.9, 2.71, 6.65] |  | N[101];A[53] |  |  |  | Serum |  | Inhalant allergen mix IgE Ab [Units/volume] in Serum |
| 6693 | s-tnf | ng/l | ng/l | 105 | 74 | 67% | name+unit+values | 0 | [4.7, 5.4, 6.4, 7, 7.7, 8.7, 11, 13, 24] |  | N[21];A[21];H[27] |  | S -Tuumorinekroositekijä, alfa |  | Serum |  | Tumor necrosis factor alpha [Mass/volume] in Serum or Plasma |
| 6694 | sars-cov-2,influenssaa,bja |  |  | 231 | 209 | 100% | name | 100 |  |  |  |  |  |  |  |  | SARS-CoV-2 (COVID-19) and Influenza virus A and B and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection |
| 6695 | sars-cov-2-antigeenitesti,pikatesti |  |  | 119 | 104 | 100% | name | 100 |  |  | A[15] | POS 13%, NEG 87% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay |
| 6696 | seeruminkokonaisiga-pitoisuusphadiaprimella |  |  | 120 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | IgA [Mass/volume] in Serum or Plasma |
| 6697 | somaattistenmutaatioidenngs-tuumoripaneeli(32geeniä) |  |  | 146 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  | Somatic gene mutations panel - Tissue by Molecular genetics method |
| 6698 | sukupuolihormonejasitovaglobuliini | nmol/l | nmol/l | 179 | 109 | 100% | name+unit+values | 0 | [16, 22, 26, 30, 35, 38, 45, 50, 60] | AM[14,71] | N[165];A[14] |  |  |  |  |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 6699 | tntvieritesti,terveyskeskuksille |  |  | 155 | 142 | 88% | name | 100 |  |  |  | BELOW 95% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 6700 | trisyklisetantidepressantit(kval),virtsasta |  |  | 183 | 93 | 100% | name | 100 |  |  |  | NEG 78% |  |  |  |  | Tricyclic antidepressants [Presence] in Urine |
| 6701 | troponiini-t-pit.hoitoyksikkötekeevieritestilaitteella |  |  | 127 | 83 | 92% | name | 100 |  |  |  |  |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 6702 | u-kemiallinenseulonta,vieritestihoitoyksikössä |  |  | 142 | 119 | 100% | name | 100 |  |  |  | NEG 6% |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 6703 | u-trisyklisetantidepressantit(kval) |  |  | 175 | 126 | 100% | name | 100 |  |  | N[19] | NEG 90% |  |  | Urine |  | Tricyclic antidepressants [Presence] in Urine |
| 6704 | verenpainetauti,erotusdiagnostiikka |  |  | 189 | 188 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hypertension differential diagnosis panel |

