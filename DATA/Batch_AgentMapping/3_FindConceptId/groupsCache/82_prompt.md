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
Here is group 82.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 1.000 | 3,403,090 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 1.000 | 1,537,530 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 1.000 | 682,320 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 1.000 | 28,990,570 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 1.000 | 0 |
| 3018418 | pH of Serum or Plasma | LOINC | TRUE | [pH] | 1.000 | 2,714,570 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 1.000 | 1,655,540 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 1.000 | 207,270 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 1.000 | 554,540 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 1.000 | 52,179,580 |
| 3035880 | pH of Pleural fluid | LOINC | TRUE | [pH] | 1.000 | 82,250 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 1.000 | 15,315,560 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.941 | 0 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.927 | 0 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 40762499 | Oxygen saturation in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.907 | 430,503,000 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.891 | 3,770 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 0.883 | 409,190 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 3041849 | Gas panel - Venous cord blood | LOINC | TRUE |  | 0.875 | 4,140 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.865 | 2,069,150 |
| 3030251 | pH of Pleural fluid by Test strip | LOINC | TRUE | [pH] | 0.855 | 0 |
| 3006598 | pH of Arterial cord blood | LOINC | TRUE | [pH] | 0.855 | 1,096,240 |
| 3030327 | pH of Capillary blood from Fetus | LOINC | TRUE | [pH] | 0.845 | 0 |
| 3005833 | Gas panel - Blood | LOINC | TRUE |  | 0.845 | 404,120 |
| 3022670 | pH of Venous cord blood | LOINC | TRUE | [pH] | 0.841 | 114,270 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.839 | 0 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.836 | 2,836,020,740 |
| 40483579 | Arterial oxygen saturation | SNOMED | TRUE |  | 0.835 | 140,470 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.833 | 125,016,930 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.821 | 0 |
| 3043112 | pH of Pericardial fluid | LOINC | TRUE | [pH] | 0.820 | 3,100 |
| 4136739 | Pleural fluid pH measurement | SNOMED | TRUE |  | 0.817 | 0 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.817 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.816 | 48,240 |
| 44806434 | pH of umbilical cord arterial blood | SNOMED | TRUE |  | 0.815 | 0 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.813 | 417,580 |
| 44806428 | pH of umbilical cord venous blood | SNOMED | TRUE |  | 0.811 | 0 |
| 1617447 | pH of Central venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.809 | 0 |
| 3014295 | Oxygen saturation in Arterial cord blood | LOINC | TRUE | % | 0.807 | 248,660 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.804 | 0 |
| 3040135 | pH of Capillary blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.804 | 0 |
| 3040042 | pH of 4 hour Urine | LOINC | TRUE | [pH] | 0.804 | 0 |
| 3038908 | pH of Blood product unit | LOINC | TRUE | [pH] | 0.801 | 0 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.796 | 4,841,100 |
| 3023037 | pH of Peritoneal fluid | LOINC | TRUE | [pH] | 0.789 | 68,040 |
| 3018672 | pH of Body fluid | LOINC | TRUE | [pH] | 0.788 | 3,876,790 |
| 3015501 | pH of 24 hour Urine | LOINC | TRUE | [pH] | 0.786 | 81,270 |
| 40761501 | Specimen pH acceptable of Urine | LOINC | TRUE |  | 0.780 | 150,700 |
| 3040007 | pH of 2 hour Urine | LOINC | TRUE | [pH] | 0.775 | 0 |
| 40762508 | Oxygen saturation in Arterial blood by Pulse oximetry --resting | LOINC | TRUE |  | 0.774 | 0 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.773 | 30,240,600 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.771 | 0 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.769 | 2,700 |
| 40762501 | Oxygen saturation in Arterial blood by Pulse oximetry --on room air | LOINC | TRUE |  | 0.769 | 0 |
| 3011090 | Gas panel - Body fluid | LOINC | TRUE |  | 0.766 | 0 |
| 1617445 | Oxygen content in Central venous blood | LOINC | TRUE | mol/L | 0.764 | 0 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.763 | 3,062,840 |
| 606776 | Finding of venous blood pH | SNOMED | TRUE |  | 0.756 | 0 |
| 1469660 | pH of Arterial cord blood by calculation adjusted to eucapnic level | LOINC | TRUE | [pH] | 0.753 | 0 |
| 4315792 | pH measurement, venous | SNOMED | TRUE |  | 0.751 | 959,590 |
| 3030091 | pH of Blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.749 | 2,047,740 |
| 3030238 | pH of Mixed venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.745 | 84,960 |
| 3038999 | pH of Venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.743 | 404,160 |
| 4055298 | Urine pH test | SNOMED | TRUE |  | 0.742 | 6,066,250 |
| 21493904 | pH of Lower respiratory specimen | LOINC | TRUE | [pH] | 0.736 | 0 |
| 40491344 | Measurement of pH of serum or plasma of fetal blood specimen | SNOMED | TRUE |  | 0.732 | 0 |
| 3008065 | pH of Synovial fluid | LOINC | TRUE | [pH] | 0.732 | 8,110 |
| 40770970 | pH of Pericardial fluid by Test strip | LOINC | TRUE | [pH] | 0.729 | 0 |
| 40485069 | Measurement of pH of plasma of arterial blood specimen at 37 degrees Celsius | SNOMED | TRUE |  | 0.728 | 0 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.727 | 0 |
| 3016098 | Osmolality of Pleural fluid | LOINC | TRUE | mmol/kg | 0.723 | 0 |
| 3024762 | Glucose [Mass/volume] in Serum or Plasma --8 hours fasting | LOINC | TRUE | mg/L | 0.720 | 437,840 |
| 3025211 | Glucose [Mass/volume] in Serum or Plasma --10 hours fasting | LOINC | TRUE | mg/L | 0.715 | 82,150 |
| 1002133 | Osmolality of Serum or Plasma--5 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.714 | 0 |
| 3002009 | Glucose [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.713 | 161,860 |
| 3019225 | pH of Specimen | LOINC | TRUE | [pH] | 0.713 | 881,140 |
| 3030171 | Hydrogen ion [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.712 | 0 |
| 3009482 | Gastrin [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ng/L | 0.711 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.710 | 0 |
| 1002379 | Osmolality of Serum or Plasma--7 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.709 | 0 |
| 1002040 | Osmolality of Serum or Plasma--6 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.709 | 0 |
| 3017758 | pH of Cerebral spinal fluid | LOINC | TRUE | [pH] | 0.706 | 70,670 |
| 4276432 | pH - finding | SNOMED | TRUE |  | 0.699 | 0 |
| 4215028 | pH measurement | SNOMED | TRUE |  | 0.696 | 619,800 |
| 4005519 | pH, free acid measurement | SNOMED | TRUE |  | 0.648 | 0 |
| 3034220 | pH of Water | LOINC | TRUE | [pH] | 0.640 | 0 |
| 4091267 | Point pH monitoring | SNOMED | TRUE |  | 0.639 | 0 |
| 40480459 | Fecal pH | SNOMED | TRUE |  | 0.624 | 0 |
| 4097822 | pH measurement, arterial | SNOMED | TRUE |  | 0.622 | 0 |
| 4309216 | pH measurement, body fluid | SNOMED | TRUE |  | 0.615 | 0 |
| 4089633 | Vaginal pH | SNOMED | TRUE |  | 0.614 | 0 |
| 4092179 | pH profile measurement | SNOMED | TRUE |  | 0.612 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3766 | -ph |  |  | 2721 | 1970 | 100% | name+values | 0.81 | [7.2, 7.37, 7.39, 7.42, 7.5, 7.5, 7.5, 7.5, 7.7] | AM[7.2,] MM[7.2,] | N[963];A[17];L[13] | ABOVE <1% |  |  |  |  | pH |
| 3767 | ab-happamuusaste |  |  | 1589 | 810 | 98% | name+values | 1.07 | [7.32, 7.37, 7.4, 7.41, 7.43, 7.44, 7.45, 7.47, 7.49] | AF[7.35,7.45] AM[7.35,7.45] | N[82];A[698] |  |  |  | Arterial blood |  | pH of Arterial blood |
| 3768 | ab-happikyllästeisyys | % | % | 528 | 142 | 98% | name+unit+values | 0 | [94, 96, 98, 98, 99, 99, 99, 100, 100] |  | A[361] |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 3769 | ab-he-tase |  |  | 7782 | 3973 | 100% | name | 100 |  |  | N[1079] |  | aB-Happoemästase |  | Arterial blood |  | Gas panel - Arterial blood |
| 3770 | ab-ph | form | form | 1072 | 421 | 0% | name+unit+values | 0 | [7.37, 7.4, 7.41, 7.42, 7.43, 7.44, 7.46, 7.47, 7.49] | AM[7.35,7.45] | A[454] |  | aB-Happamuusaste |  | Arterial blood |  | pH of Arterial blood |
| 3771 | ab-ph | ph | ph | 416966 | 50709 | 96% | name+unit+values | 0 | [7.33, 7.36, 7.39, 7.4, 7.42, 7.43, 7.45, 7.46, 7.49] | AF[7.35,7.45] AM[7.35,7.45] MF[7.35,7.43] MM[7.35,7.43] | N[163740];A[53250];L[47033];H[77470] |  | aB-Happamuusaste |  | Arterial blood |  | pH of Arterial blood |
| 3772 | ab-ph |  |  | 18457 | 4496 | 4% | name | 100 |  | AF[7.35,7.45] AM[7.35,7.42] MM[7.35,7.42] | N[52];A[9442] | BELOW <1% | aB-Happamuusaste |  | Arterial blood |  | pH of Arterial blood |
| 3773 | b-happamuusaste |  |  | 1462 | 600 | 100% | name+values | 0.07 | [7.32, 7.35, 7.37, 7.38, 7.39, 7.41, 7.42, 7.44, 7.46] | AF[7.32,7.42] AM[7.32,7.42] | A[534] |  |  |  | Blood |  | pH of Blood |
| 3774 | b-ph | ph | ph | 39803 | 10091 | 98% | name+unit+values | 1.65 | [7.34, 7.37, 7.39, 7.41, 7.42, 7.43, 7.44, 7.46, 7.47] | AF[7.35,7.44] AM[7.35,7.44] MF[7.35,7.44] MM[7.35,7.44] | A[14542] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Blood |  | pH of Blood |
| 3775 | b-ph |  |  | 699 | 547 | 2% | name | 100 |  | AF[7.35,7.44] AM[7.35,7.44] MM[7.35,7.44] |  |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Blood |  | pH of Blood |
| 3776 | cb-happamuusaste |  |  | 1181 | 731 | 100% | name+values | 2.88 | [7.35, 7.38, 7.39, 7.41, 7.42, 7.43, 7.44, 7.46, 7.48] | AF[7.35,7.45] AM[7.35,7.45] | N[64];A[403] |  |  |  | Capillary blood |  | pH of Capillary blood |
| 3777 | cb-he-tase |  |  | 73688 | 19818 | 100% | name | 99.92 |  |  | N[3438];A[11] |  | cB-Happoemästase |  | Capillary blood |  | Gas panel - Capillary blood |
| 3778 | cb-ph | ph | ph | 122099 | 30244 | 99% | name+unit+values | 0 | [7.35, 7.38, 7.39, 7.41, 7.42, 7.43, 7.44, 7.45, 7.47] | AF[7.35,7.43] AM[7.35,7.43] MF[7.35,7.43] MM[7.35,7.43] | N[16538];A[42200];L[1353];H[4055] |  | cB-Happamuusaste |  | Capillary blood |  | pH of Capillary blood |
| 3779 | cb-ph |  |  | 1706 | 1340 | 1% | name | 100 |  | AF[7.35,7.45] AM[7.35,7.45] MF[7.35,7.45] MM[7.35,7.45] | N[66];A[128] |  | cB-Happamuusaste |  | Capillary blood |  | pH of Capillary blood |
| 3780 | crp-pikamääritys | mg/l | mg/l | 670 | 289 | 86% | name+unit+values | 0 | [2, 6, 10, 17, 27, 40, 54, 80, 107] | AF[0,8] AM[0,8] | N[185];H[485] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 3781 | fp-ph |  |  | 1029 | 558 | 100% | name+values | 0.39 | [7.33, 7.35, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.43] |  | N[22] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Fasting plasma |  | pH of Serum or Plasma --fasting |
| 3782 | fs-ph | ph | ph | 33046 | 9444 | 100% | name+unit+values | 0 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.42, 7.44] | AF[7.32,7.42] AM[7.32,7.42] MM[7.32,7.42] | N[241];A[814] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Fasting serum |  | pH of Serum or Plasma --fasting |
| 3783 | happamuusaste |  |  | 630 | 516 | 100% | name+values | 1.43 | [5, 5.5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7] |  | N[452] |  |  |  |  |  | pH of Urine |
| 3784 | happamuusaste,koneveri |  |  | 563 | 81 | 90% | name+values | 1.95 | [7.3, 7.33, 7.35, 7.36, 7.37, 7.39, 7.4, 7.41, 7.43] |  |  |  |  |  |  |  | pH of Blood |
| 3785 | happamuusaste,laskimoveri | ph | ph | 7649 | 3799 | 96% | name+unit+values | 0 | [7.32, 7.35, 7.37, 7.38, 7.39, 7.4, 7.41, 7.43, 7.45] | AF[7.32,7.42] AM[7.32,7.42] MF[7.32,7.42] MM[7.32,7.42] | A[2390] |  |  |  |  |  | pH of Venous blood |
| 3786 | happamuusaste,seerumi | ph | ph | 7706 | 3117 | 99% | name+unit+values | 0 | [7.33, 7.35, 7.37, 7.38, 7.39, 7.4, 7.41, 7.42, 7.44] |  | N[78] |  |  |  |  |  | pH of Serum or Plasma |
| 3787 | happamuusaste,valtimoveri |  |  | 966 | 544 | 93% | name+values | 4.97 | [7.32, 7.36, 7.38, 7.4, 7.41, 7.42, 7.44, 7.45, 7.47] | AM[7.35,7.45] | A[270];L[14];H[22] |  |  |  |  |  | pH of Arterial blood |
| 3788 | happamuusaste,virtsasta |  |  | 1714 | 300 | 100% | name+values | 0.29 | [5, 5.5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7] |  |  |  |  |  |  |  | pH of Urine |
| 3789 | happamuusaste,virtsasta,osatutk. |  |  | 1832 | 931 | 100% | name+values | 2.29 | [5.5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7, 7] | AF[5,9] AM[5,9] |  |  |  |  |  |  | pH of Urine |
| 3790 | happamuusaste,virtsasta,vieritesti |  |  | 709 | 531 | 100% | name+values | 0.42 | [5.5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7, 7.5] |  |  |  |  |  |  |  | pH of Urine |
| 3791 | p-happamuusaste(ionis.ca) |  |  | 40366 | 13656 | 100% | name+values | 0.34 | [7.33, 7.35, 7.36, 7.37, 7.38, 7.39, 7.4, 7.42, 7.44] |  | N[8689] |  |  |  | Plasma |  | pH of Serum or Plasma |
| 3792 | p-ph |  |  | 8494 | 5051 | 100% | name+values | 5.14 | [7.33, 7.35, 7.37, 7.38, 7.39, 7.4, 7.41, 7.43, 7.45] |  | N[1532];A[33] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Plasma |  | pH of Serum or Plasma |
| 3793 | pf-ph |  |  | 2812 | 2212 | 99% | name+values | 9.07 | [7.2, 7.31, 7.39, 7.4, 7.44, 7.48, 7.5, 7.51, 7.57] |  | N[349];A[171];L[46];LL[6] | BELOW <1% |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Pleural fluid |  | pH of Pleural fluid |
| 3794 | ph |  |  | 169399 | 40650 | 100% | name+values | 0.64 | [7.33, 7.35, 7.36, 7.38, 7.39, 7.4, 7.41, 7.42, 7.44] | AF[5,7] AM[5,7] MF[5,7] | N[3159];A[1315] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  | pH of Blood |
| 3795 | s-happamuusaste |  |  | 4345 | 1471 | 100% | name+values | 0.35 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.4, 7.41, 7.42, 7.44] |  |  |  |  |  | Serum |  | pH of Serum or Plasma |
| 3796 | s-ph | 1 | ph | 429834 | 96040 | 98% | name+unit+values | 0 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.4, 7.42, 7.43, 7.45] | AF[7.35,7.45] AM[7.35,7.45] MF[7.32,7.42] MM[7.35,7.45] | N[121775];A[3975];L[419];H[996] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Serum |  | pH of Serum or Plasma |
| 3797 | s-ph |  |  | 10713 | 4544 | 2% | name | 100 |  | AF[7.35,7.45] AM[7.35,7.45] | N[187];A[1044] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti | Serum |  | pH of Serum or Plasma |
| 3798 | s-seeruminhappamuusaste | 1 | 1 | 2968 | 2057 | 99% | name+unit+values | 0 | [7.34, 7.36, 7.37, 7.38, 7.38, 7.39, 7.4, 7.41, 7.43] |  |  |  |  |  | Serum |  | pH of Serum or Plasma |
| 3799 | seeruminhappamuusaste |  |  | 11199 | 4628 | 100% | name+values | 0.2 | [7.34, 7.36, 7.37, 7.38, 7.39, 7.39, 7.4, 7.41, 7.43] |  | N[2117] |  |  |  |  |  | pH of Serum or Plasma |
| 3800 | u-hapaamuusaste(kval) |  |  | 812 | 554 | 100% | name+values | 0.99 | [6.5, 6.5, 7, 7, 7, 7.5, 7.5, 7.5, 8] |  | A[365] |  |  |  | Urine |  | pH of Urine |
| 3801 | u-happamuusaste |  |  | 12184 | 6964 | 98% | name+values | 1.01 | [5.5, 6, 6, 6.5, 6.5, 7, 7, 7.5, 7.5] | AF[5,7] AM[5,7] | N[3857];A[1512];H[1073] | ABOVE <1% |  |  | Urine |  | pH of Urine |
| 3802 | u-happamuusaste(kval) | form | form | 3612 | 1712 | 100% | name+unit+values | 0 | [5, 5.5, 5.5, 5.5, 6, 6, 6, 6.5, 7] | AF[5,7] AM[5,7] MM[5,7] | N[112];H[86] |  |  |  | Urine |  | pH of Urine |
| 3803 | u-ph | 1 | 1 | 663 | 536 | 0% | name+unit+values | 0 | [5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7, 7] |  |  |  | U -Happamuusaste |  | Urine |  | pH of Urine |
| 3804 | u-ph | form | ph | 688672 | 200736 | 97% | name+unit+values | 0 | [5, 5.5, 6, 6, 6.5, 6.5, 7, 7, 7.5] | AF[5,7] AM[5,7] MF[5,7] MM[5,7] | N[158652];A[46636];L[28];H[44888] |  | U -Happamuusaste |  | Urine |  | pH of Urine |
| 3805 | u-ph |  |  | 21310 | 13674 | 3% | name | 100 |  | AF[5,9] AM[5,9] MF[5,9] | N[1538];A[177];L[70];H[98] | POS <1%, NEG <1%, ABOVE 4%, BELOW <1% | U -Happamuusaste |  | Urine |  | pH of Urine |
| 3806 | u-ph-o | N | ph | 55589 | 24346 | 96% | name+unit+values | 0 | [5.5, 5.5, 6, 6, 6, 6.5, 7, 7, 7.5] | AF[5,7] AM[5,7] MF[5,9] | N[14284];A[822];H[80] |  | U -Happamuusaste (kval) |  | Urine | Qualitative test (also semi-quantitative) | pH of Urine |
| 3807 | u-ph-o | form | ph | 1990 | 1493 | 3% | name+unit+values | 0.1 | [5, 5.5, 5.5, 6, 6, 6, 6.5, 7, 7] | AF[5,7] AM[5,7] MF[5,7] MM[5,7] | N[870];A[47];H[40] |  | U -Happamuusaste (kval) |  | Urine | Qualitative test (also semi-quantitative) | pH of Urine |
| 3808 | u-ph-o |  |  | 614 | 526 | 1% | name | 100 |  | AF[5,7] AM[5,7] | N[200];L[11] | NEG 1%, ABOVE 6% | U -Happamuusaste (kval) |  | Urine | Qualitative test (also semi-quantitative) | pH of Urine |
| 3809 | vb-happamuusaste | 1 | 1 | 3158 | 1573 | 100% | name+unit+values | 0 | [7.31, 7.34, 7.36, 7.37, 7.39, 7.4, 7.41, 7.43, 7.45] | AF[7.32,7.42] AM[7.32,7.42] MF[7.32,7.42] | N[151];A[966];L[22];H[52] |  |  |  | Venous blood |  | pH of Venous blood |
| 3810 | vb-he-tase |  |  | 54963 | 11042 | 100% | name | 100 |  |  | N[18251] |  | vB-Happoemästase |  | Venous blood |  | Gas panel - Venous blood |
| 3811 | vb-ph | ph | ph | 189845 | 45113 | 98% | name+unit+values | 0 | [7.3, 7.33, 7.35, 7.37, 7.38, 7.39, 7.41, 7.42, 7.45] | AF[7.32,7.42] AM[7.32,7.42] MF[7.32,7.42] MM[7.32,7.42] | N[51798];A[35813];L[13713];LL[558];H[17840];HH[29] |  | vB-Happamuusaste |  | Venous blood |  | pH of Venous blood |
| 3812 | vb-ph |  |  | 3758 | 2070 | 2% | name | 100 |  | AF[7.32,7.43] AM[7.32,7.43] MF[7.32,7.42] MM[7.32,7.42] | N[145];A[751] |  | vB-Happamuusaste |  | Venous blood |  | pH of Venous blood |
| 3813 | vp-happamuusaste |  |  | 2401 | 575 | 100% | name+values | 0.37 | [7.25, 7.29, 7.31, 7.32, 7.34, 7.35, 7.37, 7.39, 7.41] | AF[7.32,7.42] AM[7.32,7.42] | A[1009] |  |  |  |  |  | pH of Venous plasma |
| 3814 | zb-ph |  |  | 5880 | 850 | 100% | name+values | 23.72 | [7.29, 7.32, 7.34, 7.35, 7.37, 7.38, 7.39, 7.41, 7.44] | AF[7.32,7.42] AM[7.32,7.42] | N[115];A[1412];L[37];H[9] |  | zB-Happamuusaste |  | Central blood |  | pH of Central venous blood |

