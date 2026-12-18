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
Here is group 1045.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3004789 | Transferrin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 7,008,090 |
| 3004809 | Band form neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 19,107,730 |
| 3045209 | Lutropin/Follitropin [Ratio] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 1.000 | 52,179,580 |
| 3025059 | Transferrin.carbohydrate deficient [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 39,050 |
| 3053209 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.970 | 651,890 |
| 1091281 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.966 | 0 |
| 3023884 | Cholesterol in HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.960 | 5,105,590 |
| 3011163 | Cholesterol.total/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.958 | 75,064,970 |
| 3005268 | Transferrin.carbohydrate deficient [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.957 | 17,440 |
| 3026782 | Osmolality of Urine | LOINC | TRUE | mmol/kg | 0.956 | 1,849,520 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.951 | 325,230 |
| 21493215 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum by Nephelometry | LOINC | TRUE | 1 | 0.947 | 6,660 |
| 42868674 | Cholesterol in HDL/Cholesterol.total [Molar ratio] in Serum or Plasma | LOINC | TRUE | /10*3 | 0.941 | 0 |
| 3037884 | Follitropin/Lutropin [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.940 | 0 |
| 3016087 | Cholesterol.total/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.940 | 1,334,960 |
| 3017161 | Band form neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.935 | 614,200 |
| 3053248 | Omega 6 fatty acids (w6)/Omega 3 fatty acids (w3) [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.932 | 30,050 |
| 3007591 | Band form neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.930 | 6,906,650 |
| 1617024 | Amyloid beta 42 peptide/Amyloid beta 40 peptide [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.927 | 2,500 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.924 | 35,660 |
| 36304618 | Eicosapentaenoate (C20:5w3)/Arachidonate (C20:4w6) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.915 | 11,660 |
| 3014599 | Egg white IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.914 | 414,710 |
| 37173033 | Kappa/Lambda free light chain ratio in serum | SNOMED | TRUE |  | 0.912 | 0 |
| 3007778 | Kappa light chains/Lambda light chains [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.908 | 325,930 |
| 40762499 | Oxygen saturation in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.907 | 430,503,000 |
| 3013104 | Cholesterol.total/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.905 | 9,710 |
| 3031501 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Urine | LOINC | TRUE |  | 0.904 | 32,790 |
| 3003633 | Ovomucoid IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.903 | 23,010 |
| 43055410 | Prostate Specific Ag Free/Prostate specific Ag.total [Pure mass fraction] in Serum or Plasma | LOINC | TRUE |  | 0.903 | 0 |
| 648872 | Transferrin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.903 | 0 |
| 3032461 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in 24 hour Urine | LOINC | TRUE |  | 0.899 | 3,390 |
| 3048227 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.894 | 0 |
| 3034860 | Kappa light chains.free [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.893 | 705,000 |
| 3042151 | Tau protein/Amyloid beta 42 peptide [Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.891 | 1,850 |
| 37172937 | Free kappa/lambda light chain ratio in serum | SNOMED | TRUE |  | 0.890 | 0 |
| 3006118 | Egg white IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.890 | 2,500 |
| 3052708 | Transferrin.carbohydrate deficient/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.889 | 5,860 |
| 3018199 | Band form neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.888 | 5,898,250 |
| 3001784 | Prostate Specific Ag Free/Prostate specific Ag.total in Serum or Plasma | LOINC | TRUE | % | 0.886 | 2,174,130 |
| 3010132 | Cholesterol in LDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.883 | 111,830 |
| 1988962 | Transferrin [Mass/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | mg/L | 0.881 | 0 |
| 3020886 | Egg white IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.880 | 0 |
| 3042845 | Band form neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.876 | 0 |
| 3018352 | Whole Egg IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.875 | 112,440 |
| 3023017 | Iron/Transferrin [Mass Ratio] in Serum or Plasma | LOINC | TRUE | /10*6 | 0.874 | 166,840 |
| 3027939 | Cholesterol in HDL/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.874 | 142,360 |
| 37208861 | Transferrin mass concentration in serum | SNOMED | TRUE |  | 0.871 | 0 |
| 37208860 | Transferrin mass concentration in plasma | SNOMED | TRUE |  | 0.870 | 0 |
| 3040026 | Transferrin.carbohydrate deficient panel - Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 3003031 | Transferrin.carbohydrate deficient.disialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.870 | 10,830 |
| 3015399 | Transferrin receptor.soluble [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.870 | 26,540 |
| 3034154 | Transferrin.carbohydrate deficient.trisialo/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.869 | 0 |
| 1175635 | Transferrin.carbohydrate deficient.trisialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.868 | 0 |
| 3015123 | Egg yolk IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 46,600 |
| 3034238 | Transferrin.carbohydrate deficient.disialo/Transferrin.carbohydrate deficient.tetrasialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.867 | 5,460 |
| 3000998 | Ovalbumin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 21,300 |
| 3014725 | Band form neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.867 | 141,640 |
| 3007886 | Transferrin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.865 | 0 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.865 | 2,069,150 |
| 3043266 | Transferrin.carbohydrate deficient.asialo/Transferrin.carbohydrate deficient.disialo [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.863 | 0 |
| 3030929 | Transferrin.carbohydrate deficient.XXX/Transferrin.total in Serum or Plasma | LOINC | TRUE | % | 0.861 | 0 |
| 647802 | Chicken egg white IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.860 | 0 |
| 3001122 | Ferritin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.860 | 17,170,840 |
| 3020979 | Major crossmatch.re-crossmatch [Interpretation] | LOINC | TRUE |  | 0.860 | 0 |
| 3049783 | Cholesterol in HDL/Cholesterol in HDL+VLDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.856 | 0 |
| 3002109 | Cholesterol in LDL/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.856 | 11,690,630 |
| 3006147 | Osmolality of 24 hour Urine | LOINC | TRUE | mmol/kg | 0.855 | 10,800 |
| 3052202 | Cholesterol non HDL/Cholesterol.total [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.855 | 882,520 |
| 3025271 | CD3-CD16+CD56+ (Natural killer) cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.853 | 105,780 |
| 1175503 | Arachidonate (C20:4w6)/Eicosapentaenoate (C20:5w3) [Mass Ratio] in Blood | LOINC | TRUE | 1 | 0.852 | 34,870 |
| 3009214 | Lutropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.851 | 2,042,340 |
| 4019563 | Follitropin/lutropin ratio measurement | SNOMED | TRUE |  | 0.851 | 0 |
| 647582 | Lutropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.851 | 0 |
| 3045001 | Cholesterol in LDL/Cholesterol in HDL [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.850 | 71,410 |
| 1091122 | Band form neutrophils [Presence] in Blood | LOINC | TRUE |  | 0.850 | 0 |
| 1989444 | Band form neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.849 | 0 |
| 3043238 | Trisomy 21 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.848 | 253,240 |
| 3034247 | Egg white IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.847 | 7,150 |
| 646185 | Egg white IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.847 | 0 |
| 3044002 | Follitropin and Lutropin panel [Units/volume] - Serum or Plasma | LOINC | TRUE |  | 0.846 | 1,700 |
| 37398646 | Urine osmolality | SNOMED | TRUE |  | 0.845 | 0 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.845 | 1,397,470 |
| 4193226 | Osmolality measurement, urine | SNOMED | TRUE |  | 0.843 | 5,086,180 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 0.840 | 824,550 |
| 1176498 | Omega 6 fatty acids (w6)/Omega 3 fatty acids (w3) [Mass Ratio] in Blood | LOINC | TRUE | 1 | 0.838 | 34,660 |
| 1617650 | Phosphorylated tau 181/Amyloid beta 42 peptide [Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.837 | 0 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.836 | 2,836,020,740 |
| 40758490 | Osmolality of Urine--baseline | LOINC | TRUE | mmol/kg | 0.836 | 0 |
| 3013603 | Prostate specific Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.836 | 64,853,740 |
| 40483579 | Arterial oxygen saturation | SNOMED | TRUE |  | 0.835 | 140,470 |
| 3010582 | Lutropin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE |  | 0.834 | 0 |
| 3036078 | Lutropin [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.830 | 150,640 |
| 42529220 | Lutropin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.827 | 25,920 |
| 3023323 | Follitropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.827 | 2,568,390 |
| 3036932 | Minor crossmatch [Interpretation] | LOINC | TRUE |  | 0.825 | 0 |
| 42868555 | Amyloid beta 40 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.824 | 0 |
| 3042793 | Prostate specific Ag.protein bound [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.820 | 35,240 |
| 3026757 | CD56 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.818 | 29,340 |
| 42529562 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.817 | 33,990 |
| 3020358 | CD16+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.816 | 206,390 |
| 3051698 | Osmolality of Urine by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.814 | 18,180 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.813 | 417,580 |
| 3001138 | Prostate Specific Ag Free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.813 | 109,040 |
| 649172 | Prostate Specific Ag Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.809 | 0 |
| 3039219 | CD3-CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.809 | 1,330 |
| 3045467 | Natural killer cell function [Units/volume] in Blood | LOINC | TRUE | [arb'U] | 0.808 | 1,890 |
| 3042810 | Amyloid beta 42 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.808 | 0 |
| 44811982 | Serum free:total prostate specific antigen ratio measurement | SNOMED | TRUE |  | 0.808 | 0 |
| 3014295 | Oxygen saturation in Arterial cord blood | LOINC | TRUE | % | 0.807 | 248,660 |
| 3019082 | CD3+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.806 | 0 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.805 | 73,930 |
| 42529229 | Prostate specific Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.804 | 470,000 |
| 3036717 | Trienoate (C20:3w9)/Arachidonate (C20:4w6) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.804 | 3,620 |
| 3012302 | CD16C+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.802 | 1,380 |
| 1091801 | Beta-Amyloid 1-42 and 1-40 panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.802 | 0 |
| 40760486 | Osmolality of 12 hour Urine | LOINC | TRUE | mmol/kg | 0.800 | 0 |
| 3032337 | Omega 6 fatty acids (w6) [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.800 | 3,620 |
| 3032842 | CD3+CD16+CD56+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.800 | 13,460 |
| 40762329 | Prostate Specific Ag Free/Prostate specific Ag.total in Body fluid | LOINC | TRUE | % | 0.799 | 3,770 |
| 3027831 | CD3-CD16+CD56+ (Natural killer) cells/cells in Blood | LOINC | TRUE | % | 0.796 | 115,280 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.795 | 0 |
| 37208932 | Kt/V (clearance multiplied by time divided by volume) for haemodialysis | SNOMED | TRUE |  | 0.795 | 0 |
| 4237146 | Osmolality | SNOMED | TRUE |  | 0.793 | 0 |
| 3031450 | Arachidonate (C20:4w6) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.791 | 4,140 |
| 3036099 | CD158 cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.790 | 0 |
| 3965570 | Beta-Amyloid [Ratio] in Plasma by LC/MS/MS | LOINC | FALSE |  | 0.788 | 0 |
| 3003488 | Major crossmatch [Interpretation] by Immediate spin | LOINC | TRUE |  | 0.787 | 18,646,360 |
| 3049207 | Fetal Trisomy 21 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.787 | 248,480 |
| 3028160 | Osmolality of Specimen | LOINC | TRUE | mmol/kg | 0.786 | 30,430 |
| 3010083 | CD3-CD16+CD56+ (Natural killer) cells [#/volume] in Specimen | LOINC | TRUE | 10*6/L | 0.784 | 29,130 |
| 1469579 | Amyloid beta 42 peptide/Amyloid beta 40 peptide [Mass Ratio] in Plasma by LC/MS/MS | LOINC | TRUE | 1 | 0.783 | 0 |
| 3003160 | Major crossmatch [Interpretation] --post immediate spin | LOINC | TRUE |  | 0.778 | 0 |
| 36659836 | Osmolality of Urine from Fetus | LOINC | TRUE | mmol/kg | 0.775 | 0 |
| 40762508 | Oxygen saturation in Arterial blood by Pulse oximetry --resting | LOINC | TRUE |  | 0.774 | 0 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.773 | 30,240,600 |
| 3049860 | Trisomy 21+Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.772 | 0 |
| 37208931 | Kt/V (clearance multiplied by time divided by volume) by combined peritoneal dialysate and urine method | SNOMED | TRUE |  | 0.772 | 0 |
| 36304001 | Fatty acid omega-3 and omega-6 panel - Serum or Plasma | LOINC | TRUE |  | 0.771 | 0 |
| 3005460 | CD56 cells/cells in Blood | LOINC | TRUE | % | 0.770 | 73,510 |
| 3035607 | CD8+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.770 | 0 |
| 3032660 | Eicosapentaenoate (C20:5w3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.770 | 4,070 |
| 40762501 | Oxygen saturation in Arterial blood by Pulse oximetry --on room air | LOINC | TRUE |  | 0.769 | 0 |
| 40758220 | CD3-CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.767 | 2,240 |
| 3030157 | CD56+CD57+ cells/cells in Blood | LOINC | TRUE | % | 0.767 | 0 |
| 3049997 | Major crossmatch [Interpretation] --after transfusion reaction | LOINC | TRUE |  | 0.766 | 0 |
| 3003466 | CD3+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.766 | 18,590 |
| 46235244 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.764 | 0 |
| 3015455 | CD16+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.763 | 206,110 |
| 3001997 | Major crossmatch [Interpretation] by Prewarmed | LOINC | TRUE |  | 0.763 | 0 |
| 46235246 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.762 | 1,960 |
| 3002095 | CD94 cells/cells in Blood | LOINC | TRUE | % | 0.759 | 0 |
| 36303453 | Omega-3 (EPA+DHA) index in Serum or Plasma | LOINC | TRUE | % | 0.758 | 12,350 |
| 1552128 | Beta amyloid, A40 and A42 by liquid chromatography with tandem mass spectrometry (LC-MS/MS), ratio, plasma | CPT4 | TRUE |  | 0.756 | 2,580 |
| 3051807 | B cell crossmatch [Interpretation] | LOINC | TRUE |  | 0.753 | 49,260 |
| 3007672 | Kappa lymphocytes/Lymphocytes in Blood | LOINC | TRUE | % | 0.753 | 13,510 |
| 3009722 | CD16C+CD56+ cells/cells in Blood | LOINC | TRUE | % | 0.750 | 0 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.749 | 0 |
| 3032325 | Omega 3 fatty acids (w3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.749 | 20,400 |
| 3029686 | TCR gamma delta cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.748 | 0 |
| 3038350 | Major crossmatch [Interpretation] by Electronic | LOINC | TRUE |  | 0.747 | 13,187,150 |
| 40762135 | TCR gamma delta cells/cells in Tissue | LOINC | TRUE | % | 0.747 | 0 |
| 3032190 | Trisomy 21 risk cutoff in Fetus | LOINC | TRUE |  | 0.745 | 38,260 |
| 3047352 | Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.745 | 257,130 |
| 36303532 | Eicosapentaenoate (C20:5w3)/Fatty acids.C14-C24 in Serum or Plasma | LOINC | TRUE | % | 0.737 | 12,150 |
| 36304949 | Omega-3 (EPA+DHA) index risk in Serum or Plasma | LOINC | TRUE |  | 0.737 | 10,250 |
| 3964616 | Tau protein/Tau protein.phosphorilated 181 [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | % | 0.733 | 0 |
| 4089853 | kt/V | SNOMED | TRUE |  | 0.733 | 0 |
| 36304692 | Arachidonate (C20:4w6)/Fatty acids.C14-C24 in Serum or Plasma | LOINC | TRUE | % | 0.732 | 12,160 |
| 21491414 | Eicosadienoate (C20:2w6) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.730 | 0 |
| 3050401 | Trisomy 21 risk based on maternal age+Pregnancy associated plasma protein A+Choriogonadotropin+Nuchal translucency [Likelihood] in Fetus | LOINC | TRUE |  | 0.730 | 0 |
| 40761863 | Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.728 | 4,160 |
| 43533992 | Fetal Trisomy 21 risk [Likelihood] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE | 1 | 0.727 | 4,840 |
| 3046045 | TCR gamma delta cells/cells in Specimen | LOINC | TRUE | % | 0.721 | 0 |
| 21493683 | TCR gamma delta cells/Cells.CD3 in Blood | LOINC | TRUE | % | 0.716 | 0 |
| 40760541 | CD3+TCR gamma delta+ cells/cells in Body fluid | LOINC | TRUE | % | 0.704 | 0 |
| 4036125 | Inhalation bronchial challenge testing | SNOMED | TRUE |  | 0.702 | 0 |
| 4091112 | Histamine challenge | SNOMED | TRUE |  | 0.701 | 0 |
| 4064734 | Bronchial provocation test | SNOMED | TRUE |  | 0.693 | 159,060 |
| 4092506 | kt/V - log ratio | SNOMED | TRUE |  | 0.689 | 0 |
| 3036737 | CD3+TCR gamma delta+ cells [#/volume] in Blood | LOINC | TRUE | 10*6/L | 0.685 | 0 |
| 3036444 | CD3+TCR gamma delta+ cells/cells in Specimen | LOINC | TRUE | % | 0.683 | 0 |
| 44789788 | Bronchial reaction studies | SNOMED | TRUE |  | 0.667 | 0 |
| 44790391 | Bronchial reactivity | SNOMED | TRUE |  | 0.658 | 0 |
| 4091113 | Methacholine challenge | SNOMED | TRUE |  | 0.647 | 1,100 |
| 738874 | Bronchodilatation test | OMOP Extension | TRUE |  | 0.625 | 0 |
| 40487879 | Exercise bronchial provocation test | SNOMED | TRUE |  | 0.617 | 0 |
| 4090318 | kt/V - iteration | SNOMED | TRUE |  | 0.617 | 0 |
| 44509522 | Other specified bronchial reaction studies | OPCS4 | TRUE |  | 0.613 | 0 |
| 4091608 | Inhalational provocation test | SNOMED | TRUE |  | 0.610 | 0 |
| 4271754 | Measure of dialysis | SNOMED | TRUE |  | 0.600 | 0 |
| 4166597 | Renal index | SNOMED | TRUE |  | 0.591 | 0 |
| 36304044 | Isotopic Tubular extraction rate/1.73 sq M [Volume Rate/Area] in Serum or Blood | LOINC | TRUE | mL/min | 0.591 | 0 |
| 40757510 | Cystatin C/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.584 | 0 |
| 3022673 | Creatinine [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.584 | 20,650 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1958 | aa/epasuhdeluku |  |  | 314 | 253 | 100% | name+values | 0.32 | [1.4, 2.2, 2.6, 3.2, 3.8, 4.4, 5, 6, 7.6] |  | N[314] |  |  |  |  |  | Arachidonate/Eicosapentaenoate [Ratio] in Serum or Plasma |
| 1959 | ab-vka-o2s |  |  | 153 | 97 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 1960 | b-jxkoe |  |  | 110 | 68 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 1961 | b-nk | e6/l | e6/l | 6324 | 2178 | 67% | name+unit+values | 0 | [59, 99, 134, 167, 202, 243, 293, 363, 504] | AF[90,590] AM[90,590] MM[84,724] | N[737];A[1475];L[26] |  | B -NK-solut |  | Blood |  | NK cells [#/volume] in Blood |
| 1962 | b-nk | e9/l | e9/l | 2764 | 1217 | 29% | name+unit+values | 0 | [0.05, 0.08, 0.11, 0.14, 0.18, 0.22, 0.27, 0.34, 0.46] |  | N[806];A[216];L[99];H[12] |  | B -NK-solut |  | Blood |  | NK cells [#/volume] in Blood |
| 1963 | b-nk |  |  | 376 | 293 | 4% | name+values | 73.4 | [0.06, 0.15, 0.21, 0.31, 0.47, 0.73, 87, 153, 233] | AF[84,724] AM[84,724] | N[12];A[71] |  | B -NK-solut |  | Blood |  | NK cells [#/volume] in Blood |
| 1964 | b-nk,nk-solut | e9/l | e9/l | 131 | 101 | 100% | name+unit+values | 0 | [0.09, 0.12, 0.16, 0.2, 0.23, 0.28, 0.36, 0.42, 0.59] |  | N[81];A[24] |  |  |  | Blood |  | NK cells [#/volume] in Blood |
| 1965 | b-sop.koe |  |  | 174 | 148 | 100% | name | 100 |  |  |  | NEG 7% |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 1966 | dialyysinriittävyydensuhdeluku |  |  | 117 | 22 | 100% | name | 0 |  |  |  |  |  |  |  |  | Kt/V [Ratio] |
| 1967 | down-riskisuhde |  |  | 230 | 207 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trisomy 21 risk [Ratio] |
| 1968 | fs-kolesteroli/hdl-kolesteroli-suhde |  |  | 382 | 321 | 100% | name+values | 54.97 | [2.2, 2.4, 2.7, 2.9, 3.2, 3.4, 3.8, 4.1, 4.6] |  |  |  |  |  | Fasting serum |  | Cholesterol.total/Cholesterol in HDL [Ratio] in Serum or Plasma --fasting |
| 1969 | fs-kolesterolinjahdl-kolesterolinsuhde |  |  | 303 | 251 | 100% | name+values | 20.13 | [2.3, 2.6, 2.9, 3.1, 3.3, 3.6, 4, 4.5, 5.2] |  | N[229] |  |  |  | Fasting serum |  | Cholesterol.total/Cholesterol in HDL [Ratio] in Serum or Plasma --fasting |
| 1970 | hdl-kol/kol-suhde | ratio | ratio | 331 | 131 | 100% | name+unit+values | 0 | [0.2, 0.23, 0.25, 0.27, 0.29, 0.32, 0.34, 0.38, 0.41] | AF[0.2,] AM[0.2,] | N[301];A[30] |  |  |  |  |  | Cholesterol in HDL/Cholesterol.total [Ratio] in Serum or Plasma |
| 1971 | histamp |  |  | 356 | 353 | 100% | name | 100 |  |  |  |  | Histamiinialtistuskoe, keuhkoputket |  |  |  | Bronchial challenge with histamine [Interpretation] |
| 1972 | kappa-lambda-suhde,kevytketjut,vapaat | ratio | ratio | 470 | 274 | 95% | name+unit+values | 0 | [0.2, 0.64, 0.77, 0.88, 0.95, 1.03, 1.14, 1.64, 6.69] | AF[0.31,1.56] AM[0.31,1.56] | N[297];A[10];L[54];H[88] |  |  |  |  |  | Kappa light chains.free/Lambda light chains.free [Ratio] in Serum |
| 1973 | kappa/lambda-suhde,kevytketjut,vapaat | ratio | ratio | 208 | 101 | 92% | name+unit+values | 0 | [0.01, 0.65, 0.72, 0.8, 0.85, 0.92, 0.98, 1.1, 1.49] |  | A[45] |  |  |  |  |  | Kappa light chains.free/Lambda light chains.free [Ratio] in Serum |
| 1974 | kol.kvot |  |  | 179 | 124 | 100% | name+values | 0 | [2.3, 2.6, 2.87, 3.06, 3.29, 3.6, 4.11, 4.42, 5.37] | AF[0.4,6.6] AM[0.4,6.6] | N[163];A[16] |  |  |  |  |  | Cholesterol.total/Cholesterol in HDL [Ratio] in Serum or Plasma |
| 1975 | kolesteroli/hdl-suhdevv65 |  |  | 250 | 226 | 100% | name+values | 0 | [2.1, 2.4, 2.5, 2.7, 2.9, 3.1, 3.3, 3.7, 4] |  | N[223];H[27] |  |  |  |  |  | Cholesterol.total/Cholesterol in HDL [Ratio] in Serum or Plasma |
| 1976 | kolesterolinjahdl-kolest.suhde |  | ratio | 268 | 163 | 100% | name+unit+values | 0.37 | [2.6, 2.8, 3, 3.2, 3.4, 3.6, 3.8, 4.1, 4.7] |  | N[207] |  |  |  |  |  | Cholesterol.total/Cholesterol in HDL [Ratio] in Serum or Plasma |
| 1977 | l-nst | % | % | 9164 | 2985 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 1, 1, 1, 2, 5] | AF[0,5] AM[0,5] | N[125];A[761] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 1978 | l-nst |  |  | 144 | 93 | 2% | name | 100 |  | AF[0,6] AM[0,6] | N[131] |  |  |  | Leukocyte |  | Band form neutrophils/100 leukocytes in Blood |
| 1979 | la-t-solut |  |  | 160 | 133 | 100% | name | 100 |  |  | N[61] |  |  | T-solureseptori gamma/delta-positiiviset solut ohutsuolen pintaepiteelissä |  |  | T cells.gamma delta [#/length] in Small intestine |
| 1980 | li-bam42/bam40suhdeluku |  |  | 101 | 100 | 100% | name+values | 1.98 | [0.037, 0.041, 0.044, 0.053, 0.06, 0.075, 0.086, 0.091, 0.1] |  | N[44];A[57] |  |  |  | Cerebrospinal fluid |  | Beta amyloid 1-42/Beta amyloid 1-40 [Ratio] in Cerebral spinal fluid |
| 1981 | lks-kokeet |  |  | 109 | 40 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 1982 | ly-nk | % | % | 4021 | 1860 | 94% | name+unit+values | 0 | [4, 6, 8, 9, 11, 14, 17, 21, 29] | AF[5,26] AM[5,26] MM[5,26] | N[779];A[603];L[88];H[52] |  |  | NK-solut | Lymphocyte |  | NK cells/100 lymphocytes in Blood |
| 1983 | ly-nk |  |  | 252 | 190 | 6% | name | 97.22 |  | AF[5,26] AM[5,26] | N[10];A[48] |  |  | NK-solut | Lymphocyte |  | NK cells/100 lymphocytes in Blood |
| 1984 | omega6/omega3suhdeluku |  |  | 330 | 265 | 100% | name+values | 0.3 | [4.1, 4.8, 5.5, 6, 6.5, 7.1, 7.7, 8.3, 9.3] |  |  |  |  |  |  |  | Omega 6 fatty acids/Omega 3 fatty acids [Ratio] in Serum or Plasma |
| 1985 | p-lh:njafsh:nsuhde |  |  | 139 | 126 | 100% | name+values | 2.16 | [0.6, 0.7, 0.8, 1, 1.1, 1.4, 1.6, 1.9, 2.5] |  | N[35] |  |  |  | Plasma |  | Lutropin/Follitropin [Ratio] in Serum or Plasma |
| 1986 | psavapaanjatotaalinsuhde |  |  | 194 | 136 | 72% | name | 100 |  |  | N[94] |  |  |  |  |  | Prostate specific Ag.free/Prostate specific Ag.total [Ratio] in Serum or Plasma |
| 1987 | s-kol/kol-hdl-suhde |  |  | 126 | 102 | 100% | name+values | 36.51 | [2.6, 2.9, 3.2, 3.3, 3.5, 3.7, 4, 4.5, 5] |  | N[103];A[23] |  |  |  | Serum |  | Cholesterol.total/Cholesterol in HDL [Ratio] in Serum or Plasma |
| 1988 | s-osacdt | mg/l | mg/l | 4577 | 2971 | 91% | name+unit+values | 0 | [29.3, 33, 35.9, 38.2, 40.6, 43.2, 46.4, 50.8, 59.2] |  | N[321] |  |  |  | Serum |  | Transferrin.carbohydrate deficient [Mass/volume] in Serum or Plasma |
| 1989 | s-osacdt |  |  | 432 | 374 | 9% | name+values | 2.55 | [27.2, 32.2, 34.2, 37.1, 40.1, 42, 45.2, 49.9, 61.7] |  |  | BELOW 2% |  |  | Serum |  | Transferrin.carbohydrate deficient [Mass/volume] in Serum or Plasma |
| 1990 | s-osacdtr | g/l | g/l | 4461 | 2885 | 91% | name+unit+values | 0 | [2.03, 2.22, 2.34, 2.45, 2.55, 2.67, 2.79, 2.94, 3.16] |  | N[317] |  |  |  | Serum |  | Transferrin [Mass/volume] in Serum or Plasma |
| 1991 | s-osacdtr |  |  | 455 | 393 | 9% | name+values | 7.69 | [1.93, 2.16, 2.32, 2.46, 2.57, 2.69, 2.84, 2.98, 3.21] |  |  | BELOW 7% |  |  | Serum |  | Transferrin [Mass/volume] in Serum or Plasma |
| 1992 | s-ovomuke | u/ml | u/ml | 467 | 309 | 86% | name+unit+values | 0.21 | [0, 0.01, 0.05, 0.18, 0.48, 1.41, 3.39, 8.4, 34.5] |  | N[70];A[128];H[116] |  |  |  | Serum |  | Egg white Gal d 1 (Ovomucoid) IgE Ab [Units/volume] in Serum |
| 1993 | s-psavapaanjatotaalinsuhde | % | % | 125 | 87 | 27% | name+unit+values | 0 | [11, 13, 15, 17, 19, 21, 24, 27, 32] | AM[15,] | N[87];A[24] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total [Mass Ratio] in Serum or Plasma |
| 1994 | s-psavapaanjatotaalinsuhde |  |  | 345 | 272 | 73% | name | 100 |  |  | N[158] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total [Ratio] in Serum or Plasma |
| 1995 | s-yskät |  |  | 102 | 99 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 1996 | sprxkoe1 |  |  | 156 | 94 | 100% | name | 100 |  |  | N[71] |  |  |  |  |  | Crossmatch [Interpretation] in Blood |
| 1997 | u-osmoe | mosm/kgh2o | mosm/kgh2o | 398 | 290 | 97% | name+unit+values | 0 | [309, 385, 439, 479, 530, 580, 642, 739, 848] | AF[100,900] | N[367];A[31] |  |  |  | Urine |  | Osmolality in Urine |
| 1998 | u-osmoet | mosm/kgh2o | mosm/kgh2o | 356 | 218 | 100% | name+unit+values | 0 | [170, 260, 300, 380, 420, 460, 590, 630, 800] | AF[400,] AM[400,] | N[184];A[172] |  |  |  | Urine |  | Osmolality in Urine |
| 1999 | u-osmoie | mosm/kgh2o | mosm/kgh2o | 281 | 129 | 47% | name+unit+values | 0 | [284, 353, 396, 429, 457, 508, 552, 619, 721] |  | A[11] |  |  |  | Urine |  | Osmolality in Urine |
| 2000 | u-osmoie |  |  | 323 | 260 | 53% | name+values | 13.93 | [402, 448, 508, 553, 597, 656, 711, 793, 944] | AF[300,900] AM[300,900] | N[52] |  |  |  | Urine |  | Osmolality in Urine |

