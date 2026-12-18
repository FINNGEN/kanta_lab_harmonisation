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
Here is group 1060.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010517 | Carboxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 1.000 | 328,480 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 394,272,380 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 1,267,800 |
| 3002951 | Fungus identified in Skin by Culture | LOINC | TRUE |  | 1.000 | 159,350 |
| 3000494 | Fungus identified in Specimen by Culture | LOINC | TRUE |  | 1.000 | 543,550 |
| 40759836 | Histone Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 3000068 | oxyCODONE [Presence] in Urine | LOINC | TRUE |  | 1.000 | 4,962,540 |
| 3043238 | Trisomy 21 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 1.000 | 253,240 |
| 3020717 | Zinc [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 29,220 |
| 3018308 | Bromide [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3006567 | Chloride [Moles/time] in 24 hour Urine | LOINC | TRUE | mmol/(24.h) | 1.000 | 94,380 |
| 3017461 | Flecainide [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3005219 | Iodine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 1.000 | 137,420 |
| 40761863 | Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 1.000 | 4,160 |
| 3047352 | Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 1.000 | 257,130 |
| 4092505 | Urea reduction ratio | SNOMED | TRUE |  | 1.000 | 0 |
| 36660697 | Celiac disease serology panel - Serum | LOINC | TRUE |  | 0.966 | 0 |
| 3002752 | Chloride [Moles/volume] in 24 hour Urine | LOINC | TRUE | mmol/L | 0.966 | 29,180 |
| 3048530 | Fibrin D-dimer DDU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.962 | 228,960 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.955 | 1,125,480 |
| 3026383 | Bromide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.950 | 0 |
| 3000636 | Histone Ab [Presence] in Serum | LOINC | TRUE |  | 0.946 | 20,000 |
| 40760460 | Chloride [Moles/time] in 12 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.946 | 0 |
| 3021180 | Histone Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.943 | 2,920 |
| 3030704 | Iodide [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.941 | 0 |
| 4089159 | Grip strength | SNOMED | TRUE |  | 0.941 | 2,306,050 |
| 40761859 | Histone Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.940 | 0 |
| 3049207 | Fetal Trisomy 21 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.939 | 248,480 |
| 645204 | Flecainide [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.936 | 0 |
| 3041519 | Chloride [Mass/time] in 24 hour Urine | LOINC | TRUE | g/(24.h) | 0.932 | 1,670 |
| 44816941 | Coenzyme Q10 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.930 | 0 |
| 3010879 | Iodine [Mass/volume] in 24 hour Urine | LOINC | TRUE | mg/L | 0.930 | 0 |
| 3013607 | Fungus # 2 identified in Specimen by Culture | LOINC | TRUE |  | 0.929 | 152,390 |
| 3037869 | Flecainide [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.928 | 0 |
| 3007534 | oxyCODONE [Presence] in Specimen | LOINC | TRUE |  | 0.927 | 34,800 |
| 3051714 | Fibrin D-dimer FEU [Mass/volume] in Platelet poor plasma | LOINC | TRUE | ug/L | 0.927 | 1,760,430 |
| 3006689 | Flecainide [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.927 | 3,030 |
| 1616670 | Carboxyhemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.923 | 0 |
| 40762092 | Chloride [Moles/time] in 18 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.922 | 0 |
| 1091634 | Fungus [Presence] in Specimen | LOINC | TRUE |  | 0.919 | 0 |
| 3023081 | Carboxyhemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.918 | 1,158,940 |
| 3021016 | oxyCODONE [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.918 | 3,753,820 |
| 3014948 | Fungus # 4 identified in Specimen by Culture | LOINC | TRUE |  | 0.918 | 151,960 |
| 3027244 | Fungus identified in Specimen by Environmental culture | LOINC | TRUE |  | 0.914 | 7,540 |
| 3046138 | Fungus # 5 identified in Specimen by Culture | LOINC | TRUE |  | 0.914 | 0 |
| 3052845 | Fungus # 6 identified in Specimen by Culture | LOINC | TRUE |  | 0.912 | 0 |
| 40760458 | Chloride [Moles/volume] in 12 hour Urine | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3034030 | Carboxyhemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 0.912 | 11,410 |
| 3044908 | Iodine [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.911 | 0 |
| 3011033 | Fungus # 3 identified in Specimen by Culture | LOINC | TRUE |  | 0.911 | 151,950 |
| 3038383 | Fibrin D-dimer [Titer] in Platelet poor plasma | LOINC | TRUE | 1 | 0.911 | 26,440 |
| 3017394 | Zinc [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.910 | 272,840 |
| 3029977 | Fungus # 8 identified in Specimen by Culture | LOINC | TRUE |  | 0.910 | 0 |
| 3049736 | Fungus # 7 identified in Specimen by Culture | LOINC | TRUE |  | 0.908 | 0 |
| 3030590 | Histone IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.908 | 0 |
| 40766251 | Carboxyhemoglobin/Hemoglobin.total in Venous cord blood | LOINC | TRUE | % | 0.907 | 0 |
| 3028653 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.906 | 4,826,990 |
| 3033427 | Fungus identified in Specimen | LOINC | TRUE |  | 0.906 | 3,560 |
| 37208922 | Urea reduction ratio in serum | SNOMED | TRUE |  | 0.906 | 0 |
| 3026941 | Chloride [Moles/time] in 24 hour Stool | LOINC | TRUE | mmol/(24.h) | 0.905 | 0 |
| 46235244 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.904 | 0 |
| 3036184 | Bromide [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.903 | 0 |
| 3052716 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.DDU | LOINC | TRUE | ug/L | 0.902 | 3,550 |
| 648018 | Fibrin D-dimer [Measurement] in Platelet poor plasma | LOINC | FALSE |  | 0.901 | 0 |
| 3031798 | Histone IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.901 | 0 |
| 3024317 | Carboxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.900 | 4,530 |
| 40760459 | Chloride [Moles/volume] in 2 hour Urine | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 1988260 | Cardiovascular disease 10Y risk [Likelihood] | LOINC | TRUE |  | 0.899 | 0 |
| 3039169 | Iodine [Mass/volume] in Urine collected for unspecified duration | LOINC | TRUE | mg/L | 0.897 | 0 |
| 3019439 | Fungus identified in Tissue by Culture | LOINC | TRUE |  | 0.896 | 8,120 |
| 3005639 | oxyCODONE [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.896 | 817,620 |
| 42869639 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Venous blood | LOINC | TRUE |  | 0.892 | 0 |
| 40770418 | Trisomy 18 + Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.891 | 6,510 |
| 3019364 | Iodine Free [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.891 | 0 |
| 3012868 | oxyCODONE [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.891 | 6,670 |
| 4030741 | Hand grip | SNOMED | TRUE |  | 0.890 | 0 |
| 3049860 | Trisomy 21+Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.889 | 0 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.888 | 6,720,790 |
| 3034740 | Histone H2a+H2b Ab [Presence] in Serum | LOINC | TRUE |  | 0.886 | 0 |
| 3015823 | Fibrin D-dimer [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.885 | 524,360 |
| 37208921 | Urea reduction ratio in plasma | SNOMED | TRUE |  | 0.884 | 0 |
| 40757587 | Urea reduction ratio in Serum or Plasma | LOINC | TRUE | % | 0.884 | 311,920 |
| 3007561 | Coenzyme Q10 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.883 | 41,120 |
| 3009475 | Histone H2a+H2b Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.882 | 1,180 |
| 3000401 | Fibrin+Fibrinogen fragments [Mass/volume] in Platelet poor plasma | LOINC | TRUE | mg/L | 0.880 | 54,090 |
| 3048559 | Fetal Nuchal fold [Multiple of the median] Thickness US | LOINC | TRUE |  | 0.879 | 145,370 |
| 645251 | Iodine [Measurement] in Urine | LOINC | FALSE |  | 0.877 | 0 |
| 3052648 | Fibrin D-dimer [Mass/volume] in Platelet poor plasma by Immunoassay.FEU | LOINC | TRUE | mg/L | 0.876 | 176,770 |
| 1469485 | Fungus identified in Pus by Culture | LOINC | TRUE |  | 0.876 | 0 |
| 3030847 | Flecainide [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.876 | 0 |
| 3005433 | Fungus identified in Nail by Culture | LOINC | TRUE |  | 0.874 | 5,760 |
| 40758958 | Chloride [Moles/volume] in 24 hour Stool | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.873 | 34,820 |
| 3004167 | Zinc [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.872 | 15,020 |
| 3035133 | Fungus identified in Wound by Culture | LOINC | TRUE |  | 0.871 | 11,950 |
| 37164068 | Bromide molar concentration in serum | SNOMED | TRUE |  | 0.869 | 0 |
| 3034223 | HYDROcodone [Presence] in Urine | LOINC | TRUE |  | 0.868 | 178,920 |
| 903650 | Cigarettes pack-years smoked during life | OMOP Extension | TRUE |  | 0.867 | 0 |
| 3037311 | Chloride [Moles/volume] in Urine collected for unspecified duration | LOINC | TRUE | mmol/L | 0.866 | 0 |
| 648044 | oxyCODONE [Measurement] in Urine | LOINC | FALSE |  | 0.864 | 0 |
| 3052868 | Fetal Trisomy 18 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.863 | 205,910 |
| 3009171 | Fungus identified in Blood by Culture | LOINC | TRUE |  | 0.863 | 8,250 |
| 646935 | Zinc [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.862 | 0 |
| 40761531 | oxyCODONE+oxyMORphone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.862 | 354,240 |
| 40758434 | Fungus [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.859 | 48,660 |
| 3019359 | Fungus identified in Hair by Culture | LOINC | TRUE |  | 0.858 | 0 |
| 3015597 | Iodine [Mass/time] in 24 hour Urine | LOINC | TRUE | mg/(24.h) | 0.858 | 2,310 |
| 36660507 | Chloride [Moles/volume] in Urine from Fetus | LOINC | TRUE | mmol/L | 0.857 | 0 |
| 3017228 | Iodine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.856 | 0 |
| 3000372 | Fungus identified in Isolate by Culture | LOINC | TRUE |  | 0.856 | 10,330 |
| 44807138 | Nuchal translucency multiple of median | SNOMED | TRUE |  | 0.856 | 0 |
| 3008771 | Zinc [Moles/volume] in Red Blood Cells | LOINC | TRUE | umol/L | 0.855 | 0 |
| 3037371 | Bromide [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.855 | 0 |
| 3030960 | Fetal nuchal translucency measured by US | LOINC | TRUE |  | 0.854 | 0 |
| 648568 | Histone Ab [Measurement] in Serum | LOINC | FALSE |  | 0.853 | 0 |
| 3000186 | Fungus identified in Aspirate by Culture | LOINC | TRUE |  | 0.852 | 17,260 |
| 40763958 | oxyCODONE+oxyMORphone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.852 | 0 |
| 3031814 | Bromide [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.851 | 0 |
| 46235246 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.851 | 1,960 |
| 647064 | Coenzyme Q10 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.851 | 0 |
| 36305056 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.851 | 0 |
| 40765995 | Histone Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.850 | 0 |
| 37169010 | Bromide molar concentration in plasma | SNOMED | TRUE |  | 0.850 | 0 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.849 | 4,788,950 |
| 3025644 | oxyMORphone [Presence] in Urine | LOINC | TRUE |  | 0.849 | 26,370 |
| 42869640 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE |  | 0.849 | 0 |
| 3046746 | Zinc [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.847 | 0 |
| 3001260 | Chloride [Moles/volume] in Stool | LOINC | TRUE | mmol/L | 0.847 | 11,010 |
| 3044223 | Zinc [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.846 | 0 |
| 40760886 | Gliadin peptide IgA and IgG panel - Serum | LOINC | TRUE |  | 0.846 | 2,060 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.845 | 78,560 |
| 3038738 | Fungus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.844 | 27,900 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.841 | 534,400 |
| 3008193 | Fungus identified in Specimen by Fungus stain | LOINC | TRUE |  | 0.840 | 72,430 |
| 37166967 | Iodine molar concentration in urine | SNOMED | TRUE |  | 0.839 | 0 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.838 | 350,670 |
| 37160139 | Flecainide mass concentration in plasma | SNOMED | TRUE |  | 0.838 | 0 |
| 46235238 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.837 | 0 |
| 3042119 | Coenzyme Q10 [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.837 | 0 |
| 46235159 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.835 | 0 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 0.833 | 116,475,150 |
| 3030596 | Flecainide [Mass/volume] in Serum or Plasma --peak | LOINC | TRUE | mg/L | 0.833 | 0 |
| 3022795 | Bromazepam [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.833 | 0 |
| 3045527 | Zinc [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.828 | 0 |
| 44805437 | Grip strength of left hand | SNOMED | TRUE |  | 0.828 | 0 |
| 4010414 | Flecainide measurement | SNOMED | TRUE |  | 0.826 | 3,140 |
| 46235163 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.825 | 1,920 |
| 3010969 | Propafenone [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.824 | 0 |
| 3032190 | Trisomy 21 risk cutoff in Fetus | LOINC | TRUE |  | 0.823 | 38,260 |
| 42870586 | Tissue transglutaminase IgA + Gliadin peptides IgA and IgG panel - Serum | LOINC | TRUE |  | 0.822 | 3,540 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.822 | 324,020 |
| 3029040 | Trisomy 18 risk cutoff in Fetus | LOINC | TRUE |  | 0.822 | 39,420 |
| 40757500 | Chloride [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.821 | 6,590 |
| 3024445 | Bromide [Mass/volume] in Specimen | LOINC | TRUE | mg/L | 0.820 | 0 |
| 40758856 | Tissue transglutaminase IgA and IgG panel - Serum | LOINC | TRUE |  | 0.818 | 0 |
| 4307436 | Serum flecainide level | SNOMED | TRUE |  | 0.818 | 0 |
| 40758655 | Brompheniramine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.818 | 0 |
| 44805438 | Grip strength of right hand | SNOMED | TRUE |  | 0.817 | 0 |
| 3013059 | Manganese [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.814 | 0 |
| 3002156 | Zinc [Moles/volume] in Semen | LOINC | TRUE | umol/L | 0.814 | 0 |
| 46235240 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.813 | 1,920 |
| 3036317 | Flecainide [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.811 | 0 |
| 21494713 | Coenzyme Q10.reduced [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.811 | 0 |
| 3025883 | Mexiletine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.810 | 0 |
| 3005033 | Fetal Nuchal fold Thickness US | LOINC | TRUE |  | 0.809 | 160,580 |
| 3001186 | Copper [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.804 | 10,320 |
| 1091400 | Fungus [Presence] in Tissue by KOH preparation | LOINC | TRUE |  | 0.803 | 0 |
| 43533991 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.802 | 4,840 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 0.802 | 1,972,810 |
| 3034859 | Tissue transglutaminase Ab panel - Serum | LOINC | TRUE |  | 0.801 | 10,660 |
| 3050401 | Trisomy 21 risk based on maternal age+Pregnancy associated plasma protein A+Choriogonadotropin+Nuchal translucency [Likelihood] in Fetus | LOINC | TRUE |  | 0.800 | 0 |
| 21492787 | Cardiovascular disease 10Y risk [Likelihood] ACC-AHA Pooled Cohort by Goff 2013 | LOINC | TRUE |  | 0.798 | 1,430 |
| 40758447 | Fungus [Presence] in Bronchial specimen by KOH preparation | LOINC | TRUE |  | 0.796 | 24,540 |
| 3012095 | Magnesium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.794 | 4,765,280 |
| 40763531 | Fetal Nuchal fold [Multiple of the median] Thickness adjusted for maternal weight | LOINC | TRUE |  | 0.789 | 0 |
| 3022475 | Manganese [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 0.789 | 0 |
| 3026103 | Zinc [Presence] in Blood | LOINC | TRUE |  | 0.789 | 36,790 |
| 46235161 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.786 | 0 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.785 | 59,780 |
| 36032156 | Cardiovascular disease lifetime risk [Likelihood] ACC-AHA Pooled Cohort by Goff 2013 | LOINC | TRUE |  | 0.785 | 0 |
| 36660558 | Celiac disease IgA and HLA typing and serology panel - Blood or Tissue | LOINC | TRUE |  | 0.783 | 0 |
| 40758433 | Fungus [Presence] in Sputum by KOH preparation | LOINC | TRUE |  | 0.783 | 55,230 |
| 3051339 | Copper [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.782 | 0 |
| 3045436 | Fungus identified in Body fluid by Fungus stain | LOINC | TRUE |  | 0.781 | 18,690 |
| 46235164 | Fetal Trisomy 13 risk [Likelihood] based on Plasma cell-free+WBC DNA by Dosage of chromosome-specific cfDNA Narrative | LOINC | TRUE |  | 0.780 | 1,920 |
| 3022316 | Zinc [Moles/volume] in Cerebral spinal fluid | LOINC | TRUE | umol/L | 0.778 | 0 |
| 4310351 | Celiac disease screen | SNOMED | TRUE |  | 0.778 | 83,730 |
| 3051868 | Trisomy 21 risk based on maternal age+Alpha-1-Fetoprotein+Choriogonadotropin+Estriol.unconjugated [Likelihood] in Fetus | LOINC | TRUE |  | 0.777 | 5,420 |
| 43533990 | Fetal Trisomy 18 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.776 | 4,840 |
| 40762271 | Insulin [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | pmol/L | 0.769 | 0 |
| 44816657 | Yeast [Presence] in Specimen by Gram stain | LOINC | TRUE |  | 0.768 | 46,540 |
| 21494712 | Coenzyme Q10.reduced/Coenzyme Q10 in Serum or Plasma | LOINC | TRUE | % | 0.764 | 0 |
| 646786 | Synthetic opioids [Presence] in Urine | LOINC | FALSE |  | 0.762 | 0 |
| 3044182 | Acetaminophen+oxyCODONE [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.755 | 62,320 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.754 | 31,430 |
| 3015370 | Fetal Nuchal fold Study observation US | LOINC | TRUE |  | 0.749 | 0 |
| 40768546 | Cardiovascular disease 10Y risk [#] SCORE.PC.Conroy 2003 | LOINC | TRUE |  | 0.747 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.744 | 0 |
| 42529367 | Grip strength Hand - left Dynamometer | LOINC | TRUE |  | 0.743 | 0 |
| 44786676 | Probability of developing disease assessed [Likelihood] | LOINC | TRUE |  | 0.741 | 0 |
| 40768547 | Cardiovascular disease 10Y risk [#] SCORE.Quick.Conroy 2003 | LOINC | TRUE |  | 0.737 | 0 |
| 37397947 | Coeliac disease screen | SNOMED | TRUE |  | 0.735 | 0 |
| 42529368 | Grip strength Hand - right Dynamometer | LOINC | TRUE |  | 0.732 | 0 |
| 1091995 | Prostate cancer risk [Likelihood] | LOINC | TRUE | 1 | 0.732 | 0 |
| 37170842 | Ubiquinone mass concentration in serum | SNOMED | TRUE |  | 0.731 | 0 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.728 | 0 |
| 40771561 | Enterocyte Ab panel - Serum | LOINC | TRUE |  | 0.726 | 0 |
| 3001951 | Fetal Crown Rump length US | LOINC | TRUE |  | 0.725 | 160,500 |
| 43055127 | Homocyst(e)ine [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | umol/L | 0.724 | 0 |
| 1091080 | Coenzyme Q10 [Moles/mass] in Tissue | LOINC | TRUE | umol/kg | 0.720 | 0 |
| 36203349 | Presumptive Rh [Type] in Saliva (oral fluid) by Molecular genetics method | LOINC | TRUE |  | 0.719 | 0 |
| 44814110 | Urea/creatinine ratio measurement | SNOMED | TRUE |  | 0.716 | 6,630 |
| 3008803 | Fetal Nuchal fold Narrative Study observation US | LOINC | TRUE |  | 0.716 | 0 |
| 3046005 | Fetal Spine Length from T6 to L3 US | LOINC | TRUE |  | 0.716 | 0 |
| 4201940 | Coronary heart disease risk | SNOMED | TRUE |  | 0.714 | 63,200 |
| 745526 | Red blood cell antigen (fetal RhD gene analysis), next-generation sequencing of circulating cell-free DNA (cfDNA) of blood in pregnant individuals known to be RhD negative, reported as positive or negative | CPT4 | TRUE |  | 0.712 | 0 |
| 745568 | Red blood cell antigen (fetal rhd), pcr analysis of exon 4 of rhd gene and housekeeping control gene gapdh from whole blood in pregnant individuals at 10+ weeks gestation known to be rhd negative, reported as fetal rhd status (Deprecated) | CPT4 | TRUE |  | 0.712 | 0 |
| 42529268 | Grip Strength Test [NIH Toolbox] | LOINC | TRUE |  | 0.710 | 0 |
| 3037640 | RHD gene allele [Genotype] in Amniotic fluid by Molecular genetics method Nominal | LOINC | TRUE |  | 0.708 | 0 |
| 3002155 | Fetal Femur diaphysis [Length] US | LOINC | TRUE |  | 0.706 | 0 |
| 3010441 | Fetal Femur length/Abdominal circumference derived by US | LOINC | TRUE |  | 0.703 | 0 |
| 3040332 | Fetal Nasal bone diaphysis [Length] US | LOINC | TRUE |  | 0.702 | 5,940 |
| 3033744 | RHD and RHCE gene alleles [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.699 | 0 |
| 3034603 | RHD gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.696 | 0 |
| 46236730 | Fetal RhD antigen in Plasma cell-free DNA by MS.MALDI-TOF | LOINC | TRUE |  | 0.695 | 0 |
| 44811592 | Urine urea:creatinine ratio measurement | SNOMED | TRUE |  | 0.691 | 0 |
| 3038276 | Urea/Creatinine [Ratio] in Urine | LOINC | TRUE | mol/kg | 0.686 | 4,370 |
| 3004943 | Alpha-1-Fetoprotein [Multiple of the median] in Amniotic fluid | LOINC | TRUE | 1 | 0.686 | 4,620 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.686 | 220,360 |
| 3046305 | Fetal cell screen [Presence] in Blood by Rosette test | LOINC | TRUE |  | 0.683 | 6,300 |
| 40758373 | HPFH-6 gene [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.683 | 0 |
| 44807243 | Alpha fetoprotein multiple of median measurement | SNOMED | TRUE |  | 0.680 | 0 |
| 40757556 | Weak D Ag [Presence] on Red Blood Cells from Fetus | LOINC | TRUE |  | 0.679 | 0 |
| 4074649 | Urea nitrogen measurement | SNOMED | TRUE |  | 0.678 | 45,387,550 |
| 4197842 | Urine reducing substance measurement | SNOMED | TRUE |  | 0.677 | 0 |
| 21495000 | Muscle strength | LOINC | TRUE |  | 0.674 | 0 |
| 4327332 | Manual muscle-testing of hand | SNOMED | TRUE |  | 0.672 | 29,270 |
| 4055969 | Urine total reducing substance measurement | SNOMED | TRUE |  | 0.672 | 0 |
| 3007668 | Fetal Thorax Circumference US | LOINC | TRUE |  | 0.670 | 0 |
| 602833 | Framingham cardiovascular disease 30 year risk score | SNOMED | TRUE |  | 0.663 | 0 |
| 44802483 | Grip ability test scale | SNOMED | TRUE |  | 0.660 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.659 | 1,518,890 |
| 36031274 | Cardiovascular disease 10Y risk goal based on ACC-AHA Pooled Cohort by Goff 2013 | LOINC | TRUE |  | 0.654 | 0 |
| 36305032 | Tobacco use panel | LOINC | TRUE |  | 0.643 | 0 |
| 4151768 | Pack years | SNOMED | TRUE |  | 0.641 | 91,033,880 |
| 36304949 | Omega-3 (EPA+DHA) index risk in Serum or Plasma | LOINC | TRUE |  | 0.640 | 10,250 |
| 37174452 | Icterus index ordinal value in serum | SNOMED | TRUE |  | 0.639 | 0 |
| 4169147 | Health status index | SNOMED | TRUE |  | 0.636 | 0 |
| 21491594 | Liver fibrosis score in Serum or Plasma Calculated by HepaScore | LOINC | TRUE | 1 | 0.636 | 0 |
| 36303453 | Omega-3 (EPA+DHA) index in Serum or Plasma | LOINC | TRUE | % | 0.634 | 12,350 |
| 1002455 | Nonalcoholic steatohepatitis score in Serum or Plasma | LOINC | TRUE | 1 | 0.632 | 3,920 |
| 21491254 | Liver fibrosis score panel - Serum or Plasma Calculated by HepaScore | LOINC | TRUE |  | 0.628 | 0 |
| 37021342 | Insulin resistance score in Serum by Calculated.CardioIQ | LOINC | TRUE | 1 | 0.626 | 33,110 |
| 1761797 | Liver fibrosis score in Serum or Plasma by Calculated.Agile4 | LOINC | TRUE | 1 | 0.624 | 0 |
| 3029316 | Horowitz index in Venous blood | LOINC | TRUE | mm[Hg] | 0.623 | 3,840 |
| 4306239 | International normalized ratio | SNOMED | TRUE |  | 0.617 | 3,956,220 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.605 | 72,776,170 |
| 4261078 | Calculation of international normalized ratio | SNOMED | TRUE |  | 0.596 | 92,593,680 |
| 3964788 | Bone marrow transplant chimerism panel - Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.594 | 0 |
| 4306576 | International normalized ratio within reference range | SNOMED | TRUE |  | 0.590 | 34,900 |
| 21491379 | Acenocoumarol [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.588 | 0 |
| 42742321 | Chimerism (engraftment) analysis, post transplantation specimen (eg, hematopoietic stem cell), includes comparison to previously performed baseline analyses; with cell selection (eg, CD3, CD33), each cell type | CPT4 | TRUE |  | 0.584 | 111,620 |
| 3034698 | Nitrate [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.581 | 0 |
| 42742320 | Chimerism (engraftment) analysis, post transplantation specimen (eg, hematopoietic stem cell), includes comparison to previously performed baseline analyses; without cell selection | CPT4 | TRUE |  | 0.581 | 116,440 |
| 3005533 | CD34+DR+ cells/cells in Blood | LOINC | TRUE | % | 0.574 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.571 | 7,019,740 |
| 3037816 | CD4+CD8+ cells/cells in Blood | LOINC | TRUE | % | 0.571 | 33,660 |
| 44817113 | Chediak-Higashi cells [Presence] in Blood | LOINC | TRUE |  | 0.571 | 0 |
| 3030305 | CD1 blasts/Blasts in Blood | LOINC | TRUE | % | 0.566 | 0 |
| 3044446 | CD20+CD52+ cells/cells in Blood | LOINC | TRUE | % | 0.566 | 0 |
| 3030535 | CD1a blasts/Blasts in Blood | LOINC | TRUE | % | 0.563 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2693 | -kvriski |  |  | 149 | 141 | 100% | name+values | 0.67 | [0, 2, 2, 4, 5, 6, 7, 7, 9] |  |  |  |  |  |  |  | Cardiovascular disease risk [Likelihood] |
| 2694 | -niskaturvotus | mm | mm | 824 | 801 | 89% | name+unit+values | 0 | [0.9, 1.04, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.9] |  | N[9] |  |  |  |  |  | Nuchal translucency [Length] in Fetus by US |
| 2695 | -niskaturvotus |  |  | 102 | 102 | 11% | name | 48.04 |  |  |  |  |  |  |  |  | Nuchal translucency [Length] in Fetus by US |
| 2696 | -sien-vi |  |  | 164 | 144 | 100% | name | 100 |  |  |  |  |  |  |  | Culture | Fungus identified in Specimen by Culture |
| 2697 | -sien-vr |  |  | 181 | 161 | 100% | name | 100 |  |  | N[6] |  |  |  |  | Staining | Fungus [Presence] in Specimen by Stain |
| 2698 | askivuosia | u/24h | u/24h | 177 | 177 | 88% | name+unit+values | 0 | [0, 0, 0, 0, 0, 3, 10, 20, 30] |  |  |  |  |  |  |  | Tobacco pack years |
| 2699 | b-aivoinr | inr | inr | 203 | 188 | 100% | name+unit+values | 0 | [0.9, 1, 1, 1, 1, 1, 1.1, 1.1, 1.6] |  |  |  |  |  | Blood |  | INR in Blood |
| 2700 | b-elinkim |  |  | 152 | 126 | 100% | name | 100 |  |  | N[107] |  |  |  | Blood |  | Chimerism in Blood |
| 2701 | b-sikiör |  |  | 110 | 66 | 100% | name | 100 |  |  |  | POS 56%, NEG 37% |  |  | Blood |  | Fetal RhD [Presence] in Maternal blood by Molecular genetics |
| 2702 | b-zn | umol/l | umol/l | 488 | 408 | 99% | name+unit+values | 0.61 | [74, 80, 84, 87, 89, 92, 95, 100, 105] | AF[61,115] AM[61,115] | N[338] |  | B -Sinkki |  | Blood |  | Zinc [Moles/volume] in Blood |
| 2703 | down-riskisuhde,2.-sikiö |  |  | 118 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 21 risk [Likelihood] in Fetus |
| 2704 | du-cl | mmol | mmol | 423 | 369 | 81% | name+unit+values | 0 | [82, 103, 124, 139, 159, 174, 205, 248, 309] | AF[85,260] AM[85,260] | N[71];A[114];L[16];H[26] |  | dU-Kloridi |  | 24-hour urine | Clearance | Chloride [Moles/time] in 24 hour Urine |
| 2705 | eivoitu |  |  | 216 | 193 | 100% | name | 100 |  |  | N[36] |  |  |  |  |  |  |
| 2706 | fp-zn | umol/l | umol/l | 173 | 150 | 84% | name+unit+values | 0 | [8.7, 9.7, 10.4, 11, 11.9, 12.4, 13, 14.1, 15.9] |  | N[98];L[36] |  | fP-Sinkki |  | Fasting plasma |  | Zinc [Moles/volume] in Serum or Plasma --fasting |
| 2707 | fs-ubikin | umol/l | umol/l | 457 | 381 | 100% | name+unit+values | 0 | [0.72, 0.85, 0.96, 1.07, 1.2, 1.4, 1.6, 1.99, 2.57] |  | N[343];H[74] |  | fS-Ubikinoni |  | Fasting serum |  | Coenzyme Q10 [Moles/volume] in Serum or Plasma --fasting |
| 2708 | histoni-ib |  |  | 113 | 109 | 100% | name | 100 |  |  |  | POS 6%, NEG 88% |  |  |  |  | Histone Ab [Presence] in Serum by Immunoblot |
| 2709 | ikäriski,trisomia |  |  | 334 | 308 | 100% | name | 100 |  |  | N[11] |  |  |  |  |  | Trisomy 21 risk based on maternal age [Likelihood] |
| 2710 | ntmomk2,2.-sikiö |  |  | 118 | 118 | 100% | name | 86.44 |  |  |  |  |  |  |  |  | Nuchal translucency [Multiple of the median] in Fetus by US |
| 2711 | oksikodoni |  |  | 190 | 66 | 100% | name | 100 |  |  |  | NEG 90% |  |  |  |  | Oxycodone [Presence] |
| 2712 | p-kloridi | mmol/l | mmol/l | 342 | 259 | 97% | name+unit+values | 0 | [94, 98, 100, 102, 103, 104, 106, 107, 108] | AF[96,111] AM[96,111] | N[217];A[10];L[38] |  |  |  | Plasma |  | Chloride [Moles/volume] in Serum or Plasma |
| 2713 | p-tkfiddo | mg/l | mg/l | 192 | 147 | 52% | name+unit+values | 0 | [0.14, 0.19, 0.22, 0.26, 0.33, 0.46, 0.54, 0.74, 1.27] | AF[,0.5] AM[,0.5] | N[108];A[65] |  |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Platelet poor plasma |
| 2714 | p-tkfiddo |  |  | 180 | 158 | 48% | name+values | 15.56 | [0.18, 0.24, 0.3, 0.34, 0.39, 0.49, 0.7, 1, 1.7] |  | N[100];A[62] | BELOW 4% |  |  | Plasma |  | Fibrin D-dimer [Mass/volume] in Platelet poor plasma |
| 2715 | p-zn | umol/l | umol/l | 4140 | 2587 | 93% | name+unit+values | 0.19 | [8.6, 9.6, 10.3, 11, 11.7, 12.1, 13, 14, 15.8] | AF[9,22] AM[12,26] | N[1306];A[718];L[167];H[66] |  | P -Sinkki |  | Plasma |  | Zinc [Moles/volume] in Serum or Plasma |
| 2716 | p-zn |  |  | 296 | 244 | 7% | name+values | 32.43 | [7.5, 9, 10, 11, 11.6, 12, 12.5, 13, 14.1] | AF[9,22] AM[12,26] | N[35];A[52];L[6] |  | P -Sinkki |  | Plasma |  | Zinc [Moles/volume] in Serum or Plasma |
| 2717 | pt-ureaindeksi |  |  | 208 | 35 | 100% | name | 52.4 |  |  |  |  |  |  | Patient |  | Urea reduction ratio |
| 2718 | puristusvoima |  |  | 153 | 115 | 100% | name | 100 |  |  |  |  |  |  |  |  | Hand grip strength |
| 2719 | s-br | mmol/l | mmol/l | 136 | 9 | 100% | name+unit | 2.21 |  |  | N[58] |  | S -Bromidi |  | Serum |  | Bromide [Moles/volume] in Serum or Plasma |
| 2720 | s-cl | mmol/l | mmol/l | 213 | 128 | 100% | name+unit+values | 0 | [98, 100, 101, 102, 103, 104, 105, 106, 108] | AF[99,111] AM[99,111] | N[68];A[6];L[13] |  | S -Kloridi |  | Serum | Clearance | Chloride [Moles/volume] in Serum or Plasma |
| 2721 | s-flekain | umol/l | umol/l | 342 | 197 | 76% | name+unit+values | 0.29 | [0.24, 0.31, 0.4, 0.5, 0.6, 0.7, 0.82, 1, 1.3] | AF[0.4,2.1] AM[0.4,2.1] | N[24];A[66];L[22] |  | S -Flekainidi |  | Serum |  | Flecainide [Moles/volume] in Serum or Plasma |
| 2722 | s-flekain |  |  | 106 | 75 | 24% | name | 30.19 |  |  | A[25];L[12] | BELOW 17% | S -Flekainidi |  | Serum |  | Flecainide in Serum or Plasma |
| 2723 | s-healthindex(nhi) |  |  | 267 | 245 | 100% | name+values | 0 | [61, 68, 70, 74, 77, 79, 81, 84, 87] |  |  |  |  |  | Serum |  | Health index [Score] in Serum |
| 2724 | s-keliakia |  |  | 224 | 218 | 100% | name | 100 |  |  | N[149] |  |  |  | Serum |  | Celiac disease panel - Serum |
| 2725 | s-kvriski |  |  | 251 | 232 | 97% | name+values | 4.38 | [1, 2, 3, 4, 5, 6, 7, 8, 10] |  | N[7] |  |  |  | Serum |  | Cardiovascular disease risk [Likelihood] |
| 2726 | s-niskaturvotus,2.-sikiö |  |  | 115 | 115 | 100% | name | 88.7 |  |  |  |  |  |  | Serum |  | Nuchal translucency [Length] in Fetus by US |
| 2727 | s-riski |  |  | 126 | 124 | 100% | name+values | 0.79 | [1, 2, 3, 4, 5, 6, 6, 7, 10] |  |  |  |  |  | Serum |  | Cardiovascular disease risk [Likelihood] |
| 2728 | s-sindhi |  |  | 255 | 220 | 100% | name | 100 |  |  | N[47] |  |  |  | Serum |  |  |
| 2729 | s-sinkki | umol/l | umol/l | 152 | 137 | 96% | name+unit+values | 0 | [9.5, 10.3, 10.8, 11.4, 12.1, 12.8, 13.5, 14, 15.1] | AF[9,18] AM[9,18] | N[106];L[8] |  |  |  | Serum |  | Zinc [Moles/volume] in Serum or Plasma |
| 2730 | s-zn | umol/l | umol/l | 586 | 461 | 84% | name+unit+values | 0 | [10, 10.6, 11, 11.9, 12, 13, 13, 14, 15] | AF[9,18] AM[9,18] | N[29];A[43] |  |  | Sinkki | Serum |  | Zinc [Moles/volume] in Serum or Plasma |
| 2731 | s-zn |  |  | 113 | 108 | 16% | name+values | 43.36 | [10, 10, 11, 12, 12, 12, 13, 13, 15] | AF[9,18] | N[8] |  |  | Sinkki | Serum |  | Zinc [Moles/volume] in Serum or Plasma |
| 2732 | sien-vi |  |  | 281 | 250 | 100% | name | 100 |  |  |  |  |  |  |  | Culture | Fungus identified in Specimen by Culture |
| 2733 | sk-sien-vi |  |  | 381 | 318 | 100% | name | 100 |  |  | A[45] |  |  |  | Skin | Culture | Fungus identified in Skin by Culture |
| 2734 | sk-sienivi |  |  | 168 | 145 | 100% | name | 100 |  |  | N[145] | NEG 6% |  |  | Skin |  | Fungus identified in Skin by Culture |
| 2735 | tr13riskisuhde,2.-sikiö |  |  | 118 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 13 risk [Likelihood] in Fetus |
| 2736 | tr18riskisuhde,2.-sikiö |  |  | 118 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 18 risk [Likelihood] in Fetus |
| 2737 | u-cl | mmol/l | mmol/l | 211 | 131 | 86% | name+unit+values | 1.42 | [30, 50, 63, 74, 86, 96, 113, 132, 174] |  | N[36] |  | U -Kloridi |  | Urine | Clearance | Chloride [Moles/volume] in Urine |
| 2738 | u-i | ug/l | ug/l | 322 | 251 | 92% | name+unit+values | 0 | [45, 61, 77, 96, 115, 135, 161, 202, 307] | AF[100,199] | N[251];L[24];H[15] |  | U -Jodidi |  | Urine |  | Iodine [Mass/volume] in Urine |
| 2739 | u-oksikodoni(kval) |  |  | 267 | 182 | 100% | name | 100 |  |  | N[56] | NEG 95% |  |  | Urine |  | Oxycodone [Presence] in Urine |
| 2740 | vb-hiilimonoksidi-hb | % | % | 16516 | 5878 | 99% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1, 1.1, 1.3, 1.4, 1.6, 2] | AF[0,3] AM[0,3] MF[0,3] MM[0,3] | N[10410];A[436] |  |  |  | Venous blood |  | Carboxyhemoglobin/Hemoglobin.total in Venous blood |
| 2741 | vb-hiilimonoksidi-hb |  |  | 106 | 80 | 1% | name | 77.36 |  | AF[0,3] AM[0,3] | N[27];A[31] | BELOW 39% |  |  | Venous blood |  | Carboxyhemoglobin/Hemoglobin.total in Venous blood |

