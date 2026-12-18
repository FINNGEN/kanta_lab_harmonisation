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
Here is group 1065.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 1.000 | 3,403,090 |
| 3008152 | Bicarbonate [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 1.000 | 24,831,800 |
| 3015235 | Bicarbonate [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 1.000 | 953,280 |
| 3013290 | Carbon dioxide [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 1.000 | 14,704,950 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 6,720,790 |
| 3033533 | Heterophile Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 1,320,340 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 1988744 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,729,720 |
| 3022551 | Methylenedioxymethamphetamine [Presence] in Urine | LOINC | TRUE |  | 1.000 | 157,010 |
| 3011069 | Methylphenidate [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,700 |
| 3001604 | Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 263,055,230 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 276,690,310 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 1.000 | 9,813,340 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 36,910 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 58,800 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,420 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 1.000 | 28,650 |
| 3028432 | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 1.000 | 0 |
| 3017181 | Myelocytes/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 7,261,480 |
| 3027315 | Oxygen [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 1.000 | 2,596,140 |
| 4147583 | Specific gravity of urine | SNOMED | TRUE |  | 1.000 | 0 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 3032641 | Amino acids panel - Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3016311 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 1.000 | 829,190 |
| 3022475 | Manganese [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 40761896 | Mononuclear cells/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 1.000 | 20,300 |
| 3051245 | Myoglobin [Mass/volume] in Blood | LOINC | TRUE | ug/L | 1.000 | 9,000 |
| 36303746 | Microscopic observation [Identifier] in Bone marrow by Giemsa stain | LOINC | TRUE |  | 0.980 | 0 |
| 21493350 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.977 | 14,420 |
| 3014837 | Microscopic observation [Identifier] in Bone marrow by Wright Giemsa stain | LOINC | TRUE |  | 0.971 | 46,710 |
| 40759756 | Mi-2 Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.957 | 0 |
| 3005836 | Basophils+Eosinophils+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.956 | 150,000 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.948 | 162,710,420 |
| 3010557 | Basophils+Eosinophils+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.946 | 150,000 |
| 3015040 | Creatine kinase.BB/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.944 | 8,830 |
| 3020853 | Mononuclear cells/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.944 | 48,480 |
| 3037429 | Mononuclear cells/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.943 | 26,140 |
| 3024394 | Myelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.943 | 754,790 |
| 3009490 | Mononuclear cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.941 | 33,060 |
| 1092020 | Mi-2 Ab [Units/volume] in Serum Qualitative | LOINC | TRUE |  | 0.941 | 0 |
| 40763814 | Methylphenidate [Presence] in Specimen | LOINC | TRUE |  | 0.940 | 1,790 |
| 3039869 | Mycoplasma pneumoniae Ab [Units/volume] in Serum by Complement fixation | LOINC | TRUE | 10*3.[arb'U]/L | 0.939 | 0 |
| 3004411 | Monocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.939 | 79,190 |
| 3014218 | Bicarbonate [Moles/volume] standard in Arterial blood | LOINC | TRUE | mmol/L | 0.937 | 3,062,860 |
| 3004490 | Bicarbonate [Moles/volume] standard in Capillary blood | LOINC | TRUE | mmol/L | 0.936 | 0 |
| 3020946 | Heterophile Ab [Presence] in Serum by Latex agglutination | LOINC | TRUE |  | 0.935 | 253,680 |
| 40763812 | Methylenedioxyethylamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.934 | 338,020 |
| 3008558 | Creatine kinase.MM/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.933 | 5,890 |
| 42868524 | Mononuclear cells/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 21493421 | Microscopic observation [Identifier] in Bone marrow by Toluidine blue O stain | LOINC | TRUE |  | 0.932 | 0 |
| 3007150 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.931 | 82,850 |
| 46235783 | Chloride [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.931 | 1,125,480 |
| 3041060 | Methylenedioxymethamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 25,560 |
| 3026802 | Heterophile Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.929 | 21,450 |
| 3025909 | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma by calculation | LOINC | TRUE | % | 0.929 | 2,001,260 |
| 3018229 | Myelocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.929 | 1,870,090 |
| 42868549 | Mononuclear cells/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.927 | 0 |
| 3029115 | Methylenedioxyamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.926 | 49,500 |
| 3048252 | Creatine kinase.MiMi/Creatine kinase.total in Serum or Plasma | LOINC | TRUE | % | 0.926 | 0 |
| 3023024 | Carbon dioxide [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.922 | 1,363,370 |
| 3015116 | Methadone [Presence] in Specimen | LOINC | TRUE |  | 0.922 | 253,490 |
| 3048863 | Creatine kinase.MB/Creatine kinase.total [Ratio] in Serum or Plasma | LOINC | TRUE | % | 0.921 | 91,670 |
| 40762526 | Lymphocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.920 | 4,430 |
| 42868528 | Mononuclear cells/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.920 | 0 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 3027946 | Carbon dioxide [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.918 | 30,284,470 |
| 3038104 | Monocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.917 | 2,797,130 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.917 | 0 |
| 3046383 | Heterophile Ab [Presence] in Control Serum | LOINC | TRUE |  | 0.917 | 0 |
| 647101 | Mi-2 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.915 | 0 |
| 3033575 | Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.915 | 137,788,160 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.914 | 23,920 |
| 36304954 | Microscopic observation [Identifier] in Bone marrow by Gram stain | LOINC | TRUE |  | 0.914 | 0 |
| 3039367 | Monocytes+Macrophages/Leukocytes in Blood | LOINC | TRUE | % | 0.914 | 0 |
| 3011429 | Monocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.913 | 10,660 |
| 3011668 | Microscopic observation [Identifier] in Bone marrow by Myeloperoxidase stain | LOINC | TRUE |  | 0.913 | 2,850 |
| 3020993 | Methylenedioxymethamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.912 | 113,380 |
| 3006044 | Creatine kinase.total/Creatine kinase.MB [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.912 | 268,020 |
| 1091215 | Spermatozoa IgA Ab/Spermatozoa in Semen | LOINC | TRUE | % | 0.912 | 0 |
| 3020923 | Manganese [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.911 | 3,220 |
| 3002148 | Methylenedioxymethamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.911 | 113,560 |
| 3051274 | Microscopic observation [Identifier] in Bone marrow by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.911 | 0 |
| 3038807 | Methylenedioxymethamphetamine [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.910 | 7,380 |
| 42870530 | Heterophile Ab [Presence] in Blood by Immunoassay | LOINC | TRUE |  | 0.910 | 0 |
| 3043733 | Spermatozoa IgA Ab [Presence] in Semen | LOINC | TRUE |  | 0.910 | 0 |
| 3024604 | Methylphenidate [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.909 | 0 |
| 3033043 | Mononuclear cells/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.909 | 2,680 |
| 1091099 | Spermatozoa IgG Ab/Spermatozoa in Semen | LOINC | TRUE | % | 0.909 | 0 |
| 36660727 | Heterophile Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.909 | 0 |
| 3003611 | Monocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.907 | 67,380 |
| 3030357 | Immature monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.907 | 0 |
| 3033843 | Methylphenidate [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.907 | 0 |
| 3013950 | Basophils+Eosinophils+Monocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.906 | 55,330 |
| 3026395 | Mycoplasma pneumoniae Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.906 | 18,210 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.906 | 30,240,600 |
| 37020636 | Mycoplasma pneumoniae Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.905 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.905 | 534,400 |
| 3009486 | Mycoplasma pneumoniae Ab [Titer] in Cerebral spinal fluid by Complement fixation | LOINC | TRUE | 1 | 0.904 | 0 |
| 3006576 | Bicarbonate [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.904 | 9,677,810 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.904 | 88,370 |
| 3042053 | Myelocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.903 | 235,110 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.903 | 4,788,950 |
| 3036480 | Mycoplasma pneumoniae Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.902 | 0 |
| 3043988 | Spermatozoa IgG Ab [Presence] in Semen | LOINC | TRUE |  | 0.902 | 0 |
| 3033090 | Heterophile Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.902 | 0 |
| 3034107 | Monocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.901 | 2,504,440 |
| 3034147 | Methylphenidate [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.900 | 388,170 |
| 36303378 | Microscopic observation [Identifier] in Bone marrow by Acid fast stain | LOINC | TRUE |  | 0.899 | 0 |
| 3033483 | Monocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.899 | 28,960 |
| 3019402 | Monocytes Abnormal/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.899 | 0 |
| 3005895 | Myoglobin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.898 | 972,310 |
| 3040708 | Monocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.898 | 25,350 |
| 3028626 | Oxygen [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.898 | 682,270 |
| 3003329 | Lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.898 | 50,660 |
| 3005730 | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation --1st specimen | LOINC | TRUE | 1 | 0.897 | 0 |
| 3027480 | Carbon dioxide [Partial pressure] in Body fluid | LOINC | TRUE | mm[Hg] | 0.895 | 1,440 |
| 44786796 | Mononuclear cells [#/volume] in Peritoneal dialysis fluid | LOINC | TRUE | 10*9/L | 0.895 | 0 |
| 3011066 | Myoglobin [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.895 | 42,840 |
| 40764130 | Listeria monocytogenes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 17,860 |
| 3005785 | Creatine kinase.MB [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.893 | 8,158,990 |
| 3013830 | Methadone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.892 | 770,660 |
| 3002179 | Metamyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.892 | 8,706,620 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.892 | 11,070 |
| 3017809 | Bicarbonate [Moles/volume] in Arterial cord blood | LOINC | TRUE | mmol/L | 0.892 | 584,490 |
| 3027227 | Creatine kinase.BB/Creatine kinase.total in Serum or Plasma by Electrophoresis | LOINC | TRUE | % | 0.892 | 81,190 |
| 645265 | Methylenedioxymethamphetamine [Measurement] in Urine | LOINC | FALSE |  | 0.891 | 0 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.891 | 78,560 |
| 1988894 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 44817188 | Amino acids panel [Moles/volume] - Urine | LOINC | TRUE |  | 0.890 | 0 |
| 36305353 | Listeria monocytogenes DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3013149 | Basophils+Eosinophils+Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.890 | 55,060 |
| 3010004 | Heterophile Ab [Presence] in Serum by Sheep Cell Agglutination | LOINC | TRUE |  | 0.890 | 9,490 |
| 3013194 | Chloride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.889 | 350,670 |
| 3014576 | Chloride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.888 | 394,272,380 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.887 | 6,580,830 |
| 3031141 | Monocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.887 | 1,329,820 |
| 21493422 | Microscopic observation [Identifier] in Bone marrow by Oil red O stain | LOINC | TRUE |  | 0.887 | 0 |
| 1091287 | Listeria sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 648586 | Methylphenidate [Measurement] in Urine | LOINC | FALSE |  | 0.886 | 0 |
| 648030 | Heterophile Ab [Measurement] in Serum | LOINC | FALSE |  | 0.886 | 0 |
| 1091179 | Spermatozoa IgA+IgG Ab/Spermatozoa in Semen | LOINC | TRUE | % | 0.886 | 0 |
| 3022545 | Myelocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.886 | 12,600 |
| 3021447 | Carbon dioxide [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.885 | 1,584,440 |
| 3020707 | Mononuclear cells/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.885 | 370,630 |
| 3005532 | Lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.885 | 80,160 |
| 3043387 | Monocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.885 | 78,870 |
| 3024309 | Mycoplasma sp Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.885 | 0 |
| 3031781 | Immature monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.884 | 0 |
| 3027379 | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation --2nd specimen | LOINC | TRUE | 1 | 0.882 | 0 |
| 3021440 | Promyelocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.882 | 7,261,480 |
| 44787042 | Monocytes [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.881 | 0 |
| 3021345 | Myelocytes/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.881 | 0 |
| 3031467 | Mononuclear cells [#/volume] in Peritoneal fluid | LOINC | TRUE | 10*9/L | 0.880 | 0 |
| 40763813 | Methylenedioxyethylamphetamine [Presence] in Specimen | LOINC | TRUE |  | 0.880 | 5,550 |
| 3013637 | Mi-2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.879 | 15,100 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.878 | 48,290 |
| 40763587 | Mycoplasma pneumoniae Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.878 | 0 |
| 3021778 | Mycoplasma pneumoniae IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.876 | 1,950 |
| 3039479 | Monocytes/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.876 | 4,430 |
| 3027641 | Methadone [Presence] in Stool | LOINC | TRUE |  | 0.876 | 0 |
| 3036402 | Amino acids panel [Moles/time] - 24 hour Urine | LOINC | TRUE |  | 0.876 | 0 |
| 3034832 | Methadone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.876 | 114,070 |
| 3027359 | Monocytes/Leukocytes in Urine | LOINC | TRUE | % | 0.875 | 0 |
| 3013059 | Manganese [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.874 | 0 |
| 3010251 | Oxygen [Partial pressure] in Body fluid | LOINC | TRUE | mm[Hg] | 0.874 | 0 |
| 40762905 | Methylenedioxyethylamphetamine [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.874 | 9,980 |
| 42869454 | Mononuclear cells/Leukocytes in Body fluid by Automated count | LOINC | TRUE | % | 0.874 | 1,800 |
| 1092234 | Monocytes [#/volume] in Blood by Flow cytometry (FC) | LOINC | TRUE | 10*9/L | 0.874 | 0 |
| 3002142 | Oxygen [Partial pressure] in Gas | LOINC | TRUE | mm[Hg] | 0.874 | 0 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.873 | 8,120 |
| 3018543 | Iron.microscopic observation [Identifier] in Bone marrow by Potassium ferrocyanide stain | LOINC | TRUE |  | 0.873 | 13,090 |
| 3032893 | Mononuclear cells [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.873 | 172,770 |
| 3013084 | Monocytes Abnormal/Leukocytes in Blood | LOINC | TRUE | % | 0.872 | 0 |
| 21493420 | Microscopic observation [Identifier] in Bone marrow by Acetate esterase stain | LOINC | TRUE |  | 0.872 | 0 |
| 44816882 | Amino acids panel [Molar ratio] - Urine | LOINC | TRUE |  | 0.871 | 0 |
| 37020933 | Listeria monocytogenes DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.871 | 2,190 |
| 21493352 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.870 | 14,420 |
| 3013932 | Carbon dioxide [Partial pressure] in Blood Postductal | LOINC | TRUE |  | 0.870 | 0 |
| 3010095 | Monocytes+Macrophages/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.870 | 4,660 |
| 1988643 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.870 | 0 |
| 3029878 | Manganese [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.869 | 0 |
| 1988730 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 36303431 | Mi-2 beta Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.868 | 8,030 |
| 36304718 | Metabolic panel.dialysis patient - Serum or Plasma | LOINC | TRUE |  | 0.868 | 0 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.868 | 85,270 |
| 3031793 | Immature monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.868 | 0 |
| 648045 | Methadone [Measurement] in Urine | LOINC | FALSE |  | 0.867 | 0 |
| 3018086 | Chloride [Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.865 | 28,740 |
| 3046816 | Methadone [Presence] in Meconium | LOINC | TRUE |  | 0.865 | 8,470 |
| 3026260 | Monocytes Abnormal [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.865 | 7,850 |
| 3008797 | Heterophile Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.864 | 2,020 |
| 3031199 | Monocytes+Macrophages/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.863 | 0 |
| 3046317 | Variant lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.862 | 3,660 |
| 3014695 | Myeloblasts/Leukocytes in Blood | LOINC | TRUE | % | 0.860 | 0 |
| 3034662 | Methadone+Metabolite [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.860 | 7,670 |
| 3024936 | Metamyelocytes/Leukocytes in Body fluid | LOINC | TRUE | % | 0.860 | 1,470 |
| 44787043 | Monocytes/Leukocytes in Cord blood | LOINC | TRUE | % | 0.860 | 0 |
| 3043877 | Spermatozoa IgA Ab/Spermatozoa in Serum | LOINC | TRUE | % | 0.859 | 0 |
| 3034758 | Carbon dioxide [Partial pressure] in Blood Preductal | LOINC | TRUE |  | 0.859 | 0 |
| 3018965 | Methylphenidate [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.859 | 37,690 |
| 3033383 | Manganese [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.858 | 0 |
| 3031805 | Promonocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.858 | 66,730 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.857 | 3,880,820 |
| 3040477 | Monocytes/Leukocytes in Peritoneal dialysis fluid by Manual count | LOINC | TRUE | % | 0.856 | 0 |
| 3011972 | Carbon dioxide [Partial pressure] in Cord blood | LOINC | TRUE | mm[Hg] | 0.855 | 86,160 |
| 3043348 | Spermatozoa IgG Ab/Spermatozoa in Serum | LOINC | TRUE | % | 0.855 | 0 |
| 1616989 | Carbon dioxide [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.854 | 0 |
| 3002328 | Lymphocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.853 | 95,650 |
| 3032360 | Lymphocytes+Monocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.853 | 0 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.853 | 220,360 |
| 36304323 | Mi-2 alpha Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.853 | 8,030 |
| 3000541 | Mononuclear cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.853 | 6,570 |
| 3046289 | Variant lymphocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.851 | 18,630 |
| 3027273 | Bicarbonate [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.851 | 1,240,060 |
| 3021513 | Carbon dioxide [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.851 | 278,560 |
| 21493201 | MYD88 gene p.Leu265Pro targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.850 | 0 |
| 3041008 | Bicarbonate [Moles/volume] standard in Arterial cord blood | LOINC | TRUE | mmol/L | 0.850 | 0 |
| 40763846 | Methylphenidate [Presence] in Gastric fluid | LOINC | TRUE |  | 0.850 | 0 |
| 40757364 | Metabolic panel.small animal - Serum or Plasma | LOINC | TRUE |  | 0.849 | 0 |
| 3020927 | Lymphocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.849 | 113,720 |
| 3037749 | Bicarbonate [Moles/volume] in Cord blood | LOINC | TRUE | mmol/L | 0.849 | 41,200 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.848 | 252,300 |
| 3022035 | Basic metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.847 | 4,632,130 |
| 3026023 | Comprehensive metabolic 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.847 | 2,101,220 |
| 36304850 | Basic metabolic and albumin panel - Serum or Plasma | LOINC | TRUE |  | 0.846 | 0 |
| 3042796 | Spermatozoa IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.846 | 0 |
| 3009024 | Chloride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.845 | 34,820 |
| 3007733 | Chloride [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.844 | 1,267,800 |
| 3001870 | Mononuclear cells [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.844 | 18,830 |
| 3016304 | Abnormal lymphocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.844 | 0 |
| 44786798 | Granulocytes/Leukocytes in Peritoneal dialysis fluid | LOINC | TRUE | % | 0.844 | 0 |
| 43055312 | Mononuclear cells/Leukocytes [Pure number fraction] in Synovial fluid by Manual count | LOINC | TRUE |  | 0.843 | 0 |
| 37208691 | Monocyte count in blood | SNOMED | TRUE |  | 0.842 | 0 |
| 3020837 | Myoglobin [Mass/volume] in 24 hour Urine | LOINC | TRUE | ug/L | 0.842 | 0 |
| 3013942 | Lymphocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.841 | 11,050 |
| 46235439 | Mononuclear cells [#] in Pleural fluid by Manual count | LOINC | TRUE | 1 | 0.840 | 0 |
| 3046283 | Spermatozoa IgM Ab [Presence] in Semen | LOINC | TRUE |  | 0.839 | 0 |
| 4048220 | Blood oxygen pressure | SNOMED | TRUE |  | 0.837 | 0 |
| 3661627 | Serum metabolic panel | SNOMED | TRUE |  | 0.837 | 0 |
| 40757363 | Metabolic panel.large animal - Serum or Plasma | LOINC | TRUE |  | 0.835 | 0 |
| 3028646 | Oxygen [Partial pressure] in Cord blood | LOINC | TRUE | mm[Hg] | 0.834 | 111,720 |
| 3042824 | Spermatozoa IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.834 | 0 |
| 3007628 | Bicarbonate [Moles/volume] standard in Venous blood | LOINC | TRUE | mmol/L | 0.834 | 1,034,110 |
| 3021002 | Oxygen [Partial pressure] in Inhaled gas | LOINC | TRUE | mm[Hg] | 0.834 | 0 |
| 1616794 | Bicarbonate [Moles/volume] in Central venous blood | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 3035173 | Hydrogen ion [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.833 | 0 |
| 1091727 | Methylphenidate [Mass/volume] in Urine by LC/MS/MS | LOINC | TRUE | mg/L | 0.833 | 0 |
| 3031189 | Monocytes+Macrophages/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.833 | 0 |
| 40768816 | Mononuclear cells atypical/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.833 | 0 |
| 40769421 | Lymphocytes/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.831 | 0 |
| 3016293 | Bicarbonate [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.831 | 32,866,510 |
| 1617100 | Bicarbonate [Moles/volume] standard in Central venous blood | LOINC | TRUE | mmol/L | 0.831 | 0 |
| 3023886 | Methylphenidate [Mass/time] in 24 hour Urine | LOINC | TRUE | ug/(24.h) | 0.829 | 0 |
| 3006343 | Basic metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.829 | 20,170 |
| 3016006 | Mycoplasma capricolum ss capripneumonia Ab [Presence] in Serum by Complement fixation | LOINC | TRUE |  | 0.828 | 0 |
| 3966389 | Mitochondrial metabolites panel - Serum or Plasma | LOINC | TRUE |  | 0.826 | 0 |
| 3025955 | Monocytes+Macrophages/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.825 | 14,930 |
| 37171080 | Myoglobin mass concentration in serum | SNOMED | TRUE |  | 0.824 | 0 |
| 3034076 | Specific gravity of 24 hour Urine | LOINC | TRUE |  | 0.823 | 8,130 |
| 1092296 | Spermatozoa IgA Ab/Spermatozoa in Cervix by Immunobead | LOINC | TRUE | % | 0.821 | 0 |
| 3004437 | Lymphocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.820 | 61,580 |
| 3030845 | Lymphocytes [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.820 | 3,820 |
| 35609595 | Urine specific gravity | SNOMED | TRUE |  | 0.820 | 0 |
| 40759862 | Mi-2 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.819 | 0 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.819 | 3,768,370 |
| 3012426 | Mycoplasma capricolum ss capripneumonia Ab [Titer] in Serum by Complement fixation | LOINC | TRUE | 1 | 0.818 | 0 |
| 40760006 | Myoglobin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.817 | 0 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 3025200 | Comprehensive metabolic 1998 panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 159,590 |
| 37393359 | Renal function tests | SNOMED | TRUE |  | 0.814 | 0 |
| 3035745 | Spermatozoa IgG Ab [Units/volume] in Semen | LOINC | TRUE | 10*3.[arb'U]/L | 0.813 | 0 |
| 927142 | MYD88 (myeloid differentiation primary response 88) (eg, Waldenstrom's macroglobulinemia, lymphoplasmacytic leukemia) gene analysis, p.Leu265Pro (L265P) variant | CPT4 | TRUE |  | 0.812 | 20,540 |
| 1091675 | Spermatozoa IgA Ab [Presence] in Specimen by Immunobead | LOINC | TRUE |  | 0.812 | 0 |
| 3052549 | Spermatozoa IgG Ab/Spermatozoa in Serum by Immunobead | LOINC | TRUE | % | 0.808 | 4,240 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 1,518,890 |
| 37165161 | Manganese molar concentration in whole blood | SNOMED | TRUE |  | 0.807 | 0 |
| 1092231 | Aminoacylase-1 deficiency panel - Urine | LOINC | TRUE |  | 0.807 | 0 |
| 40766008 | Mi-2 Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.807 | 0 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.806 | 1,537,530 |
| 3014772 | Manganese [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.805 | 3,430 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.805 | 252,239,060 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.804 | 255,264,390 |
| 3029675 | Manganese [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.803 | 0 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.801 | 125,016,930 |
| 3038908 | pH of Blood product unit | LOINC | TRUE | [pH] | 0.801 | 0 |
| 4175470 | Specific gravity | SNOMED | TRUE |  | 0.801 | 108,390 |
| 3011817 | Manganese [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.800 | 1,240 |
| 42529223 | Myoglobin [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.800 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.799 | 682,320 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.798 | 404,041,080 |
| 3032064 | Lymphocytes [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.798 | 4,660 |
| 3032376 | Amino acids panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.797 | 47,690 |
| 21494600 | Amino acid intake panel | LOINC | TRUE |  | 0.797 | 0 |
| 40483602 | Measurement of amino acid in urine | SNOMED | TRUE |  | 0.793 | 0 |
| 2212096 | Renal function panel This panel must include the following: Albumin (82040) Calcium, total (82310) Carbon dioxide (bicarbonate) (82374) Chloride (82435) Creatinine (82565) Glucose (82947) Phosphorus inorganic (phosphate) (84100) Potassium (84132) Sodiu... | CPT4 | TRUE |  | 0.793 | 34,622,860 |
| 1761427 | Amino Acids Urea Cycle Panel - Serum or Plasma by LC/MS/MS | LOINC | TRUE |  | 0.792 | 0 |
| 3052233 | Manganese [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.792 | 0 |
| 3042503 | Neutrophils/Leukocytes in Dialysis fluid | LOINC | TRUE | % | 0.790 | 4,430 |
| 3017057 | Lymphocytes+Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.789 | 3,530 |
| 37171097 | Myoglobin mass concentration in urine | SNOMED | TRUE |  | 0.789 | 0 |
| 3018672 | pH of Body fluid | LOINC | TRUE | [pH] | 0.788 | 3,876,790 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.786 | 0 |
| 3965536 | Acute myeloid leukemia minimal residual disease in Bone marrow by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.785 | 0 |
| 3012671 | Monocytes+Macrophages/Leukocytes in Body fluid | LOINC | TRUE | % | 0.784 | 34,270 |
| 42527977 | FLT3 gene internal tandem duplication [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.783 | 0 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.781 | 100,680 |
| 3007691 | PM-1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.781 | 0 |
| 4260893 | Urine amino acid chromatography | SNOMED | TRUE |  | 0.780 | 0 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 0.779 | 28,990,570 |
| 1091223 | PL-12 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.U/L | 0.778 | 0 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.775 | 130,388,900 |
| 3051232 | Leukocytes [#/volume] in Dialysis fluid | LOINC | TRUE | 10*9/L | 0.775 | 0 |
| 1616848 | MYD88 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.773 | 0 |
| 3041230 | Basic metabolic panel - Blood | LOINC | TRUE |  | 0.772 | 938,260 |
| 3047123 | Acylcarnitine panel - Serum or Plasma | LOINC | TRUE |  | 0.771 | 104,100 |
| 3046619 | Specific gravity of Specimen | LOINC | TRUE |  | 0.771 | 396,160 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 72,776,170 |
| 37021492 | Other cells/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.770 | 0 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 42527978 | BRAF gene p.Val600Glu [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.767 | 0 |
| 3966724 | Phenylalanine and Tyrosine panel - Serum or Plasma | LOINC | TRUE |  | 0.767 | 0 |
| 3039369 | Macrophages/Leukocytes in Dialysis fluid by Manual count | LOINC | TRUE | % | 0.766 | 0 |
| 3035768 | Promonocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.764 | 191,190 |
| 3037850 | Specific gravity of Body fluid | LOINC | TRUE |  | 0.763 | 217,740 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.759 | 0 |
| 649098 | B-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.757 | 0 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.755 | 76,920 |
| 3018418 | pH of Serum or Plasma | LOINC | TRUE | [pH] | 0.754 | 2,714,570 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.754 | 409,190 |
| 645216 | T-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.754 | 0 |
| 43054967 | JAK2 gene p.Val617Phe [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.754 | 1,260 |
| 648549 | B-Cell lymphoblastic leukemia monitoring minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.752 | 0 |
| 1633488 | Minimal residual disease | Cancer Modifier | TRUE |  | 0.752 | 0 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.750 | 0 |
| 3030091 | pH of Blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.749 | 2,047,740 |
| 44816903 | t(4;11)(q21.3;q23)(AFF1,MLL) fusion transcript [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.743 | 0 |
| 37019932 | FLT3 gene p.Asp835 mutations [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.743 | 0 |
| 4197593 | Plasma amino acid measurement | SNOMED | TRUE |  | 0.743 | 0 |
| 21492353 | FLT3 gene internal tandem duplication [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.741 | 1,290 |
| 3965853 | B-Cell lymphoblastic leukemia monitoring minimal residual disease detection in Blood or Marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.741 | 0 |
| 43055147 | FLT3 gene.p.Asp835+Ile836 mutations [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.739 | 0 |
| 40282772 | Renal function | SNOMED | TRUE |  | 0.739 | 0 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.738 | 4,910 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.736 | 83,500 |
| 37392178 | Renal profile | SNOMED | TRUE |  | 0.724 | 0 |
| 4182854 | Kidney panel | SNOMED | TRUE |  | 0.721 | 0 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 648844 | B-ALL minimal residual disease detection in Blood by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.713 | 0 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 3661905 | Comprehensive metabolic panel | SNOMED | TRUE |  | 0.703 | 204,470,460 |
| 646446 | B-Cell lymphoblastic leukemia monitoring minimal residual disease detection in Blood by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.702 | 0 |
| 647799 | T-ALL minimal residual disease detection in Blood by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.697 | 0 |
| 648479 | CLL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.697 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.697 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.695 | 192,170 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.693 | 655,680 |
| 1989465 | Continuous renal replacement therapy panel | LOINC | TRUE |  | 0.683 | 0 |
| 3044031 | Creatinine 24H renal clearance panel | LOINC | TRUE |  | 0.678 | 3,750 |
| 437992 | Renal function tests outside reference range | SNOMED | TRUE |  | 0.672 | 3,625,900 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2912 | -mar-iga |  |  | 128 | 113 | 100% | name | 100 |  |  |  | BELOW 9% |  |  |  |  | Sperm IgA Ab in Semen |
| 2913 | -mar-igg |  |  | 129 | 114 | 100% | name | 100 |  |  |  | BELOW 9% |  |  |  |  | Sperm IgG Ab in Semen |
| 2914 | ab-sbc | mmol/l | mmol/l | 138 | 73 | 100% | name+unit+values | 0 | [22.5, 23.5, 24.3, 24.8, 25.6, 26, 26.8, 28, 29.5] |  | A[63] |  |  |  | Arterial blood |  | Bicarbonate [Moles/volume] in Arterial blood |
| 2915 | as-mononuk | % | % | 343 | 200 | 56% | name+unit+values | 11.66 | [21, 41, 57, 68, 75, 80, 84, 89, 93] |  |  |  |  |  | Ascitic fluid |  | Mononuclear cells/100 leukocytes in Peritoneal fluid |
| 2916 | as-mononuk |  |  | 217 | 115 | 35% | name | 100 |  |  |  |  |  |  | Ascitic fluid |  | Mononuclear cells in Peritoneal fluid |
| 2917 | b-mn | umol/l | umol/l | 329 | 262 | 84% | name+unit+values | 0 | [0.1, 0.12, 0.13, 0.14, 0.15, 0.17, 0.18, 0.2, 0.23] |  | N[329] |  | B -Mangaani |  | Blood |  | Manganese [Moles/volume] in Blood |
| 2918 | b-mono | % | % | 4619 | 1317 | 6% | name+unit+values | 0 | [6, 7, 8, 9, 9.3, 10, 11, 12, 14] | AF[1,11] AM[1,11] MF[1,11] | A[625] |  |  |  | Blood |  | Monocytes/100 leukocytes in Blood |
| 2919 | b-mono | e9/l | e9/l | 69738 | 13435 | 94% | name+unit+values | 0 | [0.33, 0.4, 0.49, 0.5, 0.6, 0.62, 0.7, 0.8, 0.94] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] MM[0.2,0.8] | N[12097];A[10880];L[18];H[737] |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 2920 | b-mono |  |  | 184 | 143 | 0% | name | 100 |  | AF[0.1,1] AM[0.16,1] | N[19] |  |  |  | Blood |  | Monocytes [#/volume] in Blood |
| 2921 | b-mxd | % | % | 479 | 189 | 12% | name+unit+values | 0 | [0.077, 0.091, 0.098, 0.106, 0.118, 0.133, 6, 9, 11] |  | N[411] |  |  |  | Blood |  | Monocytes+Eosinophils+Basophils/100 leukocytes in Blood |
| 2922 | b-mxd | e9/l | e9/l | 3612 | 938 | 88% | name+unit+values | 0 | [0.5, 0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.2] |  |  |  |  |  | Blood |  | Monocytes+Eosinophils+Basophils [#/volume] in Blood |
| 2923 | b-mxdp | % | % | 183 | 161 | 100% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 11, 12, 14] |  | H[45] |  |  |  | Blood |  | Monocytes+Eosinophils+Basophils/100 leukocytes in Blood |
| 2924 | b-myogl-v |  |  | 264 | 155 | 100% | name+values | 2.27 | [40.3, 49.3, 56.5, 65.8, 74.7, 86.2, 101, 118, 148] |  | A[71] |  |  |  | Blood | Free or unconjugated | Myoglobin [Mass/volume] in Blood |
| 2925 | bm-mgg |  |  | 314 | 81 | 100% | name | 100 |  |  | N[21] |  |  |  | Bone marrow |  | Microscopic observation [Identifier] in Bone marrow by May-Grunwald-Giemsa stain |
| 2926 | bm-mrd-all |  |  | 432 | 61 | 100% | name | 100 |  |  | N[119] |  |  |  | Bone marrow |  | Acute lymphoblastic leukemia minimal residual disease in Bone marrow |
| 2927 | bm-myd88-d |  |  | 101 | 100 | 100% | name | 100 |  |  |  |  |  |  | Bone marrow | DNA test | MYD88 gene p.Leu265Pro [Presence] in Bone marrow by Molecular genetics method |
| 2928 | cb-sbc | mmol/l | mmol/l | 461 | 211 | 100% | name+unit+values | 0 | [17.9, 19.1, 20, 21.1, 21.9, 22.9, 23.7, 24.8, 26.3] |  | A[286] |  |  |  | Capillary blood |  | Bicarbonate [Moles/volume] in Capillary blood |
| 2929 | di-ly+mono |  |  | 315 | 16 | 77% | name | 100 |  |  |  |  |  |  | Dialysis fluid |  | Lymphocytes+Monocytes in Dialysis fluid |
| 2930 | fp-aminohh |  |  | 127 | 26 | 100% | name | 100 |  |  | N[82] |  |  |  | Fasting plasma |  | Amino acids panel - Serum or Plasma --fasting |
| 2931 | fs-mbopak6 |  |  | 372 | 309 | 100% | name | 100 |  |  |  |  |  |  | Fasting serum |  | Metabolic panel - Serum --fasting |
| 2932 | l-lmono | % | % | 124 | 94 | 57% | name+unit+values | 0 | [5.8, 6.5, 6.9, 7.3, 7.9, 8.3, 9.3, 9.7, 10.6] | AF[2,9] AM[2,9] | N[93];A[31] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 2933 | l-mdx | % | % | 127 | 120 | 100% | name+unit+values | 0 | [4.3, 6, 7, 8, 9, 10, 11, 12, 15] |  | H[14] |  |  |  | Leukocyte |  | Monocytes+Eosinophils+Basophils/100 leukocytes in Blood |
| 2934 | l-mono | % | % | 65566 | 14530 | 97% | name+unit+values | 0 | [4, 6, 7, 8, 9, 9.2, 10, 11.6, 14] | AF[3,11] AM[3,11] MF[3,10] MM[3,10] | N[7418];A[19187];H[134] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 2935 | l-mono | e9/l | e9/l | 1397 | 432 | 2% | name+unit+values | 0 | [0.38, 0.45, 0.5, 0.55, 0.6, 0.67, 0.76, 0.89, 1.07] | AF[0.2,0.8] AM[0.2,0.8] | A[378] |  |  |  | Leukocyte |  | Monocytes [#/volume] in Blood |
| 2936 | l-mono |  |  | 348 | 193 | 1% | name | 100 |  | AF[2,11] AM[2,11] | N[33] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 2937 | l-mono-hy | % | % | 144 | 121 | 96% | name+unit+values | 1.39 | [3, 4, 5, 5, 5, 6, 7, 7, 8] |  | A[7] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 2938 | l-mono-kd | % | % | 111 | 56 | 100% | name+unit | 0 |  | AM[1,8] | N[34];H[77] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood |
| 2939 | l-mono-m | % | % | 297 | 92 | 100% | name+unit+values | 0 | [1, 2.5, 3, 4, 5, 6, 7.5, 9.5, 12] |  | A[130] |  |  |  | Leukocyte | Supine (lying down) | Monocytes/100 leukocytes in Blood by Manual count |
| 2940 | l-myelo | % | % | 173 | 68 | 72% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0, 0, 0.5, 2.5] |  |  |  |  |  | Leukocyte |  | Myelocytes/100 leukocytes in Blood |
| 2941 | li-limonho |  |  | 229 | 215 | 100% | name | 100 |  |  |  | NEG 94% |  |  | Cerebrospinal fluid |  | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 2942 | mb-cl | mmol/l | mmol/l | 2506 | 51 | 96% | name+unit | 0 |  |  |  |  |  | Kloridi |  | Clearance | Chloride [Moles/volume] in Blood |
| 2943 | mb-cl |  |  | 105 | 29 | 4% | name | 100 |  |  |  |  |  | Kloridi |  | Clearance | Chloride [Moles/volume] in Blood |
| 2944 | mb-pco2 | kpa | kpa | 3447 | 316 | 96% | name+unit+values | 0 | [4.7, 5, 5.2, 5.4, 5.6, 5.88, 6.2, 6.5, 6.74] |  | N[268];A[63];L[12];H[310] |  |  | Hiilidioksidiosapaine |  |  | Carbon dioxide [Partial pressure] in Blood |
| 2945 | mb-pco2 |  |  | 141 | 48 | 4% | name | 74.47 |  |  |  |  |  | Hiilidioksidiosapaine |  |  | Carbon dioxide [Partial pressure] in Blood |
| 2946 | mb-ph | ph | ph | 3745 | 426 | 97% | name+unit+values | 0 | [7.29, 7.32, 7.34, 7.36, 7.375, 7.39, 7.402, 7.419, 7.437] |  | N[474] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  | pH of Blood |
| 2947 | mb-ph |  |  | 124 | 46 | 3% | name | 100 |  |  |  |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  | pH of Blood |
| 2948 | mb-po2 | kpa | kpa | 3444 | 314 | 96% | name+unit+values | 0 | [4.4, 4.8, 5.3, 6, 9.1, 10.5, 11.5, 12.5, 13.8] |  | A[237];L[591] |  |  | Happiosapaine |  |  | Oxygen [Partial pressure] in Blood |
| 2949 | mb-po2 |  |  | 142 | 49 | 4% | name | 74.65 |  |  | A[27] |  |  | Happiosapaine |  |  | Oxygen [Partial pressure] in Blood |
| 2950 | mbopak-9 |  |  | 259 | 209 | 100% | name | 100 |  |  |  |  |  |  |  |  | Metabolic panel - Serum or Plasma |
| 2951 | mdma |  |  | 253 | 72 | 100% | name | 100 |  |  |  | NEG 93% |  |  |  |  | Methylenedioxymethamphetamine [Presence] in Urine |
| 2952 | mono | % | % | 55481 | 16824 | 69% | name+unit+values | 0 | [5.9, 7, 8, 8, 9, 10, 11, 12, 14] | AF[1,11] AM[1,11] MF[1,11] MM[1,11] | N[610];A[13832];L[11];H[43] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |
| 2953 | mono | e9/l | e9/l | 24494 | 9206 | 31% | name+unit+values | 0 | [0.38, 0.44, 0.5, 0.55, 0.6, 0.67, 0.73, 0.82, 1] | AF[0.2,0.8] AM[0.2,0.8] MF[0.2,0.8] MM[0.2,0.8] | A[5586] |  |  |  |  |  | Monocytes [#/volume] in Blood |
| 2954 | mono |  |  | 189 | 122 | 0% | name | 100 |  |  |  |  |  |  |  |  | Monocytes in Blood |
| 2955 | mononuk | osuus | osuus | 181 | 148 | 73% | name+unit+values | 0 | [0.18, 0.37, 0.58, 0.75, 0.83, 0.87, 0.91, 0.95, 0.97] |  |  |  |  |  |  |  | Mononuclear cells/Leukocytes in Body fluid |
| 2956 | mpd |  |  | 386 | 78 | 100% | name | 100 |  |  |  | NEG 89% |  |  |  |  | Methylphenidate [Presence] in Urine |
| 2957 | mtd |  |  | 218 | 70 | 100% | name | 100 |  |  |  | NEG 82% |  |  |  |  | Methadone [Presence] in Urine |
| 2958 | oma-inr-pika |  |  | 212 | 53 | 100% | name | 3.77 |  |  |  |  |  |  |  |  | INR in Blood by Coagulation assay |
| 2959 | p-haglund |  |  | 220 | 214 | 100% | name | 100 |  |  | N[8] |  |  |  | Plasma |  |  |
| 2960 | p-mb/ck |  |  | 180 | 161 | 100% | name+values | 0.56 | [0.06, 0.08, 0.09, 0.12, 0.14, 0.17, 0.22, 0.28, 0.38] | AF[0,0.05] AM[0,0.05] | A[167] |  |  |  | Plasma |  | Creatine kinase.MB/Creatine kinase.total in Serum or Plasma |
| 2961 | pd-mononuk | % | % | 443 | 48 | 58% | name+unit | 19.86 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Mononuclear cells/100 leukocytes in Peritoneal dialysis fluid |
| 2962 | pd-mononuk |  |  | 253 | 59 | 33% | name | 100 |  |  |  |  |  |  | Peritoneal dialysis fluid |  | Mononuclear cells in Peritoneal dialysis fluid |
| 2963 | pf-ly+mono | % | % | 135 | 102 | 87% | name+unit+values | 0 | [27.7, 45.6, 67, 76.6, 85.1, 91, 93.9, 96.4, 97.7] |  |  |  |  |  | Pleural fluid |  | Lymphocytes+Monocytes/100 leukocytes in Pleural fluid |
| 2964 | pf-mononuk | % | % | 836 | 618 | 81% | name+unit+values | 5.14 | [23, 45, 63, 74, 82, 89, 93, 96, 98] |  |  |  |  |  | Pleural fluid |  | Mononuclear cells/100 leukocytes in Pleural fluid |
| 2965 | pf-mononuk |  |  | 202 | 163 | 19% | name | 92.08 |  |  |  |  |  |  | Pleural fluid |  | Mononuclear cells in Pleural fluid |
| 2966 | pt-munfung |  |  | 310 | 218 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Renal function panel |
| 2967 | s-haglund |  |  | 223 | 217 | 100% | name | 100 |  |  | N[9] |  |  |  | Serum |  |  |
| 2968 | s-mi-2 |  |  | 207 | 202 | 72% | name | 100 |  | AF[,7] |  |  |  |  | Serum |  | Mi-2 Ab [Units/volume] in Serum |
| 2969 | s-monabo |  |  | 173 | 161 | 100% | name | 100 |  |  | A[17] | NEG 87% |  |  | Serum |  | Heterophile Ab [Presence] in Serum |
| 2970 | s-mpnabcf |  |  | 110 | 95 | 89% | name | 100 |  |  |  |  |  |  | Serum |  | Mycoplasma pneumoniae Ab in Serum by Complement fixation |
| 2971 | s-myplcf | titre | titre | 111 | 99 | 10% | name+unit+values | 1.8 | [8, 8, 8, 8, 16, 16, 32, 32, 128] |  |  |  |  |  | Serum |  | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation |
| 2972 | s-myplcf |  |  | 978 | 845 | 90% | name | 100 |  |  | N[36] | BELOW 98% |  |  | Serum |  | Mycoplasma pneumoniae Ab [Titer] in Serum by Complement fixation |
| 2973 | sy-ly+mono | % | % | 338 | 206 | 74% | name+unit+values | 0 | [6.8, 11.4, 16.5, 24, 33, 42.6, 58.3, 80.4, 91.3] |  | N[7] |  |  |  | Synovial fluid |  | Lymphocytes+Monocytes/100 leukocytes in Synovial fluid |
| 2974 | sy-ly+mono |  |  | 118 | 86 | 26% | name | 60.17 |  |  |  |  |  |  | Synovial fluid |  | Lymphocytes+Monocytes in Synovial fluid |
| 2975 | sy-mn |  |  | 117 | 109 | 73% | name+values | 29.06 | [10, 15, 19, 21, 39, 50, 65, 81, 95] |  |  |  |  | Mangaani | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 2976 | sy-monon | % | % | 165 | 128 | 96% | name+unit+values | 0 | [5, 8, 13, 18, 31, 43, 61, 79, 92] |  | A[129] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 2977 | sy-mononuk | % | % | 2080 | 1359 | 55% | name+unit+values | 15.34 | [6, 10, 14, 20, 28, 39, 53, 72, 89] |  | N[12] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 2978 | sy-mononuk | osuus | osuus | 274 | 188 | 7% | name+unit+values | 0 | [0.06, 0.09, 0.13, 0.2, 0.27, 0.38, 0.52, 0.65, 0.86] |  |  |  |  |  | Synovial fluid |  | Mononuclear cells/Leukocytes in Synovial fluid |
| 2979 | sy-mononuk |  |  | 1403 | 1113 | 37% | name+values | 85.82 | [0.18, 0.38, 0.75, 4, 11, 18, 27, 50, 66] |  | N[11] |  |  |  | Synovial fluid |  | Mononuclear cells/100 leukocytes in Synovial fluid |
| 2980 | u-aminoh |  |  | 109 | 87 | 100% | name | 100 |  |  | N[14] |  | U -Aminohapot |  | Urine |  | Amino acids panel - Urine |
| 2981 | u-huum-10,ominaispaino |  |  | 392 | 13 | 100% | name | 21.68 |  |  |  | BELOW 11% |  |  | Urine |  | Specific gravity of Urine |
| 2982 | u-huum-7,ominaispaino |  |  | 325 | 6 | 100% | name | 20.92 |  |  |  |  |  |  | Urine |  | Specific gravity of Urine |
| 2983 | u-mtd |  |  | 144 | 11 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Urine |  | Methadone [Presence] in Urine |
| 2984 | u-omin.p- |  |  | 421 | 273 | 100% | name+values | 14.25 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  | ABOVE 2%, BELOW 1% |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 2985 | u-omin.p-pika |  |  | 247 | 185 | 100% | name+values | 11.74 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  |  |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 2986 | u-ominaisp |  |  | 325 | 234 | 100% | name+values | 8.31 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  |  |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 2987 | u-ominaispainovv65 |  |  | 122 | 118 | 100% | name+values | 15.57 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  | ABOVE 12% |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 2988 | xxmono | % | % | 199 | 161 | 100% | name+unit+values | 0 | [6, 6, 7, 7, 8, 8, 9, 10, 11] | AF[1,11] AM[1,11] | N[187];A[12] |  |  |  |  |  | Monocytes/100 leukocytes in Blood |

