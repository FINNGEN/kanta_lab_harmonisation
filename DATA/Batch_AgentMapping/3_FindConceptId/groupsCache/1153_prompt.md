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
Here is group 1153.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 1.000 | 613,875,770 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 1.000 | 3,902,940 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 4147583 | Specific gravity of urine | SNOMED | TRUE |  | 1.000 | 0 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 40492338 | Cardiopulmonary exercise test | SNOMED | TRUE |  | 1.000 | 156,240 |
| 3004501 | Glucose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 740,310,710 |
| 37021550 | Renin [Units/volume] in Plasma --upright | LOINC | TRUE | 10*-3.[iU]/L | 1.000 | 0 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 44816672 | Glucose [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.962 | 8,397,100 |
| 37019676 | Renin [Units/volume] in Plasma --supine | LOINC | TRUE | [iU]/L | 0.954 | 0 |
| 3049149 | Renin [Mass/volume] in Plasma --upright | LOINC | TRUE | ng/L | 0.950 | 0 |
| 3024848 | Renin [Enzymatic activity/volume] in Plasma --upright | LOINC | TRUE | ng/mL/h | 0.942 | 5,450 |
| 1002230 | Glucose [Mass/volume] mean in Serum or Plasma | LOINC | TRUE | mg/L | 0.934 | 0 |
| 3011985 | Renin [Units/volume] in Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.926 | 12,690 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 143,900 |
| 4095024 | Spermatozoa morphology | SNOMED | TRUE |  | 0.921 | 0 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 3965715 | Neurofilament light chain [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.918 | 0 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.912 | 0 |
| 3001620 | Renin [Enzymatic activity/volume] in Plasma --supine | LOINC | TRUE | ng/mL/h | 0.908 | 2,660 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.905 | 1,504,690 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 3012689 | House dust Allergopharma IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.904 | 0 |
| 3025262 | Renin [Mass/volume] in Plasma --supine | LOINC | TRUE | ng/L | 0.904 | 0 |
| 3040151 | Glucose [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.901 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3044630 | ABO and Rh group panel - Blood | LOINC | TRUE |  | 0.900 | 519,720 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 554,860 |
| 3002666 | Glucose [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | mg/L | 0.895 | 29,890 |
| 3044242 | Glucose [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.894 | 98,080 |
| 3019474 | Glucose [Mass/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mg/L | 0.894 | 0 |
| 3000568 | House dust AP IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.894 | 0 |
| 3038515 | Glucose [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.894 | 14,910 |
| 647796 | Glucose [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.893 | 0 |
| 4094501 | Cardiovascular stress test using bicycle ergometer | SNOMED | TRUE |  | 0.891 | 14,440 |
| 3036551 | Spermatozoa [Morphology] in Semen | LOINC | TRUE |  | 0.890 | 79,420 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.888 | 529,850 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3002009 | Glucose [Mass/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mg/L | 0.885 | 161,860 |
| 36031523 | Indoor respiratory allergen IgE panel - Serum | LOINC | TRUE |  | 0.884 | 0 |
| 3966310 | Neurofilament light chain [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.884 | 0 |
| 3966445 | Human papilloma virus cytology and high-risk genotypes panel - Cervix | LOINC | TRUE |  | 0.883 | 0 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3035729 | Glucose [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.881 | 22,960 |
| 3048585 | Glucose [Mass/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mg/L | 0.881 | 0 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 3002733 | Renin [Enzymatic activity/volume] in Plasma --baseline | LOINC | TRUE | ng/mL/h | 0.876 | 7,830 |
| 3032230 | Glucose [Mass/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | mg/L | 0.876 | 0 |
| 3012099 | American house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 5,030 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.875 | 237,200 |
| 3008790 | European house dust mite IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.871 | 4,990 |
| 3000483 | Glucose [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.871 | 61,133,820 |
| 46235168 | Fasting glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.870 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 3014146 | American house dust mite IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.869 | 0 |
| 3037310 | Renin [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.868 | 36,120 |
| 3036900 | European house dust mite IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.867 | 10,340 |
| 3022785 | House dust Hollister Stier IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.867 | 20,030 |
| 1260096 | Middle East respiratory syndrome coronavirus (MERS-CoV) [Presence] in Specimen by Neutralization test | LOINC | TRUE |  | 0.865 | 0 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.864 | 1,890 |
| 40760095 | Renin [Mass/volume] in Plasma --upright+1 hour post XXX challenge | LOINC | TRUE | ug/L | 0.864 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.857 | 15,180,960 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.853 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.845 | 2,670 |
| 44787116 | Middle East respiratory syndrome coronavirus (MERS-CoV) N2 gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.844 | 0 |
| 3033385 | SARS coronavirus [Presence] in Specimen | LOINC | TRUE |  | 0.843 | 15,930 |
| 37021116 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.842 | 0 |
| 21491710 | Neurofilament medium chain Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.842 | 0 |
| 3006893 | Glucose [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.841 | 29,300 |
| 21491848 | Neurofilament heavy chain Ab [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.841 | 0 |
| 647635 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.840 | 0 |
| 37020753 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.837 | 0 |
| 706164 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.836 | 0 |
| 44787115 | Middle East respiratory syndrome coronavirus (MERS-CoV) N3 gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.834 | 0 |
| 4213739 | Cardiovascular stress test using treadmill | SNOMED | TRUE |  | 0.830 | 270,820 |
| 37021547 | Middle East respiratory syndrome coronavirus (MERS-CoV) RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.827 | 0 |
| 3034076 | Specific gravity of 24 hour Urine | LOINC | TRUE |  | 0.823 | 8,130 |
| 44787117 | Middle East respiratory syndrome coronavirus (MERS-CoV) upE gene RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.821 | 0 |
| 40764019 | European house dust mite IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.821 | 0 |
| 35609595 | Urine specific gravity | SNOMED | TRUE |  | 0.820 | 0 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.819 | 31,430 |
| 3044649 | Blood type and Indirect antibody screen panel - Blood | LOINC | TRUE |  | 0.819 | 591,100 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.819 | 3,768,370 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 648098 | Neurofilament light chain [Z-score] in Serum or Plasma | LOINC | FALSE |  | 0.814 | 0 |
| 40764035 | House dust Greer IgE Ab/IgE total in Serum | LOINC | TRUE | % | 0.810 | 0 |
| 3033110 | Human papilloma virus high and Low risk DNA panel - Cervix | LOINC | TRUE |  | 0.809 | 2,410 |
| 1092321 | Egg White IgE Panel - Serum | LOINC | TRUE |  | 0.809 | 0 |
| 4033233 | Peripheral blood smear interpretation | SNOMED | TRUE |  | 0.805 | 2,052,220 |
| 3041250 | Core respiratory allergens panel - Serum | LOINC | TRUE |  | 0.804 | 0 |
| 36305839 | Klebsiella oxytoca ompA gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.804 | 0 |
| 36203577 | Klebsiella oxytoca DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.804 | 8,990 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.802 | 0 |
| 42868508 | Klebsiella oxytoca DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.802 | 17,460 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.801 | 125,016,930 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.801 | 5,911,060 |
| 4175470 | Specific gravity | SNOMED | TRUE |  | 0.801 | 108,390 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 646076 | American house dust mite IgE Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | FALSE |  | 0.798 | 0 |
| 37312777 | Cardiopulmonary exercise test using bicycle ergometer | SNOMED | TRUE |  | 0.798 | 28,060 |
| 1001763 | ABO and Rh group panel - Cord blood | LOINC | TRUE |  | 0.797 | 0 |
| 36031851 | Klebsiella aerogenes DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.795 | 9,670 |
| 1001702 | Klebsiella oxytoca DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.794 | 2,500 |
| 1001606 | ABO and Rh group post transfusion reaction panel - Blood | LOINC | TRUE |  | 0.793 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 1002448 | ABO and Rh group panel - Blood from Blood product unit | LOINC | TRUE |  | 0.787 | 0 |
| 1002387 | ABO and Rh group during infancy panel - Blood | LOINC | TRUE |  | 0.786 | 0 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.786 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.780 | 0 |
| 3003234 | Neurophysin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.779 | 0 |
| 3049875 | Spermatozoa morphology panel | LOINC | TRUE |  | 0.777 | 0 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.775 | 130,388,900 |
| 36204423 | Klebsiella pneumoniae DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.775 | 8,060 |
| 4036357 | Evaluation of spermatozoa morphology | SNOMED | TRUE |  | 0.772 | 0 |
| 3046619 | Specific gravity of Specimen | LOINC | TRUE |  | 0.771 | 396,160 |
| 1002284 | Klebsiella pneumoniae DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.769 | 3,840 |
| 1001526 | Blood group antigens panel - Red Blood Cells | LOINC | TRUE |  | 0.768 | 0 |
| 4098347 | Progressive exercise test on bicycle | SNOMED | TRUE |  | 0.768 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 37312776 | Cardiopulmonary exercise test using arm ergometer | SNOMED | TRUE |  | 0.766 | 0 |
| 4041970 | Spermatozoa morphology differential count | SNOMED | TRUE |  | 0.765 | 0 |
| 3037850 | Specific gravity of Body fluid | LOINC | TRUE |  | 0.763 | 217,740 |
| 40765095 | Chromosome analysis.metaphase panel - Amniotic fluid by FISH | LOINC | TRUE |  | 0.761 | 0 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.760 | 0 |
| 40769155 | Spermatozoa Abnormal head shape/Spermatozoa in Semen | LOINC | TRUE | % | 0.759 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.756 | 0 |
| 36305068 | Klebsiella pneumoniae yggE gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.756 | 0 |
| 42528602 | Human papilloma virus 16 and 18+45 E6+E7 mRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.756 | 0 |
| 36031337 | Human papilloma virus high-risk genotypes panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.755 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 1002100 | ABO and Rh group post hematopoietic stem cell transplant panel - Blood | LOINC | TRUE |  | 0.753 | 0 |
| 37162931 | Morphologically abnormal sperm percent count in semen | SNOMED | TRUE |  | 0.752 | 0 |
| 4261794 | Electrocardiogram with exercise test | SNOMED | TRUE |  | 0.751 | 220,900 |
| 36031722 | Klebsiella pneumoniae+Klebsiella variicola+Klebsiella quasipneumoniae DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.751 | 5,810 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 40765087 | Chromosome analysis.interphase panel - Amniotic fluid by FISH | LOINC | TRUE |  | 0.750 | 0 |
| 40765092 | Chromosome analysis panel - Amniotic fluid by G-banded | LOINC | TRUE |  | 0.749 | 0 |
| 37312752 | Preoperative cardiopulmonary exercise test using bicycle ergometer | SNOMED | TRUE |  | 0.747 | 0 |
| 1001651 | Rh antigens and K Ag panel - Blood | LOINC | TRUE |  | 0.744 | 0 |
| 36204323 | Chromosome analysis in Amniotic fluid or Chorionic villus sample by Microarray | LOINC | TRUE |  | 0.743 | 0 |
| 21492882 | Spermatozoa.normal morphology [#] in Semen by Automated count | LOINC | TRUE | 10*6 | 0.743 | 0 |
| 1469715 | Klebsiella oxytoca DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.743 | 0 |
| 4098070 | Blood group antibody screening | SNOMED | TRUE |  | 0.743 | 0 |
| 1469519 | Klebsiella aerogenes DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.742 | 0 |
| 1091107 | Blood smear finding [Identifier] in Blood | LOINC | TRUE |  | 0.741 | 0 |
| 1175374 | Microorganism preliminary growth [Presence] in Blood by Aerobe culture | LOINC | TRUE |  | 0.739 | 0 |
| 3031750 | Smear morphology panel - Blood | LOINC | TRUE |  | 0.738 | 65,850 |
| 3018760 | Blood smear finding [Identifier] in Blood by Light microscopy | LOINC | TRUE |  | 0.738 | 998,290 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.738 | 4,910 |
| 1002418 | Chromosome analysis in Blood or Tissue by Microarray | LOINC | TRUE |  | 0.737 | 0 |
| 3966606 | Prenatal hepatitis B and C panel - Serum or Plasma | LOINC | TRUE |  | 0.737 | 0 |
| 733021 | Neurofilament light chain, digital immunoassay, plasma, quantitative | CPT4 | TRUE |  | 0.737 | 0 |
| 4098518 | Progressive exercise test on treadmill | SNOMED | TRUE |  | 0.737 | 4,450 |
| 3006408 | Spermatozoa Pyriform Head/Spermatozoa in Semen | LOINC | TRUE | % | 0.737 | 0 |
| 710001 | Cytogenomic neoplasia (genome-wide) microarray analysis, interrogation of genomic regions for copy number and loss-of-heterozygosity variants for chromosomal abnormalities | CPT4 | TRUE |  | 0.737 | 4,530 |
| 1092196 | Klebsiella oxytoca DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.736 | 0 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.736 | 83,500 |
| 3043167 | Australian cervix cytology code [Interpretation] of Specimen | LOINC | TRUE |  | 0.734 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3050957 | Infectious diseases newborn screening panel | LOINC | TRUE |  | 0.733 | 0 |
| 36660742 | Klebsiella oxytoca DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.732 | 0 |
| 3012757 | Neuronal thread protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ug/L | 0.732 | 0 |
| 37398286 | Sperm morphology: % normal | SNOMED | TRUE |  | 0.731 | 0 |
| 1259890 | Klebsiella pneumoniae and Klebsiella oxytoca DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.731 | 0 |
| 3029318 | Maternal screen for fetal abnormalities such as Open Neural Tube Defects, Trisomy 21 or Trisomy 18 panel - Serum or Plasma | LOINC | TRUE |  | 0.731 | 44,370 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.729 | 684,850 |
| 3002061 | Neurotensin [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.728 | 0 |
| 646145 | Sexually transmitted blood borne infections panel - Serum by Immunoassay | LOINC | FALSE |  | 0.728 | 0 |
| 37312753 | Preoperative cardiopulmonary exercise test using arm ergometer | SNOMED | TRUE |  | 0.726 | 0 |
| 3965023 | Alpha globin gene deletion panel - Blood | LOINC | TRUE |  | 0.725 | 0 |
| 3025431 | Microscopic exam [Interpretation] of Sputum by Cytology | LOINC | TRUE |  | 0.725 | 0 |
| 4065416 | Exercise tolerance test | SNOMED | TRUE |  | 0.725 | 15,870 |
| 3050129 | First trimester maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.724 | 7,160 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.724 | 0 |
| 1469846 | Klebsiella pneumoniae DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.723 | 0 |
| 42742300 | Cytogenomic (genome-wide) analysis for constitutional chromosomal abnormalities; interrogation of genomic regions for copy number variants, comparative genomic hybridization [CGH] microarray analysis | CPT4 | TRUE |  | 0.721 | 47,670 |
| 1616849 | Chromosome analysis in Products of Conception by Microarray | LOINC | TRUE |  | 0.721 | 0 |
| 646837 | Histopathological diagnosis Colon Endoscopy | LOINC | FALSE |  | 0.721 | 0 |
| 745579 | Neurofilament light chain (nfl), chemiluminescent enzyme immunoassay, plasma, quantitative (Deprecated) | CPT4 | TRUE |  | 0.720 | 0 |
| 4143609 | Blood cell morphology | SNOMED | TRUE |  | 0.720 | 0 |
| 3043090 | Cervical AndOr vaginal cytology study | LOINC | TRUE |  | 0.718 | 140,080 |
| 4091303 | Exercise stress test - endocrine | SNOMED | TRUE |  | 0.717 | 0 |
| 3000264 | Human papilloma virus Ag [Presence] in Cervix | LOINC | TRUE |  | 0.717 | 10,910 |
| 40765084 | Chromosome analysis copy number change panel by Microarray | LOINC | TRUE |  | 0.715 | 0 |
| 44810379 | Cardiovascular stress test using Bruce protocol | SNOMED | TRUE |  | 0.715 | 0 |
| 3025763 | Microscopic exam [Interpretation] of Tissue fine needle aspirate by Cytology | LOINC | TRUE |  | 0.714 | 2,660 |
| 3050452 | Leukogram panel - Blood | LOINC | TRUE |  | 0.712 | 0 |
| 3007405 | General categories [Interpretation] of Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 0.712 | 1,660,520 |
| 646357 | Human papilloma virus 16 panel - Plasma cell-free DNA | LOINC | FALSE |  | 0.711 | 0 |
| 3049518 | Second trimester penta maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.710 | 1,300 |
| 40762373 | Cardiac stress echo study | LOINC | TRUE |  | 0.710 | 0 |
| 40766807 | Cells karyotyped.total [#] in Amniotic fluid | LOINC | TRUE | 1 | 0.709 | 0 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.708 | 2,280,550 |
| 1259531 | Human papilloma virus 31+33+52+58 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.708 | 0 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.708 | 3,700 |
| 40766810 | Karyotype [Identifier] in Amniotic fluid Narrative | LOINC | TRUE |  | 0.707 | 0 |
| 3006773 | TORCH 1996 panel - Serum | LOINC | TRUE |  | 0.707 | 0 |
| 3053274 | Subtelomere analysis [Interpretation] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.706 | 0 |
| 3020692 | Microscopic exam [Interpretation] of Urine by Cytology | LOINC | TRUE |  | 0.704 | 665,710 |
| 3032628 | Second trimester triple maternal screen panel - Serum or Plasma | LOINC | TRUE |  | 0.704 | 4,420 |
| 3051257 | Erythrocyte morphology [Interpretation] in Urine sediment by Light microscopy Narrative | LOINC | TRUE |  | 0.704 | 154,800 |
| 36032027 | Human papilloma virus 56+59+66 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.702 | 0 |
| 40765089 | Chromosome analysis panel - Blood by G-banded | LOINC | TRUE |  | 0.702 | 9,650 |
| 42742301 | Cytogenomic (genome-wide) analysis for constitutional chromosomal abnormalities; interrogation of genomic regions for copy number and single nucleotide polymorphism (SNP) variants, comparative genomic hybridization (CGH) microarray analysis | CPT4 | TRUE |  | 0.701 | 213,810 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.701 | 0 |
| 3030893 | Treponema pallidum IgG and IgM panel - Serum | LOINC | TRUE |  | 0.700 | 0 |
| 3044194 | HLA-A2 panel - Blood | LOINC | TRUE |  | 0.700 | 0 |
| 42870370 | Human papilloma virus 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.700 | 412,320 |
| 600692 | Electrocardiogram with exercise test using Bruce protocol | SNOMED | TRUE |  | 0.699 | 0 |
| 3032868 | Hemoglobin electrophoresis panel in Blood | LOINC | TRUE |  | 0.699 | 48,250 |
| 3028257 | Colonoscopy study | LOINC | TRUE |  | 0.699 | 219,480 |
| 4053165 | Electrocardiogram with maximal exercise test | SNOMED | TRUE |  | 0.697 | 0 |
| 3049172 | Sequence variation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.696 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.695 | 0 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.694 | 0 |
| 21492686 | Pharmacogenomic analysis basic associated observations panel - Blood or Tissue | LOINC | TRUE |  | 0.693 | 0 |
| 43055486 | Subtelomere analysis.long arm [Interpretation] in Blood or Tissue by FISH Narrative | LOINC | TRUE |  | 0.692 | 0 |
| 4181448 | Pharmacologic and exercise stress test | SNOMED | TRUE |  | 0.691 | 0 |
| 3038762 | Genetic disease DNA analysis panel | LOINC | TRUE |  | 0.691 | 0 |
| 3028315 | Blood smear finding positive [Identifier] in Blood by Light microscopy | LOINC | TRUE |  | 0.690 | 0 |
| 3018006 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep | LOINC | TRUE |  | 0.689 | 2,172,990 |
| 46235184 | Cardiac stress test EKG study Type | LOINC | TRUE |  | 0.689 | 17,430 |
| 3015697 | Hemoglobin pattern [Interpretation] in Blood | LOINC | TRUE |  | 0.686 | 385,130 |
| 36659666 | Hemoglobin panel - Blood by HPLC | LOINC | TRUE |  | 0.685 | 0 |
| 3048249 | Leukocytes+Platelets [Morphology] in Blood | LOINC | TRUE |  | 0.685 | 0 |
| 3008757 | Leukocyte morphology finding [Identifier] in Blood | LOINC | TRUE |  | 0.684 | 1,063,690 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 4150682 | Electrocardiogram with sub-maximal exercise test | SNOMED | TRUE |  | 0.684 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 40760874 | Microscopic exam [Interpretation] of Bone marrow by Cytology | LOINC | TRUE |  | 0.678 | 2,770 |
| 44790104 | Complex lung function exercise test | SNOMED | TRUE |  | 0.677 | 0 |
| 4098049 | Progressive exercise test | SNOMED | TRUE |  | 0.676 | 0 |
| 1616452 | Colonoscopy+US Study | LOINC | TRUE |  | 0.669 | 0 |
| 4319260 | Pulmonary stress testing | SNOMED | TRUE |  | 0.668 | 2,180 |
| 3022145 | Colonoscopy Study observation | LOINC | TRUE |  | 0.667 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.654 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 3018856 | Colonoscopy.thru stoma Study observation | LOINC | TRUE |  | 0.650 | 0 |
| 42527793 | Cancer pathology panel - Colorectal cancer specimen | LOINC | TRUE |  | 0.649 | 0 |
| 3026279 | Fetal Colon Study observation US | LOINC | TRUE |  | 0.645 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.638 | 19,566,170 |
| 3034079 | Colonoscopy Study observation Narrative | LOINC | TRUE |  | 0.629 | 1,260 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 645928 | Diagnosis and macroscopic findings Colon Endoscopy | LOINC | FALSE |  | 0.626 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |
| 3012808 | Fetal Colon Narrative Study observation US | LOINC | TRUE |  | 0.624 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6761 | aikuistyypindiabetes,vuosikontrolli |  |  | 200 | 172 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6762 | am-mksyn |  |  | 128 | 122 | 100% | name | 100 |  |  | N[78] |  |  | Molekyylikaryotyypitys, synnynnäiset poikkeavuudet (array) | Amniotic fluid |  | Cytogenomic microarray analysis [Interpretation] in Amniotic fluid |
| 6763 | b-geenipaneelitutkimusverestä |  |  | 136 | 125 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Gene panel - Blood |
| 6764 | b-klebsiellaaerogenes |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Klebsiella aerogenes [Presence] in Blood |
| 6765 | b-klebsiellaoxytoca |  |  | 313 | 267 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Blood |  | Klebsiella oxytoca [Presence] in Blood |
| 6766 | b-klebsiellapneumoniaegroup |  |  | 315 | 267 | 100% | name | 100 |  |  | A[22] | NEG 92% |  |  | Blood |  | Klebsiella pneumoniae [Presence] in Blood |
| 6767 | b-morfo | form | form | 144 | 130 | 3% | name+unit | 100 |  |  |  |  | B -Solujen morfologinen tarkastelu |  | Blood |  | Blood smear morphology [Interpretation] in Blood |
| 6768 | b-morfo |  |  | 5181 | 4507 | 97% | name | 100 |  |  | N[677];A[30] |  | B -Solujen morfologinen tarkastelu |  | Blood |  | Blood smear morphology [Interpretation] in Blood |
| 6769 | b-solujenmorfologinentarkastelu |  |  | 101 | 81 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Blood smear morphology [Interpretation] in Blood |
| 6770 | b-verensokeripikatesti |  |  | 146 | 118 | 100% | name+values | 0.68 | [5.9, 6.3, 6.7, 7.6, 8.1, 9.2, 10.3, 12.7, 17.3] |  | N[94] |  |  |  | Blood |  | Glucose [Moles/volume] in Blood |
| 6771 | crp(vo:nyhteydessäotettu),tth | mg/l | mg/l | 1597 | 676 | 94% | name+unit+values | 0 | [5, 5, 5, 7, 8, 9, 13, 21, 42] |  | N[1407];A[120];H[55];HH[6] |  |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 6772 | crp(vo:nyhteydessäotettu),tth |  |  | 106 | 82 | 6% | name | 100 |  |  | N[106] | BELOW 82% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 6773 | diabeetikonvuosikontrolli |  |  | 102 | 95 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6774 | fp-renin-p | mu/l | mu/l | 848 | 648 | 75% | name+unit+values | 0 | [5.6, 9.6, 14, 19.8, 28, 39, 59.4, 100, 218.4] | AF[4.4,46.1] | A[308] |  | fP-Reniini, pysty |  | Fasting plasma | Upright (standing) | Renin [Units/volume] in Plasma --upright |
| 6775 | fp-renin-p |  |  | 277 | 232 | 25% | name+values | 23.1 | [3.3, 6.7, 10.3, 16, 22.2, 30, 45.5, 96, 183.1] | AF[4.4,46.1] AM[4.4,46.1] | A[131] | BELOW 16% | fP-Reniini, pysty |  | Fasting plasma | Upright (standing) | Renin [Units/volume] in Plasma --upright |
| 6776 | geenipaneeli,veri |  |  | 287 | 249 | 100% | name | 100 |  |  |  |  |  |  |  |  | Gene panel - Blood |
| 6777 | genetiikanyleispyyntö |  |  | 164 | 147 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6778 | gluk-r,rasituksenvalmistelut |  |  | 450 | 406 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6779 | gynekologinenirtosolunäyte,hpvnho+ainanestepapa |  |  | 114 | 106 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papilloma virus and Cytology panel - Cervix |
| 6780 | gynekologinenirtosolunäyte,hpvnho+tarvnestepapa |  |  | 199 | 197 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papilloma virus and Cytology panel - Cervix |
| 6781 | hemoglobiini(vo:nyhteydessäotettu),tth |  |  | 123 | 98 | 84% | name+values | 0.81 | [118, 125, 129, 133, 137, 143, 148, 152, 156] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 6782 | hpv+nestepapayhdistelmä |  |  | 362 | 336 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papilloma virus and Cytology panel - Cervix |
| 6783 | hpvjaehdollinennestepapa |  |  | 313 | 310 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papilloma virus and Cytology panel - Cervix |
| 6784 | hpvjanestepapa-yhdistelmä |  |  | 141 | 131 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human papilloma virus and Cytology panel - Cervix |
| 6785 | hpvnho,nestepapa |  |  | 429 | 404 | 100% | name | 100 |  |  | N[205] |  |  |  |  |  | Human papilloma virus and Cytology panel - Cervix |
| 6786 | klr-tjj |  |  | 116 | 105 | 100% | name | 100 |  |  |  |  | Kliininen rasituskoe, työjohteinen, juoksumatto |  |  |  | Exercise stress test by Treadmill |
| 6787 | klr-vap |  |  | 362 | 268 | 100% | name | 100 |  |  |  |  | Kliininen rasituskoe, vapaa rasitus |  |  |  | Exercise stress test |
| 6788 | kolonoskopianäyte,suolistosyöpäseulonta |  |  | 130 | 93 | 100% | name | 100 |  |  | A[8] |  |  |  |  |  | Pathology study in Colon |
| 6789 | middleeastrespiratorysyndro |  |  | 137 | 126 | 100% | name | 100 |  |  |  |  |  |  |  |  | Middle East respiratory syndrome coronavirus [Presence] in Specimen |
| 6790 | middleeastrespiratorysyndromecoronavirus(mers-cov |  |  | 350 | 264 | 100% | name | 100 |  |  |  | NEG 2% |  |  |  |  | Middle East respiratory syndrome coronavirus [Presence] in Specimen |
| 6791 | middleeastrespiratorysyndromecoronavirus(mers-cov) |  |  | 220 | 182 | 100% | name | 100 |  |  |  | NEG 96% |  |  |  |  | Middle East respiratory syndrome coronavirus [Presence] in Specimen |
| 6792 | p-plasmanneurofilamentti,kevytketju |  |  | 150 | 146 | 86% | name+values | 6.67 | [4.99, 9.2, 12, 13.6, 15.7, 19.3, 23.4, 31.2, 41.1] |  |  |  |  |  | Plasma |  | Neurofilament light chain [Mass/volume] in Plasma |
| 6793 | pt-diagnostinengynekologinenirtosolunäyte,josta |  |  | 245 | 140 | 100% | name | 100 |  |  | A[83] |  |  |  | Patient |  | Cytology [Interpretation] in Cervix |
| 6794 | pt-ekg,sisältäentietokoneanalyysin(malmin)(pi) |  |  | 226 | 160 | 100% | name | 100 |  |  | N[226] |  |  |  | Patient |  | 12 lead EKG panel |
| 6795 | pt-ekgsis[lt[entietokoneanalyysin |  |  | 306 | 227 | 100% | name | 100 |  |  | N[183] |  |  |  | Patient |  | 12 lead EKG panel |
| 6796 | pt-ekgsisältäentietokoneanalyysin |  |  | 346 | 268 | 100% | name | 100 |  |  | N[129] |  |  |  | Patient |  | 12 lead EKG panel |
| 6797 | pt-kliininenrasituskoe,spiroergometria |  |  | 317 | 265 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Cardiopulmonary exercise test |
| 6798 | pt-kliininenrasituskoe,työjohteinen,pyöräergometria |  |  | 226 | 190 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Exercise stress test by Bicycle ergometer |
| 6799 | pt-sprneuvolanäytteet |  |  | 315 | 228 | 100% | name | 100 |  |  | N[82] |  |  |  | Patient |  | ABO and Rh group and Antibody screen panel - Blood |
| 6800 | raskaudenaikaineninfektioseula,seerumista |  |  | 325 | 277 | 100% | name | 100 |  |  |  |  |  |  |  |  | Prenatal infection screening panel - Serum |
| 6801 | s-ige-2,pölyryhmä,seulonta | u/ml | u/ml | 138 | 133 | 100% | name+unit+values | 0 | [0.01, 0.02, 0.03, 0.04, 0.05, 0.08, 0.17, 0.48, 4.5] |  | N[7];H[27] |  |  |  | Serum |  | House dust allergen mix IgE Ab [Units/volume] in Serum |
| 6802 | s-ige-sse,pölyryhmä,seulontajaerittely |  |  | 153 | 148 | 100% | name | 100 |  |  | N[19] |  |  |  | Serum |  | House dust allergen IgE Ab panel - Serum |
| 6803 | s-raskaudenaikaisetinfektioseulonnat |  |  | 189 | 175 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Prenatal infection screening panel - Serum |
| 6804 | s-verensokeri |  |  | 267 | 245 | 100% | name+values | 0 | [74, 80, 84, 86, 90, 91, 92, 93, 95] |  |  |  |  |  | Serum |  | Glucose [Mass/volume] in Serum or Plasma |
| 6805 | sp-morfo |  |  | 108 | 100 | 100% | name | 100 |  |  |  |  |  | Solujen morfologinen tarkastelu; -Solujen morfologinen tarkastelu | Sperm / semen |  | Spermatozoa morphology in Semen |
| 6806 | suhteellinentiheys |  |  | 223 | 134 | 93% | name+values | 9.42 | [1.01, 1.011, 1.015, 1.015, 1.015, 1.02, 1.02, 1.024, 1.025] | AF[1,1.03] AM[1,1.03] | N[177];A[33] | ABOVE 3%, BELOW 4% |  |  |  |  | Specific gravity of Urine |
| 6807 | suhteellinentiheys(kval) |  |  | 310 | 237 | 100% | name+values | 11.94 | [1.011, 1.014, 1.015, 1.018, 1.02, 1.021, 1.024, 1.026, 1.029] | AF[1,1.03] | N[249] |  |  |  |  |  | Specific gravity of Urine by Test strip |
| 6808 | ts-kolonoskopianäyte,suolistosyöpäseulonta |  |  | 258 | 223 | 100% | name | 100 |  |  | A[23] |  |  |  | Tissue |  | Pathology study in Colon |
| 6809 | ts-mksyn |  |  | 429 | 411 | 100% | name | 100 |  |  | N[58] |  | Ts-Molekyylikaryotyypitys, synnynnäiset poikkeavuudet (array) |  | Tissue |  | Cytogenomic microarray analysis [Interpretation] in Tissue |
| 6810 | u-suhteellinentiheys(ominaispaino) |  |  | 202 | 140 | 100% | name+values | 0.99 | [1.009, 1.011, 1.013, 1.014, 1.015, 1.016, 1.019, 1.021, 1.025] |  | A[10] |  |  |  | Urine |  | Specific gravity of Urine |
| 6811 | u-suhteellinentiheys,osatutkimus |  |  | 215 | 85 | 100% | name+values | 5.12 | [1.01, 1.012, 1.014, 1.015, 1.015, 1.018, 1.02, 1.022, 1.025] |  | N[185];A[30] |  |  |  | Urine |  | Specific gravity of Urine |
| 6812 | varanäytepyyntö,likvori |  |  | 301 | 155 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6813 | varanäytepyyntö,seerumi |  |  | 354 | 161 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6814 | verenkuva+konediffi |  |  | 262 | 122 | 100% | name | 100 |  |  |  |  |  |  |  |  | CBC W Auto Differential panel - Blood |
| 6815 | verenpainetauti,laajakontrolli |  |  | 305 | 280 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 6816 | verensokeri,tk:ntekemä |  |  | 300 | 255 | 100% | name+values | 0 | [5.1, 5.5, 5.9, 6.2, 6.5, 7, 7.6, 8.7, 10.8] |  | N[52] |  |  |  |  |  | Glucose [Moles/volume] in Blood |
| 6817 | virtsatutkimus(vo:nyhteydessäotettu),tth |  |  | 111 | 89 | 100% | name | 100 |  |  | N[95] |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 6818 | äitiysneuvoloideninfektioseulontapaketti |  |  | 111 | 93 | 100% | name | 100 |  |  |  |  |  |  |  |  | Prenatal infection screening panel - Serum |
| 6819 | äitiysneuvoloideninfektioseulontapaketti,seerumista |  |  | 115 | 107 | 100% | name | 100 |  |  |  |  |  |  |  |  | Prenatal infection screening panel - Serum |

