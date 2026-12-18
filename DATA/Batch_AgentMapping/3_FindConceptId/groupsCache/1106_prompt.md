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
Here is group 1106.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,139,390 |
| 3025839 | Triglyceride [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 3,225,460 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 6,797,280 |
| 3013293 | Extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 76,040 |
| 3029075 | Extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 1.000 | 0 |
| 3013826 | Glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 1,504,690 |
| 3028893 | Ketones [Presence] in Urine | LOINC | TRUE |  | 1.000 | 11,820,360 |
| 3012512 | Microscopic observation [Identifier] in Sputum by Cyto stain | LOINC | TRUE |  | 1.000 | 0 |
| 40758731 | Microscopic observation [Identifier] in Pleural fluid by Cyto stain | LOINC | TRUE |  | 1.000 | 0 |
| 3025156 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 1.000 | 17,230 |
| 40758729 | Microscopic observation [Identifier] in Peritoneal fluid by Cyto stain | LOINC | TRUE |  | 1.000 | 0 |
| 3025986 | Microscopic observation [Identifier] in Specimen by Cyto stain | LOINC | TRUE |  | 1.000 | 43,000 |
| 3037185 | Protein [Presence] in Urine | LOINC | TRUE |  | 1.000 | 38,093,470 |
| 3036941 | Urinalysis complete panel - Urine | LOINC | TRUE |  | 1.000 | 1,136,100 |
| 3035795 | FMR1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 20,110 |
| 40759049 | Iodine/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*6 | 1.000 | 13,670 |
| 3044589 | NPHS1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 0 |
| 40763542 | NPHS2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.988 | 3,440 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.972 | 3,110,520 |
| 46235076 | Creatinine [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | umol/L | 0.967 | 40,030 |
| 46236948 | Glucose [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.963 | 0 |
| 3036843 | Microscopic observation [Identifier] in Soft tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.961 | 0 |
| 40766122 | Extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.959 | 47,090 |
| 3014500 | Microscopic observation [Identifier] in Deep tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.957 | 0 |
| 3046425 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon [Presence] in Blood | LOINC | TRUE |  | 0.957 | 929,350 |
| 3025991 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain Narrative | LOINC | TRUE |  | 0.955 | 47,800 |
| 3031677 | Microscopic observation [Identifier] in Bronchial specimen by Cyto stain | LOINC | TRUE |  | 0.954 | 0 |
| 3044912 | Iodine/Creatinine [Molar ratio] in Urine | LOINC | TRUE | /10*3 | 0.953 | 0 |
| 1176175 | Microscopic observation [Identifier] in Peritoneal fluid by Giemsa stain | LOINC | TRUE |  | 0.952 | 0 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.952 | 2,280,550 |
| 3007738 | Microscopic observation [Identifier] in Breast fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.951 | 0 |
| 3004993 | Microscopic observation [Identifier] in Superficial tissue fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.949 | 0 |
| 36303718 | Microscopic observation [Identifier] in Pleural fluid by Giemsa stain | LOINC | TRUE |  | 0.949 | 0 |
| 3031465 | APOE gene allele 1 [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.945 | 0 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.943 | 0 |
| 40760543 | Extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.940 | 0 |
| 3019701 | Microscopic observation [Identifier] in Lymph node fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.938 | 0 |
| 3033336 | Microscopic observation [Identifier] in Peritoneal fluid by Gram stain | LOINC | TRUE |  | 0.933 | 0 |
| 3032354 | APOE gene allele 2 [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.931 | 0 |
| 3008853 | Microscopic observation [Identifier] in Thyroid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.930 | 0 |
| 3037444 | Microscopic observation [Identifier] in Abdomen fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.929 | 0 |
| 3018006 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep | LOINC | TRUE |  | 0.928 | 2,172,990 |
| 40758733 | Microscopic observation [Identifier] in Endometrium by Cyto stain | LOINC | TRUE |  | 0.927 | 0 |
| 3022192 | Triglyceride [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.926 | 122,062,100 |
| 3048773 | Triglyceride [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | mmol/L | 0.925 | 0 |
| 3043496 | Extractable nuclear Ab [Interpretation] in Serum | LOINC | TRUE |  | 0.925 | 0 |
| 3005384 | Microscopic observation [Identifier] in Pleural fluid by Gram stain | LOINC | TRUE |  | 0.925 | 0 |
| 3009522 | Microscopic observation [Identifier] in Parotid fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.924 | 0 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.922 | 0 |
| 3036321 | Microscopic observation [Identifier] in Submandibular fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.919 | 0 |
| 3014739 | Microscopic observation [Identifier] in Lung fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.919 | 0 |
| 3027114 | Cholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.917 | 125,403,880 |
| 3023428 | Smith extractable nuclear Ab [Presence] in Serum | LOINC | TRUE |  | 0.916 | 117,310 |
| 646451 | Extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.916 | 0 |
| 3043088 | Ketones [Presence] in 24 hour Urine | LOINC | TRUE |  | 0.915 | 16,700 |
| 3035330 | Microscopic observation [Identifier] in Cervix by Other stain | LOINC | TRUE |  | 0.914 | 17,760 |
| 3040373 | Mycobacterium tuberculosis tuberculin stimulated gamma interferon/Mitogen stimulated gamma interferon in Blood | LOINC | TRUE |  | 0.912 | 34,800 |
| 3044596 | NPHS1 gene targeted mutation analysis in Body fluid by Molecular genetics method | LOINC | TRUE |  | 0.911 | 0 |
| 3035350 | Ketones [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.910 | 23,396,520 |
| 21494429 | FMR1 gene CGG repeat analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.910 | 0 |
| 3016723 | Creatinine [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.908 | 409,586,930 |
| 3049840 | Microscopic observation [Identifier] in Endocervical brush by Cyto stain | LOINC | TRUE |  | 0.908 | 0 |
| 3010986 | Microscopic observation [Identifier] in Sputum by Silver stain | LOINC | TRUE |  | 0.907 | 0 |
| 1175998 | Cholesterol in LDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.907 | 0 |
| 1260102 | Creatinine [Moles/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3004501 | Glucose [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.905 | 740,310,710 |
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.905 | 0 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.905 | 3,073,020 |
| 3005135 | Extractable nuclear Ab identified in Serum | LOINC | TRUE |  | 0.904 | 2,440 |
| 3002516 | Microscopic observation [Identifier] in Sputum by Gram stain | LOINC | TRUE |  | 0.904 | 3,097,840 |
| 37169459 | Iodine/creatinine molar concentration ratio in urine | SNOMED | TRUE |  | 0.904 | 0 |
| 1175889 | Cholesterol in LDL 1 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.903 | 0 |
| 3007821 | Glucose [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | mmol/L | 0.903 | 30,130 |
| 3020963 | Microscopic observation [Identifier] in Specimen by Giemsa stain | LOINC | TRUE |  | 0.903 | 0 |
| 44787075 | Cholestanol [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.902 | 0 |
| 40766121 | Extractable nuclear Ab [Presence] in Serum by Immune diffusion (ID) | LOINC | TRUE |  | 0.902 | 0 |
| 1175571 | Cholesterol in LDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.901 | 0 |
| 3016825 | Microscopic observation [Identifier] in Body fluid by Cyto stain | LOINC | TRUE |  | 0.900 | 2,530 |
| 1175617 | Cholesterol in LDL 5 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 36305563 | Microscopic observation [Identifier] in Peritoneal fluid by Acid fast stain | LOINC | TRUE |  | 0.899 | 11,870 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.899 | 0 |
| 3006669 | Glucose [Moles/volume] in Serum or Plasma --pre 12 hour fast | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 28,650 |
| 40758730 | Microscopic observation [Identifier] in Pericardial fluid by Cyto stain | LOINC | TRUE |  | 0.898 | 0 |
| 3038920 | Triglyceride in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 1,410 |
| 40757504 | Cholesterol.non-esterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.898 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.898 | 49,040 |
| 3028437 | Cholesterol in LDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.898 | 124,476,490 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.897 | 0 |
| 3030406 | Microscopic observation [Identifier] in Bronchial brush by Cyto stain.thin prep | LOINC | TRUE |  | 0.897 | 0 |
| 3039493 | Microscopic observation [Identifier] in Peritoneal fluid by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.897 | 0 |
| 3001775 | Smith extractable nuclear Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.896 | 1,116,270 |
| 42869528 | Mycobacterium tuberculosis stimulated gamma interferon [Interpretation] in Blood Qualitative | LOINC | TRUE |  | 0.896 | 754,360 |
| 3041735 | Creatinine [Moles/volume] in Serum or Plasma --baseline | LOINC | TRUE | umol/L | 0.894 | 0 |
| 3019038 | Triglyceride [Moles/volume] in Serum or Plasma --12 hours fasting | LOINC | TRUE | mmol/L | 0.894 | 0 |
| 1175794 | Cholesterol in LDL 7 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.894 | 0 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.894 | 192,550 |
| 3011588 | Microscopic observation [Identifier] in Sputum by Acid fast stain | LOINC | TRUE |  | 0.893 | 417,360 |
| 3039791 | MLH1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.893 | 1,450 |
| 44817191 | Cholesterol sulfate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.893 | 0 |
| 3038988 | Cholesterol in LDL [Moles/volume] in Serum or Plasma by calculation | LOINC | TRUE | mmol/L | 0.892 | 298,720 |
| 42868692 | Triglyceride [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.892 | 54,410 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.891 | 0 |
| 40759849 | Smith extractable nuclear Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.891 | 0 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.891 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.890 | 0 |
| 3043058 | FMR1 gene targeted mutation analysis in Amniotic fluid by Molecular genetics method | LOINC | TRUE |  | 0.890 | 0 |
| 42869530 | Mycobacterium tuberculosis stimulated gamma interferon panel - Blood | LOINC | TRUE |  | 0.889 | 38,320 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.889 | 0 |
| 3018156 | Microscopic observation [Identifier] in Specimen by Trichrome stain | LOINC | TRUE |  | 0.888 | 0 |
| 3015548 | Cholesterol [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.888 | 17,040 |
| 3012789 | Triglyceride [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.887 | 7,410 |
| 1091494 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep.computer assisted | LOINC | TRUE |  | 0.887 | 0 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.887 | 0 |
| 3032948 | Heparin induced platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.886 | 189,970 |
| 3039496 | Microscopic observation [Identifier] in Pleural fluid by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.885 | 0 |
| 40759269 | Smith extractable nuclear Ab and Ribonucleoprotein extractable nuclear Ab panel - Serum | LOINC | TRUE |  | 0.885 | 0 |
| 3006442 | Creatine [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.884 | 3,020 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.884 | 17,660 |
| 40763541 | NPHP1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.884 | 0 |
| 3050630 | Triglyceride in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.883 | 0 |
| 3014051 | Protein [Presence] in Urine by Test strip | LOINC | TRUE |  | 0.883 | 73,560,830 |
| 1176189 | Extractable nuclear antigen Ab.IgG panel - Serum | LOINC | TRUE |  | 0.883 | 0 |
| 1091073 | Microscopic observation [Identifier] in Bronchoalveolar lavage by Gram stain | LOINC | TRUE |  | 0.883 | 0 |
| 3025346 | Microscopic observation [Identifier] in Bronchial specimen by Gram stain | LOINC | TRUE |  | 0.882 | 931,410 |
| 3029139 | APOE gene alleles e2 and e3 and e4 [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.882 | 21,810 |
| 40760844 | Ketones [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.881 | 3,680,570 |
| 3001529 | Microscopic observation [Identifier] in Cervix by Gram stain | LOINC | TRUE |  | 0.881 | 179,440 |
| 36305744 | Microscopic observation [Identifier] in Peritoneal dialysis fluid by Gram stain | LOINC | TRUE |  | 0.881 | 0 |
| 3050388 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.880 | 1,001,130 |
| 40758732 | Microscopic observation [Identifier] in Synovial fluid by Cyto stain | LOINC | TRUE |  | 0.880 | 0 |
| 3018559 | Microscopic observation [Identifier] in Buccal smear by Cyto stain | LOINC | TRUE |  | 0.880 | 0 |
| 3043536 | Glucose [Moles/volume] in Serum or Plasma --12 AM specimen | LOINC | TRUE | mmol/L | 0.880 | 0 |
| 3018042 | Microscopic observation [Identifier] in Specimen by Wright Giemsa stain | LOINC | TRUE |  | 0.879 | 0 |
| 46235761 | Microscopic observation [Identifier] in Bronchoalveolar lavage by Methenamine silver nitrate stain | LOINC | TRUE |  | 0.878 | 0 |
| 4205487 | Holter monitor test interpretation | SNOMED | TRUE |  | 0.878 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.878 | 0 |
| 3024226 | Microscopic observation [Identifier] in Specimen by Other stain | LOINC | TRUE |  | 0.878 | 2,881,070 |
| 40762876 | Glucose [Moles/volume] in Serum or Plasma --3 PM specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 3002202 | Microscopic observation [Identifier] in Tissue by Dark field examination | LOINC | TRUE |  | 0.876 | 0 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 0.876 | 880,220 |
| 40760871 | Heparin induced platelet Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.875 | 7,950 |
| 3016485 | Microscopic observation [Identifier] in Bronchial specimen by Acid fast stain | LOINC | TRUE |  | 0.875 | 43,210 |
| 40758321 | Chromosome analysis.interphase [Interpretation] in Amniotic fluid by FISH Narrative | LOINC | TRUE |  | 0.874 | 0 |
| 3045291 | Glucose [Moles/volume] in Serum or Plasma --12 PM specimen | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 40761114 | MSH2 gene+MLH1 gene+MSH6 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.874 | 0 |
| 3018251 | Fasting glucose [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.874 | 622,780 |
| 3020491 | Glucose [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.873 | 3,902,940 |
| 3043870 | Heparin induced platelet Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 3,280 |
| 3034581 | FMR1 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.873 | 1,670 |
| 3040495 | Creatinine [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 3025008 | F2 gene c.20210G>A [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.872 | 41,860 |
| 3035004 | Microscopic observation [Identifier] in Urine by Cyto stain | LOINC | TRUE |  | 0.872 | 12,620 |
| 36660277 | F2 gene.c.20210G>A and c.1691G>A panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.871 | 0 |
| 3038328 | Microscopic observation [Identifier] in Sputum by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.871 | 0 |
| 3015816 | F5 gene p.Arg506Gln [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.871 | 21,070 |
| 43533842 | Heparin induced platelet IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.870 | 3,710 |
| 3040668 | CNBP gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.870 | 0 |
| 36304997 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ and CD8+ T-cells [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.869 | 66,300 |
| 3045422 | MSH2 gene+MLH1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.868 | 0 |
| 3011836 | F2 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.868 | 66,780 |
| 3035132 | Ketones [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.866 | 233,350 |
| 1247084 | Interferon gamma in blood by Mycobacterium tuberculosis antigen stimulation | SNOMED | TRUE |  | 0.865 | 0 |
| 40762140 | F5 gene p.His1299Arg [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.861 | 0 |
| 3029275 | FBN1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.861 | 0 |
| 3035518 | FXN gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.859 | 0 |
| 3026101 | Triglyceride [Moles/volume] in Body fluid | LOINC | TRUE | mmol/L | 0.859 | 11,160 |
| 40762031 | LCT gene mutations found [Type] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.859 | 0 |
| 3047756 | MTHFR gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.859 | 5,260 |
| 3040324 | Triglyceride in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.858 | 0 |
| 647477 | Ketones [Measurement] in Urine | LOINC | FALSE |  | 0.858 | 0 |
| 3047555 | MLH1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.857 | 1,350 |
| 1616577 | CFTR and FMR1 (CGG repeat) and SMN1 gene mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.857 | 0 |
| 3030814 | Protein [Interpretation] in Urine | LOINC | TRUE |  | 0.856 | 7,230 |
| 3003556 | Acetoacetate [Presence] in Urine | LOINC | TRUE |  | 0.852 | 0 |
| 40769528 | FMR1 gene activation in Blood by Molecular genetics method | LOINC | TRUE | % | 0.851 | 0 |
| 3040114 | MSH2 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.851 | 1,440 |
| 44786924 | Mycobacterium tuberculosis stimulated gamma interferon and spot count panel - Blood | LOINC | TRUE |  | 0.851 | 34,900 |
| 647761 | Protein [Measurement] in Urine | LOINC | FALSE |  | 0.851 | 0 |
| 3040727 | MSH6 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.850 | 1,480 |
| 3036708 | FSHD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.850 | 0 |
| 21491194 | MLH1+MSH2+MSH6+PMS2 gene deletion+duplication and full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.849 | 39,790 |
| 40760845 | Protein [Presence] in Urine by Automated test strip | LOINC | TRUE |  | 0.847 | 3,715,660 |
| 40761539 | Cells [Type] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.847 | 0 |
| 46235504 | MSH2 gene+MLH1 gene+MSH6 gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.846 | 0 |
| 3030784 | F13A1 gene p.Val34Leu [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.844 | 0 |
| 21494571 | CNBP gene CCTG repeat analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.843 | 0 |
| 1617039 | Mycobacterium tuberculosis stimulated gamma interferon release by T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.843 | 0 |
| 37173660 | Vitamin K mass concentration in serum | SNOMED | TRUE |  | 0.843 | 0 |
| 40758322 | Chromosome analysis.interphase [Interpretation] in Chorionic villus sample by FISH Narrative | LOINC | TRUE |  | 0.842 | 0 |
| 40762018 | LCT gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.841 | 0 |
| 40761517 | MLH1 gene methylation [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.840 | 0 |
| 3046251 | Low molecular weight heparin induced platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.838 | 4,820 |
| 36305996 | KIT gene c.2447A>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.837 | 0 |
| 3050931 | Microscopic observation [Identifier] in Endometrium by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.837 | 0 |
| 42868527 | FSHB gene c.-211G>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.836 | 0 |
| 3031806 | HLA-B*57:01 [Presence] in Specimen | LOINC | TRUE |  | 0.836 | 13,290 |
| 37170938 | Vitamin K mass concentration in plasma | SNOMED | TRUE |  | 0.836 | 0 |
| 3029589 | HLA-B*57:01 [Presence] | LOINC | TRUE |  | 0.836 | 12,380 |
| 3026139 | F2 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.835 | 7,300 |
| 40766800 | Mycobacterium tuberculosis stimulated gamma interferon release by CD4+ T-cells [Units/volume] corrected for background in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.834 | 1,258,310 |
| 3019077 | Protein [Presence] in 24 hour Urine by Test strip | LOINC | TRUE |  | 0.833 | 1,410 |
| 3019518 | Acetone [Presence] in Urine | LOINC | TRUE |  | 0.833 | 39,870 |
| 3016220 | Menadione [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.833 | 5,480 |
| 3036151 | HNPCC genes mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.833 | 1,170 |
| 3011498 | APOE gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.831 | 20,750 |
| 3032459 | Ketones [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.831 | 3,753,420 |
| 3966642 | COL4A3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.831 | 0 |
| 3017756 | Protein [Units/volume] in Urine | LOINC | TRUE | 10*3.[arb'U]/L | 0.830 | 999,130 |
| 3002431 | Phytonadione [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.830 | 35,820 |
| 3052047 | Heparin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.829 | 0 |
| 40761178 | Urinalysis complete W Reflex Culture panel - Urine | LOINC | TRUE |  | 0.829 | 1,649,240 |
| 3048224 | HFE gene c.187G>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.829 | 0 |
| 3038623 | PHEX gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.828 | 0 |
| 3041464 | NPHS1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.827 | 0 |
| 3037121 | Protein [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.826 | 18,259,490 |
| 3052594 | NCF2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.826 | 0 |
| 3050631 | PLOD1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.824 | 0 |
| 44786921 | Mycobacterium tuberculosis stimulated gamma interferon ESAT-6 Ag spot count [#] in Blood | LOINC | TRUE | 1 | 0.824 | 83,520 |
| 21491431 | HLA-B*58:01 [Presence] in Blood or Tissue | LOINC | TRUE |  | 0.824 | 2,850 |
| 3052400 | PABPN1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.822 | 0 |
| 3023858 | Phenylketones [Presence] in Urine | LOINC | TRUE |  | 0.822 | 0 |
| 3025652 | Iron/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*6 | 0.821 | 0 |
| 4042254 | Urine microscopy for cells | SNOMED | TRUE |  | 0.820 | 14,560 |
| 3010003 | Thiocyanate/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.819 | 0 |
| 3021182 | F7 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.818 | 0 |
| 40765094 | Chromosome analysis panel - Skin by G-banded | LOINC | TRUE |  | 0.817 | 0 |
| 3025987 | Albumin [Presence] in Urine | LOINC | TRUE |  | 0.816 | 1,355,120 |
| 3038906 | Protein [Presence] in Urine by SSA method | LOINC | TRUE |  | 0.815 | 899,490 |
| 3009920 | Isoleucine/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.814 | 0 |
| 3030483 | Platelet factor 4 Ag [Presence] in Platelet poor plasma by Immunoassay | LOINC | TRUE |  | 0.813 | 0 |
| 3040391 | Heparin Ab [Presence] in Platelet poor plasma by Platelet aggregation | LOINC | TRUE |  | 0.813 | 52,500 |
| 3041491 | F9 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.811 | 0 |
| 46236486 | CLRN1 gene c.144T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.811 | 3,990 |
| 3015338 | F8 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.810 | 0 |
| 43533841 | Heparin induced platelet IgG Ab in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.810 | 11,420 |
| 3009055 | F5 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.809 | 117,320 |
| 3005219 | Iodine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.807 | 137,420 |
| 40765087 | Chromosome analysis.interphase panel - Amniotic fluid by FISH | LOINC | TRUE |  | 0.806 | 0 |
| 3033347 | HLA-B27 [Presence] by Flow cytometry (FC) | LOINC | TRUE |  | 0.806 | 94,310 |
| 3045461 | Apolipoprotein E phenotype [Identifier] in Blood | LOINC | TRUE |  | 0.806 | 0 |
| 37019707 | F5 gene c.1691G>A [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.806 | 0 |
| 37171143 | Vitamin K1 epoxide mass concentration in plasma | SNOMED | TRUE |  | 0.805 | 0 |
| 3030688 | Urinalysis panel - Urine by Automated | LOINC | TRUE |  | 0.801 | 989,750 |
| 40769146 | Heparin unfractionated [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.800 | 168,540 |
| 3036779 | HLA-B27 [Presence] by NAA with probe detection | LOINC | TRUE |  | 0.799 | 147,360 |
| 3011028 | Thiodiglycolate/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*3 | 0.799 | 0 |
| 649102 | HLA-B27 [Measurement] in Blood or Tissue | LOINC | FALSE |  | 0.799 | 0 |
| 3043136 | Platelet factor 4 [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.798 | 32,850 |
| 40765092 | Chromosome analysis panel - Amniotic fluid by G-banded | LOINC | TRUE |  | 0.797 | 0 |
| 3045535 | Isoleucine/Creatinine [Mass Ratio] in 24 hour Urine | LOINC | TRUE | /10*3 | 0.796 | 0 |
| 3052285 | Heparin cofactor II Ag [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.796 | 0 |
| 1259758 | HLA-B gene.g.31431780T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.796 | 0 |
| 3044268 | Uranium/Creatinine [Mass Ratio] in Urine | LOINC | TRUE | /10*6 | 0.796 | 0 |
| 3024856 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.796 | 149,080 |
| 3025684 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.795 | 759,030 |
| 3004519 | Platelet factor 4 Ag [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE |  | 0.795 | 0 |
| 40765095 | Chromosome analysis.metaphase panel - Amniotic fluid by FISH | LOINC | TRUE |  | 0.795 | 0 |
| 3024865 | Alpha tocopherol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.794 | 107,400 |
| 21491432 | HLA-A*31:01 [Presence] in Blood or Tissue | LOINC | TRUE |  | 0.794 | 0 |
| 43534045 | MCM6 gene c.-13910C>T and -13915T>G [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.793 | 0 |
| 3037467 | Urinalysis macro (dipstick) panel - Urine | LOINC | TRUE |  | 0.792 | 282,360 |
| 40765091 | Chromosome analysis panel - Chorionic villus sample by G-banded | LOINC | TRUE |  | 0.788 | 0 |
| 3000481 | Estrogen+Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.787 | 0 |
| 46235518 | HTR2C gene c.-759C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.785 | 0 |
| 3964707 | CYP2C Cluster Allele [Genotype] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.783 | 0 |
| 3002252 | Warfarin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.782 | 7,750 |
| 3047496 | CFTR gene c.3849+10kbC>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.782 | 0 |
| 40761887 | Phytonadione [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.781 | 1,110 |
| 3049793 | Tocopherols [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.778 | 3,200 |
| 3011422 | Epithelial cells [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.777 | 3,506,920 |
| 37020870 | LPA gene.c.3947+467T>C [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.776 | 0 |
| 3008898 | HLA-B27 [Presence] | LOINC | TRUE |  | 0.776 | 218,980 |
| 3025608 | Heparin neutralization [Presence] in Platelet poor plasma | LOINC | TRUE |  | 0.776 | 1,220 |
| 40765098 | Chromosome analysis overall interpretation Qualitative | LOINC | TRUE |  | 0.773 | 5,030 |
| 37473907 | Vitamin K molar concentration in plasma | SNOMED | FALSE |  | 0.772 | 0 |
| 3047640 | CFTR gene c.711+1G>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.772 | 0 |
| 1259562 | CYP3A4 gene c.6C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.771 | 0 |
| 46235495 | CYP1A2 gene c.-729C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.770 | 0 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.770 | 1,440 |
| 46236024 | Chromosome analysis basic associated observations panel - Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.770 | 0 |
| 3029715 | Chromosome analysis.interphase [Interpretation] in Bone marrow by FISH Narrative | LOINC | TRUE |  | 0.768 | 9,850 |
| 3051710 | Genetic variant allelic state [Type] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.767 | 0 |
| 3039353 | Urinalysis microscopic panel - Urine Qualitative by Automated | LOINC | TRUE |  | 0.766 | 225,450 |
| 4173097 | Estrogen-progesterone receptor assay measurement | SNOMED | TRUE |  | 0.766 | 0 |
| 3007561 | Coenzyme Q10 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.764 | 41,120 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.764 | 4,080 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.763 | 3,700 |
| 3051038 | Chromosome [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.762 | 20,870 |
| 3010479 | Ambulatory cardiac rhythm monitor (Holter) study | LOINC | TRUE |  | 0.761 | 19,190 |
| 3038713 | GJB1 gene allele 1 [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.760 | 0 |
| 3017064 | Microcytes [Presence] in Urine by Light microscopy | LOINC | TRUE |  | 0.759 | 7,980 |
| 40762143 | Chromosome analysis.interphase [Interpretation] in Specimen by FISH Narrative | LOINC | TRUE |  | 0.758 | 8,070 |
| 3001745 | CBS gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.758 | 3,440 |
| 3000821 | NB gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.757 | 0 |
| 36032166 | Retinol and Alpha tocopherol panel - Serum or Plasma | LOINC | TRUE |  | 0.757 | 0 |
| 40766804 | Karyotype [Identifier] in Chorionic villus sample Narrative | LOINC | TRUE |  | 0.755 | 0 |
| 40761557 | Bladder cells [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.755 | 0 |
| 1002418 | Chromosome analysis in Blood or Tissue by Microarray | LOINC | TRUE |  | 0.754 | 0 |
| 3023785 | HLA-B57(17) [Presence] | LOINC | TRUE |  | 0.753 | 0 |
| 35953767 | APOE (apolipoprotein E) gene variant measurement | OMOP Genomic | FALSE |  | 0.753 | 0 |
| 3040687 | GJB1 gene allele 2 [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.753 | 0 |
| 40759286 | CYP2C9 gene allele 3 [Identifier] in Blood by Molecular genetics method Nominal | LOINC | TRUE |  | 0.752 | 2,230 |
| 3029361 | Urinalysis dipstick panel - Urine by Automated test strip | LOINC | TRUE |  | 0.751 | 2,371,690 |
| 4043099 | Urine microscopy: epithelial cells | SNOMED | TRUE |  | 0.751 | 46,600 |
| 3049852 | CYBB gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.751 | 0 |
| 3042800 | 7-Dehydrocholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.750 | 0 |
| 3003289 | Progesterone receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.750 | 4,870 |
| 4042255 | Urine Microscopy: white cells | SNOMED | TRUE |  | 0.750 | 3,127,090 |
| 42537964 | HLA-B*57:01 detected | SNOMED | TRUE |  | 0.749 | 0 |
| 40761085 | HLA-B*15:02 [Presence] | LOINC | TRUE |  | 0.749 | 0 |
| 1450298 | Count of epithelial cells in mid-stream urine by microscopy | SNOMED | TRUE |  | 0.749 | 0 |
| 3022113 | Urinalysis microscopic panel - Urine sediment | LOINC | TRUE |  | 0.748 | 3,119,440 |
| 37174426 | Epithelial cells in mid-stream urine microscopy qualitative result | SNOMED | TRUE |  | 0.748 | 0 |
| 1260013 | Apolipoprotein E phenotype [Identifier] in Plasma by LC/MS/MS | LOINC | TRUE |  | 0.748 | 0 |
| 3040311 | Epithelial cells.non-squamous [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.747 | 7,580 |
| 40758369 | HBB gene c.251G>A [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.744 | 0 |
| 4306238 | Serum vitamin K measurement | SNOMED | TRUE |  | 0.744 | 0 |
| 40766810 | Karyotype [Identifier] in Amniotic fluid Narrative | LOINC | TRUE |  | 0.743 | 0 |
| 3000593 | Cobalamin (Vitamin B12) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.741 | 25,971,160 |
| 4133684 | Apolipoprotein E genotype determination | SNOMED | TRUE |  | 0.741 | 0 |
| 3024120 | Thiamine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.741 | 103,840 |
| 3037564 | HLA-B67 [Presence] | LOINC | TRUE |  | 0.741 | 0 |
| 40758367 | HBA2 gene c.429A>T [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.740 | 0 |
| 40759285 | CYP2C9 gene allele 2 [Identifier] in Blood by Molecular genetics method Nominal | LOINC | TRUE |  | 0.739 | 2,230 |
| 3004390 | Estrogen receptor [Interpretation] in Tissue | LOINC | TRUE |  | 0.738 | 4,480 |
| 3028484 | HLA-B27 related Ag [Presence] | LOINC | TRUE |  | 0.738 | 5,120 |
| 40760139 | Urinalysis dipstick W Reflex Microscopic panel - Urine | LOINC | TRUE |  | 0.737 | 267,200 |
| 37019633 | U Ag inferred phenotype [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.735 | 0 |
| 40758370 | HBB gene c.19G>A [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.734 | 0 |
| 3040541 | Urinalysis other formed elements panel - Urine by Computer assisted method | LOINC | TRUE |  | 0.733 | 0 |
| 3006615 | Calciferol (Vit D2) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.732 | 1,995,740 |
| 40766801 | Cells karyotyped.total [#] in Chorionic villus sample | LOINC | TRUE | 1 | 0.731 | 0 |
| 40766807 | Cells karyotyped.total [#] in Amniotic fluid | LOINC | TRUE | 1 | 0.731 | 0 |
| 3032978 | Calcidiol and Calciferol panel - Serum or Plasma | LOINC | TRUE |  | 0.729 | 10,110 |
| 4020127 | Vitamin K measurement | SNOMED | TRUE |  | 0.729 | 149,060 |
| 44816941 | Coenzyme Q10 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.729 | 0 |
| 3041343 | Estrogen receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.729 | 11,420 |
| 40758283 | Biotinidase panel - Serum or Plasma | LOINC | TRUE |  | 0.727 | 0 |
| 3037334 | Vitamin D+Metabolites [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.726 | 1,559,310 |
| 36204323 | Chromosome analysis in Amniotic fluid or Chorionic villus sample by Microarray | LOINC | TRUE |  | 0.726 | 0 |
| 21494138 | Phytanate and pristanate panel - Serum or Plasma | LOINC | TRUE |  | 0.724 | 0 |
| 1469700 | Breast cancer molecular subtype in Tissue by Prosigna Nominal | LOINC | TRUE |  | 0.723 | 0 |
| 46257431 | Oncology (breast), mRNA analysis of 58 genes using hybrid capture, on formalin-fixed paraffin-embedded (FFPE) tissue, prognostic algorithm reported as a risk score (Deprecated) | CPT4 | TRUE |  | 0.715 | 0 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.715 | 136,230 |
| 3001019 | Free T4 and TSH panel - Serum or Plasma | LOINC | TRUE |  | 0.713 | 926,070 |
| 36660707 | Vitamin B6 and metabolites panel - Serum or Plasma | LOINC | TRUE |  | 0.711 | 0 |
| 3042945 | Cardiac monitor interpretation Narrative | LOINC | TRUE |  | 0.710 | 0 |
| 3032166 | Volatiles panel - Serum or Plasma | LOINC | TRUE |  | 0.710 | 0 |
| 36203795 | Cancer pathology panel - Breast cancer specimen by CAP cancer protocols | LOINC | TRUE |  | 0.710 | 0 |
| 46234856 | Breast cancer 10-year risk of distant recurrence panel by Prosigna | LOINC | TRUE |  | 0.704 | 0 |
| 3020855 | Comparison study [Interpretation] by EKG | LOINC | TRUE |  | 0.699 | 0 |
| 3041608 | Progesterone receptor Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.699 | 11,390 |
| 2721222 | Gene expression profiling panel for use in the management of breast cancer treatment | HCPCS | TRUE |  | 0.699 | 92,790 |
| 3016794 | Cells.estrogen receptor/cells in Tissue by Immune stain | LOINC | TRUE | % | 0.693 | 7,310 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.692 | 0 |
| 3022156 | Cells.progesterone receptor/cells in Tissue by Immune stain | LOINC | TRUE | % | 0.692 | 7,340 |
| 37174421 | Status of progesterone receptor stain in control cells by immunohistochemistry | SNOMED | TRUE |  | 0.691 | 0 |
| 1616849 | Chromosome analysis in Products of Conception by Microarray | LOINC | TRUE |  | 0.688 | 0 |
| 725102 | Oncology (breast), mRNA gene expression profiling by hybrid capture of 58 genes (50 content and 8 housekeeping), utilizing formalin-fixed paraffin-embedded tissue, algorithm reported as a recurrence risk score | CPT4 | TRUE |  | 0.685 | 2,410 |
| 46236490 | Tumor morphology panel Cancer | LOINC | TRUE |  | 0.681 | 0 |
| 927154 | Oncology (breast), mRNA, gene expression profiling by real-time RT-PCR of 11 genes (7 content and 4 housekeeping), utilizing formalin-fixed paraffin-embedded tissue, algorithms reported as percentage risk for metastatic recurrence and likelihood of ben... | CPT4 | TRUE |  | 0.680 | 7,830 |
| 1259975 | Breast Cancer recurrence risk multigene analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.680 | 0 |
| 3003981 | EKG Study observation overall (narrative) | LOINC | TRUE |  | 0.672 | 425,600 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.658 | 19,566,170 |
| 3009544 | EKG Study overall | LOINC | TRUE |  | 0.654 | 0 |
| 3037088 | Myocardial ischemia [Interpretation] by EKG | LOINC | TRUE |  | 0.646 | 0 |
| 4234466 | Cardiovascular stress test interpretation | SNOMED | TRUE |  | 0.645 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.644 | 0 |
| 3014761 | Prosthetic cardiac pacemaker [Interpretation] by EKG | LOINC | TRUE |  | 0.644 | 0 |
| 43533728 | Pathology report preliminary diagnosis [Interpretation] in Specimen | LOINC | TRUE |  | 0.643 | 716,020 |
| 3030243 | Pathologist interpretation of Specimen tests | LOINC | TRUE |  | 0.638 | 80,820 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.633 | 0 |
| 40765093 | Chromosome analysis panel - Products of Conception by G-banded | LOINC | TRUE |  | 0.626 | 0 |
| 3037993 | Fetal Narrative [Interpretation] Study observation.general transvaginal 1st trimester US | LOINC | TRUE |  | 0.626 | 0 |
| 3010134 | Fetal [Interpretation] Study observation general US | LOINC | TRUE |  | 0.625 | 0 |
| 46237006 | Karyotype [Identifier] in Products of Conception Nominal | LOINC | TRUE |  | 0.624 | 0 |
| 1617280 | Sex [Type] in Products of Conception by Molecular genetics method | LOINC | TRUE |  | 0.620 | 0 |
| 36769612 | Abdomen | Cancer Modifier | TRUE |  | 0.620 | 0 |
| 36305536 | Placenta examination findings Document | LOINC | TRUE |  | 0.616 | 0 |
| 3025013 | Fetal Abdomen [Area] Cross section derived by US | LOINC | TRUE |  | 0.572 | 0 |
| 3009218 | Diagnosis Abdomen | LOINC | TRUE |  | 0.569 | 0 |
| 46287261 | Young Townson FootSkin Scale for Diabetic Neuropathy | SNOMED | TRUE |  | 0.538 | 0 |
| 4265866 | Skin antibody measurement | SNOMED | TRUE |  | 0.529 | 0 |
| 36685542 | Young Townson FootSkin Hydration Scale for Diabetic Neuropathy level | SNOMED | TRUE |  | 0.528 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4734 | -irtosolututkimus |  |  | 123 | 99 | 100% | name | 100 |  |  | A[18] |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Cyto stain |
| 4735 | am-kromos |  |  | 206 | 194 | 95% | name | 100 |  |  | N[47] |  | Am-Kromosomitutkimus |  | Amniotic fluid |  | Chromosome analysis [Interpretation] in Amniotic fluid |
| 4736 | b-apoe-d |  |  | 213 | 199 | 100% | name | 100 |  |  | N[44] |  | B -Apolipoproteiini E, DNA-tutkimus |  | Blood | DNA test | APOE gene allele [Identifier] in Blood by Molecular genetics method |
| 4737 | b-dm2alld |  |  | 158 | 157 | 89% | name | 100 |  |  | A[13] |  | B -Dystrofia myotonica tyyppi 2 (DM2), ZNF9-geenin toistojakson alleelikokojen DNA-tutkimus |  | Blood |  | CNBP gene alleles [Identifier] in Blood or Tissue by Molecular genetics method |
| 4738 | b-fii-d | form | form | 138 | 135 | 2% | name+unit | 100 |  |  |  |  | B -Protrombiinigeeni, DNA-tutkimus |  | Blood | DNA test | F2 gene c.*97G>A [Identifier] in Blood or Tissue by Molecular genetics method |
| 4739 | b-fii-d |  |  | 8081 | 7264 | 98% | name | 100 |  |  | N[1797] | NEG <1% | B -Protrombiinigeeni, DNA-tutkimus |  | Blood | DNA test | F2 gene c.*97G>A [Presence] in Blood or Tissue by Molecular genetics method |
| 4740 | b-frax-d |  |  | 366 | 358 | 100% | name | 100 |  |  | N[67] |  | B -Fragiili-X,-FMR1-geenin DNA-tutkimus |  | Blood | DNA test | FMR1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 4741 | b-hepartp | u/ml | u/ml | 128 | 113 | 23% | name+unit+values | 3.12 | [0, 0, 0.02, 0.03, 0.04, 0.06, 0.1, 0.23, 0.87] |  | N[54] |  | B -Hepariinitrombosytopeniatutkimus |  | Blood |  | Heparin platelet factor 4 Ab [Units/volume] in Serum or Plasma |
| 4742 | b-hepartp |  |  | 407 | 339 | 72% | name | 97.54 |  |  | N[89] | POS 11%, NEG 47% | B -Hepariinitrombosytopeniatutkimus |  | Blood |  | Heparin platelet factor 4 Ab [Presence] in Serum or Plasma |
| 4743 | b-hlaabac |  |  | 122 | 120 | 100% | name | 100 |  |  | N[20] |  | B -Abacavir-yliherkkyys, HLA-assosiaatio, DNA-tutkimus |  | Blood |  | HLA-B*57:01 [Presence] in Blood by Molecular genetics method |
| 4744 | b-hnpcy-d |  |  | 186 | 180 | 100% | name | 100 |  |  | N[45] |  | B -Periytyvä ei-polypoottinen paksusuolisyöpä (HNPCC), MLH1-, MSH2- tai MSH6-geenin yksittäisen mutaation DNA-tutkimus |  | Blood | DNA test | MLH1 and MSH2 and MSH6 gene mutations [Identifier] in Blood or Tissue by Molecular genetics method |
| 4745 | b-nphs1-d |  |  | 272 | 263 | 100% | name | 100 |  |  | N[6] |  | B -Kongenitaali nefroosi (CNF), kahden NPHS1-geenin valtamutaation DNA-tutkimus |  | Blood | DNA test | NPHS1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 4746 | b-protrombiinigeeni,dna-tutkimus |  |  | 203 | 183 | 100% | name | 100 |  |  | N[12] |  |  |  | Blood |  | F2 gene c.*97G>A [Presence] in Blood or Tissue by Molecular genetics method |
| 4747 | bf-bronkuseritteenirtosolututkimus |  |  | 297 | 196 | 100% | name | 100 |  |  | A[16] |  |  |  | Bronchial fluid |  | Microscopic observation [Identifier] in Bronchial fluid by Cyto stain |
| 4748 | bronkuseritteenirtosolututkimus |  |  | 194 | 166 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Bronchial fluid by Cyto stain |
| 4749 | cv-kromos |  |  | 202 | 190 | 97% | name | 100 |  |  | N[21] |  | Cv-Kromosomitutkimus |  | Chorionic villus |  | Chromosome analysis [Interpretation] in Chorionic villus |
| 4750 | ena,seulontatutkimus |  |  | 271 | 241 | 100% | name | 100 |  |  | N[80];A[27] | POS 21%, NEG 65% |  |  |  |  | Extractable nuclear Ab [Presence] in Serum |
| 4751 | ex-syto |  |  | 496 | 217 | 100% | name | 100 |  |  | N[94] |  | Ex-Ysköksen irtosolututkimus |  | Expectorate (sputum) |  | Microscopic observation [Identifier] in Sputum by Cyto stain |
| 4752 | glukoosi,plasmasta,osatutkimus | mmol/l | mmol/l | 297 | 99 | 100% | name+unit+values | 0 | [4.7, 4.9, 5.2, 5.7, 6.2, 6.5, 7.1, 7.9, 9.4] |  |  |  |  |  |  |  | Glucose [Moles/volume] in Serum or Plasma |
| 4753 | gynegologinenirtosolututkimus |  |  | 239 | 177 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 4754 | irtosolututkimus |  |  | 158 | 136 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Specimen by Cyto stain |
| 4755 | k-vitamiinitk1jak2,pakettitutkimus |  |  | 211 | 174 | 100% | name | 100 |  |  |  |  |  |  |  |  | Vitamin K1 and K2 panel - Serum or Plasma |
| 4756 | k1-vitamiini(fyllokinoni)osatutkimus | ug/l | ug/l | 195 | 162 | 95% | name+unit+values | 0 | [0.15, 0.22, 0.28, 0.36, 0.44, 0.52, 0.7, 0.88, 1.49] |  | N[162] |  |  |  |  |  | Vitamin K1 [Mass/volume] in Serum or Plasma |
| 4757 | k2-vitamiini,menakinoni-4(mk4)osatutkimus | ug/l | ug/l | 203 | 165 | 94% | name+unit+values | 0 | [0.14, 0.16, 0.2, 0.23, 0.26, 0.3, 0.34, 0.44, 0.57] |  | N[194] |  |  |  |  |  | Menaquinone-4 [Mass/volume] in Serum or Plasma |
| 4758 | k2-vitamiini,menakinoni-7(mk7)osatutkimus | ug/l | ug/l | 185 | 151 | 85% | name+unit+values | 0 | [0.13, 0.16, 0.2, 0.24, 0.32, 0.41, 0.73, 1.37, 2.69] |  | N[133] |  |  |  |  |  | Menaquinone-7 [Mass/volume] in Serum or Plasma |
| 4759 | kolesteroli,lowdensitylipoproteiinit(ldl)/lipidit(4599fp-kol-ldl/lipidit),osatutkimus | mmol/l | mmol/l | 270 | 246 | 100% | name+unit+values | 0 | [1.8, 2.3, 2.5, 2.7, 2.9, 3.2, 3.4, 3.7, 4.2] | AF[0,3] AM[0,3] | N[145];A[125] |  |  |  |  |  | Cholesterol.in LDL [Moles/volume] in Serum or Plasma |
| 4760 | koti-holtertutkimus |  |  | 214 | 190 | 100% | name | 100 |  |  |  |  |  |  |  |  | Holter monitor study [Interpretation] |
| 4761 | kreatiniiniplasmasta,osatutkimus | umol/l | umol/l | 173 | 79 | 100% | name+unit+values | 0 | [56, 62, 67, 71, 76, 81, 88, 94, 103] | AF[50,90] AM[60,100] | N[137];A[36] |  |  |  |  |  | Creatinine [Moles/volume] in Serum or Plasma |
| 4762 | kudosantigeenib27,dna-tutkimus |  |  | 119 | 115 | 100% | name | 100 |  |  | A[17] | POS 24%, NEG 76% |  |  |  |  | HLA-B27 [Presence] in Blood by Molecular genetics method |
| 4763 | laktoosi-intoleranssi,dna-tutkimus |  |  | 194 | 184 | 100% | name | 100 |  |  | N[37] |  |  |  |  |  | LCT gene c.-13910C>T [Identifier] in Blood or Tissue by Molecular genetics method |
| 4764 | laktoosi-intoleranssi,dna-tutkimus,verestä |  |  | 211 | 190 | 100% | name | 100 |  |  |  |  |  |  |  |  | LCT gene c.-13910C>T [Identifier] in Blood or Tissue by Molecular genetics method |
| 4765 | lisätutkim |  |  | 179 | 166 | 100% | name | 100 |  |  | N[6];A[58] |  |  |  |  |  |  |
| 4766 | ohutneulabiopsiatutkimus |  |  | 286 | 206 | 100% | name | 100 |  |  | A[8] |  |  |  |  |  | Microscopic observation [Identifier] in Fine needle aspirate by Cyto stain |
| 4767 | osatutkimus |  |  | 113 | 96 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 4768 | peritoneaalinesteenirtosolututkimus |  |  | 119 | 94 | 100% | name | 100 |  |  | A[8] |  |  |  |  |  | Microscopic observation [Identifier] in Peritoneal fluid by Cyto stain |
| 4769 | pf-pleuranesteenirtosolututkimus |  |  | 195 | 115 | 100% | name | 100 |  |  | A[30] |  |  |  | Pleural fluid |  | Microscopic observation [Identifier] in Pleural fluid by Cyto stain |
| 4770 | pleuranesteenirtosolututkimus |  |  | 263 | 174 | 100% | name | 100 |  |  | A[12] |  |  |  |  |  | Microscopic observation [Identifier] in Pleural fluid by Cyto stain |
| 4771 | protrombiinigeeni,dna-tutkimus |  |  | 118 | 87 | 100% | name | 100 |  |  |  |  |  |  |  |  | F2 gene c.*97G>A [Presence] in Blood or Tissue by Molecular genetics method |
| 4772 | pt-gynekol.irtosolututk |  |  | 350 | 326 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 4773 | s-enaabjatkotutkimus |  |  | 116 | 78 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Extractable nuclear Ab panel - Serum |
| 4774 | s-kolesteroliosatutkimus | mmol/l | mmol/l | 211 | 157 | 100% | name+unit+values | 0 | [3.7, 4.1, 4.6, 4.8, 5, 5.3, 5.7, 6.2, 6.6] | AF[0,5] AM[0,5] | N[107];A[104] |  |  |  | Serum |  | Cholesterol [Moles/volume] in Serum or Plasma |
| 4775 | s-triglyseriditosatutkimus | mmol/l | mmol/l | 212 | 157 | 100% | name+unit+values | 0 | [0.8, 0.9, 1.1, 1.3, 1.4, 1.6, 2, 2.5, 3.3] |  | N[159];A[53] |  |  |  | Serum |  | Triglyceride [Moles/volume] in Serum or Plasma |
| 4776 | sk-kromos |  |  | 159 | 148 | 100% | name | 100 |  |  | N[30] |  | Sk-Kromosomitutkimus |  | Skin |  | Chromosome analysis [Interpretation] in Skin |
| 4777 | sk-padnerv |  |  | 214 | 205 | 100% | name | 100 |  |  |  |  | Sk-Ihohermotutkimus |  | Skin |  | Intraepidermal nerve fiber density in Skin |
| 4778 | tb1(b-tbifngosatutkimus) |  |  | 187 | 178 | 100% | name | 100 |  |  |  | NEG 96% |  |  |  |  | Mycobacterium tuberculosis stimulated gamma interferon [Presence] in Blood |
| 4779 | tb2(b-tbifngosatutkimus) |  |  | 185 | 177 | 96% | name | 100 |  |  |  |  |  |  |  |  | Mycobacterium tuberculosis stimulated gamma interferon in Blood |
| 4780 | ts-abortti |  |  | 341 | 325 | 100% | name | 100 |  |  | N[52] |  | Ts-Aborttikudoksen dissektiotutkimus |  | Tissue |  | Pathology study [Interpretation] in Products of conception |
| 4781 | ts-elektronimikrosk.tutk.edeltävämuovil.valomikrosk.tutkimus |  |  | 107 | 101 | 100% | name | 100 |  |  | N[15] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Light microscopy |
| 4782 | ts-kromos |  |  | 336 | 309 | 100% | name | 100 |  |  |  |  | Ts-Kromosomitutkimus |  | Tissue |  | Chromosome analysis [Interpretation] in Tissue |
| 4783 | ts-ohutneulabiopsiatutkimus |  |  | 172 | 107 | 100% | name | 100 |  |  | A[8] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Fine needle aspirate by Cyto stain |
| 4784 | ts-ohutneulatutkimus |  |  | 233 | 151 | 100% | name | 100 |  |  | N[16];A[11] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Fine needle aspirate by Cyto stain |
| 4785 | ts-reseptoritutkimus |  |  | 153 | 126 | 100% | name | 100 |  |  |  |  |  |  | Tissue |  | Estrogen and Progesterone receptor panel - Tissue |
| 4786 | ts-rintasyövänennustekijätutkimus |  |  | 249 | 229 | 100% | name | 100 |  |  | N[52] |  |  |  | Tissue |  | Breast cancer prognostic panel - Tissue |
| 4787 | u-asetoniaineet(kval),osatutkimus |  |  | 212 | 82 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Ketones [Presence] in Urine |
| 4788 | u-i/u-kreaosatutkimus | ug/g | ug/g | 129 | 113 | 100% | name+unit+values | 0 | [50, 67, 85, 100, 119, 148, 204, 265, 635] |  | N[129] |  |  |  | Urine |  | Iodine/Creatinine [Mass Ratio] in Urine |
| 4789 | u-proteiini(kval),osatutkimus |  |  | 211 | 82 | 100% | name | 91.94 |  |  | N[184];A[27] | POS 13%, NEG 87% |  |  | Urine |  | Protein [Presence] in Urine |
| 4790 | u-solu,osatutkimus |  |  | 175 | 121 | 100% | name | 100 |  |  | N[161] |  |  |  | Urine |  | Cells in Urine by Microscopy |
| 4791 | u-tutk-3 |  |  | 456 | 333 | 100% | name | 100 |  |  | N[15] |  | U -Virtsatutkimus 3 |  | Urine |  | Urinalysis complete panel - Urine |
| 4792 | ut-syto |  |  | 488 | 421 | 100% | name | 100 |  |  |  |  | Ut-Kohdun irtosolututkimus |  | Uterus (womb) |  | Microscopic observation [Identifier] in Uterus by Cyto stain |
| 4793 | ylävatsalaajatutkimus |  |  | 180 | 177 | 100% | name | 100 |  |  |  |  |  |  |  |  | US Abdomen.upper |

