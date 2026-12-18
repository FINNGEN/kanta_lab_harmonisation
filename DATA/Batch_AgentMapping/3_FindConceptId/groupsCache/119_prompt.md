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
Here is group 119.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3044889 | 12 lead EKG panel | LOINC | TRUE |  | 1.000 | 349,550 |
| 3006363 | Amphetamines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 1.000 | 633,900 |
| 3009508 | Creatinine [Moles/volume] in Urine | LOINC | TRUE | mmol/L | 1.000 | 880,220 |
| 3028531 | Enolase.neuron specific [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 29,420 |
| 3013115 | Eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 1.000 | 255,264,390 |
| 3006504 | Eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 267,035,210 |
| 3001893 | Eosinophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 64,780 |
| 3030793 | Esophageal manometry study | LOINC | TRUE |  | 1.000 | 0 |
| 3044643 | HFE gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 54,790 |
| 3014326 | Insulin-like growth factor-I [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 17,620 |
| 3048822 | levETIRAcetam [Moles/volume] in Serum or Plasma | LOINC | TRUE | mol/L | 1.000 | 4,960 |
| 3029187 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 2,860,760 |
| 3008295 | Osmolality of Serum or Plasma | LOINC | TRUE | mmol/kg | 1.000 | 39,991,130 |
| 3026782 | Osmolality of Urine | LOINC | TRUE | mmol/kg | 1.000 | 1,849,520 |
| 3051698 | Osmolality of Urine by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 1.000 | 18,180 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,120 |
| 21493451 | Spirometry panel | LOINC | TRUE |  | 1.000 | 0 |
| 37020818 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,630 |
| 3019083 | Insulin-like growth factor [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.978 | 3,940 |
| 3003017 | Amphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.974 | 159,220 |
| 3025684 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.971 | 759,030 |
| 3001784 | Prostate Specific Ag Free/Prostate specific Ag.total in Serum or Plasma | LOINC | TRUE | % | 0.970 | 2,174,130 |
| 3011371 | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.969 | 565,760 |
| 44816808 | CXCL13 Ag [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.968 | 0 |
| 21493470 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.968 | 69,620 |
| 3007104 | Heparinoid [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.965 | 8,520 |
| 3007164 | IgA [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.962 | 4,188,400 |
| 3029435 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.961 | 1,930 |
| 648637 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.957 | 0 |
| 3040905 | Dermatophagoides sp IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.956 | 6,820 |
| 42529224 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.955 | 5,650 |
| 3005791 | Eosinophil cationic protein (ECP) [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.948 | 44,250 |
| 3010034 | Eosinophils/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.948 | 34,500 |
| 3006792 | LMW Heparin [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.947 | 397,150 |
| 3028956 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.946 | 74,400 |
| 3020666 | levETIRAcetam [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.945 | 163,730 |
| 42870364 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ng/L | 0.944 | 4,964,660 |
| 40760485 | Enolase.neuron specific [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.944 | 16,960 |
| 1469712 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ng/L | 0.941 | 0 |
| 3012002 | Dermatophagoides microceras IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.941 | 0 |
| 1091300 | Yersinia enterocolitica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 40771903 | t(9;22)(q34.1;q11)(ABL1,BCR) b3a2 fusion transcript/control transcript (International Scale) in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.940 | 0 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 25,690 |
| 3049207 | Fetal Trisomy 21 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.939 | 248,480 |
| 3050361 | Neisseria gonorrhoeae DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.939 | 50,650 |
| 44786869 | Apixaban [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.939 | 0 |
| 3004338 | Enolase.neuron specific [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.938 | 0 |
| 40771902 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript/control transcript (International Scale) in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.938 | 6,700 |
| 3049056 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | 1 | 0.937 | 12,020 |
| 3015834 | Enolase.neuron specific [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.936 | 1,530 |
| 3013273 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.935 | 397,450 |
| 649308 | Natriuretic peptide.B prohormone N-Terminal [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.935 | 0 |
| 3013314 | Amphetamines [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.933 | 0 |
| 3045028 | Neisseria gonorrhoeae rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 3,986,310 |
| 42868526 | Granulocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 42529225 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.932 | 0 |
| 3052427 | Insulin-like growth factor-I [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.929 | 4,600 |
| 3043238 | Trisomy 21 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.929 | 253,240 |
| 3013321 | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.928 | 59,550 |
| 3021453 | Eosinophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.926 | 1,803,510 |
| 3004398 | Amphetamines [Identifier] in Urine by Confirmatory method | LOINC | TRUE |  | 0.925 | 0 |
| 3041559 | t(9;22)(q34.1;q11)(ABL1,BCR) b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.925 | 25,960 |
| 3034222 | Amphetamines [Presence] in Urine by SAMHSA confirm method | LOINC | TRUE |  | 0.924 | 0 |
| 3015956 | Eosinophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.923 | 4,637,190 |
| 21492663 | Yersinia enterocolitica recN gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.922 | 54,340 |
| 3039381 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.922 | 25,960 |
| 36304353 | Dermatophagoides pteronyssinus recombinant (rDer p) 1 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.922 | 0 |
| 40760140 | CBC W Auto Differential panel - Blood | LOINC | TRUE |  | 0.921 | 613,875,770 |
| 36031188 | Dermatophagoides pteronyssinus recombinant (rDer p) 23 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.920 | 0 |
| 40758277 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2+b3a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.920 | 11,600 |
| 3010457 | Eosinophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.920 | 169,163,810 |
| 40764191 | Aquaporin 4 water channel Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 3,950 |
| 3017626 | IgA.secretory [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.919 | 0 |
| 3028615 | Eosinophils [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.917 | 153,493,630 |
| 3042391 | t(9;22)(q34.1;q11)(ABL1,BCR) e1a2 fusion transcript/control transcript [# Ratio] in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.917 | 28,840 |
| 3000866 | Neisseria gonorrhoeae DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.916 | 42,370 |
| 1469767 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Body fluid by Immunoassay | LOINC | TRUE | ng/L | 0.916 | 0 |
| 3049111 | Enolase.neuron specific [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.916 | 0 |
| 44816906 | t(9;22)(q34.1;q11)(ABL1,BCR) b2a2 fusion transcript [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.914 | 0 |
| 3009932 | Eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.914 | 1,283,810 |
| 3033848 | Amphetamines [Presence] in Meconium by Confirmatory method | LOINC | TRUE |  | 0.914 | 0 |
| 3049473 | Enolase.neuron specific [Mass/volume] in Serum or Plasma by Radioimmunoassay (RIA) | LOINC | TRUE | ug/L | 0.914 | 0 |
| 21494265 | Dermatophagoides pteronyssinus native (nDer p) 2 IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.913 | 0 |
| 3037491 | Amphetamines [Mass/volume] in Urine by Confirmatory method | LOINC | TRUE | ug/L | 0.912 | 8,260 |
| 3002272 | Eosinophils/Leukocytes in Specimen | LOINC | TRUE | % | 0.912 | 1,650 |
| 40771131 | Aquaporin 4 water channel IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.911 | 27,330 |
| 42870589 | Drugs of abuse panel - Urine by Screen method | LOINC | TRUE |  | 0.911 | 71,900 |
| 40757581 | CYP2C9 and VKORC1 panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.911 | 0 |
| 3012579 | Amphetamines [Presence] in Unknown substance by Confirmatory method | LOINC | TRUE |  | 0.911 | 0 |
| 3003510 | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.909 | 1,186,050 |
| 40768810 | Amphetamine [Presence] in Serum or Plasma by Confirmatory method | LOINC | TRUE |  | 0.909 | 0 |
| 3047712 | IgA [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.908 | 9,720 |
| 3014028 | Methamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.908 | 155,360 |
| 3013539 | Creatinine [Moles/volume] in 24 hour Urine | LOINC | TRUE | umol/L | 0.908 | 6,710 |
| 40762887 | Creatinine [Moles/volume] in Blood | LOINC | TRUE | umol/L | 0.907 | 192,550 |
| 46235244 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.904 | 0 |
| 3011007 | Insulin-like growth factor-II [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.904 | 42,820 |
| 3021257 | Drugs of abuse 5 panel - Urine | LOINC | TRUE |  | 0.899 | 83,690 |
| 3046703 | Aquaporin 4 water channel IgG Ab [Units/volume] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 10*3.[arb'U]/L | 0.899 | 8,440 |
| 3042779 | Enolase.neuron specific [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ug/L | 0.899 | 1,850 |
| 3019298 | Eosinophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.899 | 89,410 |
| 3024856 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.898 | 149,080 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.897 | 20,710 |
| 3033270 | Neisseria gonorrhoeae DNA [Presence] in Specimen from Donor by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 43055410 | Prostate Specific Ag Free/Prostate specific Ag.total [Pure mass fraction] in Serum or Plasma | LOINC | TRUE |  | 0.896 | 0 |
| 3007957 | LMW Heparin [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.896 | 39,720 |
| 3029869 | HBB gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.896 | 3,560 |
| 44816756 | IgA.kappa [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.895 | 2,270 |
| 40769146 | Heparin unfractionated [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.894 | 168,540 |
| 40760299 | Neisseria gonorrhoeae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 36032175 | Neisseria gonorrhoeae DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.893 | 165,820 |
| 3042761 | Neisseria gonorrhoeae DNA [Presence] in Specimen by Probe with signal amplification | LOINC | TRUE |  | 0.893 | 44,690 |
| 647727 | Enolase.neuron specific [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.893 | 0 |
| 40759242 | IgA [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.893 | 0 |
| 3026726 | Creatinine [Moles/volume] in Specimen | LOINC | TRUE | umol/L | 0.893 | 17,660 |
| 3021479 | IgA [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.893 | 14,020 |
| 3032084 | Eosinophils [#/volume] in Body fluid | LOINC | TRUE | 10*9/L | 0.892 | 1,335,220 |
| 4049641 | Esophageal manometry | SNOMED | TRUE |  | 0.892 | 28,870 |
| 3045452 | LMW Heparin [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.892 | 75,490 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.890 | 67,960 |
| 43055442 | Apixaban [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.890 | 1,020 |
| 21490587 | Arterial blood temperature | LOINC | TRUE |  | 0.889 | 0 |
| 1469653 | Neisseria gonorrhoeae DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.889 | 0 |
| 3023351 | European house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 529,850 |
| 44816757 | IgA.lambda [Mass/volume] in Serum or Plasma | LOINC | TRUE | g/L | 0.888 | 2,270 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.888 | 88,370 |
| 1091454 | Yersinia pseudotuberculosis complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 3032917 | Immature eosinophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.887 | 0 |
| 3036030 | Mite dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.887 | 0 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.887 | 48,290 |
| 1616308 | Escherichia coli enteropathogenic DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 3035611 | Eosinophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.886 | 31,280 |
| 3040006 | Creatinine [Moles/volume] in 12 hour Urine | LOINC | TRUE | umol/L | 0.885 | 0 |
| 40759023 | IgA [Mass/volume] in Serum by Electrophoresis | LOINC | TRUE | mg/L | 0.885 | 75,210 |
| 3011960 | Natriuretic peptide B [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.885 | 6,007,880 |
| 46234772 | IgA [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.885 | 0 |
| 3037459 | Creatinine [Moles/volume] in Body fluid | LOINC | TRUE | umol/L | 0.885 | 1,900 |
| 42870592 | CBC W Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.884 | 15,180,960 |
| 3017250 | Creatinine [Mass/volume] in Urine | LOINC | TRUE | mg/L | 0.884 | 35,760,710 |
| 1616626 | Enolase.neuron specific [Mass/volume] in Aspirate | LOINC | TRUE | ug/L | 0.884 | 0 |
| 3021940 | Eosinophils/Leukocytes in Sputum | LOINC | TRUE | % | 0.882 | 36,630 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.882 | 13,205,110 |
| 647581 | Insulin-like growth factor-I [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.881 | 0 |
| 1469649 | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 44786873 | Apixaban [Mass/volume] in Serum or Plasma by LC/MS/MS | LOINC | TRUE | ug/L | 0.880 | 0 |
| 3048400 | Enolase.neuron specific [Mass/volume] in Cerebral spinal fluid by Immunoassay | LOINC | TRUE | ug/L | 0.880 | 8,770 |
| 3040510 | Creatinine [Moles/time] in 1 hour Urine | LOINC | TRUE | mmol/(24.h) | 0.879 | 0 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.879 | 102,610 |
| 44787055 | CBC W Differential panel - Cord blood | LOINC | TRUE |  | 0.879 | 1,890 |
| 3050126 | Yersinia sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 87,540 |
| 3038830 | Creatinine [Moles/volume] in Urine --baseline | LOINC | TRUE | mmol/L | 0.878 | 0 |
| 3021147 | House dust IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.878 | 143,900 |
| 1617651 | Dermatophagoides pteronyssinus recombinant (rDer p) 1 IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.878 | 0 |
| 40763594 | HBA2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.877 | 0 |
| 3965696 | Yersinia enterocolitica DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 3031022 | Hirudin [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.876 | 0 |
| 3020564 | Creatinine [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.876 | 6,797,280 |
| 3000121 | Eosinophils/Leukocytes in Bronchial specimen | LOINC | TRUE | % | 0.876 | 9,610 |
| 40769162 | HBA1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.876 | 0 |
| 4265529 | Carbon monoxide diffusing capacity measurement | SNOMED | TRUE |  | 0.876 | 3,013,090 |
| 42868767 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.875 | 80,210 |
| 40768439 | Drugs of abuse 5 panel - Urine by Screen method | LOINC | TRUE |  | 0.875 | 13,290 |
| 3033284 | Insulin-like growth factor-I [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE | ug/L | 0.875 | 0 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.874 | 3,280 |
| 37471414 | Single breath carbon monoxide diffusing capacity | SNOMED | FALSE |  | 0.874 | 0 |
| 3007361 | Insulin-like growth factor-I [Units/volume] in Blood | LOINC | TRUE | 10*3.[iU]/L | 0.873 | 0 |
| 3966289 | Campylobacter jejuni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.872 | 0 |
| 37208784 | IgA (immunoglobulin A) mass concentration in serum | SNOMED | TRUE |  | 0.872 | 0 |
| 44787047 | Eosinophils [#/volume] in Cord blood | LOINC | TRUE | 10*9/L | 0.871 | 0 |
| 3032444 | FH gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.871 | 0 |
| 3036780 | American house dust mite IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.870 | 554,860 |
| 3002535 | Plasminogen [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3/L | 0.870 | 8,500 |
| 645606 | Chemokine (C-X3-C motif) ligand 1 [Mass/volume] in Cerebral spinal fluid | LOINC | FALSE |  | 0.870 | 0 |
| 3027955 | HFE gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.869 | 77,230 |
| 647641 | Aquaporin 4 water channel IgG Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.869 | 0 |
| 3016487 | Eosinophils/Leukocytes in Pericardial fluid by Manual count | LOINC | TRUE | % | 0.869 | 2,760 |
| 3012610 | Eosinophils/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.868 | 0 |
| 3022231 | Eosinophils/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.868 | 80,500 |
| 4091113 | Methacholine challenge | SNOMED | TRUE |  | 0.867 | 1,100 |
| 36305828 | Drugs of abuse screen W Reflex confirm panel - Urine | LOINC | TRUE |  | 0.865 | 0 |
| 1092160 | HBG2 gene mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.864 | 0 |
| 3052868 | Fetal Trisomy 18 risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.863 | 205,910 |
| 3052285 | Heparin cofactor II Ag [Units/volume] in Platelet poor plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.863 | 0 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.863 | 0 |
| 3032929 | Immature eosinophils/Leukocytes in Blood | LOINC | TRUE | % | 0.862 | 0 |
| 40762329 | Prostate Specific Ag Free/Prostate specific Ag.total in Body fluid | LOINC | TRUE | % | 0.861 | 3,770 |
| 3007922 | Insulin-like growth factor-I [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.861 | 447,590 |
| 3050687 | CBC WO Differential panel - Cord blood | LOINC | TRUE |  | 0.860 | 2,670 |
| 3006147 | Osmolality of 24 hour Urine | LOINC | TRUE | mmol/kg | 0.859 | 10,800 |
| 43534060 | CYP2D6 gene and CYP2C19 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.858 | 0 |
| 3966163 | Shigella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.858 | 0 |
| 3026898 | HFE gene.p.Cys282Tyr [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.858 | 26,220 |
| 1092152 | HBG1 gene mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.857 | 0 |
| 1616933 | Salmonella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.856 | 0 |
| 40758490 | Osmolality of Urine--baseline | LOINC | TRUE | mmol/kg | 0.855 | 0 |
| 3043414 | Insulin-like growth factor binding protein 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.854 | 0 |
| 4192939 | Drugs of abuse urine screening test | SNOMED | TRUE |  | 0.853 | 295,160 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.852 | 1,397,470 |
| 649172 | Prostate Specific Ag Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.852 | 0 |
| 37398646 | Urine osmolality | SNOMED | TRUE |  | 0.851 | 0 |
| 21493567 | CYP2C9 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.851 | 0 |
| 46235246 | Fetal Trisomy 21 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.851 | 1,960 |
| 3044429 | Aquaporin 4 water channel IgG Ab [Titer] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 1 | 0.849 | 0 |
| 3042569 | HPS1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.849 | 0 |
| 3038720 | Eosinophils [#/volume] in Body fluid by Manual count | LOINC | TRUE | 10*9/L | 0.847 | 25,700 |
| 3046426 | Aquaporin 4 water channel IgG Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.846 | 3,420 |
| 3006315 | Basophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.846 | 252,239,060 |
| 3034739 | Osmolality of Serum or Plasma by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.844 | 13,986,230 |
| 40760892 | CBC W Ordered Manual Differential panel - Blood | LOINC | TRUE |  | 0.844 | 237,200 |
| 43055139 | VKORC1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.843 | 0 |
| 3001138 | Prostate Specific Ag Free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.842 | 109,040 |
| 3035782 | levETIRAcetam [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.842 | 0 |
| 42868572 | Interleukin 13 [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.838 | 0 |
| 43533384 | Drugs of abuse panel - Blood by Screen method | LOINC | TRUE |  | 0.838 | 0 |
| 648650 | CXCL13 Ag [Mass/volume] in Serum | LOINC | FALSE |  | 0.838 | 0 |
| 46235238 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.837 | 0 |
| 3032072 | Eosinophils [#/volume] in Pleural fluid | LOINC | TRUE | 10*9/L | 0.836 | 1,110 |
| 3005377 | Eosinophils/Leukocytes in Stool | LOINC | TRUE | % | 0.836 | 0 |
| 37170859 | AQP4 (aquaporin-4) antibody arbitrary concentration in serum | SNOMED | TRUE |  | 0.836 | 0 |
| 3043107 | Immature eosinophils [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.836 | 0 |
| 21493868 | CYP3A4 and CYP3A5 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.835 | 0 |
| 40762328 | Prostate Specific Ag Free/Prostate specific Ag.total in Pleural fluid | LOINC | TRUE | % | 0.834 | 0 |
| 44816763 | Rivaroxaban [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.834 | 0 |
| 3032183 | Eosinophils [Presence] in Nose by Hansel stain | LOINC | TRUE |  | 0.834 | 0 |
| 4193226 | Osmolality measurement, urine | SNOMED | TRUE |  | 0.834 | 5,086,180 |
| 1175703 | Drugs of abuse panel - Body fluid | LOINC | TRUE |  | 0.833 | 0 |
| 3028754 | Eosinophils [Presence] in Nose by Wright stain | LOINC | TRUE |  | 0.832 | 0 |
| 37169890 | Apixaban mass concentration in plasma | SNOMED | TRUE |  | 0.830 | 0 |
| 44786875 | Dabigatran [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | ug/L | 0.829 | 0 |
| 40760208 | Eosinophil cationic protein (ECP) [Mass/volume] in Nasal fluid | LOINC | TRUE | ug/L | 0.829 | 0 |
| 3029272 | Interleukin 6 [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.829 | 0 |
| 36660577 | Edoxaban [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | ug/L | 0.828 | 0 |
| 44786872 | Fondaparinux [Mass/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | mg/L | 0.825 | 0 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.825 | 0 |
| 1002308 | Osmolality of Serum or Plasma--3 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.825 | 0 |
| 36660608 | Aquaporin 4 water channel IgG Ab [Titer] in Serum by Cell binding immunofluorescent assay | LOINC | TRUE | 1 | 0.825 | 0 |
| 40758548 | Home drug screening panel - Urine | LOINC | TRUE |  | 0.824 | 0 |
| 1002022 | Osmolality of Serum or Plasma--1 hour post fluid fast | LOINC | TRUE | mmol/kg | 0.824 | 0 |
| 36203860 | Aquaporin 4 water channel IgG Ab [Titer] in Serum or Plasma by Flow cytometry (FC) | LOINC | TRUE | 1 | 0.823 | 0 |
| 1091949 | Eosinophils/Leukocytes in Urine sediment | LOINC | TRUE | % | 0.823 | 0 |
| 1988559 | Interleukin 8 [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.823 | 0 |
| 40760141 | CBC W Reflex Manual Differential panel - Blood | LOINC | TRUE |  | 0.822 | 0 |
| 4232336 | Drug of abuse screen | SNOMED | TRUE |  | 0.822 | 0 |
| 3965452 | Osmolality of Arterial blood by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.821 | 0 |
| 1002012 | Osmolality of Serum or Plasma--2 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.821 | 0 |
| 3036349 | Prostate Specific Ag Free [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.821 | 7,430 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.820 | 73,930 |
| 1002018 | Osmolality of Serum or Plasma--4 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.820 | 0 |
| 1469682 | Chromosome analysis in Blood by Microarray | LOINC | TRUE |  | 0.818 | 0 |
| 40766170 | Aquaporin 4 water channel IgG Ab [Presence] in Serum or Plasma by Immunofluorescence | LOINC | TRUE |  | 0.818 | 1,390 |
| 3047352 | Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE | 1 | 0.817 | 257,130 |
| 4212065 | Erythrocyte sedimentation rate measurement | SNOMED | TRUE |  | 0.816 | 9,435,020 |
| 1175629 | Drugs of abuse panel - Hair | LOINC | TRUE |  | 0.815 | 0 |
| 1988550 | Interleukin 12 [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.815 | 0 |
| 42868570 | Interleukin 7 [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.814 | 0 |
| 1002040 | Osmolality of Serum or Plasma--6 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.814 | 0 |
| 3049860 | Trisomy 21+Trisomy 18 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.814 | 0 |
| 46235159 | Fetal Trisomy 13 prior risk [Likelihood] Based on maternal age | LOINC | TRUE | 1 | 0.814 | 0 |
| 1002133 | Osmolality of Serum or Plasma--5 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.811 | 0 |
| 40758492 | Argatroban [Mass/volume] in Platelet poor plasma | LOINC | TRUE | mg/L | 0.809 | 0 |
| 40769150 | CYP2C19 gene targeted mutation analysis in Blood by Molecular genetics method | LOINC | TRUE |  | 0.809 | 2,450 |
| 42868567 | Interleukin 5 [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.809 | 0 |
| 434481 | Erythrocyte sedimentation rate - finding | SNOMED | TRUE |  | 0.808 | 0 |
| 40757582 | CYP2C9 and VKORC1 [Interpretation] in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.807 | 0 |
| 37392177 | Serum osmolality | SNOMED | TRUE |  | 0.807 | 0 |
| 1002379 | Osmolality of Serum or Plasma--7 hours post fluid fast | LOINC | TRUE | mmol/kg | 0.806 | 0 |
| 1989352 | Interleukin 17 [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.806 | 0 |
| 40760486 | Osmolality of 12 hour Urine | LOINC | TRUE | mmol/kg | 0.806 | 0 |
| 3015183 | Erythrocyte sedimentation rate [Velocity] in Red Blood Cells | LOINC | TRUE | mm/h | 0.804 | 20,843,310 |
| 3964627 | Osmolality of Venous blood by calculated by sum of electrolytes | LOINC | TRUE | mmol/kg | 0.804 | 0 |
| 40761863 | Trisomy 13 risk [Likelihood] in Fetus | LOINC | TRUE |  | 0.802 | 4,160 |
| 1092282 | Methadone Confirmatory panel - Urine | LOINC | TRUE |  | 0.801 | 0 |
| 3028160 | Osmolality of Specimen | LOINC | TRUE | mmol/kg | 0.800 | 30,430 |
| 3050401 | Trisomy 21 risk based on maternal age+Pregnancy associated plasma protein A+Choriogonadotropin+Nuchal translucency [Likelihood] in Fetus | LOINC | TRUE |  | 0.800 | 0 |
| 3023300 | Diffusion capacity/Alveolar volume by Single breath.carbon monoxide+Helium | LOINC | TRUE |  | 0.800 | 0 |
| 42870512 | Rivaroxaban [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.798 | 0 |
| 4218581 | Osmolality measurement, calculated | SNOMED | TRUE |  | 0.797 | 29,870 |
| 36659836 | Osmolality of Urine from Fetus | LOINC | TRUE | mmol/kg | 0.795 | 0 |
| 3049410 | CYP2D6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.794 | 2,060 |
| 4237146 | Osmolality | SNOMED | TRUE |  | 0.792 | 0 |
| 40766806 | Chromosome analysis overall interpretation in Specimen Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.792 | 3,700 |
| 21494702 | CYP3A4 and CYP3A5 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.792 | 0 |
| 3007558 | Diffusion capacity.carbon monoxide adjusted for hemoglobin by Helium single breath | LOINC | TRUE |  | 0.789 | 25,880 |
| 46235240 | Fetal Trisomy 18 prior risk [Likelihood] Based on maternal age Narrative | LOINC | TRUE |  | 0.789 | 1,920 |
| 3052990 | Drugs of abuse panel - Meconium | LOINC | TRUE |  | 0.788 | 0 |
| 1002327 | Warfarin response genotype panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.788 | 0 |
| 4064734 | Bronchial provocation test | SNOMED | TRUE |  | 0.785 | 159,060 |
| 1002418 | Chromosome analysis in Blood or Tissue by Microarray | LOINC | TRUE |  | 0.781 | 0 |
| 3008905 | Diffusion capacity.carbon monoxide | LOINC | TRUE |  | 0.781 | 69,320 |
| 3002845 | Eosinophils/Leukocytes in Nose | LOINC | TRUE | % | 0.780 | 5,310 |
| 3037640 | RHD gene allele [Genotype] in Amniotic fluid by Molecular genetics method Nominal | LOINC | TRUE |  | 0.779 | 0 |
| 3027837 | Diffusion capacity adjusted to body conditions by Single breath.carbon monoxide+Helium | LOINC | TRUE |  | 0.778 | 0 |
| 3051868 | Trisomy 21 risk based on maternal age+Alpha-1-Fetoprotein+Choriogonadotropin+Estriol.unconjugated [Likelihood] in Fetus | LOINC | TRUE |  | 0.777 | 5,420 |
| 4016246 | Erythrocyte sedimentation rate, automated | SNOMED | TRUE |  | 0.771 | 24,936,950 |
| 4001671 | Eosinophil count, nasal | SNOMED | TRUE |  | 0.771 | 410,680 |
| 21493450 | Pulmonary function test panel | LOINC | TRUE |  | 0.770 | 0 |
| 21491048 | Levulinate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.769 | 0 |
| 3034603 | RHD gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.769 | 0 |
| 40761511 | CBC panel - Blood by Automated count | LOINC | TRUE |  | 0.768 | 5,911,060 |
| 3022515 | Vigabatrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.768 | 0 |
| 3009466 | Valproate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.764 | 22,610 |
| 36660656 | CBC W Differential panel - Stem cell product | LOINC | TRUE |  | 0.764 | 0 |
| 3036032 | LORazepam [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.763 | 0 |
| 37169560 | Levetiracetam mass concentration in serum | SNOMED | TRUE |  | 0.763 | 0 |
| 3029802 | Eosinophils [Presence] in Sputum by Hansel stain | LOINC | TRUE |  | 0.759 | 0 |
| 40758373 | HPFH-6 gene [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.757 | 0 |
| 4036125 | Inhalation bronchial challenge testing | SNOMED | TRUE |  | 0.756 | 0 |
| 3024684 | Eosinophils [Presence] in Sputum by Wright stain | LOINC | TRUE |  | 0.756 | 0 |
| 44810004 | International normalized ratio time in therapeutic range expressed as percentage | SNOMED | TRUE |  | 0.756 | 0 |
| 44806451 | Calculated osmolarity measurement | SNOMED | TRUE |  | 0.755 | 0 |
| 3033744 | RHD and RHCE gene alleles [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.754 | 0 |
| 40758532 | Asthma tracking panel | LOINC | TRUE |  | 0.753 | 0 |
| 21494996 | Respiratory assessment panel | LOINC | TRUE |  | 0.751 | 0 |
| 4015181 | Erythrocyte sedimentation rate, non-automated | SNOMED | TRUE |  | 0.751 | 15,837,600 |
| 3051038 | Chromosome [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.751 | 20,870 |
| 43055246 | Days in therapeutic INR range/Days INR result determined [Ratio] | LOINC | TRUE | % | 0.751 | 0 |
| 3044044 | Levodopa [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.751 | 0 |
| 3027159 | OXcarbazepine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.750 | 0 |
| 3013707 | Erythrocyte sedimentation rate [Velocity] in Red Blood Cells by Westergren method | LOINC | TRUE | mm/h | 0.746 | 9,827,300 |
| 40765085 | Chromosome analysis.metaphase panel - Blood by FISH | LOINC | TRUE |  | 0.746 | 0 |
| 3048921 | Eosinophils [Presence] in Specimen by Light microscopy | LOINC | TRUE |  | 0.746 | 22,800,600 |
| 3006400 | Diffusion capacity.carbon monoxide adjusted for hemoglobin | LOINC | TRUE |  | 0.746 | 8,000 |
| 3045014 | Basophils [Presence] in Nose by Light microscopy | LOINC | TRUE |  | 0.746 | 0 |
| 3002083 | Esophagoscopy study | LOINC | TRUE |  | 0.745 | 0 |
| 4013851 | Erythrocyte sedimentation rate within reference range | SNOMED | TRUE |  | 0.744 | 0 |
| 21492232 | Plethysmogram Arterial blood Pulse oximetry | LOINC | TRUE |  | 0.743 | 0 |
| 44789157 | Calculated serum osmolarity | SNOMED | TRUE |  | 0.741 | 0 |
| 3002844 | Eosinophils [Presence] in Specimen by Wright stain | LOINC | TRUE |  | 0.741 | 16,900 |
| 3015145 | Diffusion capacity.carbon monoxide Predicted | LOINC | TRUE |  | 0.740 | 0 |
| 3965552 | Eosinophil derived neurotoxin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.740 | 0 |
| 745568 | Red blood cell antigen (fetal rhd), pcr analysis of exon 4 of rhd gene and housekeeping control gene gapdh from whole blood in pregnant individuals at 10+ weeks gestation known to be rhd negative, reported as fetal rhd status (Deprecated) | CPT4 | TRUE |  | 0.740 | 0 |
| 1259672 | Eosinophil derived neurotoxin [Mass/volume] in Serum by Immunoassay | LOINC | TRUE | ug/L | 0.734 | 0 |
| 40487879 | Exercise bronchial provocation test | SNOMED | TRUE |  | 0.733 | 0 |
| 1617299 | Diffusion capacity.carbon monoxide/Predicted | LOINC | TRUE |  | 0.730 | 0 |
| 40765089 | Chromosome analysis panel - Blood by G-banded | LOINC | TRUE |  | 0.730 | 9,650 |
| 42870588 | Differential panel, method unspecified - Blood | LOINC | TRUE |  | 0.730 | 684,850 |
| 745526 | Red blood cell antigen (fetal RhD gene analysis), next-generation sequencing of circulating cell-free DNA (cfDNA) of blood in pregnant individuals known to be RhD negative, reported as positive or negative | CPT4 | TRUE |  | 0.729 | 0 |
| 3016604 | IgE [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.729 | 334,980 |
| 40487877 | 24 hour esophageal pH study | SNOMED | TRUE |  | 0.728 | 0 |
| 3017569 | Oxygen content in Arterial blood | LOINC | TRUE | mol/L | 0.728 | 2,069,150 |
| 3000492 | Spirometry study | LOINC | TRUE |  | 0.727 | 0 |
| 3030728 | Chromosome analysis.interphase [Interpretation] in Blood by FISH Narrative | LOINC | TRUE |  | 0.727 | 1,440 |
| 1761368 | RHD gene allele [Identifier] in Plasma cell-free DNA Nominal--fetus | LOINC | TRUE |  | 0.723 | 0 |
| 3021133 | Inter alpha trypsin inhibitor [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.723 | 0 |
| 1617225 | Diffusion capacity.carbon monoxide --pre bronchodilation | LOINC | TRUE |  | 0.723 | 0 |
| 40760911 | Chromosome analysis.interphase [Interpretation] in Blood or Marrow by FISH Narrative | LOINC | TRUE |  | 0.723 | 4,080 |
| 4013526 | Erythrocyte sedimentation rate above reference range | SNOMED | TRUE |  | 0.722 | 2,573,400 |
| 44792519 | International normalised ratio within target range | SNOMED | TRUE |  | 0.722 | 0 |
| 44789788 | Bronchial reaction studies | SNOMED | TRUE |  | 0.722 | 0 |
| 3966680 | HBA1+2 gene FIL deletion [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.720 | 0 |
| 40765084 | Chromosome analysis copy number change panel by Microarray | LOINC | TRUE |  | 0.720 | 0 |
| 36203349 | Presumptive Rh [Type] in Saliva (oral fluid) by Molecular genetics method | LOINC | TRUE |  | 0.720 | 0 |
| 40765086 | Chromosome analysis.interphase panel - Blood by FISH | LOINC | TRUE |  | 0.719 | 0 |
| 3029473 | pH of Arterial blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.718 | 3,062,840 |
| 3019251 | Erythrocyte sedimentation rate [Relative Velocity] in Red Blood Cells by Zetafuge | LOINC | TRUE |  | 0.717 | 1,150 |
| 40767142 | KIR3DP1 gene full variant [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.717 | 0 |
| 3051246 | Choriogonadotropin.tumor marker [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.710 | 0 |
| 21493223 | Uroflowmetry panel | LOINC | TRUE |  | 0.708 | 0 |
| 40760142 | Auto Differential panel - Blood | LOINC | TRUE |  | 0.705 | 0 |
| 3033688 | Peak flow meter device panel | LOINC | TRUE |  | 0.703 | 0 |
| 3049799 | Mullerian inhibiting substance [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.695 | 0 |
| 3043216 | Cardiovascular physiologic and EKG assessment panel | LOINC | TRUE |  | 0.695 | 0 |
| 3019977 | pH of Arterial blood | LOINC | TRUE | [pH] | 0.691 | 28,990,570 |
| 4298391 | Arterial blood pressure | SNOMED | TRUE |  | 0.690 | 415,320 |
| 3000374 | Elastase.pancreatic [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.690 | 7,030 |
| 3004185 | IgE.monoclonal [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.690 | 0 |
| 4091608 | Inhalational provocation test | SNOMED | TRUE |  | 0.686 | 0 |
| 3023075 | Type of EKG leads | LOINC | TRUE |  | 0.684 | 0 |
| 3007675 | Apolipoprotein E [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.683 | 0 |
| 3042818 | Melanoma inhibitory activity protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.683 | 0 |
| 3030860 | Tumor necrosis factor.alpha [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.683 | 0 |
| 4101912 | Pulse volume recorder plethysmography | SNOMED | TRUE |  | 0.680 | 0 |
| 46234766 | Alpha 1 antitrypsin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.680 | 0 |
| 3039211 | Alpha-1-fetoprotein.tumor marker [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.680 | 21,150 |
| 3030109 | pH of Arterial cord blood adjusted to patient's actual temperature | LOINC | TRUE | [pH] | 0.680 | 0 |
| 3030073 | Trypsin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.680 | 3,520 |
| 3016502 | Oxygen saturation in Arterial blood | LOINC | TRUE | % | 0.679 | 52,179,580 |
| 3027665 | Carcinoembryonic Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.676 | 0 |
| 4354254 | Non-invasive arterial pressure | SNOMED | TRUE |  | 0.675 | 2,706,550 |
| 4082379 | Plethysmographic monitoring | SNOMED | TRUE |  | 0.673 | 0 |
| 3035542 | Esophagoscopy Study observation | LOINC | TRUE |  | 0.673 | 0 |
| 738874 | Bronchodilatation test | OMOP Extension | TRUE |  | 0.673 | 0 |
| 37472303 | Dose of methacholine to maximal drop of forced expired volume in 1 second | SNOMED | FALSE |  | 0.672 | 0 |
| 3042084 | Tryptase [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.671 | 0 |
| 1002224 | Polysomnography panel | LOINC | TRUE |  | 0.670 | 0 |
| 42710021 | Prothrombin time within target range | SNOMED | TRUE |  | 0.669 | 0 |
| 3022803 | Oxygen [Partial pressure] adjusted to patient's actual temperature in Arterial blood | LOINC | TRUE | mm[Hg] | 0.669 | 3,062,860 |
| 36031657 | Pulmonary vasodilator test panel | LOINC | TRUE |  | 0.668 | 0 |
| 4306576 | International normalized ratio within reference range | SNOMED | TRUE |  | 0.667 | 34,900 |
| 3027801 | Oxygen [Partial pressure] in Arterial blood | LOINC | TRUE | mm[Hg] | 0.667 | 30,240,600 |
| 44509522 | Other specified bronchial reaction studies | OPCS4 | TRUE |  | 0.666 | 0 |
| 3034937 | Oxygen saturation device panel | LOINC | TRUE |  | 0.665 | 0 |
| 2314069 | Inhalation bronchial challenge testing (not including necessary pulmonary function tests), with histamine, methacholine, or similar compounds | CPT4 | TRUE |  | 0.665 | 203,970 |
| 4321858 | Esophagus acid reflux test with intraluminal pH electrode | SNOMED | TRUE |  | 0.664 | 6,930 |
| 4098042 | Strain gauge plethysmography | SNOMED | TRUE |  | 0.660 | 0 |
| 21490586 | Blood temperature | LOINC | TRUE |  | 0.657 | 0 |
| 1988764 | Electromyography panel | LOINC | TRUE |  | 0.654 | 0 |
| 4353958 | Plethysmograph waveform | SNOMED | TRUE |  | 0.653 | 0 |
| 1259654 | Diagnostic multisection transesophageal and cardioversion panel Heart | LOINC | TRUE |  | 0.652 | 0 |
| 4226401 | Taking arterial blood pressure | SNOMED | TRUE |  | 0.651 | 573,020 |
| 1259761 | Pulse pressure by Noninvasive | LOINC | TRUE |  | 0.649 | 0 |
| 1260125 | Pulse pressure by Invasive | LOINC | TRUE |  | 0.645 | 0 |
| 1988411 | Permanent pacemaker panel | LOINC | TRUE |  | 0.642 | 0 |
| 3044933 | Cardiac 2D echo panel | LOINC | TRUE |  | 0.641 | 2,810 |
| 3013512 | EKG study | LOINC | TRUE |  | 0.638 | 19,566,170 |
| 44813798 | International normalised ratio above target range | SNOMED | TRUE |  | 0.637 | 0 |
| 37017257 | Anorectal manometry | SNOMED | TRUE |  | 0.631 | 177,520 |
| 3036957 | EGD Study | LOINC | TRUE |  | 0.629 | 0 |
| 1988318 | Temporary pacemaker panel | LOINC | TRUE |  | 0.628 | 0 |
| 3044671 | QRS duration {Electrocardiograph lead} | LOINC | TRUE |  | 0.625 | 0 |
| 4196718 | International normalized ratio above reference range | SNOMED | TRUE |  | 0.623 | 4,030 |
| 4306239 | International normalized ratio | SNOMED | TRUE |  | 0.619 | 3,956,220 |
| 44793006 | International normalised ratio below target range | SNOMED | TRUE |  | 0.611 | 0 |
| 21490514 | Intraluminal [Pressure] Esophagus | LOINC | TRUE |  | 0.611 | 0 |
| 4306577 | International normalized ratio outside reference range | SNOMED | TRUE |  | 0.609 | 12,160 |
| 3015588 | Electromyogram study | LOINC | TRUE |  | 0.573 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5154 | -eos | % | ratio | 1176 | 341 | 100% | name+unit+values | 0 | [0.006, 0.013, 0.019, 0.023, 0.027, 0.033, 0.04, 0.051, 0.067] |  | A[309] |  |  |  |  |  | Eosinophils/Leukocytes in Blood |
| 5155 | ..-gonokokki/neisserea,nukl.haponos.(kval),pcr |  |  | 606 | 321 | 100% | name | 100 |  |  |  | NEG 97% |  |  |  |  | Neisseria gonorrhoeae [Presence] in Specimen by NAA with probe detection |
| 5156 | ab-lämpötila(he-tase) | °c | °c | 660 | 404 | 100% | name+unit+values | 0 | [36.3, 36.8, 37, 37, 37, 37, 37, 37.5, 38.1] |  |  |  |  |  | Arterial blood |  | Temperature of Arterial blood |
| 5157 | b-bcr-qr |  |  | 1649 | 298 | 91% | name | 100 |  |  | N[30];A[31] |  | B -BCR-ABL1 -geenien fuusio-RNA: t(9:22), (kvant) |  | Blood |  | t(9;22)(q34.1;q11)(ABL1,BCR) fusion transcript/control transcript in Blood by Molecular genetics method |
| 5158 | b-hfe-d |  |  | 789 | 768 | 100% | name | 100 |  |  | N[155] | NEG 1% | B -Periytyvään hemokromatoosiin liittyvien HFE-geenin valtamutaatioiden tutkimus |  | Blood | DNA test | HFE gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 5159 | b-lap | mm/h | mm/h | 2727 | 2271 | 100% | name+unit+values | 0 | [2, 3, 5, 5, 7, 8, 10, 15, 23] | AF[,20] AM[,20] MF[,20] | H[234] |  |  | Leusiiniaminopeptidaasi | Blood |  | Erythrocyte sedimentation rate |
| 5160 | b-mksyn |  |  | 614 | 605 | 99% | name | 100 |  |  | N[92];A[9] |  | B -Molekyylikaryotyypitys, synnynnäiset poikkeavuudet (array) |  | Blood |  | Chromosome microarray analysis [Interpretation] in Blood by Molecular genetics method |
| 5161 | b-sikiönrhd-veriryhmäsuojaustavarten |  |  | 717 | 585 | 100% | name | 100 |  |  | N[48];A[57] | POS 51%, NEG 26% |  |  | Blood |  | Fetal RHD gene [Presence] in Maternal blood by Molecular genetics method |
| 5162 | b-varfa-d |  |  | 884 | 837 | 100% | name | 100 |  |  | N[261] |  | B -Varfariinin yksilölliseen annostukseen liittyvät VKORC1- ja CYP2C9-geenivariaatiot, DNA-tutkimus verestä |  | Blood | DNA test | CYP2C9 and VKORC1 gene mutation analysis panel - Blood by Molecular genetics method |
| 5163 | dcos-b1 |  |  | 5320 | 3403 | 100% | name | 100 |  |  | N[7] |  | Diffuusiokapasiteetti, single-breath-menetelmä, tavallinen perusmittaus |  |  |  | Carbon monoxide diffusing capacity by Single breath |
| 5164 | eos | % | % | 64284 | 17994 | 93% | name+unit+values | 0 | [0, 1, 2, 2, 3, 3, 4, 5, 7] | AF[1,5] AM[1,5] MF[1,5] MM[1,5] | N[8873];A[20038];L[54];H[958] |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös |  |  | Eosinophils/100 leukocytes in Blood |
| 5165 | eos | e9/l | e9/l | 4351 | 591 | 6% | name+unit+values | 0 | [0, 0, 0.01, 0.07, 0.11, 0.16, 0.21, 0.28, 0.41] | AF[0.01,0.4] AM[0.01,0.4] | A[1558] |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös |  |  | Eosinophils [#/volume] in Blood |
| 5166 | eso-pai |  |  | 1065 | 953 | 100% | name | 100 |  |  |  |  | Esofaguksen ja kardian painemittaus |  |  |  | Esophageal manometry study |
| 5167 | f-yersiniaenterocoliticanukl.haponos. |  |  | 607 | 473 | 100% | name | 100 |  |  |  | NEG 96% |  |  | Feces |  | Yersinia enterocolitica DNA [Presence] in Stool by NAA with probe detection |
| 5168 | huumeseulonta(amfet.,bents.,opiaatit,kannabis,kokaiini,buprenorfiini) |  |  | 544 | 486 | 100% | name | 100 |  |  | N[510];A[34] |  |  |  |  |  | Drugs of abuse screen panel - Urine |
| 5169 | kreatiniini,virtsasta(huumeseulonnanyhteydessä) | mmol/l | mmol/l | 874 | 756 | 99% | name+unit+values | 0 | [2.2, 3.1, 4.2, 5.5, 6.8, 8.5, 10.5, 13.2, 17.6] | AF[2.1,99999] AM[2.1,99999] | N[798];A[76] |  |  |  |  |  | Creatinine [Moles/volume] in Urine |
| 5170 | laajahuumeseulonta,varmistustasoinen,virtsasta |  |  | 1455 | 290 | 100% | name | 100 |  |  | N[265] | NEG 9% |  |  |  |  | Drugs of abuse confirmation panel - Urine |
| 5171 | li-cxcl13 | ng/l | ng/l | 642 | 594 | 28% | name+unit+values | 4.05 | [0, 0, 8, 16, 25, 41, 72, 143, 470] |  | N[106];A[242];H[13] |  | Li-CXCL13 -kemokiinipitoisuus |  | Cerebrospinal fluid |  | CXCL13 [Mass/volume] in Cerebral spinal fluid |
| 5172 | li-cxcl13 |  |  | 1632 | 1524 | 72% | name | 98.59 |  | AF[,7.8] AM[,7.8] | N[215];A[34] | NEG <1%, ABOVE 3%, BELOW 88% | Li-CXCL13 -kemokiinipitoisuus |  | Cerebrospinal fluid |  | CXCL13 [Mass/volume] in Cerebral spinal fluid |
| 5173 | metak-p |  |  | 1734 | 1612 | 100% | name | 100 |  |  |  |  | Metakoliinialtistuskoe, keuhkoputket |  |  | Upright (standing) | Methacholine bronchial provocation study |
| 5174 | n-terminaalinenpro-bnp(nt-probnp) | ng/l | ng/l | 3619 | 2432 | 99% | name+unit+values | 0 | [68, 125, 212, 345, 634, 1133, 1858, 2879, 5490] | AF[0,1800] | N[2397] |  |  |  |  |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 5175 | neutrofiilit+eosinofiilit,nivelneste | % | % | 694 | 466 | 57% | name+unit+values | 0 | [10, 22, 43, 60, 71, 79, 86, 90, 94] | AF[0,25] AM[0,25] | N[38];A[317];H[109] |  |  |  |  |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 5176 | neutrofiilit+eosinofiilit,nivelneste |  |  | 534 | 398 | 43% | name | 100 |  |  |  |  |  |  |  |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 5177 | normaaliekgrekisteröinti,osastollaotettava |  |  | 778 | 586 | 100% | name | 100 |  |  |  |  |  |  |  |  | 12 lead EKG panel |
| 5178 | ns-eos |  |  | 1464 | 1156 | 100% | name+values | 92.01 | [0, 0, 0, 0, 0, 0, 0, 0, 1] |  | N[247];A[63] | POS 10%, NEG 47% | Ns-Eosinofiilit nenän limakalvolta |  | Nasal secretion |  | Eosinophils [Presence] in Nasal secretion |
| 5179 | osmolaliteetinestimaatti | mosm/kgh2o | mosm/kgh2o | 8791 | 5090 | 95% | name+unit+values | 0 | [197, 251, 295, 335, 378, 421, 476, 548, 656] | AF[50,1200] AM[50,1200] MF[50,1200] MM[50,1200] | N[8401] |  |  |  |  |  | Osmolality of Urine by calculation |
| 5180 | otettujenpurkkien/putkienlkm | u | u | 34426 | 23998 | 100% | name+unit+values | 0 | [1, 1, 1, 1, 1, 2, 3, 3, 4] |  |  |  |  |  |  |  |  |
| 5181 | p-afxaapi | ug/l | ug/l | 1052 | 644 | 83% | name+unit+values | 0.19 | [28, 41, 54, 69, 88, 114, 138, 177, 252] |  | N[780] |  | P -Apiksabaani, estovaikutus hyytymistekijä Xa:han |  | Plasma |  | Apixaban [Mass/volume] in Platelet poor plasma by Anti-Xa assay |
| 5182 | p-antifxa | iu/ml | iu/ml | 25470 | 7465 | 52% | name+unit+values | 0 | [0.13, 0.17, 0.21, 0.25, 0.3, 0.36, 0.43, 0.52, 0.69] |  | N[9364];A[10];HH[68] |  | P -Antifactori X-aktiivisuus (hepariinin estovaikutus aktivoituneeseen hyytymistekijä X) |  | Plasma |  | Heparin [Units/volume] in Platelet poor plasma by Chromogenic method |
| 5183 | p-antifxa | u/ml | u/ml | 11380 | 3835 | 23% | name+unit+values | 1.7 | [0.14, 0.2, 0.27, 0.31, 0.4, 0.5, 0.59, 0.7, 0.9] |  | N[87];A[23] |  | P -Antifactori X-aktiivisuus (hepariinin estovaikutus aktivoituneeseen hyytymistekijä X) |  | Plasma |  | Heparin [Units/volume] in Platelet poor plasma by Chromogenic method |
| 5184 | p-antifxa |  |  | 12120 | 6784 | 25% | name | 100 |  |  | N[5337];HH[8] | ABOVE 2%, BELOW 93% | P -Antifactori X-aktiivisuus (hepariinin estovaikutus aktivoituneeseen hyytymistekijä X) |  | Plasma |  | Heparin [Units/volume] in Platelet poor plasma by Chromogenic method |
| 5185 | p-osmol | mosm/kgh2o | mosm/kgh2o | 1028 | 700 | 89% | name+unit+values | 0 | [255, 266, 276, 283, 289, 294, 298, 305, 321] |  | N[173];A[342];L[255];H[111] |  | P -Osmolaliteetti |  | Plasma |  | Osmolality of Serum or Plasma |
| 5186 | pf-eos | % | % | 1318 | 992 | 82% | name+unit+values | 3.57 | [0, 0, 0, 0, 1, 1, 2, 3, 7] |  |  |  |  | Eosinofiilit nenän limakalvolta; Eosinofiilit; Eosinofiilit, yskös | Pleural fluid |  | Eosinophils/100 leukocytes in Pleural fluid |
| 5187 | pt-diffuusiokapasiteetti,single-breath-menetelmä,tavallinenperusmittaus |  |  | 4781 | 2437 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Carbon monoxide diffusing capacity by Single breath |
| 5188 | pt-down,trisomianmääritettyriskisuhde |  |  | 526 | 503 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Trisomy 21 risk [Likelihood] |
| 5189 | pt-down,äidiniänmukainenriskisuhde |  |  | 526 | 503 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Trisomy 21 risk based on maternal age [Likelihood] |
| 5190 | pt-enmgbo2 |  |  | 523 | 88 | 100% | name | 100 |  |  |  |  | Pt-Botuliinihoito elektromyografia (EMG) ohjauksessa, vaativa |  | Patient |  | Electromyography guidance for botulinum toxin injection |
| 5191 | pt-spirom |  |  | 821 | 673 | 100% | name | 100 |  |  | N[159] |  |  | Spirometria, tavallinen dynaaminen aikatilavuusmittaus | Patient |  | Spirometry panel |
| 5192 | s-allige,dermatophagoidespteronyssinus,pölypun |  |  | 515 | 511 | 85% | name | 100 |  |  | N[431] | NEG 4%, BELOW 78% |  |  | Serum |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 5193 | s-aqp4ab |  |  | 999 | 867 | 97% | name | 100 |  |  | N[337] | NEG 26%, BELOW 69% | S -Akvaporiini 4, vasta-aineet (Neuromyelitis optica’n diagnostiikka) |  | Serum |  | Aquaporin 4 Ab [Units/volume] in Serum |
| 5194 | s-dpteroe | u/ml | u/ml | 5946 | 5387 | 50% | name+unit+values | 1.65 | [0.03, 0.04, 0.05, 0.09, 0.13, 0.22, 0.41, 0.79, 2.36] | AF[,0.35] AM[,0.35] MF[,0.35] MM[,0.35] | N[1954];A[807];H[981] |  | S -Dermatophagoides pteronyssinus (d1), IgE-vasta-aineet |  | Serum |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 5195 | s-dpteroe |  |  | 5888 | 5622 | 50% | name+values | 91.78 | [0.03, 0.06, 0.11, 0.16, 0.29, 0.44, 0.74, 1.18, 2.89] | AF[,0.35] AM[,0.35] MF[0,0.35] MM[,0.35] | N[1162];A[112];H[105] | NEG <1%, ABOVE <1%, BELOW 79% | S -Dermatophagoides pteronyssinus (d1), IgE-vasta-aineet |  | Serum |  | Dermatophagoides pteronyssinus IgE Ab [Units/volume] in Serum |
| 5196 | s-ecp | ug/l | ug/l | 5078 | 1992 | 96% | name+unit+values | 0.02 | [6.8, 9.5, 12, 14.8, 17.5, 20.6, 24.7, 31, 43.2] | AF[,16] AM[,16] MF[,16] MM[,16] | N[931];A[1108];H[1743] |  | S -Eosinofiilisten granulosyyttien kationinen proteiini |  | Serum |  | Eosinophil cationic protein [Mass/volume] in Serum |
| 5197 | s-igf1 | nmol/l | nmol/l | 10402 | 4140 | 97% | name+unit+values | 0.03 | [9, 12, 15, 17, 20, 22.1, 26, 31, 41] | AF[6,30] AM[7,33] | N[2359];A[914];L[158];H[326] |  | S -Insuliinin kaltainen kasvutekijä 1 |  | Serum |  | Insulin-like growth factor-I [Moles/volume] in Serum or Plasma |
| 5198 | s-leveti | umol/l | umol/l | 510 | 221 | 83% | name+unit+values | 0.39 | [22.05, 32, 42, 53.92, 70, 93, 123, 157, 220] |  | N[108];A[132];L[77];H[9] |  | S -Levetirasetaami |  | Serum |  | Levetiracetam [Moles/volume] in Serum or Plasma |
| 5199 | s-nse | ug/l | ug/l | 10781 | 5433 | 98% | name+unit+values | 0.04 | [9.3, 11, 12, 13, 14.34, 16, 19, 24, 44.4] | AF[0,17] AM[0,17] MF[,18] MM[,18] | N[1667];A[2848];H[994];HH[9] |  | S -Neuronispesifinen enolaasi |  | Serum |  | Enolase.neuron specific [Mass/volume] in Serum or Plasma |
| 5200 | s-osmol | mosm/kgh2o | mosm/kgh2o | 5706 | 3865 | 87% | name+unit+values | 0.12 | [254, 264, 272, 279, 285, 289, 292, 296, 302] | AF[285,300] AM[285,300] MF[285,300] MM[285,300] | N[437];A[2770];L[333];H[94] |  | S -Osmolaliteetti |  | Serum |  | Osmolality of Serum or Plasma |
| 5201 | s-osmol |  |  | 815 | 675 | 12% | name+values | 19.39 | [255, 263, 267, 272, 277, 283, 288, 292, 297] | AF[280,300] AM[280,300] | N[30];A[321];L[108];H[27] |  | S -Osmolaliteetti |  | Serum |  | Osmolality of Serum or Plasma |
| 5202 | s-tati | nmol/l | nmol/l | 551 | 482 | 51% | name+unit+values | 0 | [1.3, 1.5, 1.6, 1.8, 2.1, 2.4, 2.7, 3.4, 6.1] | AF[,2.9] | N[68];A[133];H[36] |  | S -Tuumoriin liittyvä trypsiini-inhibiittori |  | Serum |  | Trypsin inhibitor.tumor associated [Moles/volume] in Serum or Plasma |
| 5203 | s-vapaanjakokonais-psa:nsuhde | % | % | 816 | 543 | 25% | name+unit+values | 0 | [12, 15, 17, 19, 22, 24, 28, 31, 37] | AM[15,] | N[646];L[43];H[127] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 5204 | s-vapaanjakokonais-psa:nsuhde |  |  | 2478 | 1465 | 75% | name | 100 |  |  | N[1808] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total in Serum or Plasma |
| 5205 | seeruminkokonais-iga-pitoisuusphadiaprimella |  |  | 3030 | 2847 | 100% | name | 100 |  |  | N[1087] |  |  |  |  |  | IgA [Mass/volume] in Serum |
| 5206 | spirom |  |  | 645 | 575 | 100% | name | 98.6 |  |  | N[105];L[18] |  | Spirometria, tavallinen dynaaminen aikatilavuusmittaus |  |  |  | Spirometry panel |
| 5207 | timeintherapeuticrange(sis.inr:n) | % | % | 1524 | 92 | 73% | name+unit+values | 0 | [47, 57, 65, 71, 76, 81, 85, 89, 95] |  | N[1032] |  |  |  |  |  | Time in therapeutic range.INR |
| 5208 | timeintherapeuticrange(sis.inr:n) |  |  | 555 | 161 | 27% | name | 100 |  |  | N[371] |  |  |  |  |  | Time in therapeutic range.INR |
| 5209 | tth-pakettia(ilmanpaastoa) |  |  | 1845 | 1753 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5210 | täydellinennimi:pt-näytteenotto0maksu,kierronulkopuolisetnäytteet |  |  | 1688 | 890 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 5211 | täydellinenverenkuva,sis.perusverenkuvanjaleukosyyttienerittelylaskennan |  |  | 13262 | 3064 | 100% | name | 100 |  |  |  |  |  |  |  |  | CBC with differential panel - Blood |
| 5212 | u-amfetct |  |  | 598 | 269 | 100% | name | 100 |  |  | N[59];A[30] | POS 14%, NEG 14% | U -Amfetamiini ja sen johdannaiset, varmistus |  | Urine |  | Amphetamines [Presence] in Urine by Confirmatory method |
| 5213 | u-huumeseulonta(amfet.,bents.,opiaatit,kannabis,kokaiini,buprenorfiini) |  |  | 732 | 631 | 100% | name | 100 |  |  | N[732] |  |  |  | Urine |  | Drugs of abuse screen panel - Urine |
| 5214 | u-osmol | mosm/kgh2o | mosm/kgh2o | 11357 | 8195 | 97% | name+unit+values | 0.09 | [172, 230, 278, 321, 367, 415, 471, 543, 642] | AF[50,1200] AM[50,1200] MF[50,1200] MM[50,1200] | N[2580];A[1086];L[45];LL[11] |  | U -Osmolaliteetti |  | Urine |  | Osmolality of Urine |
| 5215 | u-osmolaliteetti | mosm/kgh2o | mosm/kgh2o | 5218 | 2852 | 94% | name+unit+values | 0 | [226, 280, 324, 366, 407, 447, 496, 562, 653] | AF[50,1200] AM[50,1200] | N[39];A[22] |  |  |  | Urine |  | Osmolality of Urine |
| 5216 | vp-ple |  |  | 839 | 588 | 100% | name | 100 |  |  | N[9] |  | Valtimopaine ja verenvirtaus, pletysmografi |  |  |  | Arterial pressure and blood flow by Plethysmography |
| 5217 | yersinia(lajitenterocolitica,pseudotuberculosis,pestis)nho,ulosteesta |  |  | 607 | 495 | 100% | name | 100 |  |  | A[12] | NEG 98% |  |  |  |  | Yersinia sp DNA [Presence] in Stool by NAA with probe detection |

