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
Here is group 1129.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 10,020 |
| 3036428 | Adenosine deaminase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 1.000 | 19,740 |
| 3034552 | Adenosine deaminase [Enzymatic activity/volume] in Cerebral spinal fluid | LOINC | TRUE | U/L | 1.000 | 12,680 |
| 3052649 | Adenosine deaminase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 9,710 |
| 3006923 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 246,945,240 |
| 3013721 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 244,847,400 |
| 3035995 | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 233,686,740 |
| 3040491 | Angiotensin converting enzyme [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 1.000 | 0 |
| 3013869 | Basophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 164,852,120 |
| 3007220 | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 25,107,120 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 169,163,810 |
| 3026910 | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 38,093,470 |
| 1761868 | Lipid panel - Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3037511 | Lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 184,384,600 |
| 3011948 | Monocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 162,710,420 |
| 3008342 | Neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 1.000 | 142,440,150 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3010415 | cloBAZam [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3023964 | clonazePAM [Presence] in Urine | LOINC | TRUE |  | 1.000 | 57,210 |
| 3017293 | Norclobazam [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 46236949 | Alanine aminotransferase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.975 | 12,980 |
| 3045066 | Thymidine kinase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.970 | 0 |
| 46235781 | Urea [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.968 | 0 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.962 | 7,420 |
| 46235077 | Alkaline phosphatase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.960 | 64,100 |
| 36304617 | Golimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.956 | 0 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.955 | 4,637,190 |
| 36305790 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.954 | 2,400 |
| 3024641 | Urea nitrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.953 | 1,499,880 |
| 3009797 | Basophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.952 | 16,728,500 |
| 36305075 | Vedolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.951 | 2,500 |
| 46235711 | KRAS gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.950 | 0 |
| 3022407 | Monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.948 | 9,813,340 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.944 | 0 |
| 36306063 | Golimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.938 | 0 |
| 36305882 | Vedolizumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.934 | 2,510 |
| 46235106 | Alanine aminotransferase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.933 | 3,050,320 |
| 3034204 | Urea [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.933 | 2,687,660 |
| 3026989 | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.932 | 153,240 |
| 3007218 | cloBAZam [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.932 | 2,350 |
| 3034780 | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.932 | 208,090 |
| 3029790 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.931 | 756,270 |
| 36660394 | Lipid and glucose panel - Serum or Plasma | LOINC | TRUE |  | 0.930 | 0 |
| 3028531 | Enolase.neuron specific [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.930 | 29,420 |
| 3035400 | Alkaline phosphatase.liver [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.930 | 16,160 |
| 3009960 | Adenosine deaminase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.928 | 1,650 |
| 3027368 | Neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.927 | 1,878,280 |
| 36304805 | Adalimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 3032341 | Norclobazam [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.923 | 1,790 |
| 3011985 | Renin [Units/volume] in Plasma | LOINC | TRUE | 10*-3.[iU]/L | 0.922 | 12,690 |
| 3004671 | Alpha galactosidase A [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | umol/h/L | 0.921 | 0 |
| 37021550 | Renin [Units/volume] in Plasma --upright | LOINC | TRUE | 10*-3.[iU]/L | 0.921 | 0 |
| 40758475 | cloBAZam+Norclobazam [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.920 | 0 |
| 3033622 | Lymphocytes/Leukocytes in Specimen by Automated count | LOINC | TRUE | % | 0.920 | 353,140 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.920 | 267,035,210 |
| 3015531 | Creatine kinase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.919 | 0 |
| 3020013 | Alkaline phosphatase.intestinal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.918 | 11,270 |
| 3001110 | Alkaline phosphatase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.918 | 1,880,530 |
| 1259464 | KRAS Somatic mutation analysis in Tumor by Molecular genetics method | LOINC | TRUE |  | 0.918 | 0 |
| 36305389 | Ustekinumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.918 | 2,010 |
| 3038058 | Lymphocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.917 | 5,701,050 |
| 37019676 | Renin [Units/volume] in Plasma --supine | LOINC | TRUE | [iU]/L | 0.915 | 0 |
| 36304052 | Adalimumab Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 0 |
| 3007970 | Alkaline phosphatase.bile [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 0 |
| 3019069 | Monocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.913 | 276,690,310 |
| 3020233 | Acid phosphatase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.913 | 8,620 |
| 40762155 | Lipoprofile panel - Serum or Plasma | LOINC | TRUE |  | 0.913 | 2,660 |
| 3014950 | clonazePAM [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.913 | 2,980 |
| 3052577 | Aspartate aminotransferase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.912 | 0 |
| 40763803 | clonazePAM [Presence] in Specimen | LOINC | TRUE |  | 0.912 | 2,970 |
| 1175553 | Vedolizumab and Vedolizumab Ab panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.912 | 0 |
| 3001467 | Alkaline phosphatase.bone [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.911 | 17,390 |
| 3022096 | Basophils/Leukocytes in Blood | LOINC | TRUE | % | 0.910 | 262,177,290 |
| 3052018 | Alanine aminotransferase.macromolecular [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.908 | 0 |
| 3029213 | Adenosine deaminase [Enzymatic activity/volume] in Pericardial fluid | LOINC | TRUE | U/L | 0.908 | 22,240 |
| 3005755 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by With P-5'-P | LOINC | TRUE | U/L | 0.907 | 5,494,120 |
| 3024574 | Basophils/Leukocytes in Specimen by Manual count | LOINC | TRUE | % | 0.906 | 1,900 |
| 3002214 | Alkaline phosphatase.renal [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.905 | 0 |
| 3008839 | Basophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.904 | 17,330 |
| 40760809 | Lipid panel with direct LDL - Serum or Plasma | LOINC | TRUE |  | 0.904 | 919,580 |
| 3003860 | Alkaline phosphatase.regan [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U | 0.903 | 0 |
| 1617227 | Adalimumab [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.903 | 0 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.902 | 80,500 |
| 1175847 | Vedolizumab [Mass/volume] in Serum or Plasma by LC/MS/MS --trough | LOINC | TRUE | mg/L | 0.902 | 0 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.901 | 282,512,310 |
| 40763376 | Norclobazam [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.901 | 0 |
| 3009651 | clonazePAM [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.900 | 3,720 |
| 3010946 | Lipid 1996 panel - Serum or Plasma | LOINC | TRUE |  | 0.899 | 483,130 |
| 3033252 | Adenosine deaminase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.899 | 7,600 |
| 43534077 | Urea [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.897 | 1,086,630 |
| 3008304 | Triiodothyronine (T3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.897 | 8,360 |
| 3037081 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma by With P-5'-P | LOINC | TRUE | U/L | 0.896 | 5,489,070 |
| 3965878 | Ustekinumab [Mass/volume] in Serum or Plasma by Immunoassay --trough | LOINC | TRUE | mg/L | 0.896 | 0 |
| 40762998 | Norclobazam [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.896 | 0 |
| 3039179 | Angiotensin converting enzyme [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.895 | 0 |
| 3010067 | clonazePAM [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.895 | 1,570 |
| 3039815 | Urea [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.893 | 0 |
| 1175909 | Lipoprotein metabolism panel - Serum or Plasma | LOINC | TRUE |  | 0.893 | 0 |
| 648890 | cloBAZam [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.892 | 0 |
| 3004411 | Monocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.892 | 79,190 |
| 3019056 | Alanine aminotransferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.890 | 20,710 |
| 40760485 | Enolase.neuron specific [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.889 | 16,960 |
| 37161076 | Golimumab mass concentration in serum | SNOMED | TRUE |  | 0.889 | 0 |
| 3003792 | Aspartate aminotransferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.888 | 38,093,470 |
| 3041244 | Adenosine deaminase [Enzymatic activity/volume] in Synovial fluid | LOINC | TRUE | U/L | 0.888 | 0 |
| 3028465 | Gamma glutamyl transferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.888 | 12,653,490 |
| 3009923 | Basophils/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.887 | 8,390 |
| 3023980 | Creatine kinase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.886 | 85,240 |
| 649315 | Aspartate aminotransferase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.886 | 0 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.885 | 7,427,620 |
| 3042781 | Aspartate aminotransferase [Enzymatic activity/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | U/L | 0.885 | 0 |
| 3000784 | Alanine aminotransferase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.884 | 6,111,260 |
| 3026925 | Triiodothyronine (T3) Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.884 | 4,863,590 |
| 645672 | Alanine aminotransferase [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.883 | 0 |
| 3037437 | Adenosine deaminase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.883 | 4,130 |
| 3005124 | Urea [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.882 | 0 |
| 3011136 | Eosinophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.882 | 7,070 |
| 3004338 | Enolase.neuron specific [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.882 | 0 |
| 40763351 | cloBAZam [Moles/volume] in Specimen | LOINC | TRUE | nmol/L | 0.882 | 0 |
| 3013682 | Urea nitrogen [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.881 | 237,270,300 |
| 37156002 | Neurone specific enolase mass concentration in serum | SNOMED | TRUE |  | 0.881 | 0 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.881 | 1,650 |
| 645941 | Urea [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.880 | 0 |
| 3028515 | Gamma glutamyl transferase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.879 | 0 |
| 3019947 | Neutrophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.878 | 108,200 |
| 3027388 | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma by No addition of P-5'-P | LOINC | TRUE | U/L | 0.878 | 3,425,910 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.877 | 280,827,340 |
| 3008080 | Adenosine monophosphate deaminase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.877 | 0 |
| 3020043 | Norcitalopram [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.877 | 0 |
| 42529255 | Triiodothyronine (T3) Free [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.876 | 0 |
| 646157 | clonazePAM [Measurement] in Urine | LOINC | FALSE |  | 0.876 | 0 |
| 1091897 | Risankizumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.875 | 0 |
| 37208555 | Creatine kinase enzyme activity in serum | SNOMED | TRUE |  | 0.874 | 0 |
| 3011185 | Granulocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.874 | 19,828,660 |
| 37208554 | Creatine kinase enzyme activity in plasma | SNOMED | TRUE |  | 0.874 | 0 |
| 3022055 | Basophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.873 | 9,500 |
| 3016970 | Eosinophils/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.872 | 221,780 |
| 3015834 | Enolase.neuron specific [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.872 | 1,530 |
| 43534101 | Urea [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.871 | 0 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.871 | 1,803,510 |
| 3006166 | Beta galactosidase [Enzymatic activity/volume] in Blood | LOINC | TRUE | umol/h/L | 0.870 | 1,660 |
| 3005940 | Basophils/Leukocytes in Bronchial specimen by Manual count | LOINC | TRUE | % | 0.870 | 2,500 |
| 36305398 | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma by No addition of P-5'-P | LOINC | TRUE | U/L | 0.869 | 750,960 |
| 3008994 | Creatine kinase.BB [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.869 | 10,080 |
| 3002521 | Monocytes/Leukocytes in Urine by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 3019402 | Monocytes Abnormal/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.869 | 0 |
| 37166968 | Adalimumab mass concentration in serum | SNOMED | TRUE |  | 0.869 | 0 |
| 3022893 | Aspartate aminotransferase/Alanine aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.868 | 4,675,240 |
| 3013942 | Lymphocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.868 | 11,050 |
| 3016070 | Creatine kinase.MB [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.867 | 42,220 |
| 3002733 | Renin [Enzymatic activity/volume] in Plasma --baseline | LOINC | TRUE | ng/mL/h | 0.867 | 7,830 |
| 3016913 | Creatine kinase.MM [Enzymatic activity/volume] in Serum or Plasma by Electrophoresis | LOINC | TRUE | U/L | 0.866 | 10,080 |
| 3030357 | Immature monocytes/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.866 | 0 |
| 3037310 | Renin [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.866 | 36,120 |
| 3049149 | Renin [Mass/volume] in Plasma --upright | LOINC | TRUE | ng/L | 0.866 | 0 |
| 645787 | Guselkumab [Mass/volume] in Serum or Plasma | LOINC | FALSE |  | 0.866 | 0 |
| 3036335 | Angiotensin converting enzyme [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.865 | 8,170 |
| 3001620 | Renin [Enzymatic activity/volume] in Plasma --supine | LOINC | TRUE | ng/mL/h | 0.865 | 2,660 |
| 3010332 | Basophils/Leukocytes in Sputum by Manual count | LOINC | TRUE | % | 0.864 | 0 |
| 3010307 | Gamma glutamyl transferase/Aspartate aminotransferase [Enzymatic activity ratio] in Serum or Plasma | LOINC | TRUE |  | 0.864 | 0 |
| 3025262 | Renin [Mass/volume] in Plasma --supine | LOINC | TRUE | ng/L | 0.864 | 0 |
| 3005785 | Creatine kinase.MB [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.863 | 8,158,990 |
| 36305036 | Ustekinumab Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.863 | 0 |
| 3011429 | Monocytes/cells in Bone marrow by Manual count | LOINC | TRUE | % | 0.863 | 10,660 |
| 40762948 | cloBAZam [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.862 | 0 |
| 3024848 | Renin [Enzymatic activity/volume] in Plasma --upright | LOINC | TRUE | ng/mL/h | 0.862 | 5,450 |
| 3027828 | Triiodothyronine (T3).reverse [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.862 | 1,580 |
| 3031368 | Variant lymphocytes/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.862 | 287,160 |
| 3008486 | Thyroxine (T4) free [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.860 | 1,747,240 |
| 3003611 | Monocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.859 | 67,380 |
| 3022573 | NRAS gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.858 | 1,120 |
| 40762999 | Norclobazam [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.857 | 0 |
| 3003540 | Lymphocytes/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.856 | 88,370 |
| 3036348 | Alpha galactosidase A [Enzymatic activity/mass] in Leukocytes | LOINC | TRUE | mmol/h/kg | 0.855 | 11,620 |
| 40759029 | Alpha galactosidase A [Enzymatic activity/volume] in DBS | LOINC | TRUE | umol/h/L | 0.854 | 0 |
| 40762694 | cloBAZam [Mass/volume] in Serum or Plasma by Confirmatory method | LOINC | TRUE | ug/L | 0.850 | 0 |
| 3012843 | Norflunitrazepam [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.850 | 0 |
| 3049473 | Enolase.neuron specific [Mass/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | ug/L | 0.850 | 0 |
| 42529254 | Triiodothyronine (T3) [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.849 | 0 |
| 3014316 | Alpha fucosidase [Enzymatic activity/volume] in Blood | LOINC | TRUE | umol/h/L | 0.849 | 0 |
| 3041420 | cloBAZam [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.848 | 0 |
| 3011732 | Aspartate aminotransferase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.848 | 0 |
| 3007808 | Renin [Enzymatic activity/volume] in Plasma | LOINC | TRUE | ng/mL/h | 0.848 | 267,720 |
| 40762116 | Adenosine deaminase [Enzymatic activity/volume] in Peritoneal dialysis fluid | LOINC | TRUE | U/L | 0.848 | 0 |
| 40771878 | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting | LOINC | TRUE | U/L | 0.847 | 0 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.847 | 14,130 |
| 649422 | Adalimumab Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.845 | 0 |
| 3010340 | Triiodothyronine (T3) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.844 | 3,023,810 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.844 | 10,781,090 |
| 42528713 | KRAS gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.842 | 0 |
| 37173180 | Alpha-galactosidase enzyme activity in serum | SNOMED | TRUE |  | 0.841 | 0 |
| 37473971 | Alpha-galactosidase enzyme activity in plasma | SNOMED | FALSE |  | 0.841 | 0 |
| 43055369 | Neutrophils/Leukocytes [Pure number fraction] in Blood by Automated count | LOINC | TRUE |  | 0.840 | 5,500 |
| 3000235 | Alkaline phosphatase.placental [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.839 | 11,240 |
| 37163729 | Vedolizamab mass concentration in serum | SNOMED | TRUE |  | 0.839 | 0 |
| 3026408 | clonazePAM [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.838 | 3,950 |
| 1175645 | Adalimumab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.836 | 2,360 |
| 3027034 | KRAS gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.836 | 3,150 |
| 40762688 | cloBAZam [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.836 | 0 |
| 3041399 | clonazePAM [Presence] in Gastric fluid | LOINC | TRUE |  | 0.836 | 0 |
| 44816943 | Adenosine deaminase [Enzymatic activity/volume] in DBS | LOINC | TRUE | umol/h/L | 0.835 | 0 |
| 647727 | Enolase.neuron specific [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.835 | 0 |
| 36031836 | Tocilizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.835 | 0 |
| 3020844 | Nordiazepam [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.835 | 0 |
| 3035839 | Band form neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.835 | 325,230 |
| 37208636 | Gamma-glutamyl transferase enzyme activity in plasma | SNOMED | TRUE |  | 0.834 | 0 |
| 3003949 | Midazolam [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.833 | 0 |
| 3022979 | Gamma glutamyl cysteine synthetase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.833 | 0 |
| 647113 | Triiodothyronine (T3) Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.832 | 0 |
| 3004327 | Lymphocytes [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.832 | 158,057,640 |
| 3009991 | Angiotensin converting enzyme [Enzymatic activity/volume] in Cerebral spinal fluid | LOINC | TRUE | U/L | 0.831 | 12,630 |
| 3049111 | Enolase.neuron specific [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.831 | 0 |
| 3028895 | Lymphoblasts/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.830 | 1,750 |
| 37208490 | Alanine aminotransferase enzyme activity in plasma | SNOMED | TRUE |  | 0.830 | 0 |
| 40761934 | Triiodothyronine (T3) Free [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ng/L | 0.829 | 1,260 |
| 3016318 | Galactose 1 phosphate uridyl transferase [Enzymatic activity/volume] in Blood | LOINC | TRUE | 10*3.U/kg | 0.829 | 5,860 |
| 37208637 | Gamma-glutamyl transferase enzyme activity in serum | SNOMED | TRUE |  | 0.828 | 0 |
| 3021313 | Alpha galactosidase A [Enzymatic activity/mass] in Fibroblast | LOINC | TRUE | mmol/h/kg | 0.827 | 0 |
| 3000477 | Aspartate aminotransferase [Enzymatic activity/volume] in Cerebral spinal fluid | LOINC | TRUE | U/L | 0.826 | 0 |
| 36303722 | Certolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.825 | 0 |
| 3026365 | Gamma glutamyl transferase [Enzymatic activity/volume] in Semen | LOINC | TRUE | U/L | 0.821 | 0 |
| 36032012 | Gamma glutamyl transferase [Enzymatic activity/volume] in DBS | LOINC | TRUE | U/L | 0.821 | 0 |
| 40762690 | cloBAZam [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.816 | 0 |
| 3965527 | Cardiovascular risk panel - Serum or Plasma | LOINC | TRUE |  | 0.815 | 0 |
| 3042779 | Enolase.neuron specific [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ug/L | 0.815 | 1,850 |
| 40757623 | Alanine aminotransferase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.815 | 0 |
| 3029957 | clonazePAM [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.814 | 0 |
| 3048400 | Enolase.neuron specific [Mass/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | ug/L | 0.813 | 8,770 |
| 3050925 | HRAS gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.813 | 0 |
| 3036485 | Alpha-L-iduronidase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.813 | 0 |
| 40763794 | 7-Aminoclonazepam [Presence] in Urine | LOINC | TRUE |  | 0.813 | 20,550 |
| 3039274 | RS1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.812 | 0 |
| 1175178 | Eculizumab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.809 | 0 |
| 36306064 | KIT gene exon 17 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.807 | 0 |
| 3035178 | RPS6KA3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.805 | 0 |
| 3039156 | BRAF gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.804 | 5,490 |
| 3046505 | Aldolase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.803 | 0 |
| 3035099 | Clorazepate [Presence] in Urine | LOINC | TRUE |  | 0.803 | 0 |
| 3966317 | NAT2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.801 | 0 |
| 3032648 | NR0B1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.800 | 0 |
| 21494290 | RMRP gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.798 | 3,440 |
| 645995 | 7-Aminoclonazepam [Measurement] in Urine | LOINC | FALSE |  | 0.796 | 0 |
| 40758330 | KIT gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.795 | 1,340 |
| 44808563 | 7-aminoclonazepam measurement | SNOMED | TRUE |  | 0.795 | 0 |
| 40763093 | PIK3CA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.795 | 0 |
| 3037989 | GNAS1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.794 | 0 |
| 3015401 | Amylase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.794 | 49,570 |
| 40763795 | 7-Aminoclonazepam [Presence] in Specimen | LOINC | TRUE |  | 0.794 | 2,970 |
| 37165351 | ACE (angiotensin converting enzyme) enzyme activity in serum | SNOMED | TRUE |  | 0.794 | 0 |
| 3965582 | MT-RNR1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.792 | 0 |
| 1091396 | NTRK1 and NTRK2 and NTRK3 targeted gene mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.792 | 0 |
| 40770913 | Hypoglycemics panel - Serum or Plasma | LOINC | TRUE |  | 0.791 | 0 |
| 3034022 | Lactate dehydrogenase panel - Serum or Plasma | LOINC | TRUE |  | 0.790 | 871,840 |
| 40763793 | 7-Aminoclonazepam [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.789 | 0 |
| 40761862 | Gamma glutamyl transferase [Enzymatic activity/time] in 24 hour Urine | LOINC | TRUE | U/(24.h) | 0.788 | 0 |
| 36304516 | KIT gene exon 13 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.785 | 0 |
| 37019495 | Oxysterols panel - Serum or Plasma | LOINC | TRUE |  | 0.782 | 0 |
| 3018180 | Pyruvate kinase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.780 | 0 |
| 3006729 | Transketolase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.777 | 0 |
| 3013614 | 5'-Nucleotidase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.774 | 13,820 |
| 3001740 | Acetylcholinesterase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.772 | 0 |
| 3008966 | Adenylate kinase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.769 | 0 |
| 3052601 | Thymidine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.761 | 0 |
| 44816949 | Thymidine phosphorylase [Enzymatic activity/volume] in DBS | LOINC | TRUE | umol/h/L | 0.755 | 0 |
| 3015624 | Triokinase [Enzymatic activity/volume] in Plasma | LOINC | TRUE | U/L | 0.752 | 0 |
| 3020216 | 7-Aminoclonazepam [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.752 | 155,040 |
| 4285572 | Lymphocyte transformation, spontaneous blastogenesis | SNOMED | TRUE |  | 0.751 | 0 |
| 40763832 | 7-Aminoclonazepam [Presence] in Gastric fluid | LOINC | TRUE |  | 0.750 | 0 |
| 40761465 | 7-Aminoclonazepam/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*6 | 0.739 | 723,500 |
| 4291178 | Lymphocyte blast cell transformation assay | SNOMED | TRUE |  | 0.735 | 0 |
| 40761466 | 7-Aminoclonazepam [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.727 | 129,640 |
| 1092278 | 7-Aminoclonazepam [Mass/volume] in Serum by LC/MS/MS | LOINC | TRUE | ug/L | 0.726 | 0 |
| 46235445 | Prolymphocytes [Presence] in Blood | LOINC | TRUE |  | 0.722 | 0 |
| 40762870 | Lymphoma cells [Presence] in Blood | LOINC | TRUE |  | 0.711 | 0 |
| 1091596 | Variant lymphocytes [Presence] in Blood | LOINC | TRUE |  | 0.707 | 0 |
| 46235383 | Immature lymphocytes [Presence] in Blood | LOINC | TRUE |  | 0.698 | 0 |
| 44787000 | Lymphocytes Immunoblastic [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.693 | 0 |
| 3002113 | Variant lymphocytes [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.687 | 224,070 |
| 4069828 | Lymphocyte transformation, PHA | SNOMED | TRUE |  | 0.683 | 0 |
| 4061319 | Lymphocyte transformation, antigen induced | SNOMED | TRUE |  | 0.676 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5791 | adalimumabi | mg/l | mg/l | 247 | 172 | 86% | name+unit+values | 0 | [4.06, 5.95, 7.34, 8.72, 10.3, 11.6, 12.7, 14.2, 16.1] |  |  |  |  |  |  |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 5792 | alaniiniaminotransferaasi,plasmasta | u/l | u/l | 122 | 63 | 83% | name+unit+values | 0 | [14, 17, 19, 22, 25, 28, 33, 41, 57] | AF[,35] AM[,50] | N[96];A[26] |  |  |  |  |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5793 | alkalinenfosfataasi | u/l | u/l | 7240 | 4832 | 94% | name+unit+values | 0 | [52, 59, 66, 72, 79, 86, 96, 111, 143] | AF[35,105] AM[35,105] | N[5495];A[29];L[62];H[1593] |  |  |  |  |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5794 | alkalinenfosfataasi |  |  | 475 | 252 | 6% | name | 100 |  |  | N[106] |  |  |  |  |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5795 | aminoklonatsepaami |  |  | 107 | 53 | 100% | name | 100 |  |  |  |  |  |  |  |  | 7-Aminoclonazepam |
| 5796 | aspartaattiaminotransferaasi | u/l | u/l | 620 | 442 | 85% | name+unit+values | 0 | [20, 22, 25, 27, 29, 32, 37, 42, 65] | AF[15,35] AM[15,45] | N[466];H[142] |  |  |  |  |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5797 | aspartaattiaminotransferaasi |  |  | 112 | 21 | 15% | name | 100 |  |  | N[11] |  |  |  |  |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5798 | b-agalak |  |  | 107 | 85 | 88% | name | 100 |  |  |  |  |  | Alfa-galaktosidaasi | Blood |  | Alpha galactosidase A [Enzymatic activity/volume] in Blood |
| 5799 | erikoislääkärinkonsultaatio |  |  | 121 | 111 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5800 | f-transfo |  |  | 116 | 91 | 100% | name | 100 |  |  | A[29] | NEG 70% |  | Lymfoblastitransformaatio | Feces |  | Lymphoblast transformation [Presence] |
| 5801 | fp-glutamyylitransferaasi | u/l | u/l | 102 | 53 | 100% | name+unit | 0 |  |  | N[55];H[47] |  |  |  | Fasting plasma |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5802 | fp-reniini,konsentraatio | mu/l | mu/l | 426 | 273 | 97% | name+unit+values | 0 | [2.7, 4.2, 7.1, 10.8, 15.4, 22.4, 37.1, 71.9, 155.9] | AF[4.4,46] AM[4.4,46] | N[159];A[129];L[27];H[42] |  |  |  | Fasting plasma |  | Renin [Units/volume] in Plasma --fasting |
| 5803 | fp-reninm | mu/l | mu/l | 1660 | 1119 | 91% | name+unit+values | 0.54 | [3, 5, 8.8, 12.3, 17.5, 25.9, 39.3, 68.7, 151.3] | AF[4.4,46] AM[4.4,46] | N[23];A[498];L[53];H[59] |  | fP-Reniini, konsentraatio |  | Fasting plasma |  | Renin [Units/volume] in Plasma --fasting |
| 5804 | fp-reninm |  |  | 158 | 135 | 9% | name | 64.56 |  | AF[4.4,46] | N[13];A[46];L[17];H[6] | ABOVE 5%, BELOW 20% | fP-Reniini, konsentraatio |  | Fasting plasma |  | Renin [Units/volume] in Plasma --fasting |
| 5805 | fs-alaniiniaminotransferaasi | u/l | u/l | 404 | 283 | 100% | name+unit+values | 0 | [11, 14, 16, 19, 21, 24, 28, 35, 48] |  | N[352];H[52] |  |  |  | Fasting serum |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5806 | fs-alkalinenfosfataasi | u/l | u/l | 114 | 59 | 100% | name+unit | 0 |  |  | N[84] |  |  |  | Fasting serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5807 | fs-angiotensiini-1-konvertaasi | u/l | u/l | 221 | 159 | 89% | name+unit+values | 0 | [22, 28, 36, 42, 50, 58, 64, 69, 89] | AF[9,65] AM[,65] | N[20];A[48];H[15] |  |  |  | Fasting serum |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 5808 | glutamyylitransferaasi | u/l | u/l | 2092 | 1405 | 93% | name+unit+values | 0 | [15, 19, 23, 30, 38, 49, 66, 101, 188] | AF[0,40] | N[1258];A[59];H[775] |  |  |  |  |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5809 | glutamyylitransferaasi |  |  | 151 | 73 | 7% | name | 100 |  |  | N[39] |  |  |  |  |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5810 | konsulf |  |  | 127 | 124 | 100% | name | 100 |  |  |  |  | Kliinisen fysiologian konsultaatio |  |  |  |  |
| 5811 | l-basofiilit,automaatio | % | % | 15896 | 5750 | 98% | name+unit+values | 0 | [0, 0, 0, 1, 1, 1, 1, 1, 1] | AF[0,1] AM[0,1] MF[0,1] MM[0,1] | N[495];A[2206];H[124] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood by Automated count |
| 5812 | l-basofiilit,automaatio |  |  | 263 | 222 | 2% | name+values | 1.9 | [0, 0, 0, 1, 1, 1, 1, 1, 1] | AF[0,1] | N[227] |  |  |  | Leukocyte |  | Basophils/100 leukocytes in Blood by Automated count |
| 5813 | l-eosnofiilit,automaatio |  |  | 259 | 219 | 100% | name+values | 0 | [0, 1, 1, 2, 2, 3, 4, 4, 6] | AF[1,6] | N[176];L[58];H[25] |  |  |  | Leukocyte |  | Eosinophils/100 leukocytes in Blood by Automated count |
| 5814 | l-lymfoosyytit,automaatio |  |  | 260 | 220 | 100% | name+values | 0 | [13, 18, 20, 23, 26, 29, 33, 36, 40] | AF[20,45] | N[171];L[75];H[14] |  |  |  | Leukocyte |  | Lymphocytes/100 leukocytes in Blood by Automated count |
| 5815 | l-monosyytit,automaatio | % | % | 27343 | 10057 | 99% | name+unit+values | 0 | [6, 7, 7, 8, 9, 9, 10, 11, 13] | AF[1,11] AM[1,11] MF[1,11] | N[4148];A[5265];H[159] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood by Automated count |
| 5816 | l-monosyytit,automaatio |  |  | 283 | 238 | 1% | name+values | 8.48 | [6, 7, 7, 8, 8, 9, 10, 11, 13] | AF[1,11] AM[1,11] | N[213];H[54] |  |  |  | Leukocyte |  | Monocytes/100 leukocytes in Blood by Automated count |
| 5817 | l-neutrofiilit,automaatio | % | % | 27346 | 10057 | 99% | name+unit+values | 0 | [41, 47, 51, 54, 57, 60, 63, 67, 73] | AF[41,81] AM[41,81] MF[41,81] | N[4204];A[3259];L[41];H[13] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 5818 | l-neutrofiilit,automaatio |  |  | 321 | 264 | 1% | name+values | 19 | [44, 49, 54, 57, 61, 64, 67, 71, 76] | AF[41,81] AM[41,81] | N[239];L[19];H[9] |  |  |  | Leukocyte |  | Neutrophils/100 leukocytes in Blood by Automated count |
| 5819 | li-ada |  |  | 220 | 213 | 75% | name | 100 |  |  | N[8] | BELOW 93% | Li-Adenosiinideaminaasi |  | Cerebrospinal fluid |  | Adenosine deaminase [Enzymatic activity/volume] in Cerebral spinal fluid |
| 5820 | p-alkaalinenfosfataasi | u/l | u/l | 268 | 172 | 94% | name+unit+values | 0 | [54, 63, 69, 75, 83, 90, 98, 109, 130] | AF[35,105] AM[35,105] | N[207];A[61] |  |  |  | Plasma |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5821 | p-asat | u/l | u/l | 493773 | 147005 | 97% | name+unit+values | 0.01 | [17, 20, 22, 24, 27, 30, 35, 45, 70] | AF[15,35] AM[15,45] MF[15,50] MM[,50] | N[98292];A[95902];L[8753];H[32318] |  | P -Aspartaattiaminotransferaasi |  | Plasma |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5822 | p-asat | umol/l | umol/l | 216 | 150 | 0% | name+unit+values | 0 | [18, 20, 22, 25, 27, 29, 33, 38, 51] | AF[15,] AM[15,] | N[176];A[40] |  | P -Aspartaattiaminotransferaasi |  | Plasma |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5823 | p-asat |  |  | 15407 | 7872 | 3% | name | 100 |  | AF[15,35] AM[15,45] MF[,35] MM[,50] | N[477];A[1963];L[603];H[55] | ABOVE <1%, BELOW 7% | P -Aspartaattiaminotransferaasi |  | Plasma |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5824 | p-aspartaattiaminotransferaasi | u/l | u/l | 13617 | 8088 | 98% | name+unit+values | 0 | [15, 18, 20, 22, 25, 27, 31, 37, 54] | AF[15,35] AM[15,45] | N[828];A[3522];H[26] |  |  |  | Plasma |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5825 | p-aspartaattiaminotransferaasi |  |  | 308 | 243 | 2% | name | 94.81 |  | AF[15,35] AM[15,45] | N[13];A[79] | BELOW 26% |  |  | Plasma |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5826 | p-urea,resirkulaatio | mmol/l | mmol/l | 314 | 77 | 100% | name+unit+values | 0 | [4.3, 9.1, 13.3, 15.1, 16.2, 17.9, 19.4, 21.3, 23.5] |  | N[56] |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma |
| 5827 | pf-ace | u/l | u/l | 324 | 298 | 66% | name+unit+values | 3.4 | [6.4, 10, 13, 16, 18, 20, 24, 29, 37] |  | N[43] |  | Pf-Angiotensiini-1-konvertaasi |  | Pleural fluid |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Pleural fluid |
| 5828 | pf-ace |  |  | 169 | 160 | 34% | name | 100 |  |  | N[29] | BELOW 64% | Pf-Angiotensiini-1-konvertaasi |  | Pleural fluid |  | Angiotensin converting enzyme [Enzymatic activity/volume] in Pleural fluid |
| 5829 | pf-ada | u/l | u/l | 3896 | 3102 | 90% | name+unit+values | 0.13 | [4, 5, 7, 8, 9, 11, 14, 17, 25] |  | N[904] |  | Pf-Adenosiinideaminaasi |  | Pleural fluid |  | Adenosine deaminase [Enzymatic activity/volume] in Pleural fluid |
| 5830 | pf-ada |  |  | 447 | 394 | 10% | name | 92.62 |  |  | N[11] | BELOW 4% | Pf-Adenosiinideaminaasi |  | Pleural fluid |  | Adenosine deaminase [Enzymatic activity/volume] in Pleural fluid |
| 5831 | pt-konsnh |  |  | 128 | 126 | 100% | name | 100 |  |  |  |  | Pt-Neurofysiologinen konsultaatio, hoitajan tekemä |  | Patient |  |  |
| 5832 | s-ada | u/l | u/l | 4425 | 3204 | 94% | name+unit+values | 1.24 | [7, 8, 9, 10, 12, 13, 15, 17, 21] | AF[,15] AM[,15] | N[564];A[1019];H[171] |  | S -Adenosiinideaminaasi |  | Serum |  | Adenosine deaminase [Enzymatic activity/volume] in Serum or Plasma |
| 5833 | s-ada |  |  | 269 | 234 | 6% | name | 85.13 |  | AF[,15] AM[,15] | A[17] |  | S -Adenosiinideaminaasi |  | Serum |  | Adenosine deaminase [Enzymatic activity/volume] in Serum or Plasma |
| 5834 | s-afos | iu/l | iu/l | 240 | 188 | 0% | name+unit+values | 0 | [47, 54, 59, 65, 70, 76, 84, 97, 129] |  | N[240] |  | S -Alkalinen fosfataasi |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5835 | s-afos | u/l | u/l | 72425 | 47232 | 98% | name+unit+values | 0 | [49, 57, 63, 69, 75, 81, 90, 103, 128] | AF[35,105] AM[35,105] MF[80,210] | N[26003];A[3763];L[664];H[9192] |  | S -Alkalinen fosfataasi |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5836 | s-afos |  |  | 1161 | 1028 | 2% | name+values | 43.41 | [69, 105, 115, 124, 134, 142, 154, 180, 245] | AF[35,105] AM[35,105] | N[70];A[244];L[104];H[150] |  | S -Alkalinen fosfataasi |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5837 | s-alat | iu/l | iu/l | 251 | 195 | 0% | name+unit+values | 0 | [13, 16, 17, 20, 22, 24, 28, 34, 56] |  | N[251] |  | S -Alaniiniaminotransferaasi |  | Serum |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5838 | s-alat | u/l | u/l | 367414 | 137876 | 99% | name+unit+values | 0 | [14, 17, 20, 23, 26, 30, 35, 43, 57] | AF[,35] AM[,50] MF[,35] MM[,50] | N[114134];A[3924];L[211];H[69154] |  | S -Alaniiniaminotransferaasi |  | Serum |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5839 | s-alat |  |  | 4778 | 3825 | 1% | name+values | 83.76 | [14, 17, 21, 24, 27, 33, 40, 48, 67] | AF[,35] AM[,50] MF[,35] | N[590];A[125];L[40];H[34] | BELOW 61% | S -Alaniiniaminotransferaasi |  | Serum |  | Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5840 | s-alkalinenfosfataasi | u/l | u/l | 432 | 369 | 100% | name+unit+values | 0 | [55, 67, 79, 94, 113, 123, 137, 156, 216] | AF[35,105] AM[35,105] | N[216];A[143] |  |  |  | Serum |  | Alkaline phosphatase [Enzymatic activity/volume] in Serum or Plasma |
| 5841 | s-asat | iu/l | iu/l | 247 | 190 | 1% | name+unit+values | 0 | [18, 20, 22, 24, 25, 27, 30, 34, 42] |  | N[247] |  | S -Aspartaattiaminotransferaasi |  | Serum |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5842 | s-asat | u/l | u/l | 24809 | 16379 | 98% | name+unit+values | 0 | [18, 21, 23, 25, 27, 29, 33, 38, 50] | AF[15,35] AM[15,45] MF[15,35] | N[5802];A[573];L[358];H[3771] |  | S -Aspartaattiaminotransferaasi |  | Serum |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5843 | s-asat |  |  | 206 | 190 | 1% | name+values | 66.02 | [18, 19, 22, 24, 24, 26, 29, 35, 47] | AF[15,35] | N[52];L[13] |  | S -Aspartaattiaminotransferaasi |  | Serum |  | Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma |
| 5844 | s-ck | u/l | u/l | 12713 | 9676 | 99% | name+unit+values | 0 | [55, 69, 81, 94, 109, 128, 154, 197, 289] | AF[35,210] AM[40,280] MF[35,210] | N[3865];A[206];L[214];H[1393] |  | S -Kreatiinikinaasi |  | Serum |  | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma |
| 5845 | s-ck |  |  | 104 | 101 | 1% | name | 48.08 |  | AF[35,210] AM[,280] | N[7];A[14];L[27] | ABOVE 7% | S -Kreatiinikinaasi |  | Serum |  | Creatine kinase [Enzymatic activity/volume] in Serum or Plasma |
| 5846 | s-golim | mg/l | mg/l | 821 | 466 | 84% | name+unit+values | 0.12 | [0.5, 0.9, 1.1, 1.4, 1.7, 2, 2.4, 3, 4.2] |  | N[121];A[54] |  | S -Golimumabi |  | Serum |  | Golimumab [Mass/volume] in Serum or Plasma |
| 5847 | s-golim |  |  | 156 | 119 | 16% | name+values | 27.56 | [0.5, 0.8, 0.9, 1.1, 1.4, 1.6, 2.3, 2.8, 3.8] |  | A[22] | BELOW 19% | S -Golimumabi |  | Serum |  | Golimumab [Mass/volume] in Serum or Plasma |
| 5848 | s-golimumabi | mg/l | mg/l | 133 | 94 | 86% | name+unit+values | 0 | [0.4, 0.7, 1.1, 1.5, 1.8, 2.3, 2.8, 3.4, 4.9] |  | N[21];A[19] |  |  |  | Serum |  | Golimumab [Mass/volume] in Serum or Plasma |
| 5849 | s-gt | iu/l | iu/l | 216 | 174 | 0% | name+unit+values | 0 | [13, 16, 18, 20, 22, 27, 34, 45, 90] |  | N[216] |  | S -Glutamyylitransferaasi |  | Serum |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5850 | s-gt | u/l | u/l | 195067 | 100360 | 99% | name+unit+values | 0 | [13, 16, 19, 22, 27, 33, 41, 55, 85] | AF[,40] AM[,60] MF[,40] | N[48116];A[2967];L[36];H[40514] |  | S -Glutamyylitransferaasi |  | Serum |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5851 | s-gt |  |  | 1284 | 1104 | 1% | name+values | 44.55 | [12, 16, 19, 22, 27, 32, 43, 58, 98] | AF[,40] AM[10,60] | N[348];A[97];L[9];H[29] | BELOW 15% | S -Glutamyylitransferaasi |  | Serum |  | Gamma glutamyl transferase [Enzymatic activity/volume] in Serum or Plasma |
| 5852 | s-klobat | umol/l | umol/l | 429 | 93 | 85% | name+unit+values | 0 | [0.2, 0.23, 0.3, 0.4, 0.5, 0.6, 0.7, 0.9, 1.3] | AF[0.1,1] | N[200];A[70];H[18] |  | S -Klobatsaami |  | Serum |  | Clobazam [Moles/volume] in Serum or Plasma |
| 5853 | s-lipiditeipaast |  |  | 331 | 276 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Lipid panel - Serum or Plasma |
| 5854 | s-neuronispesifinenenolaasi | ug/l | ug/l | 140 | 56 | 100% | name+unit | 0 |  |  | A[24] |  |  |  | Serum |  | Neuron specific enolase [Mass/volume] in Serum or Plasma |
| 5855 | s-norklob | umol/l | umol/l | 447 | 98 | 94% | name+unit+values | 0 | [2, 3.43, 4.7, 7, 8.5, 10.5, 12.1, 14.1, 17.15] | AF[1,10.5] AM[1,10.5] | N[142];A[142];L[14];H[65] |  | S -Norklobatsaami |  | Serum |  | Norclobazam [Moles/volume] in Serum or Plasma |
| 5856 | s-nse | ug/l | ug/l | 10781 | 5433 | 98% | name+unit+values | 0.04 | [9.3, 11, 12, 13, 14.34, 16, 19, 24, 44.4] | AF[0,17] AM[0,17] MF[,18] MM[,18] | N[1667];A[2848];H[994];HH[9] |  | S -Neuronispesifinen enolaasi |  | Serum |  | Neuron specific enolase [Mass/volume] in Serum or Plasma |
| 5857 | s-nse |  |  | 228 | 202 | 2% | name+values | 50 | [8.6, 10, 10.8, 12, 14, 17, 20.3, 23.6, 29.1] | AF[0,16] AM[0,16] | A[67] | ABOVE 10% | S -Neuronispesifinen enolaasi |  | Serum |  | Neuron specific enolase [Mass/volume] in Serum or Plasma |
| 5858 | s-tymidiinikinaasi | u/l | u/l | 333 | 152 | 100% | name+unit+values | 0 | [4, 4.7, 5.7, 6.6, 7.6, 9.1, 10.9, 14, 38] |  | A[166] |  |  |  | Serum |  | Thymidine kinase [Enzymatic activity/volume] in Serum or Plasma |
| 5859 | s-tymidk | u/l | u/l | 1895 | 1027 | 90% | name+unit+values | 0.11 | [4, 5.6, 6.7, 7.9, 9.2, 11, 14.3, 21.2, 43.7] | AF[,8] AM[,8] | N[102];A[928];H[165] |  | S -Tymidiinikinaasi |  | Serum |  | Thymidine kinase [Enzymatic activity/volume] in Serum or Plasma |
| 5860 | s-tymidk |  |  | 218 | 173 | 10% | name | 77.98 |  | AF[,8] AM[,8] | N[6];A[24] | BELOW 70% | S -Tymidiinikinaasi |  | Serum |  | Thymidine kinase [Enzymatic activity/volume] in Serum or Plasma |
| 5861 | s-ustek | mg/l | mg/l | 192 | 94 | 95% | name+unit+values | 0 | [0.9, 1.4, 1.7, 2.4, 3, 3.7, 4.5, 5.5, 7.3] |  | N[42] |  | S -Ustekinumabi |  | Serum |  | Ustekinumab [Mass/volume] in Serum or Plasma |
| 5862 | s-vedol | mg/l | mg/l | 1630 | 571 | 88% | name+unit+values | 0 | [11, 14, 18, 21, 24, 28, 32, 37, 44] |  | N[552] |  | S -Vedolitsumabi |  | Serum |  | Vedolizumab [Mass/volume] in Serum or Plasma |
| 5863 | s-vedol |  |  | 223 | 122 | 12% | name+values | 13 | [5.8, 9.1, 13, 17, 21, 26, 29, 33, 39] |  | N[172] | BELOW 4% | S -Vedolitsumabi |  | Serum |  | Vedolizumab [Mass/volume] in Serum or Plasma |
| 5864 | trijodityroniini,vapaa(t3v) | pmol/l | pmol/l | 491 | 318 | 99% | name+unit+values | 0 | [3.8, 4, 4.2, 4.4, 4.6, 4.8, 5, 5.3, 5.8] | AF[3.1,6.8] AM[3.1,6.8] | N[466];A[25] |  |  |  |  |  | Triiodothyronine.free [Moles/volume] in Serum or Plasma |
| 5865 | ts-kras-d |  |  | 359 | 351 | 100% | name | 100 |  |  |  |  | Ts-KRAS geenin pistemutaatiot |  | Tissue | DNA test | KRAS gene targeted mutation analysis in Tissue by Molecular genetics method |
| 5866 | ts-nras-d |  |  | 173 | 172 | 100% | name | 100 |  |  |  |  | Ts-NRAS geenin pistemutaatio |  | Tissue | DNA test | NRAS gene targeted mutation analysis in Tissue by Molecular genetics method |
| 5867 | u-klona-o |  |  | 103 | 89 | 100% | name | 100 |  |  |  | POS 27%, NEG 73% |  | Klonatsepaami (kval) | Urine | Qualitative test (also semi-quantitative) | Clonazepam [Presence] in Urine |

