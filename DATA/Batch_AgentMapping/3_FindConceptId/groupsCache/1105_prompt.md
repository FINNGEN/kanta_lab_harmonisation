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
Here is group 1105.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.967 | 0 |
| 3037320 | Microscopic observation [Identifier] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.949 | 8,890 |
| 3044928 | Microscopic observation [Identifier] in Specimen by Electron microscopy | LOINC | TRUE |  | 0.920 | 0 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.887 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.883 | 0 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.881 | 0 |
| 3014155 | Microscopic observation [Identifier] in Tissue by Quinacrine fluorescent stain | LOINC | TRUE |  | 0.879 | 0 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.878 | 0 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.874 | 0 |
| 3019634 | Microscopic observation [Identifier] in Tissue by Wright stain | LOINC | TRUE |  | 0.870 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.870 | 0 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.868 | 0 |
| 3016717 | Microscopic observation [Identifier] in Tissue by Steiner stain | LOINC | TRUE |  | 0.864 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.864 | 49,040 |
| 3005656 | Microscopic observation [Identifier] in Tissue by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.859 | 0 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.849 | 0 |
| 1091136 | Microscopic observation [Identifier] in Specimen | LOINC | TRUE |  | 0.838 | 0 |
| 3007222 | Microscopic observation [Identifier] in Tissue by Silver nitrate stain | LOINC | TRUE |  | 0.836 | 0 |
| 36660327 | Microscopic observation [Identifier] in Skin by Acid fast stain | LOINC | TRUE |  | 0.827 | 0 |
| 3026719 | Microscopic observation [Identifier] in Skin by Tzanck smear | LOINC | TRUE |  | 0.813 | 1,020 |
| 1176003 | Microscopic observation [Identifier] in Skin by Gram stain | LOINC | TRUE |  | 0.812 | 0 |
| 3022001 | Microscopic observation [Identifier] in Skin by KOH preparation | LOINC | TRUE |  | 0.802 | 3,220 |
| 3045142 | Bone marrow Pathology biopsy report | LOINC | TRUE |  | 0.761 | 10,470 |
| 3008996 | Microscopic observation [Identifier] in Tissue by Reticulin stain | LOINC | TRUE |  | 0.750 | 1,070 |
| 3036613 | Microscopic observation [Identifier] in Tissue by Calcofluor white | LOINC | TRUE |  | 0.749 | 0 |
| 40768797 | Stomach Pathology biopsy report | LOINC | TRUE |  | 0.739 | 0 |
| 40768800 | Prostate Pathology biopsy report | LOINC | TRUE |  | 0.735 | 0 |
| 40768796 | Uterus Pathology biopsy report | LOINC | TRUE |  | 0.725 | 0 |
| 648335 | Histopathological diagnosis Stomach Endoscopy | LOINC | FALSE |  | 0.725 | 0 |
| 40768802 | Bone marrow Pathology biopsy report Narrative | LOINC | TRUE |  | 0.722 | 0 |
| 40768441 | Liver Pathology biopsy report | LOINC | TRUE |  | 0.715 | 0 |
| 1617408 | Cancer pathology panel - Endometrial cancer specimen | LOINC | TRUE |  | 0.711 | 0 |
| 40768793 | Breast Pathology biopsy report | LOINC | TRUE |  | 0.706 | 0 |
| 42527794 | Cancer pathology panel - Prostate cancer | LOINC | TRUE |  | 0.687 | 0 |
| 4043761 | Bone marrow examination | SNOMED | TRUE |  | 0.683 | 803,960 |
| 4192429 | Bone marrow trephine examination | SNOMED | TRUE |  | 0.677 | 0 |
| 40760874 | Microscopic exam [Interpretation] of Bone marrow by Cytology | LOINC | TRUE |  | 0.675 | 2,770 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.669 | 17,650 |
| 1617632 | Background endometrium findings in Endometrial cancer specimen | LOINC | TRUE |  | 0.666 | 0 |
| 43530791 | Microscopic cytologic examination of specimen from prostate | SNOMED | TRUE |  | 0.659 | 0 |
| 40768791 | Bone Pathology biopsy report | LOINC | TRUE |  | 0.657 | 0 |
| 3048879 | Bone marrow aspiration report | LOINC | TRUE |  | 0.655 | 6,490 |
| 4094377 | Bone marrow laboratory procedure | SNOMED | TRUE |  | 0.651 | 0 |
| 3042111 | Morphology [Interpretation] in Bone marrow Narrative | LOINC | TRUE |  | 0.648 | 1,820 |
| 44786882 | Other observations in Bone marrow Narrative | LOINC | TRUE |  | 0.647 | 0 |
| 40758733 | Microscopic observation [Identifier] in Endometrium by Cyto stain | LOINC | TRUE |  | 0.643 | 0 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.643 | 2,719,960 |
| 36203795 | Cancer pathology panel - Breast cancer specimen by CAP cancer protocols | LOINC | TRUE |  | 0.641 | 0 |
| 40768805 | Adrenal gland Pathology biopsy report | LOINC | TRUE |  | 0.639 | 0 |
| 648434 | Endoscopic findings Stomach Endoscopy | LOINC | FALSE |  | 0.637 | 0 |
| 35226256 | Metastasis to pituitary gland | Cancer Modifier | TRUE |  | 0.635 | 0 |
| 3042720 | Histologic type in Prostate tumor | LOINC | TRUE |  | 0.630 | 0 |
| 646375 | Histopathological diagnosis Esophagus Endoscopy | LOINC | FALSE |  | 0.629 | 0 |
| 40768799 | Ovary Pathology biopsy report | LOINC | TRUE |  | 0.628 | 0 |
| 4156558 | Cytologic examination of breast | SNOMED | TRUE |  | 0.627 | 0 |
| 649534 | Histopathological diagnosis Duodenum Endoscopy | LOINC | FALSE |  | 0.626 | 0 |
| 3014902 | Physical findings of Prostate | LOINC | TRUE |  | 0.617 | 0 |
| 36769074 | Endometrium | Cancer Modifier | TRUE |  | 0.615 | 0 |
| 35226132 | Metastasis to endometrium | Cancer Modifier | TRUE |  | 0.614 | 0 |
| 21492978 | Gastric cancer pathology panel | LOINC | TRUE |  | 0.612 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.611 | 0 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.608 | 0 |
| 43531397 | Microscopic examination of cell block of specimen from liver | SNOMED | TRUE |  | 0.608 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.606 | 0 |
| 4215692 | Endocrine studies | SNOMED | TRUE |  | 0.606 | 0 |
| 647384 | Histopathological diagnosis Small bowel Endoscopy | LOINC | FALSE |  | 0.605 | 0 |
| 3035023 | Physical findings of Mouth | LOINC | TRUE |  | 0.605 | 0 |
| 40762603 | Grade pathology system Cancer | LOINC | TRUE |  | 0.604 | 0 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.603 | 247,690 |
| 3034130 | Physical findings of Liver | LOINC | TRUE |  | 0.603 | 0 |
| 43531214 | Microscopic examination of bacterial smear of specimen from prostate | SNOMED | TRUE |  | 0.602 | 0 |
| 42869893 | Pathology report.section heading | LOINC | TRUE |  | 0.601 | 0 |
| 648133 | Diagnosis characterization Stomach Endoscopy | LOINC | FALSE |  | 0.601 | 0 |
| 3045035 | Histologic type in Breast tumor | LOINC | TRUE |  | 0.601 | 0 |
| 3002208 | Microscopic observation [Identifier] in Prostate fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.599 | 0 |
| 4183347 | Prostate, apical surgical margin, involved by tumor | SNOMED | TRUE |  | 0.599 | 0 |
| 37160268 | Presence of primary malignant neoplasm of endometrium at ectocervical surgical margin in hysterectomy specimen | SNOMED | TRUE |  | 0.598 | 0 |
| 3001095 | Microscopic observation [Identifier] in Liver fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.597 | 0 |
| 37160337 | Presence of primary malignant neoplasm of endometrium at paracervical surgical margin in hysterectomy specimen | SNOMED | TRUE |  | 0.596 | 0 |
| 648237 | Diagnosis Stomach Narrative Endoscopy | LOINC | FALSE |  | 0.596 | 0 |
| 3014845 | Stager.pathology Cancer | LOINC | TRUE |  | 0.594 | 0 |
| 43531202 | Microscopic examination of bacterial smear of specimen from endocrine gland | SNOMED | TRUE |  | 0.593 | 0 |
| 43531320 | Microscopic cytologic examination of smear of specimen from liver prepared using Papanicolaou technique | SNOMED | TRUE |  | 0.593 | 0 |
| 43531206 | Microscopic examination of bacterial smear of specimen from liver | SNOMED | TRUE |  | 0.591 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.584 | 57,870 |
| 3030935 | Alveolar ridge pathology Gingiva | LOINC | TRUE |  | 0.583 | 0 |
| 759437 | Liver disease, analysis of 3 biomarkers (hyaluronic acid [HA], procollagen III amino terminal peptide [PIIINP], tissue inhibitor of metalloproteinase 1 [TIMP-1]), using immunoassays, utilizing serum, prognostic algorithm reported as a risk... (Deprecated) | CPT4 | TRUE |  | 0.579 | 1,660 |
| 46257430 | Liver disease, ten biochemical assays (ALT, A2-macroglobulin, apolipoprotein A-1, total bilirubin, GGT, haptoglobin, AST, glucose, total cholesterol and triglycerides) utilizing serum, prognostic algorithm reported as quantitative scores for fibrosis,... | CPT4 | TRUE |  | 0.579 | 0 |
| 46257721 | Infectious disease, HCV, six biochemical assays (ALT, A2-macroglobulin, apolipoprotein A-1, total bilirubin, GGT, and haptoglobin) utilizing serum, prognostic algorithm reported as scores for fibrosis and necroinflammatory activity in liver (Deprecated) | CPT4 | TRUE |  | 0.579 | 42,120 |
| 3011466 | Physical findings of Breast | LOINC | TRUE |  | 0.579 | 0 |
| 35226187 | Metastasis to mouth | Cancer Modifier | TRUE |  | 0.576 | 0 |
| 37398966 | Histology laboratory test | SNOMED | TRUE |  | 0.575 | 65,290 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.574 | 0 |
| 3037250 | Physical findings of Intraoral | LOINC | TRUE |  | 0.562 | 0 |
| 3006328 | Physical findings of Mouth and Throat and Teeth | LOINC | TRUE |  | 0.559 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4707 | -pad |  |  | 216 | 134 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pathology study in Tissue |
| 4708 | bm-luuytimenhistologinentutkimus |  |  | 305 | 223 | 100% | name | 100 |  |  | A[65] |  |  |  | Bone marrow |  | Pathology study in Bone marrow |
| 4709 | gastroskopianäytteenhistologinentutkimus |  |  | 323 | 236 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pathology study in Stomach |
| 4710 | immunohistokemiallinentutkimus |  |  | 199 | 143 | 100% | name | 100 |  |  | A[30] |  |  |  |  |  | Microscopic observation [Identifier] in Tissue by Immune stain |
| 4711 | kohdunlimakalvonhistologinentutkimus |  |  | 287 | 268 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pathology study in Endometrium |
| 4712 | kohdunlimakalvonhistologisenmateriaalintutkimus |  |  | 363 | 274 | 100% | name | 100 |  |  | N[9];A[10] |  |  |  |  |  | Pathology study in Endometrium |
| 4713 | kohdunlimakalvonkudosnäyte |  |  | 105 | 72 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pathology study in Endometrium |
| 4714 | kudosnäytteenhistologinentutkimus |  |  | 253 | 208 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pathology study in Tissue |
| 4715 | kudosnäytteenhistologinentutkimus4 |  |  | 167 | 129 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pathology study in Tissue |
| 4716 | lr-maksanhistologinentutkimus |  |  | 178 | 138 | 100% | name | 100 |  |  | A[39] |  |  |  | Liver |  | Pathology study in Liver |
| 4717 | luuytimenhistologinentutkimus |  |  | 102 | 77 | 100% | name | 100 |  |  | A[20] |  |  |  |  |  | Pathology study in Bone marrow |
| 4718 | pad |  |  | 415 | 282 | 100% | name | 100 |  |  | N[390] |  |  | Endomyocardiumin histologinen tutkimus; Hermon histologinen tutkimus; Imusolmukkeen histologinen tutkimus; Lihaksen histologinen tutkimus; Luun tai kovakudoksen histologinen tutkimus; Luuytimen histologinen tutkimus; Maksan histologinen tutkimus; Munuaisen histologinen tutkimus; Aivolisäkkeen histologinen tutkimus; Keskushermoston erillinen neuropatologinen tutkimus, obduktionäyte; Keuhkon histologinen tutkimus, parenkyymitaudin selvittely; Istukan histologinen tutkimus; Keuhkon parenkyymitaudin selvittely, biopsianäyte |  |  | Pathology study in Tissue |
| 4719 | paksuneulabiopsianhistologinentutkimus |  |  | 441 | 324 | 100% | name | 100 |  |  | A[119] |  |  |  |  |  | Pathology study in Tissue |
| 4720 | pi-pad |  |  | 106 | 96 | 100% | name | 100 |  |  |  |  | Pi-Aivolisäkkeen histologinen tutkimus |  | Pituitary gland |  | Pathology study in Pituitary gland |
| 4721 | prostatabiopsianhistologinentutkimus |  |  | 263 | 195 | 100% | name | 100 |  |  | A[113] |  |  |  |  |  | Pathology study in Prostate |
| 4722 | prostatabiopsianäytteidenhistologinentutkimus |  |  | 105 | 81 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pathology study in Prostate |
| 4723 | sk-iho,immunofluoresenssitutkimus |  |  | 228 | 195 | 100% | name | 100 |  |  |  |  |  |  | Skin |  | Microscopic observation [Identifier] in Skin by Immunofluorescence |
| 4724 | suunnäytteenhistologinentutkimus |  |  | 126 | 123 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pathology study in Mouth |
| 4725 | ts-gastroskopianäytteenhistologinentutkimus |  |  | 219 | 175 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Pathology study in Stomach |
| 4726 | ts-kohdunlimakalvonhistologisenmateriaalintutkimus |  |  | 320 | 251 | 100% | name | 100 |  |  | N[37] |  |  |  | Tissue |  | Pathology study in Endometrium |
| 4727 | ts-kudosnäyte,immunohistokemiallinentutkimus |  |  | 452 | 372 | 100% | name | 100 |  |  | N[30];A[90] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Immune stain |
| 4728 | ts-pad-em |  |  | 116 | 114 | 100% | name | 100 |  |  |  |  | Ts-Kudosnäyte, elektronimikroskooppinen tutkimus |  | Tissue | Electron microscopic | Microscopic observation [Identifier] in Tissue by Electron microscopy |
| 4729 | ts-pad-if |  |  | 311 | 285 | 100% | name | 100 |  |  | N[9] |  | Ts-Kudosnäyte, immunofluoresenssitutkimus |  | Tissue | Immunofluorescence | Microscopic observation [Identifier] in Tissue by Immunofluorescence |
| 4730 | ts-prostatabiopsianhistologinentutkimus |  |  | 345 | 267 | 100% | name | 100 |  |  | A[196] |  |  |  | Tissue |  | Pathology study in Prostate |
| 4731 | ts-rinnanpaksuneulabiopsianhistologinentutkimus |  |  | 322 | 217 | 100% | name | 100 |  |  | A[88] |  |  |  | Tissue |  | Pathology study in Breast |
| 4732 | ts-yksinkertainenhistologinentutkimus |  |  | 221 | 185 | 100% | name | 100 |  |  | N[120] |  |  |  | Tissue |  | Pathology study in Tissue |
| 4733 | yksinkertainenhistologinentutkimus |  |  | 419 | 352 | 100% | name | 100 |  |  | N[261] |  |  |  |  |  | Pathology study in Tissue |

