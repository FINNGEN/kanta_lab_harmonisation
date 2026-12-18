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
Here is group 100.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3027923 | C peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 25,620 |
| 3032836 | C peptide [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 40759040 | C peptide [Moles/volume] in Serum or Plasma --post meal | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 1092199 | Hyaline casts [#/volume] in Urine | LOINC | TRUE | 10*6/L | 1.000 | 0 |
| 3965193 | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 4091134 | Pure tone audiometry | SNOMED | TRUE |  | 1.000 | 459,010 |
| 3965179 | Scopulariopsis brevicaulis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3017354 | Segmented neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 1.000 | 18,073,290 |
| 3004248 | Sex hormone binding globulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 843,460 |
| 3018851 | Theophylline [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 0 |
| 3001686 | Cold agglutinin [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.968 | 14,620 |
| 1091300 | Yersinia enterocolitica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.964 | 0 |
| 3002385 | Erythrocyte [DistWidth] in Red Blood Cells | LOINC | TRUE | % | 0.963 | 361,155,380 |
| 40759039 | C peptide [Mass/volume] in Serum or Plasma --post meal | LOINC | TRUE | ug/L | 0.962 | 0 |
| 3964758 | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.961 | 0 |
| 3035364 | C peptide [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ug/L | 0.956 | 15,970 |
| 3965981 | Microsporum ferrugineum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 1616406 | Base excess standard in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.948 | 0 |
| 3050126 | Yersinia sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 87,540 |
| 3010084 | C peptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.944 | 510,920 |
| 3965477 | Pathologic casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.940 | 0 |
| 3026531 | Cold agglutinin [Titer] in Serum or Plasma by Agglutination | LOINC | TRUE | 1 | 0.936 | 12,240 |
| 1616922 | Base excess in Central venous blood by calculation | LOINC | TRUE | mmol/L | 0.930 | 0 |
| 1091454 | Yersinia pseudotuberculosis complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 36659861 | C peptide [Mass/volume] in Serum or Plasma --1 hour post meal | LOINC | TRUE | ug/L | 0.928 | 0 |
| 3049479 | C peptide [Moles/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | nmol/L | 0.928 | 0 |
| 3048845 | C peptide [Moles/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | nmol/L | 0.926 | 0 |
| 36660342 | C peptide [Mass/volume] in Serum or Plasma --2 hours post meal | LOINC | TRUE | ug/L | 0.926 | 0 |
| 3049810 | C peptide [Moles/volume] in Serum or Plasma --1 minute post dose glucose | LOINC | TRUE | nmol/L | 0.923 | 0 |
| 3053233 | C peptide [Moles/volume] in Serum or Plasma --10 minutes post dose glucose | LOINC | TRUE | nmol/L | 0.921 | 0 |
| 36660548 | C peptide [Mass/volume] in Serum or Plasma --5 hours post meal | LOINC | TRUE | ug/L | 0.921 | 0 |
| 3016072 | Theophylline [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.921 | 396,380 |
| 3010473 | Theophylline [Moles/volume] in Serum or Plasma --trough | LOINC | TRUE | umol/L | 0.921 | 0 |
| 36659733 | C peptide [Mass/volume] in Serum or Plasma --3 hours post meal | LOINC | TRUE | ug/L | 0.921 | 0 |
| 3011099 | Sex hormone binding globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.918 | 151,630 |
| 3022005 | Segmented neutrophils/Leukocytes in Body fluid | LOINC | TRUE | % | 0.918 | 680,130 |
| 1469831 | Hyaline casts [#/volume] in Urine sediment by Automated count | LOINC | TRUE | 10*6/L | 0.917 | 0 |
| 3050769 | C peptide [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | nmol/L | 0.913 | 0 |
| 3012501 | Base excess in Blood by calculation | LOINC | TRUE | mmol/L | 0.909 | 2,510,070 |
| 37020818 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.908 | 10,630 |
| 3030808 | C peptide [Moles/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | nmol/L | 0.907 | 0 |
| 3009928 | Theophylline [Moles/volume] in Serum or Plasma --peak | LOINC | TRUE | umol/L | 0.906 | 0 |
| 3030981 | Hyaline casts [#/volume] in Urine by Automated count | LOINC | TRUE | 10*6/L | 0.905 | 813,770 |
| 3030298 | C peptide [Moles/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 1616423 | Base deficit in Central venous blood | LOINC | TRUE | % | 0.904 | 0 |
| 3029605 | C peptide [Moles/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 3011089 | Cold agglutinin [Titer] in Serum or Plasma by Cord RBC agglutination | LOINC | TRUE | 1 | 0.903 | 0 |
| 36306016 | Hyaline casts [#/area] in Urine sediment | LOINC | TRUE | /[LPF] | 0.903 | 78,630 |
| 36305153 | Scedosporium apiospermum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 0 |
| 3030208 | C peptide [Moles/volume] in Serum or Plasma --7th specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 3029593 | C peptide [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 4017913 | Cold agglutinin titer | SNOMED | TRUE |  | 0.901 | 93,670 |
| 3029438 | Yersinia pestis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 3010554 | Cold agglutinin [Titer] in Serum or Plasma by Adult RBC Agglutination | LOINC | TRUE | 1 | 0.900 | 0 |
| 4030916 | Base excess | SNOMED | TRUE |  | 0.896 | 0 |
| 3049383 | Erythrocyte [DistWidth] in Red Blood Cells from Cord blood | LOINC | TRUE | % | 0.895 | 1,963,280 |
| 21492226 | Cold agglutinin [Titer] in Serum by 4 deg C incubation --1 hour post incubation | LOINC | TRUE | 1 | 0.895 | 0 |
| 1091218 | Scedosporium sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 36304480 | Scedosporium prolificans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 3012608 | Segmented neutrophils/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.890 | 7,427,620 |
| 646220 | Cold agglutinin [Measurement] in Serum | LOINC | FALSE |  | 0.890 | 0 |
| 1091817 | Yersinia enterocolitica DNA [Presence] in Specimen | LOINC | TRUE |  | 0.888 | 0 |
| 3052060 | C peptide [Moles/volume] in Serum or Plasma --5 minutes pre dose glucose | LOINC | TRUE | nmol/L | 0.887 | 0 |
| 21492225 | Cold agglutinin [Titer] in Serum by 22 degree C incubation --1 hour post incubation | LOINC | TRUE | 1 | 0.887 | 0 |
| 43055193 | Pathologic casts [Presence] in Urine by Automated | LOINC | TRUE |  | 0.885 | 14,660 |
| 21492227 | Cold agglutinin [Titer] in Serum by 4 deg C incubation --24 hour post incubation | LOINC | TRUE | 1 | 0.880 | 0 |
| 21492224 | Cold agglutinin [Titer] in Serum by 37 degree C incubation --1 hour post incubation | LOINC | TRUE | 1 | 0.879 | 0 |
| 36303856 | Scedosporium apiospermum DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.876 | 0 |
| 3965975 | Dermatophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.876 | 0 |
| 3043759 | Theophylline [Moles/volume] in Urine | LOINC | TRUE | umol/L | 0.874 | 0 |
| 21493470 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.873 | 69,620 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 3965696 | Yersinia enterocolitica DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.868 | 0 |
| 3021800 | Base deficit in Blood | LOINC | TRUE | mmol/L | 0.868 | 391,650 |
| 1091162 | Fungus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.868 | 0 |
| 44813260 | Base excess measurement | SNOMED | TRUE |  | 0.867 | 136,570 |
| 36304195 | Scedosporium prolificans DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.867 | 0 |
| 1092052 | Cladosporium sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.866 | 0 |
| 36306190 | Scedosporium apiospermum DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.865 | 0 |
| 3965492 | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.865 | 0 |
| 3966334 | Trichophyton quinckeanum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.864 | 0 |
| 21494222 | Theophylline free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.864 | 0 |
| 42529404 | Yersinia enterocolitica [Presence] in Specimen by Culture | LOINC | TRUE |  | 0.864 | 0 |
| 3966223 | Trichophyton eriotrephon DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.863 | 0 |
| 3022780 | Almecillin [Susceptibility] | LOINC | TRUE |  | 0.863 | 0 |
| 3965727 | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 3033218 | Yersinia pestis DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.861 | 0 |
| 1091485 | Nakaseomyces nivariensis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.861 | 0 |
| 3028108 | Segmented neutrophils/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.859 | 10,781,090 |
| 40768055 | Sex hormone binding globulin [Moles/volume] in Serum or Plasma --pre or post XXX challenge | LOINC | TRUE | nmol/L | 0.857 | 0 |
| 3015586 | Segmented neutrophils [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.856 | 18,074,310 |
| 1091481 | Hyaline casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.856 | 0 |
| 3016091 | Mezlocillin [Susceptibility] | LOINC | TRUE |  | 0.856 | 9,350 |
| 1092449 | Base excess in Venous cord blood | LOINC | TRUE | mmol/L | 0.855 | 0 |
| 1988296 | Hyaline-granular casts [#/volume] in Urine sediment by Computer assisted method | LOINC | TRUE | 10*6/L | 0.854 | 0 |
| 3042033 | Yersinia sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.853 | 0 |
| 3003396 | Base excess in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.853 | 25,185,360 |
| 3002032 | Base excess in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.853 | 1,178,870 |
| 4090967 | Low dose dexamethasone suppression test | SNOMED | TRUE |  | 0.849 | 0 |
| 4091300 | Dexamethasone suppression test | SNOMED | TRUE |  | 0.849 | 1,510 |
| 3027215 | Base excess standard in Venous blood by calculation | LOINC | TRUE | mmol/L | 0.848 | 24,690 |
| 648453 | Theophylline [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.848 | 0 |
| 3021421 | Base excess standard in Arterial blood by calculation | LOINC | TRUE | mmol/L | 0.847 | 142,410 |
| 40765008 | Erythrocyte [DistWidth] in Red Blood Cells from Fetus by Automated count | LOINC | TRUE | % | 0.847 | 0 |
| 3037285 | Segmented neutrophils/cells in Bone marrow | LOINC | TRUE | % | 0.846 | 22,720 |
| 3043722 | Hyaline casts [#/area] in Urine sediment by Automated count | LOINC | TRUE | /[HPF] | 0.845 | 6,848,910 |
| 43055507 | Theophylline [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.845 | 0 |
| 21492663 | Yersinia enterocolitica recN gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.845 | 54,340 |
| 3965977 | Trichophyton equinum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.844 | 0 |
| 3030913 | Segmented neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.843 | 14,850 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.843 | 0 |
| 46235808 | Reticulocyte distribution width [Ratio] in Blood by calculation | LOINC | TRUE | % | 0.842 | 0 |
| 3003129 | Base excess in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.842 | 420,320 |
| 3012234 | Amdinocillin [Susceptibility] | LOINC | TRUE |  | 0.841 | 0 |
| 3965391 | Trichophyton erinacei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.840 | 0 |
| 3026613 | Base excess standard in Capillary blood by calculation | LOINC | TRUE | mmol/L | 0.839 | 34,070 |
| 3033834 | Cefmenoxime [Susceptibility] | LOINC | TRUE |  | 0.838 | 0 |
| 3023001 | Base excess in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.836 | 275,340 |
| 3009403 | Ampicillin [Susceptibility] | LOINC | TRUE |  | 0.835 | 1,371,460 |
| 3039417 | Platelet distribution width [Ratio] in Blood | LOINC | TRUE | % | 0.835 | 18,125,380 |
| 3025195 | Pivampicillin [Susceptibility] | LOINC | TRUE |  | 0.834 | 0 |
| 1260070 | Yersinia enterocolitica biotype [Presence] in Stool | LOINC | TRUE |  | 0.834 | 0 |
| 3034838 | Amoxicillin [Susceptibility] | LOINC | TRUE |  | 0.833 | 58,660 |
| 3009072 | Theophylline [Mass/volume] in Blood | LOINC | TRUE | mg/L | 0.833 | 23,770 |
| 3018010 | Neutrophils/Leukocytes in Blood | LOINC | TRUE | % | 0.832 | 282,512,310 |
| 3012622 | Cloxacillin [Susceptibility] | LOINC | TRUE |  | 0.831 | 0 |
| 3048435 | Yersinia pestis Ab [Presence] in Specimen | LOINC | TRUE |  | 0.831 | 0 |
| 3036566 | Thyroxine binding globulin [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.828 | 0 |
| 3033954 | Theophylline [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | mg/L | 0.828 | 0 |
| 3038144 | Cefotiam [Susceptibility] | LOINC | TRUE |  | 0.827 | 0 |
| 40758862 | Cefotiam hexetil [Susceptibility] | LOINC | TRUE |  | 0.827 | 0 |
| 3046561 | Hyaline casts [#/area] in Urine sediment by Microscopy high power field | LOINC | TRUE | /[HPF] | 0.825 | 1,335,990 |
| 4091301 | High dose dexamethasone suppression test | SNOMED | TRUE |  | 0.825 | 0 |
| 3010329 | Base excess standard in Mixed venous blood by calculation | LOINC | TRUE | mmol/L | 0.824 | 0 |
| 1091227 | Hyaline casts [#/area] in Urine by Computer assisted method | LOINC | TRUE | /[HPF] | 0.823 | 0 |
| 3033308 | Hyaline casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.822 | 710,990 |
| 647683 | Hyaline casts [Measurement] in Urine sediment | LOINC | FALSE |  | 0.822 | 0 |
| 3001873 | Granular casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.821 | 407,740 |
| 1092319 | Casts [Presence] in Urine sediment | LOINC | TRUE |  | 0.820 | 0 |
| 3004559 | Base deficit in Venous blood | LOINC | TRUE | mmol/L | 0.818 | 232,970 |
| 3038106 | Epithelial casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.817 | 83,140 |
| 1260126 | Yersinia enterocolitica O:5 Ab [Presence] in Stool | LOINC | TRUE |  | 0.814 | 0 |
| 3002888 | Erythrocyte distribution width [Entitic volume] | LOINC | FALSE |  | 0.813 | 11,134,140 |
| 3040917 | Yersinia enterocolitica Ab [Presence] in Serum | LOINC | TRUE |  | 0.813 | 0 |
| 3025468 | Yersinia sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.811 | 9,020 |
| 37397924 | Red blood cell distribution width | SNOMED | TRUE |  | 0.811 | 5,390,340 |
| 1259933 | Yersinia enterocolitica O:9 Ab [Presence] in Stool | LOINC | TRUE |  | 0.810 | 0 |
| 3027073 | Fine Granular Casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.810 | 27,200 |
| 3045769 | Mixed cellular casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.809 | 32,960 |
| 3032431 | Human papilloma virus 16+18+31+33+35+39+45+51+52+56+58+59+68 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.807 | 66,480 |
| 3006206 | Coarse Granular Casts [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.806 | 36,980 |
| 4079014 | Pure tone audiometry using attention raising techniques | SNOMED | TRUE |  | 0.801 | 0 |
| 1091602 | Human papilloma virus DNA [Presence] in Specimen | LOINC | TRUE |  | 0.800 | 0 |
| 3015182 | Erythrocyte distribution width [Entitic volume] by Automated count | LOINC | FALSE |  | 0.797 | 39,847,170 |
| 3017446 | Testosterone [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.797 | 67,010 |
| 37020875 | Human papilloma virus 16+18+31+33+35+39+45+51+52+56+58+59+68 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.794 | 0 |
| 42868547 | Human papilloma virus 16 and 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.789 | 5,960 |
| 3017921 | Human papilloma virus 16+18 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.785 | 4,340 |
| 42868681 | Estrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.784 | 0 |
| 36305393 | Pure tone threshold audiometry panel | LOINC | TRUE |  | 0.782 | 0 |
| 46236082 | Human papilloma virus 16 and 18 and 31+33+35+39+45+51+52+56+58+59+66+68 DNA [Interpretation] in Specimen | LOINC | TRUE |  | 0.781 | 14,550 |
| 1617200 | Human papilloma virus 16+18+31+33+35+39+45+51+52+56+58+59+68 DNA [Presence] in Genital specimen by Probe with signal amplification | LOINC | TRUE |  | 0.780 | 0 |
| 46236083 | Human papilloma virus 16 and 18 and 31+33+35+39+45+51+52+56+58+59+66+68 DNA - Specimen | LOINC | TRUE |  | 0.778 | 1,880 |
| 3025283 | Somatotropin binding protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.778 | 0 |
| 1091119 | Human papilloma virus 16+18+31+33+35+39+45+51+52+56+58+59+68 DNA [Presence] in Cervix by Molecular genetics method | LOINC | TRUE |  | 0.777 | 0 |
| 3022608 | Human papilloma virus 16+18+31+33+35+39+45+51+52+56+58+68+70 DNA [Presence] in Tissue by Probe | LOINC | TRUE |  | 0.776 | 0 |
| 37169086 | SHBG (sex hormone binding globulin) molar concentration in serum | SNOMED | TRUE |  | 0.772 | 0 |
| 3020924 | Thyroxine binding globulin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.771 | 29,680 |
| 4281085 | Red cell distribution width determination | SNOMED | TRUE |  | 0.766 | 59,584,140 |
| 37175322 | SHBG (sex hormone binding globulin) molar concentration in plasma | SNOMED | TRUE |  | 0.761 | 0 |
| 4091729 | Automated pure tone audiometry | SNOMED | TRUE |  | 0.757 | 0 |
| 4069408 | Basic pure tone audiometry, air and bone | SNOMED | TRUE |  | 0.754 | 0 |
| 1761861 | Pure tone bone conduction threshold audiometry panel | LOINC | TRUE |  | 0.751 | 0 |
| 4091581 | Short tetracosactrin test | SNOMED | TRUE |  | 0.747 | 0 |
| 3050032 | Hemoglobin distribution width [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.731 | 2,795,540 |
| 4239190 | Autopsy review, consultation and report | SNOMED | TRUE |  | 0.730 | 0 |
| 4202350 | Basic comprehensive audiometry testing | SNOMED | TRUE |  | 0.727 | 0 |
| 4081506 | Ascending/descending threshold audiometry | SNOMED | TRUE |  | 0.722 | 0 |
| 4071702 | Audiometric test | SNOMED | TRUE |  | 0.721 | 511,750 |
| 4091727 | Air conduction pure tone audiometry, manual with ear phones | SNOMED | TRUE |  | 0.720 | 0 |
| 44805651 | Cortisol measurement after overnight dexamethasone | SNOMED | TRUE |  | 0.673 | 0 |
| 44790248 | Adrenal suppression test | SNOMED | TRUE |  | 0.660 | 0 |
| 4007168 | Dexamethasone measurement | SNOMED | TRUE |  | 0.659 | 2,320 |
| 4313003 | Autopsy review for teaching | SNOMED | TRUE |  | 0.656 | 0 |
| 4263852 | Autopsy review for conference | SNOMED | TRUE |  | 0.654 | 0 |
| 4091428 | Hydrocortisone suppression test | SNOMED | TRUE |  | 0.640 | 0 |
| 35610613 | Short synacthen test cortisol level at 30 minutes | SNOMED | TRUE |  | 0.623 | 0 |
| 4178439 | Suppression test | SNOMED | TRUE |  | 0.621 | 0 |
| 3045178 | Pathology report final diagnosis | LOINC | TRUE |  | 0.615 | 247,690 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.595 | 57,870 |
| 3034072 | Total metabolism [Mass] 24 hour | LOINC | TRUE |  | 0.588 | 0 |
| 21493634 | Activity metabolic rate/Standard resting metabolic rate [Relative Energy/Time] adjusted for age+sex+race+BMI 1 minute mean Estimated | LOINC | TRUE |  | 0.586 | 0 |
| 3007597 | Pathology report gross observation Narrative | LOINC | TRUE |  | 0.586 | 2,926,940 |
| 21493637 | Estimated metabolic rate/Predicted RMR [Relative energy/Time] | LOINC | TRUE |  | 0.586 | 0 |
| 3025891 | Pathology report final diagnosis Narrative | LOINC | TRUE |  | 0.581 | 16,562,420 |
| 40768792 | Brain Pathology biopsy report | LOINC | TRUE |  | 0.580 | 0 |
| 21493625 | Estimated activity metabolic rate/Standard RMR [Relative energy/Time] | LOINC | TRUE |  | 0.577 | 0 |
| 21493628 | Measured Activity metabolic rate/Measured RMR [Relative energy/Time] | LOINC | TRUE |  | 0.573 | 0 |
| 21493629 | Estimated Activity metabolic rate/Measured RMR [Relative energy/Time] | LOINC | TRUE |  | 0.572 | 0 |
| 40762528 | Pathologist review of results | LOINC | TRUE |  | 0.570 | 430,610 |
| 21493639 | Measured Activity metabolic rate/Predicted RMR [Relative energy/Time] | LOINC | TRUE |  | 0.568 | 0 |
| 647602 | Craniocaudal length by Autopsy | LOINC | FALSE |  | 0.567 | 0 |
| 21493624 | Measured activity metabolic rate/Standard RMR [Relative energy/Time] | LOINC | TRUE |  | 0.566 | 0 |
| 21493633 | Measured Activity metabolic rate/Population RMR [Relative energy/Time] | LOINC | TRUE |  | 0.559 | 0 |
| 21493638 | Reported Activity metabolic rate/Predicted RMR [Relative energy/Time] | LOINC | TRUE |  | 0.559 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4505 | -microsporumaudouiniinho |  |  | 697 | 626 | 100% | name | 100 |  |  | N[70] |  |  |  |  |  | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection |
| 4506 | -microsporumcanis/ferrugineumnho |  |  | 692 | 621 | 100% | name | 100 |  |  | N[57] |  |  |  |  |  | Microsporum canis and Microsporum ferrugineum DNA [Presence] in Specimen by NAA with probe detection |
| 4507 | -scopulariopsisbrevicaulisnho |  |  | 502 | 457 | 100% | name | 100 |  |  | N[33] |  |  |  |  |  | Scopulariopsis brevicaulis DNA [Presence] in Specimen by NAA with probe detection |
| 4508 | b-be | mmol/l | mmol/l | 36182 | 9297 | 98% | name+unit+values | 1.76 | [-5.1, -3, -1.5, -0.4, 0.6, 1.6, 2.8, 4.4, 7.1] | AF[-3,3] AM[-3,3] MF[-3,3] MM[-3,3] | A[16908] |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Blood |  | Base excess in Blood |
| 4509 | b-be |  |  | 657 | 509 | 2% | name | 100 |  | AF[-3,3] AM[-3,3] MM[-3,3] |  |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Blood |  | Base excess in Blood |
| 4510 | e-redcelldistributionwidth | % | % | 5372 | 2061 | 100% | name+unit+values | 0 | [12.6, 13, 13, 13.3, 13.9, 14, 14.6, 15, 16.7] | AF[,15] | N[3907];A[1465] |  |  |  | Erythrocyte |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4511 | fp-c-pept | nmol/l | nmol/l | 3321 | 1885 | 82% | name+unit+values | 0.66 | [0.29, 0.46, 0.58, 0.7, 0.83, 0.97, 1.12, 1.37, 1.78] | AF[0.37,1.47] AM[0.37,1.47] | N[442];A[765];L[12];H[26] |  | fP-C-peptidi, proinsuliinin |  | Fasting plasma |  | C peptide [Moles/volume] in Serum or Plasma --fasting |
| 4512 | fp-c-pept |  |  | 728 | 581 | 18% | name+values | 24.59 | [0.25, 0.4, 0.53, 0.69, 0.83, 1, 1.3, 1.5, 2] | AF[0.37,1.47] AM[0.37,1.47] | N[11];A[296] | BELOW 10% | fP-C-peptidi, proinsuliinin |  | Fasting plasma |  | C peptide [Moles/volume] in Serum or Plasma --fasting |
| 4513 | fs-c-pept | nmol/l | nmol/l | 15731 | 6715 | 95% | name+unit+values | 0.01 | [0.24, 0.406, 0.54, 0.67, 0.79, 0.93, 1.12, 1.39, 1.905] | AF[0.26,1.72] AM[0.26,1.72] MF[0.26,1.72] MM[0.26,1.72] | N[5158];A[2948];L[693];H[806] |  | fS-C-peptidi, proinsuliinin |  | Fasting serum |  | C peptide [Moles/volume] in Serum or Plasma --fasting |
| 4514 | fs-c-pept |  |  | 873 | 704 | 5% | name | 100 |  | AF[0.2,1] AM[0.2,1] MF[0.26,1.72] MM[0.26,1.72] | N[315];A[344];L[57] | BELOW 45% | fS-C-peptidi, proinsuliinin |  | Fasting serum |  | C peptide [Moles/volume] in Serum or Plasma --fasting |
| 4515 | l-liuskatumaisetneutrofiilit | % | % | 1558 | 476 | 100% | name+unit+values | 0 | [12, 25, 35, 42, 47, 54, 61, 69, 78] | AM[40,75] | A[765] |  |  |  | Leukocyte |  | Segmented neutrophils/Leukocytes in Blood |
| 4516 | mecillinam |  |  | 931 | 326 | 100% | name | 100 |  |  | N[931] |  |  |  |  |  | Mecillinam [Susceptibility] |
| 4517 | mesillin |  |  | 709 | 356 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mecillinam [Susceptibility] |
| 4518 | metabolinenikä |  |  | 4000 | 3943 | 100% | name+values | 3.3 | [35, 40, 45, 50, 53, 57, 61, 64, 69] |  | N[1759];H[2215] | ABOVE <1%, BELOW 2% |  |  |  |  | Metabolic age [Time] |
| 4519 | muuhpvtyyppikuin16/18 |  |  | 1348 | 1291 | 100% | name | 100 |  |  | A[67] | POS 10%, NEG 90% |  |  |  |  | Human papillomavirus high risk other than 16 and 18 DNA [Presence] in Specimen |
| 4520 | p-c-pept | nmol/l | nmol/l | 1625 | 793 | 77% | name+unit+values | 0 | [0.39, 0.63, 0.83, 1.1, 1.4, 1.7, 2.25, 2.8, 3.8] | AF[0.3,0.8] AM[0.3,0.8] | N[12];A[12] |  |  | C-peptidi, proinsuliinin; C-peptidi | Plasma |  | C peptide [Moles/volume] in Serum or Plasma |
| 4521 | p-c-pepta | nmol/l | nmol/l | 2173 | 1610 | 93% | name+unit+values | 0.83 | [0.58, 0.8, 1.02, 1.23, 1.43, 1.7, 1.99, 2.4, 3.11] | AF[0.7,1.6] AM[0.7,1.6] | N[144];A[975];L[26];H[102] |  | P -C-peptidi, proinsuliinin, aterianjälkeinen |  | Plasma |  | C peptide [Moles/volume] in Serum or Plasma --post meal |
| 4522 | p-shbg | nmol/l | nmol/l | 791 | 465 | 51% | name+unit+values | 0 | [18, 23, 27, 30, 34, 38, 43, 51, 64] | AM[18,54] | N[17];A[160] |  |  | Sukupuolihormoneja sitova globuliini | Plasma |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 4523 | p-shbg |  |  | 771 | 423 | 49% | name+values | 4.15 | [17, 22, 26, 31, 35, 41, 47, 56, 71] | AF[32,128] AM[21,77] | A[245] |  |  | Sukupuolihormoneja sitova globuliini | Plasma |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 4524 | patologisetlieriöt |  |  | 508 | 307 | 100% | name | 100 |  |  | N[96] | POS 95% |  |  |  |  | Pathologic casts [Presence] in Urine sediment |
| 4525 | pt-dxm-r1 |  |  | 6485 | 5002 | 99% | name | 99.8 |  |  | N[158] |  | Pt-Deksametasoni-koe, lyhyt |  | Patient |  | Short dexamethasone suppression test |
| 4526 | pt-obd-1 |  |  | 1721 | 1663 | 100% | name | 100 |  |  | N[332];A[16];AA[55] |  | Pt-Obduktio, aikuinen |  | Patient |  | Autopsy report |
| 4527 | redcelldistributionwidth | % | % | 3647 | 3268 | 99% | name+unit+values | 0 | [12, 12, 13, 13, 13, 13, 13, 14, 14] | AF[,15] AM[,14] | N[3311] |  |  |  |  |  | Erythrocyte distribution width [Ratio] in Red Blood Cells |
| 4528 | s-kyhemag |  |  | 877 | 724 | 83% | name | 100 |  | AF[,16] | N[160];A[71];H[68] | NEG 44%, ABOVE 16%, BELOW 33% | S -Kylmähemagglutiniinit |  | Serum |  | Cold agglutinin [Titer] in Serum |
| 4529 | s-shbg | nmol/l | nmol/l | 33706 | 18032 | 98% | name+unit+values | 0 | [17, 21, 25, 29, 33, 38, 44, 52, 65] | AF[26,128] AM[18,71] | N[10671];A[2163];L[1893];LL[16];H[1414] |  | S -Sukupuolihormoneja sitova globuliini |  | Serum |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 4530 | s-shbg |  |  | 755 | 542 | 2% | name | 100 |  | AM[11,48] | N[12];L[7] |  | S -Sukupuolihormoneja sitova globuliini |  | Serum |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 4531 | s-sukupuolihormonejasitovaglobuliini | nmol/l | nmol/l | 569 | 377 | 90% | name+unit+values | 0 | [16, 21, 26, 30, 33, 37, 43, 50, 65] | AF[26,110] AM[15,48] | N[280];A[37];L[18];H[55] |  |  |  | Serum |  | Sex hormone binding globulin [Moles/volume] in Serum or Plasma |
| 4532 | s-teofy | umol/l | umol/l | 621 | 346 | 77% | name+unit+values | 0 | [20, 28, 34, 40, 45, 52, 58, 69, 84] | AF[25,100] AM[25,100] | N[96];A[200];L[30];H[6] |  | S -Teofylliini |  | Serum |  | Theophylline [Moles/volume] in Serum or Plasma |
| 4533 | u-hyaliinilieriöt | e6/l | e6/l | 742 | 437 | 98% | name+unit+values | 0 | [0, 0, 0, 0, 0, 0.1, 0.1, 0.3, 0.7] |  | N[361];A[18];H[27] |  |  |  | Urine |  | Hyaline casts [#/volume] in Urine |
| 4534 | yersinia |  |  | 1278 | 1026 | 100% | name | 100 |  |  | N[391];A[7] | NEG 99% |  |  |  |  | Yersinia sp [Presence] in Specimen |
| 4535 | yersiniabakteerinho |  |  | 579 | 557 | 100% | name | 100 |  |  |  | NEG 98% |  |  |  |  | Yersinia sp DNA [Presence] in Specimen by NAA with probe detection |
| 4536 | zb-be | mmol/l | mmol/l | 4875 | 687 | 88% | name+unit+values | 0 | [-4.1, -2.6, -1.6, -0.8, -0.1, 0.8, 1.7, 2.9, 4.9] | AF[-2.5,2.5] AM[-2.5,2.5] | A[1795] |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Central blood |  | Base excess in Central venous blood |
| 4537 | zb-be |  |  | 695 | 120 | 12% | name | 100 |  |  |  |  |  | Beryllium; aBE-emäsylimäärä; vBE-emäsylimäärä; cBE-emäsylimäärä | Central blood |  | Base excess in Central venous blood |
| 4538 | äänesaudio |  |  | 2795 | 2573 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pure tone audiometry |

