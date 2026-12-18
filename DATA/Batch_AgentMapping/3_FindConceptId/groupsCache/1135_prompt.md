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
Here is group 1135.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3042086 | Cefuroxime [Susceptibility] | LOINC | TRUE |  | 1.000 | 81,560 |
| 3026402 | Cephalexin [Susceptibility] | LOINC | TRUE |  | 1.000 | 0 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 1.000 | 361,155,380 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 1.000 | 362,010,460 |
| 3009261 | Glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 1.000 | 19,218,720 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3010813 | Leukocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 375,926,800 |
| 3024731 | MCV [Entitic mean volume] in Red Blood Cells | LOINC | TRUE | fL | 1.000 | 360,858,490 |
| 3036180 | Methadone [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,729,720 |
| 3027008 | Opiates [Presence] in Urine | LOINC | TRUE |  | 1.000 | 1,972,810 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 3011802 | Propoxyphene [Presence] in Urine | LOINC | TRUE |  | 1.000 | 919,620 |
| 4087260 | Peak expiratory flow rate | SNOMED | TRUE |  | 0.951 | 1,465,220 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.948 | 613,875,770 |
| 3036120 | Cefuroxime Oral [Susceptibility] | LOINC | TRUE |  | 0.946 | 21,990 |
| 3030260 | Glucose [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.942 | 3,683,640 |
| 618886 | Peak expiratory flow rate after exercise | SNOMED | TRUE |  | 0.932 | 0 |
| 3012190 | Cefuroxime Parenteral [Susceptibility] | LOINC | TRUE |  | 0.931 | 103,480 |
| 3027141 | Cefotaxime [Susceptibility] | LOINC | TRUE |  | 0.928 | 269,690 |
| 3045043 | Propoxyphene [Presence] in Specimen | LOINC | TRUE |  | 0.924 | 17,100 |
| 3015116 | Methadone [Presence] in Specimen | LOINC | TRUE |  | 0.922 | 253,490 |
| 3009956 | Propoxyphene [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.917 | 1,136,600 |
| 3044286 | Opiates [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 59,780 |
| 3011269 | Cephradine [Susceptibility] | LOINC | TRUE |  | 0.912 | 0 |
| 3014305 | Glucose [Presence] in Blood by Test strip | LOINC | TRUE |  | 0.912 | 3,340 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.911 | 71,900 |
| 3010910 | Erythrocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.910 | 11,519,080 |
| 3002574 | Fasting glucose [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 596,910 |
| 3033834 | Cefmenoxime [Susceptibility] | LOINC | TRUE |  | 0.908 | 0 |
| 3004709 | Norpropoxyphene [Presence] in Urine | LOINC | TRUE |  | 0.908 | 4,770 |
| 3008511 | Leukocytes other [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.905 | 21,580 |
| 3024814 | Ceftizoxime [Susceptibility] | LOINC | TRUE |  | 0.905 | 8,230 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.903 | 1,890 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.901 | 15,180,960 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.901 | 130,388,900 |
| 3019377 | Propoxyphene [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.901 | 340,750 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.899 | 83,690 |
| 4106714 | Peak expiratory flow measurement | SNOMED | TRUE |  | 0.898 | 3,370,090 |
| 3035106 | Propoxyphene [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.898 | 126,650 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.896 | 1,963,280 |
| 3024141 | Cephalothin [Susceptibility] | LOINC | TRUE |  | 0.894 | 51,760 |
| 3007374 | Cefoperazone [Susceptibility] | LOINC | TRUE |  | 0.893 | 10,670 |
| 3006713 | Cefprozil [Susceptibility] | LOINC | TRUE |  | 0.893 | 6,060 |
| 1988957 | Cefteram [Susceptibility] | LOINC | TRUE |  | 0.892 | 0 |
| 3013830 | Methadone [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.892 | 770,660 |
| 3015208 | Opiates [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.892 | 25,430,930 |
| 3016143 | Cefixime [Susceptibility] | LOINC | TRUE |  | 0.892 | 52,640 |
| 3022174 | Leukocytes [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.890 | 11,507,800 |
| 3023599 | MCV [Entitic mean volume] in Red Blood Cells by Automated count | LOINC | TRUE | fL | 0.889 | 221,833,740 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3009252 | Propoxyphene [Presence] in Stool | LOINC | TRUE |  | 0.888 | 2,110 |
| 646573 | Propoxyphene [Measurement] in Urine | LOINC | FALSE |  | 0.888 | 0 |
| 3028707 | Methadone [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.887 | 6,580,830 |
| 3000905 | Leukocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.887 | 213,920,280 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3035941 | MCH [Entitic mass] | LOINC | TRUE | pg | 0.886 | 347,881,280 |
| 3052191 | Erythrocytes [#/volume] in Cord blood | LOINC | TRUE | 10*15/L | 0.886 | 0 |
| 3003282 | Leukocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.885 | 5,093,210 |
| 3019121 | Opiates [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.885 | 0 |
| 3023562 | Opiates [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.883 | 1,023,680 |
| 3020650 | Glucose [Presence] in Urine | LOINC | TRUE |  | 0.882 | 38,093,470 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.881 | 2,670 |
| 3012479 | Opiates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.881 | 62,320 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 3020416 | Erythrocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*12/L | 0.879 | 220,404,730 |
| 3026895 | Opiates [Presence] in Stool | LOINC | TRUE |  | 0.879 | 0 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.878 | 267,765,170 |
| 3036541 | Propoxyphene + Norpropoxyphene [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.878 | 4,390 |
| 3027641 | Methadone [Presence] in Stool | LOINC | TRUE |  | 0.876 | 0 |
| 3034832 | Methadone [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.876 | 114,070 |
| 3027017 | Erythrocytes [#/volume] in Blood by Manual count | LOINC | TRUE | 10*12/L | 0.875 | 83,150 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.875 | 13,290 |
| 3037377 | Propoxyphene + Norpropoxyphene [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.874 | 0 |
| 3002582 | Erythrocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.873 | 2,559,630 |
| 3001657 | Leukocytes [#/volume] corrected for nucleated erythrocytes in Blood | LOINC | TRUE | 10*9/L | 0.873 | 1,860,570 |
| 3003453 | Glucose [Presence] in Urine by Test strip --30 minutes post dose glucose | LOINC | TRUE |  | 0.873 | 414,910 |
| 3004191 | Cefonicid [Susceptibility] | LOINC | TRUE |  | 0.873 | 0 |
| 3024729 | Cephapirin [Susceptibility] | LOINC | TRUE |  | 0.873 | 0 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.873 | 4,910 |
| 3019493 | Glucose [Presence] in Urine by Test strip --1 hour post dose glucose | LOINC | TRUE |  | 0.871 | 8,430 |
| 3044947 | aPTT.lupus sensitive in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.870 | 11,420 |
| 647067 | Opiates [Measurement] in Urine | LOINC | FALSE |  | 0.869 | 0 |
| 3015792 | Cefadroxil [Susceptibility] | LOINC | TRUE |  | 0.868 | 0 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.868 | 237,200 |
| 3018095 | Leukocytes [#/volume] in Urine | LOINC | TRUE | 10*6/L | 0.868 | 1,687,850 |
| 648045 | Methadone [Measurement] in Urine | LOINC | FALSE |  | 0.867 | 0 |
| 3015486 | Cefaclor [Susceptibility] | LOINC | TRUE |  | 0.867 | 0 |
| 3005589 | Glucose [Presence] in Urine by Test strip --1.5 hours post dose glucose | LOINC | TRUE |  | 0.865 | 0 |
| 3046816 | Methadone [Presence] in Meconium | LOINC | TRUE |  | 0.865 | 8,470 |
| 3001490 | Nucleated erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.864 | 33,315,770 |
| 3032393 | Leukocytes [#/volume] in Blood by Estimate | LOINC | TRUE | 10*9/L | 0.862 | 5,921,990 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3034662 | Methadone+Metabolite [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.860 | 7,670 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3001858 | Opiates [Presence] in Meconium | LOINC | TRUE |  | 0.859 | 5,960 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 4091300 | Dexamethasone suppression test | SNOMED | TRUE |  | 0.858 | 1,510 |
| 3047146 | Leukocytes [#/volume] in Blood from Blood product unit | LOINC | TRUE | 10*9/L | 0.857 | 2,900 |
| 4232336 | Drug of abuse screen | SNOMED | TRUE |  | 0.857 | 0 |
| 3003338 | MCHC [Entitic Mass/volume] in Red Blood Cells | LOINC | TRUE | g/L | 0.855 | 412,003,450 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.853 | 295,160 |
| 4066034 | Peak expiratory pressure | SNOMED | TRUE |  | 0.852 | 0 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.852 | 622,250 |
| 3001272 | Opiates [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.852 | 0 |
| 3044009 | aPTT.lupus sensitive (LA screen) | LOINC | TRUE | s | 0.849 | 285,390 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.849 | 0 |
| 1092301 | Erythrocytes [#/volume] in Urine sediment | LOINC | TRUE | 10*12/L | 0.848 | 0 |
| 4208965 | Expected peak expiratory flow rate | SNOMED | TRUE |  | 0.848 | 644,840 |
| 3014814 | Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.848 | 252,300 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.847 | 0 |
| 3040005 | Erythroid cells [#/volume] in Blood or Marrow | LOINC | TRUE | 10*9/L | 0.847 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3019174 | dRVVT (LA screen) | LOINC | TRUE | s | 0.844 | 330,650 |
| 3038606 | aPTT.lupus insensitive in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.843 | 0 |
| 3017427 | Lupus anticoagulant neutralization dilute phospholipid [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.841 | 16,880 |
| 36031617 | aPTT.lupus sensitive.factor substitution in Platelet poor plasma by Coagulation assay --1H post incubation with 1:1 normal plasma | LOINC | TRUE | s | 0.841 | 0 |
| 3027475 | Erythrocytes [#/volume] in Cerebral spinal fluid | LOINC | TRUE | 10*9/L | 0.840 | 91,870 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.839 | 11,134,140 |
| 36032410 | aPTT.lupus sensitive.factor substitution in Platelet poor plasma by Coagulation assay --2H post incubation with 1:1 normal plasma | LOINC | TRUE | s | 0.838 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.838 | 0 |
| 36660697 | Celiac disease serology panel - Serum | LOINC | TRUE |  | 0.838 | 0 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.835 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.834 | 0 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.833 | 0 |
| 3051341 | MCH [Entitic mass] in Cord blood | LOINC | TRUE | pg | 0.831 | 11,720 |
| 4090330 | Single peak expiratory flow rate | SNOMED | TRUE |  | 0.830 | 0 |
| 3038697 | Lupus anticoagulant neutralization platelet [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.826 | 2,790 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.824 | 0 |
| 46235122 | aPTT.lupus sensitive with 1:1 PNP actual/Normal (normalized LA mix) | LOINC | TRUE | % | 0.822 | 2,050 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.821 | 5,911,060 |
| 4090327 | Maximum expiratory flow rate | SNOMED | TRUE |  | 0.821 | 0 |
| 3027184 | Lupus anticoagulant [Interpretation] in Platelet poor plasma | LOINC | TRUE |  | 0.818 | 113,720 |
| 46235123 | aPTT.lupus sensitive with 1:1 PNP (LA mix) | LOINC | TRUE | s | 0.818 | 90,980 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.818 | 18,125,380 |
| 46235692 | aPTT.lupus sensitive/aPTT.lupus sensitive W excess phospholipid (screen to confirm ratio) | LOINC | TRUE | 1 | 0.816 | 14,260 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.815 | 0 |
| 3012030 | MCH [Entitic mass] by Automated count | LOINC | TRUE | pg | 0.814 | 223,843,360 |
| 4193576 | Peak expiratory flow rate after bronchodilation | SNOMED | TRUE |  | 0.814 | 163,440 |
| 44509509 | Measurement of peak expiratory flow rate | OPCS4 | TRUE |  | 0.814 | 0 |
| 1091801 | Beta-Amyloid 1-42 and 1-40 panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.811 | 0 |
| 3048518 | aPTT.lupus sensitive actual/normal (normalized LA screen) | LOINC | TRUE |  | 0.811 | 9,210 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.810 | 39,847,170 |
| 1616462 | Apolipoprotein E and beta amyloid Alzheimer's risk panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.810 | 0 |
| 40762531 | MCH [Entitic substance] | LOINC | TRUE | fmol | 0.810 | 71,840 |
| 4090967 | Low dose dexamethasone suppression test | SNOMED | TRUE |  | 0.810 | 0 |
| 3039363 | dRVVT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.810 | 0 |
| 4294876 | Peak expiratory flow rate post steroids | SNOMED | TRUE |  | 0.809 | 0 |
| 2212149 | Dexamethasone suppression panel, 48 hour This panel must include the following: Free cortisol, urine (82530 x 2) Cortisol (82533 x 2) Volume measurement for timed collection (81050 x 2) | CPT4 | TRUE |  | 0.807 | 6,940 |
| 43533752 | Methadone [Presence] in Hair | LOINC | TRUE |  | 0.806 | 0 |
| 36659857 | Dementia autoimmune Ab panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.805 | 0 |
| 1002269 | aPTT.lupus sensitive in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | s | 0.805 | 61,100 |
| 46235799 | aPTT.lupus sensitive W excess phospholipid (LA confirm) | LOINC | TRUE | s | 0.805 | 10,040 |
| 1002376 | aPTT.lupus sensitive.excess phospholipid actual/normal in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | % | 0.803 | 0 |
| 40762530 | MCHC [Entitic Moles/volume] in Red Blood Cells | LOINC | TRUE | mmol/L | 0.803 | 0 |
| 1002056 | dRVVT in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | s | 0.803 | 0 |
| 3017355 | Methadone [Presence] in Gastric fluid | LOINC | TRUE |  | 0.802 | 0 |
| 4193585 | Peak expiratory flow rate before bronchodilation | SNOMED | TRUE |  | 0.800 | 646,890 |
| 4091301 | High dose dexamethasone suppression test | SNOMED | TRUE |  | 0.800 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.800 | 2,371,690 |
| 44810401 | Lupus anticoagulant positive | SNOMED | TRUE |  | 0.794 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.792 | 1,136,100 |
| 1616395 | dRVVT/dRVVT.excess phospholipid [Ratio] normalized in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.792 | 0 |
| 3027112 | dRVVT actual/normal [Presence] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.792 | 20,130 |
| 3051314 | MCHC [Entitic Mass/volume] in Red Blood Cells from Cord blood | LOINC | TRUE | g/L | 0.790 | 1,350 |
| 46235801 | aPTT.lupus sensitive W excess phospholipid actual/Normal (normalized LA confirm) | LOINC | TRUE | % | 0.790 | 14,200 |
| 3051950 | MCV [Entitic mean volume] in Cord blood | LOINC | TRUE | fL | 0.790 | 5,060 |
| 1002253 | dRVVT factor substitution in Platelet poor plasma by Coagulation assay --immediately after 1:1 addition of normal plasma and heparin neutralization | LOINC | TRUE | s | 0.789 | 0 |
| 3049858 | Reticulocyte mean volume [Entitic volume] in Reticulocytes | LOINC | TRUE | fL | 0.788 | 17,080 |
| 3039385 | Mean sphered cell volume [Entitic volume] in Red Blood Cells | LOINC | TRUE | fL | 0.788 | 0 |
| 4238668 | Drug of abuse, qualitative screen | SNOMED | TRUE |  | 0.788 | 0 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.788 | 0 |
| 3046526 | FEV1 --5 minutes post exercise | LOINC | TRUE |  | 0.787 | 0 |
| 1091832 | Egg Comprehensive IgE Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.786 | 0 |
| 36659953 | Connective tissue autoimmune IgG panel - Serum or Plasma | LOINC | TRUE |  | 0.785 | 0 |
| 42529420 | Cytokines panel - Serum or Plasma | LOINC | TRUE |  | 0.785 | 0 |
| 3044378 | FEV1 --10 minutes post exercise | LOINC | TRUE |  | 0.785 | 0 |
| 3019794 | Maximum expiratory gas flow Respiratory system airway by Peak flow meter --post therapy | LOINC | TRUE |  | 0.783 | 0 |
| 1260014 | Dementia evaluation panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.781 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 1617702 | Prion disease biomarker panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.780 | 0 |
| 37169101 | Erythrocytes MCV (mean corpuscular volume) in blood | SNOMED | TRUE |  | 0.779 | 0 |
| 1001898 | Pseudomonas aeruginosa DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.778 | 2,360 |
| 3051872 | Methadone [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.777 | 0 |
| 3046362 | FEV1 --15 minutes post exercise | LOINC | TRUE |  | 0.777 | 0 |
| 40765004 | MCH [Entitic mass] in Fetus by Automated count | LOINC | TRUE | pg | 0.776 | 0 |
| 46235125 | dRVVT with 1:1 PNP actual/normal (normalized LA mix) | LOINC | TRUE | % | 0.775 | 0 |
| 46235717 | Delta dRVVT [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.775 | 0 |
| 3004588 | Protein electrophoresis panel - Serum or Plasma | LOINC | TRUE |  | 0.774 | 76,920 |
| 4294875 | Peak expiratory flow rate pre steroids | SNOMED | TRUE |  | 0.773 | 0 |
| 36304429 | Pseudomonas aeruginosa sodA gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.770 | 0 |
| 4268621 | Lupus anticoagulant assay | SNOMED | TRUE |  | 0.769 | 62,750 |
| 40760947 | dRVVT W excess phospholipid (LA confirm) | LOINC | TRUE | s | 0.769 | 57,620 |
| 1259791 | Lupus anticoagulant aPTT screening panel - Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.769 | 0 |
| 36303490 | Coccidioides immitis IgG and IgM panel - Serum or Plasma | LOINC | TRUE |  | 0.769 | 0 |
| 36660198 | dRVVT/dRVVT.excess phospholipid [Ratio] in Platelet poor plasma by Coagulation assay --post DOAC neutralization | LOINC | TRUE | 1 | 0.768 | 0 |
| 37393851 | MCV - Mean corpuscular volume | SNOMED | TRUE |  | 0.768 | 10,899,750 |
| 36203227 | Pseudomonas aeruginosa DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.768 | 9,390 |
| 36660136 | Multiplex allergen panel - Serum or Plasma | LOINC | TRUE |  | 0.768 | 0 |
| 3009744 | MCHC [Entitic Mass/volume] in Red Blood Cells by Automated count | LOINC | TRUE | g/L | 0.767 | 210,549,670 |
| 1259859 | Cat epithelium IgE panel - Serum or Plasma | LOINC | TRUE |  | 0.767 | 0 |
| 40765003 | MCV [Entitic mean volume] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | fL | 0.766 | 4,570 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.766 | 3,119,440 |
| 46235126 | dRVVT with 1:1 PNP (LA mix) | LOINC | TRUE | s | 0.765 | 30,550 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.761 | 59,584,140 |
| 1617654 | dRVVT/dRVVT.excess phospholipid [Ratio] normalized in Platelet poor plasma by Coagulation assay --post DOAC neutralization | LOINC | TRUE | 1 | 0.761 | 0 |
| 37208932 | Kt/V (clearance multiplied by time divided by volume) for haemodialysis | SNOMED | TRUE |  | 0.760 | 0 |
| 3032493 | dRVVT/dRVVT W excess phospholipid (screen to confirm ratio) | LOINC | TRUE | 1 | 0.760 | 41,660 |
| 3010528 | dRVVT actual/normal (normalized LA screen) | LOINC | TRUE | % | 0.758 | 59,820 |
| 1470037 | Subepithelial autoimmune blistering disease panel - Serum or Plasma | LOINC | TRUE |  | 0.758 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.758 | 225,450 |
| 36659978 | dRVVT in Platelet poor plasma by Coagulation assay --post DOAC neutralization | LOINC | TRUE | s | 0.755 | 0 |
| 1761723 | Pseudomonas aeruginosa [Presence] in Lower respiratory specimen by Organism specific culture | LOINC | TRUE |  | 0.755 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.755 | 989,750 |
| 36031370 | Dermatology autoimmune Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.754 | 0 |
| 4020714 | Drug, confirmation assay | SNOMED | TRUE |  | 0.751 | 1,600,860 |
| 3039189 | Lupus anticoagulant neutralization dilute phospholipid [Time] in Platelet poor plasma | LOINC | TRUE |  | 0.750 | 28,000 |
| 3009299 | Lupus anticoagulant neutralization platelet [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.748 | 58,100 |
| 37208931 | Kt/V (clearance multiplied by time divided by volume) by combined peritoneal dialysate and urine method | SNOMED | TRUE |  | 0.748 | 0 |
| 3027627 | Lupus anticoagulant neutralization high phospholipid [Time] in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.744 | 2,440 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.741 | 684,850 |
| 46235128 | Lupus anticoagulant aPTT and dRVVT screening panel W Reflex | LOINC | TRUE |  | 0.740 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 3021583 | Cardiolipin Ab [Presence] in Serum | LOINC | TRUE |  | 0.734 | 14,030 |
| 3028333 | Cardiolipin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.733 | 13,040 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.732 | 0 |
| 3033295 | Lupus anticoagulant neutralization dilute phospholipid actual/normal in Platelet poor plasma by Coagulation assay | LOINC | TRUE |  | 0.731 | 0 |
| 46235689 | Lupus anticoagulant aPTT, dRVVT and PT screening panel W Reflex | LOINC | TRUE |  | 0.731 | 4,920 |
| 4192943 | Lupus anticoagulant screening test | SNOMED | TRUE |  | 0.728 | 36,880 |
| 40766210 | Pseudomonas aeruginosa.multidrug resistant isolate [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.727 | 0 |
| 40771461 | dRVVT W excess phospholipid actual/normal (normalized LA confirm) | LOINC | TRUE | % | 0.722 | 10,180 |
| 36660602 | Encephalopathy autoimmune Ab panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.721 | 0 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.721 | 2,795,540 |
| 1001800 | dRVVT excess phospholipid in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | s | 0.715 | 0 |
| 3022485 | Pneumocystis jirovecii Ag [Presence] in Blood | LOINC | TRUE |  | 0.712 | 0 |
| 4013017 | Evocative or suppression testing panel | SNOMED | TRUE |  | 0.711 | 0 |
| 1617401 | Alzheimer's disease risk [Score] in Cerebral spinal fluid by calculation | LOINC | TRUE | 1 | 0.711 | 0 |
| 1469537 | Pseudomonas aeruginosa DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.709 | 0 |
| 1989428 | Pseudomonas aeruginosa DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.702 | 0 |
| 36659735 | Pseudomonas aeruginosa DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.702 | 0 |
| 4007168 | Dexamethasone measurement | SNOMED | TRUE |  | 0.696 | 2,320 |
| 44805651 | Cortisol measurement after overnight dexamethasone | SNOMED | TRUE |  | 0.693 | 0 |
| 44790248 | Adrenal suppression test | SNOMED | TRUE |  | 0.690 | 0 |
| 3004268 | Protein electrophoresis panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.685 | 1,280 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 36660665 | Epilepsy autoimmune Ab panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.682 | 0 |
| 36660446 | Movement disorder autoimmune Ab panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.681 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.662 | 57,870 |
| 2213280 | Level I - Surgical pathology, gross examination only | CPT4 | TRUE |  | 0.658 | 5,702,030 |
| 4178439 | Suppression test | SNOMED | TRUE |  | 0.654 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.648 | 0 |
| 4091428 | Hydrocortisone suppression test | SNOMED | TRUE |  | 0.645 | 0 |
| 40758558 | Short blood count panel - Blood | LOINC | TRUE |  | 0.645 | 0 |
| 4089853 | kt/V | SNOMED | TRUE |  | 0.638 | 0 |
| 42529483 | Pathology report intraoperative observation in Specimen Document | LOINC | TRUE |  | 0.637 | 0 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.637 | 247,690 |
| 3026893 | Collection duration of Specimen | LOINC | TRUE | h | 0.633 | 47,710 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.631 | 2,719,960 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.628 | 0 |
| 3007597 | Pathology report gross observation Narrative | LOINC | TRUE |  | 0.626 | 2,926,940 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.621 | 0 |
| 4092506 | kt/V - log ratio | SNOMED | TRUE |  | 0.615 | 0 |
| 2213281 | Level II - Surgical pathology, gross and microscopic examination Appendix, incidental Fallopian tube, sterilization Fingers/toes, amputation, traumatic Foreskin, newborn Hernia sac, any location Hydrocele sac Nerve Skin, plastic repair Sympathetic gang... | CPT4 | TRUE |  | 0.614 | 4,487,300 |
| 3045738 | Collection method - | LOINC | TRUE |  | 0.601 | 0 |
| 3965919 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine, Cystatin C and Urea-based formula (CKiD)/1.73 sq M | LOINC | TRUE | mL/min | 0.581 | 0 |
| 3052678 | Hematocrit [Volume Fraction] of Dialysis fluid by calculation | LOINC | TRUE | % | 0.578 | 0 |
| 4271754 | Measure of dialysis | SNOMED | TRUE |  | 0.576 | 0 |
| 608557 | Kidney Failure Risk Equation (4 Variable) | SNOMED | TRUE |  | 0.574 | 0 |
| 46236952 | Glomerular filtration rate [Volume Rate/Area] in Serum, Plasma or Blood by Creatinine-based formula (MDRD)/1.73 sq M | LOINC | TRUE | mL/min | 0.570 | 185,449,030 |
| 3016750 | Collection duration of Urine | LOINC | TRUE | h | 0.568 | 1,005,460 |
| 3014889 | Observation duration | LOINC | TRUE |  | 0.557 | 0 |
| 3017294 | Collection duration of Stool | LOINC | TRUE | h | 0.533 | 6,960 |
| 4092796 | Test duration | SNOMED | TRUE |  | 0.531 | 0 |
| 3042242 | Collection method - Specimen | LOINC | TRUE |  | 0.528 | 66,180 |
| 3031791 | Collection method - Semen | LOINC | TRUE |  | 0.515 | 19,170 |
| 21491190 | Collection method - DBS | LOINC | TRUE |  | 0.514 | 0 |
| 4092797 | Measurement period | SNOMED | TRUE |  | 0.512 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6077 | (alv)huumeseulonta4a |  |  | 108 | 98 | 100% | name | 100 |  |  | N[41] |  |  |  |  |  | Drugs of abuse screen panel |
| 6078 | (alv)huumeseulonta5b |  |  | 292 | 276 | 100% | name | 100 |  |  | N[118] |  |  |  |  |  | Drugs of abuse screen panel |
| 6079 | -kefaleksiimi |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cephalexin [Susceptibility] |
| 6080 | -kefuroksiimi |  |  | 133 | 75 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cefuroxime [Susceptibility] |
| 6081 | -kt/v,daugirdaksenkaava |  |  | 232 | 74 | 100% | name+values | 0 | [1.08, 1.19, 1.26, 1.31, 1.38, 1.42, 1.45, 1.5, 1.57] |  | N[48] |  |  |  |  |  | Kt/V [Ratio] by Daugirdas formula |
| 6082 | alvhuumott |  |  | 120 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drugs of abuse screen panel |
| 6083 | alzheimerintaudindiag.merkkiaineet |  |  | 121 | 120 | 100% | name | 100 |  |  | N[29] |  |  |  |  |  | Alzheimer disease markers panel - Cerebral spinal fluid |
| 6084 | b-pseudomonasaeruginosa |  |  | 370 | 310 | 100% | name | 100 |  |  | A[11] | NEG 96% |  |  | Blood |  | Pseudomonas aeruginosa [Presence] in Blood |
| 6085 | b-pvk | % | % | 1067 | 687 | 0% | name+unit+values | 0 | [13, 13, 13, 13, 14, 14, 14, 15, 42] | AF[,15] AM[,14] | N[90];H[51] |  | B -Perusverenkuva |  | Blood |  | Erythrocyte distribution width [Ratio] |
| 6086 | b-pvk | e12/l | e12/l | 180 | 133 | 0% | name+unit+values | 0 | [4.35, 4.5, 4.66, 4.75, 4.83, 4.9, 4.99, 5.13, 5.35] |  | H[9] |  | B -Perusverenkuva |  | Blood |  | Erythrocytes [#/volume] in Blood |
| 6087 | b-pvk | e9/l | e9/l | 180 | 133 | 0% | name+unit+values | 0 | [4.6, 5.3, 5.8, 6.2, 6.9, 7.6, 9.4, 210, 278] |  | H[24] |  | B -Perusverenkuva |  | Blood |  | Leukocytes [#/volume] in Blood |
| 6088 | b-pvk | fl | fl | 191 | 142 | 0% | name+unit+values | 0 | [85, 87, 88, 89, 90, 90, 91, 92, 93] |  | L[6];H[8] |  | B -Perusverenkuva |  | Blood |  | MCV [Entitic mean volume] in Red Blood Cells |
| 6089 | b-pvk | g/l | g/l | 371 | 142 | 0% | name+unit+values | 0 | [135, 143, 149, 159, 319, 329, 333, 338, 344] |  | L[14];H[14] |  | B -Perusverenkuva |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 6090 | b-pvk | paketti | paketti | 273 | 120 | 0% | name+unit+values | 0 | [10920, 20520, 30520, 40920, 50820, 60620, 70220, 71120, 81220] |  | N[256] |  | B -Perusverenkuva |  | Blood |  | CBC panel - Blood |
| 6091 | b-pvk | pg | pg | 191 | 142 | 0% | name+unit+values | 0 | [28, 29, 29, 29, 30, 30, 30, 31, 32] |  |  |  | B -Perusverenkuva |  | Blood |  | MCH [Entitic mass] in Red Blood Cells |
| 6092 | b-pvk |  |  | 1119310 | 97290 | 100% | name | 100 |  |  | N[27831];A[22] | POS <1% | B -Perusverenkuva |  | Blood |  | CBC panel - Blood |
| 6093 | b-täydellinenverenkuva(pi) |  |  | 226 | 164 | 100% | name | 100 |  |  | N[226] |  |  |  | Blood |  | CBC W Differential panel - Blood |
| 6094 | deksametasoni-koe,lyhyt |  |  | 283 | 223 | 100% | name | 100 |  |  |  |  |  |  |  |  | Dexamethasone suppression panel |
| 6095 | e-rdw,kokojakauma | % | % | 214 | 121 | 100% | name+unit+values | 0 | [12, 13, 13, 13, 13, 13, 14, 14, 14] |  | N[200];A[14] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 6096 | e-rdw,punasolujenkokojakauma | % | % | 41163 | 6119 | 100% | name+unit+values | 0 | [12, 13, 13, 13, 14, 14, 15, 16, 17] | AF[,15] AM[,14] | N[239];A[12991] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 6097 | e-rdw,punasolujenkokojakauma |  |  | 108 | 42 | 0% | name | 100 |  |  |  |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 6098 | e-rdw-vt | % | % | 264 | 239 | 100% | name+unit+values | 0 | [12, 12.6, 12.9, 13.1, 13.4, 13.8, 14.1, 14.6, 15.3] |  | N[210];H[54] |  | E -Punasolujen kokojakauma, vieritutkimus |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] |
| 6099 | huumeseulonta,virtsa |  |  | 349 | 199 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drugs of abuse screen panel - Urine |
| 6100 | huumeseulonta6 |  |  | 389 | 369 | 100% | name | 100 |  |  |  | NEG 48% |  |  |  |  | Drugs of abuse screen panel |
| 6101 | huumeseulonta6a(9582u-huum6a),alv |  |  | 118 | 99 | 100% | name | 100 |  |  |  | NEG 8% |  |  |  |  | Drugs of abuse screen panel - Urine |
| 6102 | huumeseulonta6pt |  |  | 121 | 113 | 100% | name | 100 |  |  | N[121] |  |  |  |  |  | Drugs of abuse screen panel |
| 6103 | kefuroks |  |  | 108 | 66 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cefuroxime [Susceptibility] |
| 6104 | keliakiaseulonta |  |  | 178 | 172 | 100% | name | 100 |  |  | N[81] |  |  |  |  |  | Celiac disease panel - Serum or Plasma |
| 6105 | kemiallinenseulonta,osavastausgluk |  |  | 318 | 271 | 100% | name | 100 |  |  |  |  |  |  |  |  | Glucose [Presence] in Urine by Test strip |
| 6106 | keräyksenkesto | min | min | 457 | 276 | 92% | name+unit+values | 0 | [406, 446, 468, 485, 505, 524, 545, 580, 621] |  | N[68] |  |  |  |  |  | Collection duration [Time] |
| 6107 | lupusantikoagulantti,aptt,varmistus |  |  | 125 | 98 | 100% | name | 100 |  |  |  | NEG 6% |  |  |  |  | Lupus anticoagulant [Presence] in Plasma by APTT confirm |
| 6108 | lupusantikoagulantti,hus |  |  | 314 | 246 | 100% | name | 100 |  |  |  | POS 26%, NEG 58% |  |  |  |  | Lupus anticoagulant [Presence] in Plasma |
| 6109 | metadoni,kval |  |  | 407 | 151 | 100% | name | 100 |  |  |  | POS 10%, NEG 86% |  |  |  |  | Methadone [Presence] |
| 6110 | p-luakptt | ratio | ratio | 3215 | 2822 | 95% | name+unit+values | 0.16 | [0.97, 1, 1.02, 1.03, 1.05, 1.06, 1.08, 1.12, 1.18] | AF[,1.15] AM[,1.15] MF[,1.15] | N[28];A[313];H[23] |  | P -Lupusantikoagulantti, PTT |  | Plasma |  | aPTT.lupus sensitive [Ratio] in Plasma |
| 6111 | p-luakptt |  |  | 166 | 156 | 5% | name | 100 |  |  | A[15] |  | P -Lupusantikoagulantti, PTT |  | Plasma |  | aPTT.lupus sensitive in Plasma |
| 6112 | p-luakrvv | ratio | ratio | 3187 | 2798 | 95% | name+unit+values | 0.16 | [0.89, 0.92, 0.95, 0.97, 0.98, 1.01, 1.03, 1.07, 1.16] | AF[,1.15] AM[,1.15] MF[,1.15] | N[20];A[232];H[18] |  | P -Lupusantikoagulantti, dRVVT |  | Plasma |  | dRVVT [Ratio] in Plasma |
| 6113 | p-luakrvv |  |  | 166 | 156 | 5% | name | 100 |  |  | A[10] |  | P -Lupusantikoagulantti, dRVVT |  | Plasma |  | dRVVT in Plasma |
| 6114 | p-lupusantikoagulantti |  |  | 303 | 258 | 100% | name | 100 |  |  | N[42] | POS 14%, NEG 67% |  |  | Plasma |  | Lupus anticoagulant [Presence] in Plasma |
| 6115 | p-lupusantikoagulantti,aptt,varm. |  |  | 138 | 118 | 100% | name | 100 |  |  | N[32] |  |  |  | Plasma |  | Lupus anticoagulant APTT confirm in Plasma |
| 6116 | p-lupusantikoagulantti,aptt,varmistus |  |  | 197 | 159 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Lupus anticoagulant APTT confirm in Plasma |
| 6117 | p-lupusantikoagulantti,drvv,varmistus |  |  | 197 | 159 | 100% | name | 100 |  |  |  |  |  |  | Plasma |  | Lupus anticoagulant dRVVT confirm in Plasma |
| 6118 | p-lupusantikoagulantti,drvvt,varm. |  |  | 143 | 123 | 100% | name | 100 |  |  | N[36] |  |  |  | Plasma |  | Lupus anticoagulant dRVVT confirm in Plasma |
| 6119 | p-lupusantikoagulantti. |  |  | 125 | 106 | 100% | name | 100 |  |  |  | POS 11%, NEG 67% |  |  | Plasma |  | Lupus anticoagulant [Presence] in Plasma |
| 6120 | pef-kotiseuranta |  |  | 216 | 194 | 100% | name | 100 |  |  |  |  |  |  |  |  | Peak expiratory flow |
| 6121 | perusverenkuvatth |  |  | 149 | 130 | 100% | name | 100 |  |  | N[63] |  |  |  |  |  | CBC panel - Blood |
| 6122 | pt-deksametasonikoe,lyhyt |  |  | 192 | 150 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Dexamethasone suppression panel |
| 6123 | pt-pef-ras |  |  | 105 | 103 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Peak expiratory flow --post exercise |
| 6124 | punasolujenjakaumaleveys(rdw) | % | % | 185 | 160 | 100% | name+unit+values | 0 | [12, 12, 12, 13, 13, 13, 13, 13, 14] |  | N[172];H[13] |  |  |  |  |  | Erythrocyte distribution width [Ratio] |
| 6125 | punasolujenkokojakauma,cv | % | % | 260 | 135 | 100% | name+unit+values | 0 | [12.5, 13, 13.5, 14.1, 15.2, 16.1, 16.7, 17.2, 17.9] |  |  |  |  |  |  |  | Erythrocyte distribution width [Ratio] |
| 6126 | punasolujenkokojaukauma | % | % | 109 | 108 | 100% | name+unit+values | 0 | [12, 12, 13, 13, 13, 13, 13, 14, 14] | AF[,15] AM[,14] | N[96];H[13] |  |  |  |  |  | Erythrocyte distribution width [Ratio] |
| 6127 | punasolut,kokojakauma | % | % | 170 | 145 | 100% | name+unit+values | 0 | [13, 13, 13, 13, 14, 14, 14, 14, 15] | AF[,15] AM[,14] | N[105];H[65] |  |  |  |  |  | Erythrocyte distribution width [Ratio] |
| 6128 | rdw | % | % | 6278 | 2826 | 98% | name+unit+values | 0 | [12, 13, 13, 13, 13, 13, 14, 14, 15] | AF[,14] | N[5750] |  |  | Punasolujen kokojakauma |  |  | Erythrocyte distribution width [Ratio] |
| 6129 | rdw |  |  | 119 | 98 | 2% | name+values | 10.92 | [13, 13, 13, 13, 13, 13, 14, 14, 14] |  | N[107] |  |  | Punasolujen kokojakauma |  |  | Erythrocyte distribution width [Ratio] |
| 6130 | suppealeikkausnäyte,kudosnos |  |  | 201 | 144 | 100% | name | 100 |  |  | A[38] |  |  |  |  |  | Surgical pathology study |
| 6131 | työpaikanhuumeseulontajavarmistus,4yhdistettä |  |  | 471 | 395 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drugs of abuse screen and confirmation panel |
| 6132 | työpaikanhuumeseulontajavarmistus,7yhdistettä |  |  | 330 | 267 | 100% | name | 100 |  |  | N[268] |  |  |  |  |  | Drugs of abuse screen and confirmation panel |
| 6133 | työpaikanhuumetutkimus4a |  |  | 141 | 135 | 100% | name | 100 |  |  |  |  |  |  |  |  | Drugs of abuse screen panel |
| 6134 | u-dxpro-o |  |  | 128 | 107 | 100% | name | 100 |  |  |  |  | U -Dekstropropoksifeeni, seulonta (kval) |  | Urine | Qualitative test (also semi-quantitative) | Propoxyphene [Presence] in Urine |
| 6135 | u-huumeseulonta |  |  | 304 | 199 | 100% | name | 100 |  |  | N[32] |  |  |  | Urine |  | Drugs of abuse screen panel - Urine |
| 6136 | u-huumeseulonta(kval) |  |  | 212 | 202 | 100% | name | 100 |  |  | N[212] | NEG 37% |  |  | Urine |  | Drugs of abuse screen panel - Urine |
| 6137 | u-kemiallinenseulonta,otsikko,osatutk |  |  | 188 | 105 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 6138 | u-kemiallinenseulontatyks |  |  | 123 | 105 | 100% | name | 100 |  |  | N[123] |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 6139 | u-kemiallinenseulontatykslab |  |  | 151 | 131 | 100% | name | 100 |  |  | N[151] |  |  |  | Urine |  | Urinalysis macro (dipstick) panel - Urine |
| 6140 | u-metad-o | estimate | estimate | 156 | 104 | 0% | name+unit | 100 |  |  |  |  | U -Metadoni, seulonta (kval); U -Metadoni (kval) |  | Urine | Qualitative test (also semi-quantitative) | Methadone [Presence] in Urine |
| 6141 | u-metad-o |  |  | 32513 | 10853 | 100% | name | 100 |  |  | N[5386];A[532] | POS 6%, NEG 91% | U -Metadoni, seulonta (kval); U -Metadoni (kval) |  | Urine | Qualitative test (also semi-quantitative) | Methadone [Presence] in Urine |
| 6142 | u-metadoni,seulonta |  |  | 148 | 79 | 100% | name | 100 |  |  |  | NEG 89% |  |  | Urine |  | Methadone [Presence] in Urine |
| 6143 | u-opiaa-o | estimate | estimate | 206 | 140 | 0% | name+unit | 100 |  |  |  |  | U -Opiaatit, seulonta (kval); U -Opiaatit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Opiates [Presence] in Urine |
| 6144 | u-opiaa-o |  |  | 55113 | 26154 | 100% | name | 100 |  |  | N[7550];A[319] | POS 2%, NEG 95% | U -Opiaatit, seulonta (kval); U -Opiaatit (kval) |  | Urine | Qualitative test (also semi-quantitative) | Opiates [Presence] in Urine |
| 6145 | u-työpaikanhuumeseul6sisalv |  |  | 121 | 115 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Drugs of abuse screen panel - Urine |

