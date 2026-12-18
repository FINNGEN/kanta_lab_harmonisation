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
Here is group 32.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3003694 | ABO and Rh group [Type] in Blood | LOINC | TRUE |  | 1.000 | 22,778,540 |
| 3023368 | Bacteria identified in Blood by Culture | LOINC | TRUE |  | 1.000 | 6,429,010 |
| 3031203 | Blood pressure panel | LOINC | TRUE |  | 1.000 | 0 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3015579 | Color of Body fluid | LOINC | TRUE |  | 1.000 | 1,978,170 |
| 3001729 | Color of Synovial fluid | LOINC | TRUE |  | 1.000 | 149,080 |
| 3003344 | Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 1.000 | 11,072,790 |
| 3032080 | INR in Blood by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 116,475,150 |
| 3012565 | Volume of 24 hour Urine | LOINC | TRUE | mL | 1.000 | 1,170,300 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.958 | 0 |
| 3029490 | Free Hemoglobin [Presence] in Urine | LOINC | TRUE |  | 0.939 | 45,060 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.937 | 0 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.936 | 0 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.932 | 0 |
| 3016717 | Microscopic observation [Identifier] in Tissue by Steiner stain | LOINC | TRUE |  | 0.932 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.929 | 0 |
| 3046246 | Microscopic observation [Identifier] in Tissue by Rapid stain | LOINC | TRUE |  | 0.929 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.929 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.924 | 49,040 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.923 | 0 |
| 1988420 | Gas and electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.922 | 0 |
| 3966454 | Gas and electrolytes panel - Venous blood | LOINC | TRUE |  | 0.918 | 0 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 3017768 | Volume [Flow] of 24 hour Urine | LOINC | TRUE | L/(24.h) | 0.914 | 200,510 |
| 3002529 | ABO group [Type] in Blood | LOINC | TRUE |  | 0.910 | 5,546,280 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 40758546 | Short blood pressure panel | LOINC | TRUE |  | 0.902 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3011397 | Hemoglobin [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.899 | 39,235,080 |
| 37208988 | Haemoglobin presence in urine | SNOMED | TRUE |  | 0.898 | 0 |
| 3053320 | Bacteria # 2 identified in Blood by Culture | LOINC | TRUE |  | 0.891 | 0 |
| 1175553 | Vedolizumab and Vedolizumab Ab panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.890 | 0 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 0.889 | 164,060 |
| 3044630 | ABO and Rh group panel - Blood | LOINC | TRUE |  | 0.888 | 519,720 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 3965213 | Electrolytes panel - Venous blood | LOINC | TRUE |  | 0.886 | 0 |
| 3001499 | ABO and Rh group [Type] in Capillary blood | LOINC | TRUE |  | 0.885 | 0 |
| 3044640 | Blood type and Crossmatch panel - Blood | LOINC | TRUE |  | 0.882 | 318,400 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.879 | 3,540,080 |
| 40760861 | Hemoglobin [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.879 | 754,820 |
| 3005745 | Bacteria identified in Blood by Aerobe culture | LOINC | TRUE |  | 0.876 | 69,300 |
| 3964699 | Gas and electrolytes point of care panel - Venous blood | LOINC | TRUE |  | 0.873 | 0 |
| 3049876 | Bacteria # 3 identified in Blood by Culture | LOINC | TRUE |  | 0.872 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 3045765 | ABO and Rh group [Type] in Cord blood | LOINC | TRUE |  | 0.868 | 1,708,890 |
| 3035870 | Volume of 24 hour Specimen | LOINC | TRUE | mL | 0.868 | 18,700 |
| 3005872 | Hemoglobin [Presence] in Blood | LOINC | TRUE |  | 0.867 | 143,870 |
| 3017835 | Volume of 4 hour Urine | LOINC | TRUE | mL | 0.866 | 0 |
| 3013221 | ABO and Rh group [Type] in Blood from Newborn | LOINC | TRUE |  | 0.865 | 5,180 |
| 3033173 | Hemoglobin [Presence] in Specimen | LOINC | TRUE |  | 0.862 | 153,620 |
| 4094913 | Color of fluid | SNOMED | TRUE |  | 0.860 | 0 |
| 3004607 | ABO and Rh group [Type] in Blood from Donor | LOINC | TRUE |  | 0.860 | 255,940 |
| 3020979 | Major crossmatch.re-crossmatch [Interpretation] | LOINC | TRUE |  | 0.860 | 0 |
| 3026434 | Volume of 12 hour Urine | LOINC | TRUE | mL | 0.859 | 0 |
| 3002619 | Bacteria identified in Specimen by Culture | LOINC | TRUE |  | 0.859 | 12,736,890 |
| 3051593 | INR in Capillary blood by Coagulation assay | LOINC | TRUE |  | 0.853 | 220,360 |
| 3000437 | ABO and Rh group [Type] in Blood from Blood product unit | LOINC | TRUE |  | 0.852 | 11,700 |
| 3028874 | Hemoglobin [Presence] in Body fluid | LOINC | TRUE |  | 0.852 | 0 |
| 3016727 | Bacteria identified in Body fluid by Culture | LOINC | TRUE |  | 0.851 | 598,290 |
| 40770955 | Bacteria identified in Blood product unit by Culture | LOINC | TRUE |  | 0.850 | 3,860 |
| 3002719 | Hemoglobin [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.849 | 2,338,500 |
| 3042353 | Volume of 72 hour Urine | LOINC | TRUE | mL | 0.842 | 0 |
| 3006673 | Bacteria identified in Blood by Anaerobe culture | LOINC | TRUE |  | 0.842 | 8,950 |
| 3004592 | Major crossmatch [Interpretation] | LOINC | TRUE |  | 0.840 | 824,550 |
| 3043614 | Bacteria identified in Aspirate by Culture | LOINC | TRUE |  | 0.840 | 55,840 |
| 1469525 | Bacteria identified in Pus by Culture | LOINC | TRUE |  | 0.838 | 0 |
| 40757548 | ABO and Rh group [Type] in Blood from Fetus | LOINC | TRUE |  | 0.837 | 0 |
| 3022345 | Volume of 8 hour Urine | LOINC | TRUE | mL | 0.837 | 0 |
| 4098484 | Autoantibody serology | SNOMED | TRUE |  | 0.832 | 0 |
| 3024263 | Appearance of Synovial fluid | LOINC | TRUE |  | 0.831 | 114,780 |
| 1001509 | Gas and Carbon monoxide and Electrolytes panel - Arterial blood | LOINC | TRUE |  | 0.831 | 0 |
| 1259993 | Gas and Lactate panel - Venous blood | LOINC | TRUE |  | 0.830 | 0 |
| 3039501 | Color of Spun Body fluid | LOINC | TRUE |  | 0.827 | 26,470 |
| 3028846 | Blood pressure device panel | LOINC | TRUE |  | 0.826 | 0 |
| 3044016 | Orthostatic blood pressure panel | LOINC | TRUE |  | 0.825 | 0 |
| 3036932 | Minor crossmatch [Interpretation] | LOINC | TRUE |  | 0.825 | 0 |
| 3000991 | Gas panel - Venous blood | LOINC | TRUE |  | 0.824 | 207,270 |
| 3020381 | Volume of 2 hour Urine | LOINC | TRUE | mL | 0.824 | 0 |
| 1259511 | Gas and Lactate panel - Arterial blood | LOINC | TRUE |  | 0.822 | 0 |
| 3014553 | Volume of 10 hour Urine | LOINC | TRUE | mL | 0.821 | 0 |
| 3035140 | Volume of 24 hour Stool | LOINC | TRUE | mL | 0.821 | 0 |
| 3044649 | Blood type and Indirect antibody screen panel - Blood | LOINC | TRUE |  | 0.819 | 591,100 |
| 4030799 | Blood gases, capillary measurement | SNOMED | TRUE |  | 0.817 | 7,160 |
| 40758528 | Diabetes tracking panel | LOINC | TRUE |  | 0.816 | 6,700 |
| 3019060 | Gas panel - Arterial blood | LOINC | TRUE |  | 0.815 | 1,655,540 |
| 1002240 | ABO and Rh group [Type] in Blood--during infancy | LOINC | TRUE |  | 0.812 | 0 |
| 46236098 | ABO and Rh group [Type] in Blood by Confirmatory method | LOINC | TRUE |  | 0.811 | 221,070 |
| 3011392 | Toxoplasma gondii Ab [Presence] in Serum | LOINC | TRUE |  | 0.808 | 4,840 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.808 | 1,518,890 |
| 3011470 | Myoglobin [Presence] in Urine | LOINC | TRUE |  | 0.806 | 6,480 |
| 3022313 | Gas panel - Capillary blood | LOINC | TRUE |  | 0.805 | 554,540 |
| 3013923 | Trypanosoma sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.804 | 0 |
| 3024210 | Echinococcus sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.802 | 0 |
| 3009070 | Entamoeba sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.801 | 0 |
| 1616739 | Blood pressure panel 24 hour mean | LOINC | TRUE |  | 0.799 | 0 |
| 3004818 | Ascaris sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.798 | 0 |
| 4064918 | Diabetes mellitus screening | SNOMED | TRUE |  | 0.798 | 5,901,020 |
| 3044982 | Babesia sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.797 | 0 |
| 3008623 | Trichinella sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.797 | 0 |
| 3000809 | Color of Pleural fluid | LOINC | TRUE |  | 0.796 | 120,830 |
| 1761597 | Gas and ammonia panel - Arterial blood | LOINC | TRUE |  | 0.795 | 0 |
| 3039402 | Gas panel - Mixed venous blood | LOINC | TRUE |  | 0.795 | 0 |
| 1001606 | ABO and Rh group post transfusion reaction panel - Blood | LOINC | TRUE |  | 0.795 | 0 |
| 3015350 | Toxocara sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.793 | 0 |
| 3005256 | PM-1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.792 | 1,610 |
| 1002448 | ABO and Rh group panel - Blood from Blood product unit | LOINC | TRUE |  | 0.792 | 0 |
| 3017897 | Schistosoma sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.791 | 0 |
| 36203185 | Blood pressure panel with all children optional | LOINC | TRUE |  | 0.787 | 0 |
| 3003488 | Major crossmatch [Interpretation] by Immediate spin | LOINC | TRUE |  | 0.787 | 18,646,360 |
| 36305882 | Vedolizumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.787 | 2,510 |
| 1002387 | ABO and Rh group during infancy panel - Blood | LOINC | TRUE |  | 0.787 | 0 |
| 3022200 | Gas and Carbon monoxide panel - Capillary blood | LOINC | TRUE |  | 0.787 | 0 |
| 3023757 | Gas and Carbon monoxide panel - Venous blood | LOINC | TRUE |  | 0.786 | 0 |
| 1001763 | ABO and Rh group panel - Cord blood | LOINC | TRUE |  | 0.784 | 0 |
| 1616796 | Gas panel - Central venous blood | LOINC | TRUE |  | 0.782 | 0 |
| 21494738 | Vitamin intake panel | LOINC | TRUE |  | 0.779 | 0 |
| 3044023 | Electrolytes 1998 and Venous pH panel - Serum or Plasma + Blood venous | LOINC | TRUE |  | 0.779 | 0 |
| 3003160 | Major crossmatch [Interpretation] --post immediate spin | LOINC | TRUE |  | 0.778 | 0 |
| 4267144 | Blood gases, venous measurement | SNOMED | TRUE |  | 0.776 | 2,080,280 |
| 40492414 | Measurement of blood gases in mixed venous blood specimen | SNOMED | TRUE |  | 0.775 | 225,280 |
| 3005332 | Color of Pericardial fluid | LOINC | TRUE |  | 0.775 | 3,100 |
| 36031928 | Blood pressure panel mean systolic and mean diastolic | LOINC | TRUE |  | 0.775 | 0 |
| 44806757 | Blood grouping and crossmatch | SNOMED | TRUE |  | 0.774 | 0 |
| 4081838 | Blood gas analysis | SNOMED | TRUE |  | 0.774 | 2,300,850 |
| 3021660 | Color of Peritoneal fluid | LOINC | TRUE |  | 0.773 | 170,480 |
| 4056982 | Synovial fluid appearance | SNOMED | TRUE |  | 0.771 | 0 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 0.771 | 72,776,170 |
| 1001526 | Blood group antigens panel - Red Blood Cells | LOINC | TRUE |  | 0.770 | 0 |
| 3005833 | Gas panel - Blood | LOINC | TRUE |  | 0.768 | 404,120 |
| 3013466 | aPTT in Blood by Coagulation assay | LOINC | TRUE | s | 0.768 | 41,598,930 |
| 3049997 | Major crossmatch [Interpretation] --after transfusion reaction | LOINC | TRUE |  | 0.766 | 0 |
| 3018929 | Gas and Carbon monoxide panel - Arterial blood | LOINC | TRUE |  | 0.766 | 48,240 |
| 36305075 | Vedolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.764 | 2,500 |
| 40484161 | Measurement of blood gases in venous cord blood | SNOMED | TRUE |  | 0.763 | 37,530 |
| 3001997 | Major crossmatch [Interpretation] by Prewarmed | LOINC | TRUE |  | 0.763 | 0 |
| 3014429 | Appearance of Body fluid | LOINC | TRUE |  | 0.762 | 2,701,720 |
| 40758360 | Electrolytes panel - Blood | LOINC | TRUE |  | 0.762 | 0 |
| 4239236 | Blood gases, arterial measurement | SNOMED | TRUE |  | 0.762 | 5,934,010 |
| 1002100 | ABO and Rh group post hematopoietic stem cell transplant panel - Blood | LOINC | TRUE |  | 0.761 | 0 |
| 37393419 | Blood group antibody screening test | SNOMED | TRUE |  | 0.759 | 0 |
| 4098070 | Blood group antibody screening | SNOMED | TRUE |  | 0.758 | 0 |
| 606318 | Blood gas finding | SNOMED | TRUE |  | 0.755 | 0 |
| 3002417 | Prothrombin time (PT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.754 | 7,019,740 |
| 3051807 | B cell crossmatch [Interpretation] | LOINC | TRUE |  | 0.753 | 49,260 |
| 4042746 | Blood gas measurement | SNOMED | TRUE |  | 0.752 | 1,095,870 |
| 3042095 | Gas panel - Arterial cord blood | LOINC | TRUE |  | 0.750 | 3,770 |
| 36306151 | Blood pressure with exercise and post exercise panel | LOINC | TRUE |  | 0.749 | 0 |
| 3047126 | Platelet crossmatch [Interpretation] | LOINC | TRUE |  | 0.749 | 0 |
| 3038350 | Major crossmatch [Interpretation] by Electronic | LOINC | TRUE |  | 0.747 | 13,187,150 |
| 4328657 | Color of urine | SNOMED | TRUE |  | 0.743 | 89,200 |
| 3038077 | Color of Cerebral spinal fluid | LOINC | TRUE |  | 0.743 | 162,900 |
| 1259679 | Color of Spun Pericardial fluid | LOINC | TRUE |  | 0.740 | 0 |
| 4192936 | Autoantibody measurement | SNOMED | TRUE |  | 0.737 | 10,510 |
| 1175847 | Vedolizumab [Mass/volume] in Serum or Plasma by LC/MS/MS --trough | LOINC | TRUE | mg/L | 0.737 | 0 |
| 4013367 | Autoantibody titer detected | SNOMED | TRUE |  | 0.734 | 0 |
| 1091638 | Risankizumab Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.733 | 0 |
| 37163729 | Vedolizamab mass concentration in serum | SNOMED | TRUE |  | 0.731 | 0 |
| 4269585 | Autoantibody level - finding | SNOMED | TRUE |  | 0.731 | 1,030 |
| 1001651 | Rh antigens and K Ag panel - Blood | LOINC | TRUE |  | 0.730 | 0 |
| 40757279 | Autoantibodies [Interpretation] in Serum by Immunofluorescence (IF) Hep2 substrate Narrative | LOINC | TRUE |  | 0.728 | 0 |
| 1259853 | Infliximab and Infliximab Ab Panel - Serum or Plasma | LOINC | TRUE |  | 0.727 | 0 |
| 3023585 | Reticulin IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.727 | 17,160 |
| 3965476 | Ustekinumab and Ustekinumab Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.725 | 0 |
| 3016290 | aPTT in Control Blood by Coagulation assay | LOINC | TRUE | s | 0.720 | 48,490 |
| 764135 | Diabetic nephropathy screening | SNOMED | TRUE |  | 0.719 | 0 |
| 3016819 | Reticulin IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.717 | 2,490 |
| 3043889 | HLA Ab in Serum | LOINC | TRUE | % | 0.716 | 35,540 |
| 40758476 | Ecarin clotting time (ECT) in Blood by Coagulation assay | LOINC | TRUE | s | 0.712 | 0 |
| 37397814 | Adrenal autoantibodies | SNOMED | TRUE |  | 0.710 | 0 |
| 1761322 | Febrile antibody profile in Serum | LOINC | TRUE |  | 0.709 | 0 |
| 4326744 | Blood pressure | SNOMED | TRUE |  | 0.705 | 108,936,140 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.697 | 0 |
| 3053181 | Prothrombin time (PT) in Capillary blood by Coagulation assay | LOINC | TRUE | s | 0.695 | 192,170 |
| 1469476 | Anti-hypertensive drug panel - Urine | LOINC | TRUE |  | 0.694 | 0 |
| 4064920 | Vitamin B12 deficiency screening | SNOMED | TRUE |  | 0.692 | 2,030 |
| 4269030 | Serum vitamin measurement | SNOMED | TRUE |  | 0.692 | 0 |
| 4047556 | Diabetic retinopathy screening | SNOMED | TRUE |  | 0.687 | 630,780 |
| 4101715 | General health panel | SNOMED | TRUE |  | 0.681 | 61,285,320 |
| 4191851 | Urine screening test for diabetes | SNOMED | TRUE |  | 0.676 | 0 |
| 1989156 | Adalimumab and Adalimumab Ab panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.675 | 0 |
| 4064381 | Nephropathy screening | SNOMED | TRUE |  | 0.666 | 1,419,450 |
| 44792455 | Measurement of vitamin B profile | SNOMED | TRUE |  | 0.666 | 0 |
| 37167634 | Gestational diabetes mellitus screening | SNOMED | TRUE |  | 0.664 | 0 |
| 36304405 | Cytolethal distending toxin B and Vinculin Ab panel - Serum by Immunoassay | LOINC | TRUE |  | 0.660 | 0 |
| 3964942 | Vitamin B3 and metabolites panel - Serum or Plasma by LC/MS/MS | LOINC | TRUE |  | 0.652 | 0 |
| 4149382 | Endocrine/metabolic screening | SNOMED | TRUE |  | 0.650 | 2,214,620 |
| 4152047 | Hyperlipidemia screening | SNOMED | TRUE |  | 0.641 | 8,339,040 |
| 44806419 | Blood screening test | SNOMED | TRUE |  | 0.637 | 45,880 |
| 1761394 | Routine prenatal assessment panel | LOINC | TRUE |  | 0.632 | 0 |
| 4182854 | Kidney panel | SNOMED | TRUE |  | 0.631 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1441 | -väri |  |  | 1757 | 1266 | 100% | name | 100 |  |  | N[801] |  |  |  |  |  | Color of Body fluid |
| 1442 | ab-veion |  |  | 1783 | 564 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas and electrolytes panel - Arterial blood |
| 1443 | ab-vekaasl |  |  | 48521 | 10011 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas panel - Arterial blood |
| 1444 | ab-vekaion |  |  | 2435 | 1071 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas and electrolytes panel - Arterial blood |
| 1445 | ab-vekapkt |  |  | 1226 | 582 | 100% | name | 100 |  |  |  |  |  |  | Arterial blood |  | Blood gas panel - Arterial blood |
| 1446 | b-edta |  |  | 1443 | 1380 | 100% | name | 100 |  |  | N[1102] |  |  |  | Blood |  |  |
| 1447 | b-vervi1 |  |  | 514 | 328 | 100% | name | 100 |  |  | A[14] | NEG 93% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 1448 | b-vervi2 |  |  | 575 | 363 | 100% | name | 100 |  |  | A[9] | NEG 95% |  |  | Blood |  | Bacteria identified in Blood by Culture |
| 1449 | b-vr+vrab |  |  | 11938 | 11015 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | ABO and Rh group and Blood group antibody screen panel - Blood |
| 1450 | b-xveri |  |  | 896 | 442 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Crossmatch [Interpretation] in Blood |
| 1451 | cb-veion |  |  | 8955 | 4963 | 100% | name | 100 |  |  |  |  |  |  | Capillary blood |  | Blood gas and electrolytes panel - Capillary blood |
| 1452 | cb-vekapak |  |  | 3149 | 1982 | 100% | name | 100 |  |  |  |  |  |  | Capillary blood |  | Blood gas panel - Capillary blood |
| 1453 | e-aborh |  |  | 186551 | 137978 | 100% | name | 100 |  |  | N[31392] | NEG <1% | E -Veriryhmä, ABO ja Rh |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 1454 | e-veriryhmä,abojarh |  |  | 1170 | 1138 | 100% | name | 100 |  |  | N[24] |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 1455 | e-veriryhmä,abojarh(neuvola) |  |  | 1326 | 972 | 100% | name | 100 |  |  |  |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 1456 | e-veriryhmä,tarkistus |  |  | 19537 | 11735 | 100% | name | 100 |  |  | N[4813] |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 1457 | e-veriryhmäjarh |  |  | 4787 | 3589 | 100% | name | 100 |  |  | N[258] | NEG <1% |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 1458 | e-vrtark |  |  | 285513 | 116230 | 100% | name | 100 |  |  | N[75863] |  |  |  | Erythrocyte |  | ABO and Rh group [Type] in Blood |
| 1459 | li-vara |  |  | 2916 | 2349 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  |  |
| 1460 | mb-vekaion |  |  | 2607 | 51 | 100% | name | 100 |  |  |  |  |  |  |  |  | Blood gas and electrolytes panel - Mixed venous blood |
| 1461 | pt-diascr |  |  | 527 | 460 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Diabetes screening panel |
| 1462 | pt-vitascr |  |  | 522 | 422 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Vitamin screening panel |
| 1463 | pt-vscr |  |  | 832 | 623 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Vitamin screening panel |
| 1464 | rr |  |  | 7446 | 4591 | 100% | name | 100 |  |  | N[8] |  | Verenpaine |  |  |  | Blood pressure panel |
| 1465 | s-aitma |  |  | 2064 | 1741 | 100% | name | 100 |  |  | N[861] |  |  |  | Serum |  | Autoantibodies in Serum |
| 1466 | s-aitpara |  |  | 897 | 789 | 100% | name | 100 |  |  | N[304];A[23] | POS 6%, NEG 71% |  |  | Serum |  | Parasite Ab [Presence] in Serum |
| 1467 | s-extra |  |  | 1550 | 1484 | 100% | name | 100 |  |  | N[1129] |  |  |  | Serum |  |  |
| 1468 | s-vedolpa |  |  | 1670 | 541 | 100% | name | 100 |  |  | N[677] |  |  |  | Serum |  | Vedolizumab and Vedolizumab Ab panel - Serum |
| 1469 | s-verikoh |  |  | 793 | 452 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 1470 | s-veriläh |  |  | 936 | 824 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 1471 | s-vet-koh |  |  | 875 | 475 | 100% | name | 100 |  |  |  |  |  |  | Serum |  |  |
| 1472 | sy-väri |  |  | 507 | 309 | 100% | name | 100 |  |  | N[9] |  |  |  | Synovial fluid |  | Color of Synovial fluid |
| 1473 | ts-värj |  |  | 4902 | 3986 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Stain |
| 1474 | u-veri-ou |  |  | 1081 | 562 | 100% | name | 100 |  |  | A[295] | NEG 72% |  |  | Urine |  | Hemoglobin [Presence] in Urine |
| 1475 | vb-veionos |  |  | 959 | 712 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Blood gas and electrolytes panel - Venous blood |
| 1476 | vb-vekaasl |  |  | 20214 | 6708 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Blood gas panel - Venous blood |
| 1477 | vb-vekaast |  |  | 10980 | 4562 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Blood gas panel - Venous blood |
| 1478 | vb-vekacg4 |  |  | 929 | 723 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Blood gas panel - Venous blood |
| 1479 | vb-vekaion |  |  | 16754 | 5393 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Blood gas and electrolytes panel - Venous blood |
| 1480 | vb-vekapkt |  |  | 1489 | 752 | 100% | name | 100 |  |  |  |  |  |  | Venous blood |  | Blood gas panel - Venous blood |
| 1481 | vekapak1 |  |  | 306782 | 25977 | 100% | name | 100 |  |  | N[216700] |  |  |  |  |  | Blood gas panel - Blood |
| 1482 | vekapak4 |  |  | 1936 | 51 | 100% | name | 100 |  |  | N[946] |  |  |  |  |  | Blood gas panel - Blood |
| 1483 | veriryh+va |  |  | 512 | 499 | 100% | name | 100 |  |  |  |  |  |  |  |  | ABO and Rh group and Blood group antibody screen panel - Blood |
| 1484 | veriryhmä,abojarh,punasoluista |  |  | 1590 | 1363 | 100% | name | 100 |  |  |  |  |  |  |  |  | ABO and Rh group [Type] in Blood |
| 1485 | veriryhmäjarh |  |  | 8261 | 6480 | 100% | name | 100 |  |  | N[37] | NEG 1% |  |  |  |  | ABO and Rh group [Type] in Blood |
| 1486 | veriryhmäjarh,spr |  |  | 2043 | 1404 | 100% | name | 100 |  |  | N[82] |  |  |  |  |  | ABO and Rh group [Type] in Blood |
| 1487 | veriryhmätarkistus/sopivuuskoe |  |  | 985 | 641 | 100% | name | 100 |  |  |  | NEG <1% |  |  |  |  | ABO and Rh group and Crossmatch panel - Blood |
| 1488 | vieri-crp |  |  | 624 | 228 | 100% | name+values | 11.86 | [2, 3.1, 5.2, 7.8, 11, 16, 27, 45, 77] |  |  | BELOW 11% |  |  |  |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1489 | vieri-inr | inr | inr | 564 | 534 | 93% | name+unit+values | 1.6 | [0.9, 1, 1, 1, 1, 1.1, 1.1, 1.1, 1.4] |  | A[65] |  |  |  |  |  | INR in Blood by Coagulation assay |
| 1490 | virtsam. | ml | ml | 1044 | 503 | 75% | name+unit+values | 0.48 | [460, 650, 900, 1100, 1500, 1700, 2000, 2400, 2900] |  | N[11] |  |  |  |  |  | Volume of 24 hour Urine |
| 1491 | virtsamärä? | ml | ml | 710 | 375 | 100% | name+unit+values | 0 | [1050, 1400, 1600, 1800, 2000, 2200, 2450, 2660, 3000] |  |  |  |  |  |  |  | Volume of 24 hour Urine |
| 1492 | virtsamäärä | ml | ml | 5138 | 3021 | 100% | name+unit+values | 0 | [1100, 1400, 1600, 1800, 2000, 2200, 2410, 2700, 3160] |  |  |  |  |  |  |  | Volume of 24 hour Urine |
| 1493 | vitascreen |  |  | 850 | 620 | 100% | name | 100 |  |  | N[514];A[6] |  |  |  |  |  | Vitamin screening panel |

