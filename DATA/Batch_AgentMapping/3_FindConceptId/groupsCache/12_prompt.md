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
Here is group 12.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3021513 | Carbon dioxide [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 278,560 |
| 3038071 | Oxygen [Partial pressure] in Mixed venous blood | LOINC | TRUE | mm[Hg] | 1.000 | 416,130 |
| 3023081 | Carboxyhemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 1,158,940 |
| 3034030 | Carboxyhemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 1.000 | 11,410 |
| 3031282 | Methemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 1.000 | 2,840 |
| 1761323 | Chloride [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 1.000 | 545,330 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 1.000 | 156,950 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 11,072,790 |
| 3004410 | Hemoglobin A1c/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 107,300,520 |
| 3019284 | Hepatitis B virus surface Ag [Presence] in Serum | LOINC | TRUE |  | 1.000 | 13,563,770 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3007930 | Methemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 1.000 | 785,300 |
| 3018465 | Oxygen saturation in Mixed venous blood | LOINC | TRUE |  | 1.000 | 2,218,670 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 1.000 | 52,179,580 |
| 3021901 | Oxygen saturation in Capillary blood | LOINC | TRUE |  | 1.000 | 682,180 |
| 3024928 | Oxygen saturation in Venous blood | LOINC | TRUE |  | 1.000 | 3,100,570 |
| 3012388 | pH of Mixed venous blood | LOINC | TRUE | [pH] | 1.000 | 409,190 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 993,040 |
| 3019800 | Troponin T.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,507,330 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 1.000 | 282,360 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 3021337 | Troponin I.cardiac [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.957 | 16,525,740 |
| 3017797 | Hepatitis B virus surface Ab [Presence] in Serum | LOINC | TRUE |  | 0.952 | 2,521,900 |
| 3022023 | Deoxyhemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 0.949 | 0 |
| 3048529 | Troponin T.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.948 | 11,465,700 |
| 3005446 | Hemoglobin A1/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.948 | 124,890 |
| 3028653 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.946 | 4,826,990 |
| 3025412 | Methemoglobin/Hemoglobin.total in Red Blood Cells | LOINC | TRUE | % | 0.945 | 0 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.939 | 45,060 |
| 3006217 | Methemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.936 | 4,375,210 |
| 40769783 | Troponin T.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.933 | 1,516,890 |
| 3023001 | Base excess in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.929 | 275,340 |
| 3024317 | Carboxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.929 | 4,530 |
| 3013637 | Mi-2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.928 | 15,100 |
| 3024889 | Methemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.928 | 331,590 |
| 1469858 | Troponin T.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3019510 | Hepatitis B virus surface Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.922 | 5,099,370 |
| 3021447 | Carbon dioxide [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.921 | 1,584,440 |
| 3965306 | Troponin T.cardiac [Mass/volume] in 6 hour Serum or Plasma | LOINC | TRUE | ng/L | 0.921 | 0 |
| 1092194 | Hemoglobin [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.919 | 0 |
| 3019572 | Troponin T.cardiac [Mass/volume] in Venous blood | LOINC | TRUE | ug/L | 0.918 | 562,590 |
| 3010517 | Carboxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.918 | 328,480 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 46235391 | Hemoglobin [Mass/volume] in Mixed venous blood by Oximetry | LOINC | TRUE | g/L | 0.917 | 0 |
| 3025543 | Methemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.916 | 4,740 |
| 3049865 | Hepatitis B virus surface IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 0 |
| 3016846 | Oxygen content in Mixed venous blood | LOINC | TRUE | mol/L | 0.916 | 55,160 |
| 3033745 | Troponin I.cardiac [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.913 | 38,655,570 |
| 3005673 | Hemoglobin A1c/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.912 | 3,919,530 |
| 3041682 | Base deficit in Mixed venous blood | LOINC | TRUE | mmol/L | 0.911 | 0 |
| 3042397 | Hepatitis B virus surface Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.910 | 24,450 |
| 42869635 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.910 | 0 |
| 3021879 | Hepatitis B virus core Ab [Presence] in Serum | LOINC | TRUE |  | 0.910 | 2,588,590 |
| 1616989 | Carbon dioxide [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.910 | 0 |
| 1091111 | Hemoglobin [Mass/volume] in Mixed venous blood by calculation | LOINC | TRUE | g/L | 0.910 | 0 |
| 3006453 | Hepatitis B virus surface Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 1,970,780 |
| 3035285 | Chloride [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.908 | 4,788,950 |
| 3010329 | Base excess standard in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.908 | 0 |
| 40762499 | Oxygen saturation in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.907 | 430,503,000 |
| 42869640 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE |  | 0.905 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 0.904 | 174,950 |
| 37208994 | Hepatitis B virus surface antigen presence in serum | SNOMED | TRUE |  | 0.904 | 0 |
| 3020428 | Hemoglobin A/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.904 | 765,260 |
| 1616317 | Hemoglobin [Mass/volume] in Capillary blood by Oximetry | LOINC | TRUE | g/L | 0.903 | 0 |
| 1616670 | Carboxyhemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.902 | 0 |
| 649018 | Hemoglobin [Measurement] in Mixed venous blood | LOINC | FALSE |  | 0.901 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 36306105 | Troponin I.cardiac [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | ng/L | 0.900 | 1,614,860 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.899 | 39,235,080 |
| 37208988 | Haemoglobin presence in urine | SNOMED | TRUE |  | 0.898 | 0 |
| 3024354 | Oxygen [Partial pressure] in Venous blood | LOINC | TRUE | mm[Hg] | 0.898 | 3,880,820 |
| 3004563 | Hepatitis B virus surface Ag [Presence] in Serum by Radioimmunoassay (RIA) | LOINC | TRUE |  | 0.898 | 496,700 |
| 1616557 | Methemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.897 | 0 |
| 3007263 | Hemoglobin A1c/Hemoglobin.total in Blood by calculation | LOINC | TRUE | % | 0.896 | 242,730 |
| 1616654 | Oxygen [Partial pressure] in Central venous blood | LOINC | TRUE | mm[Hg] | 0.896 | 0 |
| 42869592 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE |  | 0.896 | 0 |
| 3966498 | Troponin T. cardiac [Mass/volume] in 2 hour 5th generation Serum or Plasma | LOINC | TRUE | ng/L | 0.895 | 0 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 0.894 | 1,136,100 |
| 40771903 | t(9;22)(q34.1;q11)(ABL1,BCR) b3a2 fusion transcript/control transcript (International Scale) in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.891 | 0 |
| 3008051 | Streptococcus pyogenes Ag [Presence] in Specimen | LOINC | TRUE |  | 0.890 | 33,370 |
| 3045115 | Hepatitis B virus core IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.890 | 146,190 |
| 3014536 | Streptococcus agalactiae Ag [Presence] in Throat | LOINC | TRUE |  | 0.890 | 4,300 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3049056 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.888 | 12,020 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 40771902 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript/control transcript (International Scale) in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.887 | 6,700 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.886 | 4,280 |
| 36305056 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood by Pulse oximetry | LOINC | TRUE |  | 0.885 | 0 |
| 40759862 | Mi-2 Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.884 | 0 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.883 | 1,537,530 |
| 42529125 | Mi-2 alpha IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.882 | 0 |
| 3041559 | t(9;22)(q34.1;q11)(ABL1,BCR) b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.882 | 25,960 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 0.881 | 622,250 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 0.880 | 10,283,980 |
| 42869645 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.879 | 0 |
| 40483539 | Capillary oxygen saturation | SNOMED | TRUE |  | 0.879 | 0 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.879 | 754,820 |
| 3039381 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.879 | 25,960 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.878 | 0 |
| 3004097 | Oxygen content in Capillary blood | LOINC | TRUE | mol/L | 0.878 | 29,550 |
| 3011648 | Oxygen content in Venous blood | LOINC | TRUE | mol/L | 0.878 | 1,080,290 |
| 3041541 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Blood or Tissue by FISH | LOINC | TRUE |  | 0.877 | 179,340 |
| 1616438 | pH of Central venous blood | LOINC | TRUE | [pH] | 0.875 | 0 |
| 42869638 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE | % | 0.874 | 0 |
| 3042391 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.874 | 28,840 |
| 46236265 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.872 | 0 |
| 40759063 | Methemoglobin/Hemoglobin.total in Cord blood | LOINC | TRUE | % | 0.871 | 0 |
| 40758277 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.871 | 11,600 |
| 36031325 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.870 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 3029271 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [Log Number Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.869 | 3,090 |
| 40766250 | Carboxyhemoglobin/Hemoglobin.total in Arterial cord blood | LOINC | TRUE | % | 0.869 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.869 | 989,750 |
| 3005872 | Hemoglobin [Presence] in Blood | LOINC | TRUE |  | 0.867 | 143,870 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.867 | 0 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.865 | 2,069,150 |
| 42529124 | Mi-2 beta IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.864 | 0 |
| 37019810 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 3033173 | Hemoglobin [Presence] in Specimen | LOINC | TRUE |  | 0.862 | 153,620 |
| 42869630 | Hemoglobin A1c/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.861 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 3028956 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.860 | 74,400 |
| 3023024 | Carbon dioxide [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.859 | 1,363,370 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3007696 | Carbon dioxide [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.858 | 149,390 |
| 3018121 | Streptococcus pyogenes Ag [Presence] in Serum | LOINC | TRUE |  | 0.858 | 0 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 42869643 | Carboxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Capillary blood | LOINC | TRUE |  | 0.858 | 0 |
| 3020784 | Hemoglobin A2/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.857 | 751,980 |
| 42869636 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Capillary blood | LOINC | TRUE | % | 0.855 | 0 |
| 3029306 | Carbon dioxide [Partial pressure] adjusted to patient's actual temperature in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.854 | 85,140 |
| 43055556 | Base excess.100% oxygenated [Moles/volume] standard in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.854 | 0 |
| 42869601 | Oxygen saturation [Pure mass fraction] in Mixed venous blood | LOINC | TRUE | % | 0.853 | 0 |
| 43055688 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Specimen | LOINC | TRUE |  | 0.853 | 109,370 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.853 | 220,360 |
| 37021472 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.852 | 0 |
| 3028874 | Hemoglobin [Presence] in Body fluid | LOINC | TRUE |  | 0.852 | 0 |
| 3031973 | Hemoglobin A/Hemoglobin.total in Blood by HPLC | LOINC | TRUE | % | 0.851 | 37,940 |
| 40766251 | Carboxyhemoglobin/Hemoglobin.total in Venous cord blood | LOINC | TRUE | % | 0.851 | 0 |
| 3013290 | Carbon dioxide [Partial pressure] in Blood | LOINC | TRUE | mm[Hg] | 0.851 | 14,704,950 |
| 1469723 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ug/L | 0.850 | 0 |
| 1469828 | Troponin I.cardiac [Mass/volume] in Serum, Plasma or Blood by High sensitivity method | LOINC | TRUE | ng/L | 0.850 | 0 |
| 3002719 | Hemoglobin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.849 | 2,338,500 |
| 3002957 | Hemoglobin A3/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.848 | 0 |
| 1616373 | Oxygen saturation in Central venous blood | LOINC | TRUE | % | 0.847 | 0 |
| 40762352 | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol | LOINC | TRUE | % | 0.847 | 2,545,970 |
| 3017333 | Oxygen [Partial pressure] saturation adjusted to 0.5 in Mixed venous blood | LOINC | TRUE | mm[Hg] | 0.846 | 0 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3007339 | Hemoglobin H/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.844 | 0 |
| 3025817 | Bicarbonate [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.844 | 275,350 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.844 | 1,178,870 |
| 3032663 | Fractional oxyhemoglobin in Mixed venous blood | LOINC | TRUE | % | 0.843 | 97,900 |
| 3027946 | Carbon dioxide [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.843 | 30,284,470 |
| 40765129 | Hemoglobin A1c/Hemoglobin.total in Blood by JDS/JSCC protocol | LOINC | TRUE | % | 0.841 | 0 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.841 | 24,690 |
| 3014204 | Oxygen saturation in Venous cord blood | LOINC | TRUE | % | 0.839 | 104,540 |
| 3034037 | Hematocrit [Volume Fraction] of Mixed venous blood by calculation | LOINC | TRUE | % | 0.837 | 2,510 |
| 42869634 | Methemoglobin/Hemoglobin.total [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.837 | 0 |
| 3013502 | Oxygen saturation in Blood | LOINC | TRUE |  | 0.836 | 2,836,020,740 |
| 40483108 | Venous oxygen saturation | SNOMED | TRUE |  | 0.836 | 0 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.835 | 0 |
| 40483579 | Arterial oxygen saturation | SNOMED | TRUE |  | 0.835 | 140,470 |
| 1092148 | Glucose [Mass/volume] in Mixed venous blood | LOINC | TRUE | mg/L | 0.834 | 0 |
| 1617410 | Deoxyhemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.834 | 0 |
| 3031248 | Chloride [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.833 | 534,400 |
| 42869600 | Oxygen saturation [Pure mass fraction] in Venous blood | LOINC | TRUE | % | 0.833 | 32,190 |
| 1616922 | Base excess in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.832 | 0 |
| 42869606 | Oxygen saturation [Pure mass fraction] in Capillary blood | LOINC | TRUE | % | 0.831 | 1,070 |
| 3018572 | Chloride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.831 | 6,720,790 |
| 36303431 | Mi-2 beta Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.831 | 8,030 |
| 3039964 | Chloride [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.829 | 78,560 |
| 3002949 | Streptococcus pyogenes Ag [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.829 | 0 |
| 36304323 | Mi-2 alpha Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U]/L | 0.829 | 8,030 |
| 21490848 | Carbon dioxide [Partial pressure] in Pulmonary artery | LOINC | TRUE |  | 0.828 | 0 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.828 | 3,361,380 |
| 3026677 | Oxygen [Partial pressure] in Venous cord blood | LOINC | TRUE | mm[Hg] | 0.827 | 117,690 |
| 3006278 | Deoxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.826 | 81,480 |
| 3038101 | Streptococcus agalactiae Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.823 | 1,560 |
| 647101 | Mi-2 Ab [Measurement] in Serum | LOINC | FALSE |  | 0.822 | 0 |
| 42868638 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.818 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.817 | 3,119,440 |
| 3028626 | Oxygen [Partial pressure] in Capillary blood | LOINC | TRUE | mm[Hg] | 0.816 | 682,270 |
| 42868635 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.814 | 0 |
| 1092020 | Mi-2 Ab [Units/volume] in Serum Qualitative | LOINC | TRUE |  | 0.814 | 0 |
| 42869607 | Oxygen saturation [Pure mass fraction] in Arterial blood | LOINC | TRUE | % | 0.813 | 417,580 |
| 1175837 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.812 | 0 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.811 | 2,371,690 |
| 40766734 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.809 | 354,370 |
| 40484911 | Mixed venous oxygen saturation | SNOMED | TRUE |  | 0.809 | 0 |
| 3041392 | Hydrogen ion [Moles/volume] in Mixed venous blood | LOINC | TRUE | nmol/L | 0.808 | 0 |
| 3031579 | Sodium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.808 | 229,070 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 1,518,890 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.807 | 0 |
| 3014295 | Oxygen saturation in Arterial cord blood | LOINC | TRUE | % | 0.807 | 248,660 |
| 3011470 | Myoglobin [Presence] in Urine | LOINC | TRUE |  | 0.806 | 6,480 |
| 3030238 | pH of Mixed venous blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.806 | 84,960 |
| 3006538 | Bicarbonate [Moles/volume] standard in Mixed venous blood | LOINC | TRUE | mmol/L | 0.805 | 0 |
| 1761792 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Throat by NAA with probe detection | LOINC | TRUE |  | 0.805 | 0 |
| 40767502 | Oxygen content in Mixed venous blood by calculation | LOINC | TRUE | % | 0.803 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.802 | 225,450 |
| 3041041 | Hemoglobin [Mass/volume] in Cord blood | LOINC | TRUE | g/L | 0.802 | 2,080 |
| 3031219 | Potassium [Moles/volume] in Mixed venous blood | LOINC | TRUE | mmol/L | 0.801 | 228,640 |
| 4095045 | Capillary oxygen saturation measurement | SNOMED | TRUE |  | 0.801 | 7,127,730 |
| 40766008 | Mi-2 Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.800 | 0 |
| 3022670 | pH of Venous cord blood | LOINC | TRUE | [pH] | 0.799 | 114,270 |
| 3039986 | Oxygen saturation Calculated from oxygen partial pressure in Capillary blood | LOINC | TRUE | % | 0.793 | 544,030 |
| 44786981 | MICA*011 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.792 | 0 |
| 4096222 | Measurement of oxygen dissolved in mixed venous blood | SNOMED | TRUE |  | 0.791 | 0 |
| 44786988 | MICA*002 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.791 | 0 |
| 4160052 | Capillary oxygen content | SNOMED | TRUE |  | 0.790 | 0 |
| 37019535 | Polyclonal plasma cells [#] in Bone marrow by Flow cytometry (FC) | LOINC | TRUE | 1 | 0.786 | 0 |
| 40767503 | Oxygen content in Capillary blood by calculation | LOINC | TRUE | % | 0.784 | 0 |
| 3019230 | Fractional oxyhemoglobin in Venous blood | LOINC | TRUE | % | 0.783 | 855,820 |
| 44806428 | pH of umbilical cord venous blood | SNOMED | TRUE |  | 0.781 | 0 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.780 | 267,200 |
| 3003309 | Hemoglobin A1c/Hemoglobin.total in Blood by Electrophoresis | LOINC | TRUE | % | 0.777 | 22,940 |
| 3002717 | M1 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.775 | 0 |
| 40762508 | Oxygen saturation in Arterial blood by Pulse oximetry --resting | LOINC | TRUE |  | 0.774 | 0 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.773 | 30,240,600 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 72,776,170 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.769 | 2,250 |
| 40762501 | Oxygen saturation in Arterial blood by Pulse oximetry --on room air | LOINC | TRUE |  | 0.769 | 0 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 40761809 | Adulterants panel - Urine | LOINC | TRUE |  | 0.767 | 0 |
| 37020295 | Plasma cells with abnormal marker pattern [#] in Bone marrow by Flow cytometry (FC) | LOINC | TRUE | 1 | 0.766 | 0 |
| 36032094 | Hemoglobin A1c/Hemoglobin.total in DBS | LOINC | TRUE | % | 0.765 | 23,240 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.761 | 682,320 |
| 37020063 | Plasma cells [#] in Bone marrow by Flow cytometry (FC) | LOINC | TRUE | 1 | 0.761 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 3032641 | Amino acids panel - Urine | LOINC | TRUE |  | 0.753 | 0 |
| 3019733 | Toxoplasma gondii [Presence] in Stool | LOINC | TRUE |  | 0.750 | 0 |
| 37019751 | Plasma cells with abnormal marker pattern/Cells counted in Bone marrow by Flow cytometry (FC) | LOINC | TRUE | % | 0.747 | 0 |
| 37021317 | Polyclonal plasma cells/Total plasma cells in Bone marrow by Flow cytometry (FC) | LOINC | TRUE | % | 0.744 | 0 |
| 3008935 | Taenia hydatigena Ag [Presence] in Stool | LOINC | TRUE |  | 0.743 | 0 |
| 1002361 | Polyclonal plasma cells/Cells counted in Bone marrow by Flow cytometry (FC) | LOINC | TRUE | % | 0.742 | 0 |
| 3014875 | Echinococcus sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.741 | 0 |
| 1002183 | Plasma cells monotypic population [Identifier] in Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.738 | 0 |
| 40760138 | Urinalysis dipstick W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.734 | 13,740 |
| 1002254 | Monotypic plasma cells in S phase/cells in Bone marrow by Flow cytometry (FC) | LOINC | TRUE | % | 0.724 | 0 |
| 3025088 | Taenia sp eggs [Presence] in Stool by Probe | LOINC | TRUE |  | 0.724 | 0 |
| 1002351 | Plasma cell DNA content and proliferation panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.722 | 0 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 3050138 | Taenia solium Ag [Presence] in Stool | LOINC | TRUE |  | 0.719 | 0 |
| 4275185 | Presence of ova cysts and parasites - finding | SNOMED | TRUE |  | 0.717 | 0 |
| 3007585 | Taenia sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.716 | 0 |
| 3042694 | Eosinophils [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.715 | 80,410 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 3053230 | Eosinophils [Presence] in Stool by Wright stain | LOINC | TRUE |  | 0.710 | 1,640 |
| 3012301 | Taenia hydatigena Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.708 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.697 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.695 | 192,170 |
| 3043821 | Protein and Glucose panel - Urine by Test strip | LOINC | TRUE |  | 0.684 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.654 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.638 | 19,566,170 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |
| 3053279 | X and Y chromosome [Interpretation] in Blood or Marrow by FISH--post bone marrow transplant | LOINC | TRUE |  | 0.608 | 0 |
| 3046876 | Cell Fractions/Differential [Interpretation] in Blood | LOINC | TRUE |  | 0.602 | 1,381,880 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.600 | 4,080 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.599 | 1,440 |
| 3040037 | Lymphocyte proliferation [Interpretation] in Blood | LOINC | TRUE |  | 0.599 | 1,210 |
| 44816843 | Lymphocyte proliferation [Interpretation] in Blood Narrative | LOINC | TRUE |  | 0.597 | 0 |
| 21493691 | Lymphocyte T-cell and B-cell and Natural killer subsets [Interpretation] in Blood Narrative | LOINC | TRUE |  | 0.594 | 0 |
| 3034112 | Fetal cell screen [Interpretation] in Blood | LOINC | TRUE |  | 0.594 | 13,630 |
| 42742321 | Chimerism (engraftment) analysis, post transplantation specimen (eg, hematopoietic stem cell), includes comparison to previously performed baseline analyses; with cell selection (eg, CD3, CD33), each cell type | CPT4 | TRUE |  | 0.590 | 111,620 |
| 3032453 | Leukemia markers [Interpretation] in Blood Narrative | LOINC | TRUE |  | 0.590 | 33,850 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 430 | -mi-2a |  |  | 874 | 765 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mi-2 alpha Ab [Presence] in Serum |
| 431 | -mi-2b |  |  | 874 | 765 | 100% | name | 100 |  |  | A[12] | NEG 98% |  |  |  |  | Mi-2 beta Ab [Presence] in Serum |
| 432 | -omactgc |  |  | 606 | 360 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel |
| 433 | ab-hb02sat | % | % | 749 | 283 | 99% | name+unit+values | 0 | [90, 93, 95, 96.2, 97.3, 98, 98.9, 99, 99.7] |  | A[424] |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 434 | ab-o2sat | % | % | 270140 | 19523 | 100% | name+unit+values | 0 | [92.2, 94.3, 95.5, 96.4, 97.2, 97.8, 98.5, 99, 99.7] | AF[95,98.5] AM[95,98.5] MF[95,98.5] MM[95,98.5] | N[126066];A[835];L[66530];H[76190] |  |  |  | Arterial blood |  | Oxygen saturation in Arterial blood |
| 435 | b-hb-co. | % | % | 1009 | 238 | 99% | name+unit+values | 0 | [1, 1.4, 1.6, 1.8, 1.9, 2.1, 2.3, 2.5, 2.9] |  | A[74] |  |  |  | Blood |  | Carboxyhemoglobin/Hemoglobin.total in Blood |
| 436 | b-hb-met. | % | % | 1016 | 242 | 99% | name+unit+values | 0 | [0.6, 0.8, 0.9, 1.1, 1.1, 1.2, 1.3, 1.4, 1.6] |  | A[111] |  |  |  | Blood |  | Methemoglobin/Hemoglobin.total in Blood |
| 437 | b-hb-pt | g/l | g/l | 651 | 540 | 80% | name+unit+values | 0 | [100, 115, 122, 129, 134, 139, 144, 149, 155] | AF[117,155] AM[134,167] | N[274];A[228] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 438 | b-hb: | g/l | g/l | 625 | 280 | 100% | name+unit+values | 0 | [92, 100, 109, 115, 120, 125, 132, 139, 148] |  | A[385] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 439 | b-hbp | g/l | g/l | 6698 | 4247 | 100% | name+unit+values | 0 | [122, 129, 133, 136, 140, 143, 147, 151, 158] | AF[117,155] AM[134,167] MF[117,155] | N[928];L[703];H[277] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 440 | b-hbpoc | g/l | g/l | 639 | 342 | 100% | name+unit+values | 0 | [98, 107, 113, 118, 123, 127, 132, 139, 147] |  |  |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 441 | b-kim-fd |  |  | 1600 | 179 | 100% | name | 100 |  |  | N[767] |  |  |  | Blood |  | Chimerism [Interpretation] in Blood |
| 442 | b-kml-qr |  |  | 1947 | 206 | 100% | name | 100 |  |  | N[550] |  |  |  | Blood |  | t(9;22)(q34;q11)(ABL1,BCR) fusion transcript/control transcript in Blood |
| 443 | bm-mm-ift |  |  | 703 | 572 | 100% | name | 100 |  |  | N[247] |  |  |  | Bone marrow |  | Myeloma immunophenotyping [Interpretation] in Bone marrow by Flow cytometry (FC) |
| 444 | cb-hb-hy | g/l | g/l | 1578 | 939 | 100% | name+unit+values | 0.19 | [99, 112, 119, 124, 129, 133, 138, 144, 153] |  | A[649] |  |  |  | Capillary blood |  | Hemoglobin [Mass/volume] in Capillary blood |
| 445 | cb-o2sat | % | % | 655 | 336 | 98% | name+unit+values | 0 | [85, 90, 92, 93, 94, 95, 96, 96, 97] |  |  |  |  |  | Capillary blood |  | Oxygen saturation in Capillary blood |
| 446 | cbhbo2satp | % | % | 1695 | 710 | 100% | name+unit+values | 0 | [78, 83, 86, 88, 90, 91, 93, 94, 95] | AF[95,98] AM[95,98] | A[1359] |  |  |  |  |  | Oxygen saturation in Capillary blood |
| 447 | f-mm-touk |  |  | 6835 | 3676 | 100% | name | 100 |  |  | N[373] | NEG <1% |  |  | Feces |  | Helminth ova and larvae [Presence] in Stool |
| 448 | mb-be | mmol/l | mmol/l | 2349 | 150 | 75% | name+unit+values | 0 | [-4.6, -3.1, -1.9, -0.8, 0.2, 0.7, 1.3, 2.2, 3.6] |  | N[153] |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä |  |  | Base excess in Mixed venous blood |
| 449 | mb-be |  |  | 794 | 78 | 25% | name+values | 12.97 | [-5.1, -3.5, -2.7, -2.2, -1.7, -1.3, -1, -0.7, -0.4] |  |  |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä |  |  | Base excess in Mixed venous blood |
| 450 | mb-cl | mmol/l | mmol/l | 2506 | 51 | 96% | name+unit | 0 |  |  |  |  |  | Kloridi |  | Clearance | Chloride [Moles/volume] in Mixed venous blood |
| 451 | mb-hb | g/l | g/l | 3102 | 268 | 97% | name+unit+values | 0 | [90, 95, 100, 104, 107, 110, 114, 119, 127] |  | N[82];L[510] |  |  | Hemoglobiini; Hemoglobiini, kokonais |  |  | Hemoglobin [Mass/volume] in Mixed venous blood |
| 452 | mb-hb-co | % | % | 594 | 218 | 100% | name+unit+values | 0 | [0.8, 0.9, 1.1, 1.1, 1.2, 1.3, 1.4, 1.6, 1.8] |  | N[551] |  |  | Hemoglobiini, hiilimonoksidi |  |  | Carboxyhemoglobin/Hemoglobin.total in Mixed venous blood |
| 453 | mb-hb-met | % | % | 594 | 218 | 100% | name+unit+values | 0 | [0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.1, 1.3] |  | N[576] |  |  | Methemoglobiini |  |  | Methemoglobin/Hemoglobin.total in Mixed venous blood |
| 454 | mb-hbo2 | % | % | 594 | 218 | 100% | name+unit+values | 0 | [52.5, 58.1, 61.5, 63.4, 65.6, 68, 69.6, 72.2, 75.6] |  | N[472] |  |  | Oksihemoglobiini |  |  | Oxyhemoglobin/Hemoglobin.total in Mixed venous blood |
| 455 | mb-hbo2sat | % | % | 2509 | 51 | 96% | name+unit | 0 |  |  |  |  |  | Happikyllästeisyys (hemoglobiini) |  |  | Oxygen saturation in Mixed venous blood |
| 456 | mb-o2sat | % | % | 620 | 226 | 100% | name+unit+values | 0 | [54, 59.7, 63.1, 65.3, 67.6, 69.8, 71.9, 74.7, 78.1] |  | N[498] |  |  |  |  |  | Oxygen saturation in Mixed venous blood |
| 457 | mb-pco2 | kpa | kpa | 3447 | 316 | 96% | name+unit+values | 0 | [4.7, 5, 5.2, 5.4, 5.6, 5.88, 6.2, 6.5, 6.74] |  | N[268];A[63];L[12];H[310] |  |  | Hiilidioksidiosapaine |  |  | Carbon dioxide [Partial pressure] in Mixed venous blood |
| 458 | mb-ph | ph | ph | 3745 | 426 | 97% | name+unit+values | 0 | [7.29, 7.32, 7.34, 7.36, 7.375, 7.39, 7.402, 7.419, 7.437] |  | N[474] |  |  | Happamuusaste; Esofaguksen ja kardian pH-mittaus; Maha, pH:n pitkäaikaisrekisteröinti |  |  | pH of Mixed venous blood |
| 459 | mb-po2 | kpa | kpa | 3444 | 314 | 96% | name+unit+values | 0 | [4.4, 4.8, 5.3, 6, 9.1, 10.5, 11.5, 12.5, 13.8] |  | A[237];L[591] |  |  | Happiosapaine |  |  | Oxygen [Partial pressure] in Mixed venous blood |
| 460 | mi-2a |  |  | 1482 | 1327 | 100% | name | 100 |  |  | N[26] | POS <1%, NEG 91% |  |  |  |  | Mi-2 alpha Ab [Presence] in Serum |
| 461 | mi-2b |  |  | 1433 | 1286 | 100% | name | 100 |  |  | N[26] | POS 1%, NEG 89% |  |  |  |  | Mi-2 beta Ab [Presence] in Serum |
| 462 | oma-b-hb | g/l | g/l | 614 | 435 | 68% | name+unit+values | 0 | [91, 102, 112, 117, 123, 128, 133, 139, 147] |  |  |  |  |  |  |  | Hemoglobin [Mass/volume] in Blood |
| 463 | oma-crp | mg/l | mg/l | 23782 | 11341 | 63% | name+unit+values | 0 | [6, 8, 11, 16, 22, 30, 42, 61, 96] | AF[8,10] AM[8,10] | N[274];L[380];H[1565] |  |  | C-reaktiivinen proteiini |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 464 | oma-crp |  |  | 13954 | 8690 | 37% | name | 100 |  | AF[8,10] AM[8,10] | N[151];L[1219];H[24] | ABOVE 2%, BELOW 93% |  | C-reaktiivinen proteiini |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 465 | oma-ekg |  |  | 833 | 560 | 100% | name | 98.8 |  |  |  |  |  |  |  |  | 12 lead EKG panel |
| 466 | oma-ghb-a1 | mmol/mol | mmol/mol | 787 | 373 | 42% | name+unit+values | 0 | [50, 55, 59, 63, 66, 69, 74, 79, 87] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 467 | oma-ghb-a1 |  |  | 1087 | 477 | 58% | name+values | 2.85 | [40, 43, 49, 53, 57, 62, 66, 73, 79] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 468 | oma-ghb-a1c | mmol/mol | mmol/mol | 3249 | 1035 | 71% | name+unit+values | 0 | [46, 51, 55, 58, 62, 65, 69, 75, 82] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 469 | oma-ghb-a1c |  |  | 1331 | 516 | 29% | name+values | 1.35 | [39, 43, 46, 50, 53, 56, 60, 65, 71] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 470 | oma-ghba1c | % | % | 1078 | 465 | 40% | name+unit+values | 0 | [6.3, 6.8, 7.2, 7.5, 7.8, 8.1, 8.5, 9, 9.8] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 471 | oma-ghba1c | mmol/mol | mmol/mol | 1077 | 413 | 40% | name+unit+values | 0 | [48, 54, 57, 61, 64, 67, 72, 77, 87] |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 472 | oma-ghba1c |  |  | 546 | 257 | 20% | name | 83.7 |  |  |  |  |  |  |  |  | Hemoglobin A1c/Hemoglobin.total in Blood |
| 473 | oma-hb |  |  | 6322 | 2617 | 100% | name+values | 0.27 | [104, 115, 122, 127, 131, 136, 141, 146, 154] | AF[120,160] AM[130,180] MF[120,160] | N[362];L[193] |  |  | Hemoglobiini; Hemoglobiini, kokonais |  |  | Hemoglobin [Mass/volume] in Blood |
| 474 | oma-hba1c | mmol/mol | mmol/mol | 922 | 353 | 23% | name+unit+values | 0 | [43, 47, 50, 53, 56, 60, 63, 68, 76] |  |  |  |  | Hemoglobiini-A1c |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 475 | oma-hba1c |  |  | 2563 | 904 | 65% | name+values | 8.58 | [43, 49, 53, 57, 61, 65, 68, 75, 83] |  |  | ABOVE <1% |  | Hemoglobiini-A1c |  |  | Hemoglobin A1c/Hemoglobin.total in Blood by IFCC protocol |
| 476 | oma-inr |  |  | 6426 | 361 | 100% | name+values | 2.75 | [1.8, 2, 2.2, 2.3, 2.5, 2.6, 2.7, 2.9, 3.3] |  |  |  |  |  |  |  | INR in Blood by Coagulation assay |
| 477 | oma-inr-pi |  |  | 966 | 86 | 100% | name+values | 2.69 | [1.8, 2, 2.2, 2.3, 2.4, 2.5, 2.7, 2.9, 3.2] |  |  |  |  |  |  |  | INR in Blood by Coagulation assay |
| 478 | oma-p-crp |  | mg/l | 14773 | 6234 | 100% | name+unit+values | 38.72 | [6, 8, 11, 15, 21, 30, 43, 63, 96] |  |  | ABOVE 1%, BELOW 35% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 479 | oma-p-tnt |  |  | 2260 | 1438 | 100% | name+values | 90.27 | [41, 44, 49, 58, 65, 70, 95, 138, 272] |  |  | ABOVE <1%, BELOW 77% |  |  |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 480 | oma-pt-ekg |  |  | 14257 | 5122 | 100% | name+values | 97.36 | [1, 1, 1, 1, 1, 1, 1, 1, 1] |  |  |  |  |  |  |  | 12 lead EKG panel |
| 481 | oma-strag |  |  | 636 | 532 | 100% | name | 100 |  |  |  | POS 9%, NEG 82% |  | -Streptococcus, antigeeni |  |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 482 | oma-tnt |  |  | 584 | 434 | 100% | name+values | 83.22 | [42, 45, 49, 51, 55, 62, 85, 137, 235] |  |  | NEG 9%, BELOW 72% |  | Troponiini T |  |  | Troponin T.cardiac [Mass/volume] in Serum or Plasma |
| 483 | oma-trop-2 |  |  | 1066 | 670 | 99% | name+values | 87.62 | [0.05, 41, 45, 48, 52, 58, 66, 113, 209] |  |  | NEG 2%, BELOW 79% |  |  |  |  | Troponin [Mass/volume] in Serum or Plasma |
| 484 | oma-u-kems |  |  | 761 | 529 | 100% | name | 100 |  |  |  |  |  |  |  |  | Urinalysis macro (dipstick) panel - Urine |
| 485 | oma-u-tutk |  |  | 2419 | 1415 | 100% | name | 100 |  |  |  | POS 3%, NEG 18% |  |  |  |  | Urinalysis panel - Urine |
| 486 | pt-omaekg |  |  | 522 | 375 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | 12 lead EKG panel |
| 487 | s-hbs-ag |  |  | 1216 | 859 | 100% | name | 100 |  |  | N[20] | NEG 96% |  |  | Serum | Antigen | Hepatitis B virus surface Ag [Presence] in Serum |
| 488 | s-mi-2a-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] |  |  |  | Serum | Qualitative test (also semi-quantitative) | Mi-2 alpha Ab [Presence] in Serum |
| 489 | s-mi-2b-o |  |  | 851 | 800 | 100% | name | 100 |  |  | N[423] | NEG 98% |  |  | Serum | Qualitative test (also semi-quantitative) | Mi-2 beta Ab [Presence] in Serum |
| 490 | sms-1mak |  |  | 1192 | 288 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 491 | u-hb-o. |  |  | 24394 | 10983 | 100% | name | 99.96 |  |  | N[6982] | POS 32%, NEG 67% |  |  | Urine |  | Hemoglobin [Presence] in Urine |
| 492 | vb-o2sat | % | % | 40241 | 11951 | 98% | name+unit+values | 0 | [39.5, 52.9, 60.5, 65.9, 70.3, 74.8, 80, 87.4, 94.5] | AF[65,80] AM[65,80] MF[65,80] MM[65,80] | N[12067];A[1488];L[14571];H[11301] |  |  |  | Venous blood |  | Oxygen saturation in Venous blood |
| 493 | vb-o2sat |  |  | 908 | 653 | 2% | name+values | 7.93 | [35.7, 44.1, 51.1, 58.5, 64.9, 71.8, 77.7, 84.1, 91] | AF[65,80] AM[65,80] | N[27];A[61];L[376];H[213] |  |  |  | Venous blood |  | Oxygen saturation in Venous blood |

