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
  - **A code that tests for several analytes or pathogens at once is a panel, not its first one.** When the name or `LongName` joins them (`ja`, `+`, or an abbreviation built from several, such as a respiratory test for influenza A and B and SARS-CoV-2), take the panel that covers all of them; mapping it to one of them silently drops the others.
  - **A row with no unit and no values of a bundle code is the order, not a value.** The same `TEST_NAME` often also arrives with a unit and numbers (a component reported under the panel's code); that does not make the empty row a component. If the code orders a bundle, answer the panel for the row with no unit and no values, whatever its other rows are.
  - **The cells of a body fluid** (`Li-`, `Pf-`, `Sy-`, `As-`, `Pd-Solut`: *solut*, cells) are counted and classified together; for the row with no unit and no values, take the fluid's `Cell count panel` when the candidates offer one, not `Cells [#/volume]`.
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
Here is group 21.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3027923 | C peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 25,620 |
| 3032836 | C peptide [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3049479 | C peptide [Moles/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3020460 | C reactive protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 19,578,100 |
| 3051387 | C reactive protein [Mass/volume] in Capillary blood | LOINC | TRUE | mg/L | 1.000 | 164,060 |
| 3025156 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 1.000 | 17,230 |
| 40761606 | C peptide [Moles/volume] in Serum or Plasma --2.5 hours post dose glucose | LOINC | TRUE | nmol/L | 0.981 | 0 |
| 3048845 | C peptide [Moles/volume] in Serum or Plasma --1 hour post dose glucose | LOINC | TRUE | nmol/L | 0.971 | 0 |
| 1091617 | C reactive protein [Mass/volume] in Serum, Plasma or Blood | LOINC | TRUE | mg/L | 0.966 | 0 |
| 40761617 | C peptide [Moles/volume] in Serum or Plasma --4 hours post dose glucose | LOINC | TRUE | nmol/L | 0.963 | 0 |
| 3051746 | C peptide [Moles/volume] in Serum or Plasma --1.5 hours post dose glucose | LOINC | TRUE | nmol/L | 0.963 | 0 |
| 3052365 | C peptide [Moles/volume] in Serum or Plasma --3 hours post dose glucose | LOINC | TRUE | nmol/L | 0.962 | 0 |
| 40761786 | C peptide [Mass/volume] in Serum or Plasma --2 hours post dose glucose | LOINC | TRUE | ug/L | 0.962 | 0 |
| 40761619 | C peptide [Moles/volume] in Serum or Plasma --5 hours post dose glucose | LOINC | TRUE | nmol/L | 0.958 | 0 |
| 3035364 | C peptide [Mass/volume] in Serum or Plasma --fasting | LOINC | TRUE | ug/L | 0.956 | 15,970 |
| 3025991 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain Narrative | LOINC | TRUE |  | 0.955 | 47,800 |
| 3049810 | C peptide [Moles/volume] in Serum or Plasma --1 minute post dose glucose | LOINC | TRUE | nmol/L | 0.955 | 0 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.952 | 2,280,550 |
| 40761613 | C peptide [Moles/volume] in Serum or Plasma --4.5 hours post dose glucose | LOINC | TRUE | nmol/L | 0.951 | 0 |
| 21494697 | CYP3A5 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.950 | 1,100 |
| 43534056 | CYP2B6 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.946 | 0 |
| 3049082 | CYP2C9 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.944 | 5,770 |
| 3010084 | C peptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.944 | 510,920 |
| 3018006 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep | LOINC | TRUE |  | 0.928 | 2,172,990 |
| 46234770 | C reactive protein [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.918 | 0 |
| 40759040 | C peptide [Moles/volume] in Serum or Plasma --post meal | LOINC | TRUE | nmol/L | 0.916 | 0 |
| 3035330 | Microscopic observation [Identifier] in Cervix by Other stain | LOINC | TRUE |  | 0.914 | 17,760 |
| 3050769 | C peptide [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | nmol/L | 0.913 | 0 |
| 21494696 | CYP3A4 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.909 | 0 |
| 3049840 | Microscopic observation [Identifier] in Endocervical brush by Cyto stain | LOINC | TRUE |  | 0.908 | 0 |
| 3030808 | C peptide [Moles/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | nmol/L | 0.907 | 0 |
| 3010156 | C reactive protein [Mass/volume] in Serum or Plasma by High sensitivity method | LOINC | TRUE | mg/L | 0.905 | 6,953,000 |
| 3030298 | C peptide [Moles/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 3029605 | C peptide [Moles/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 3030208 | C peptide [Moles/volume] in Serum or Plasma --7th specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 3029593 | C peptide [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 648940 | C reactive protein [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.900 | 0 |
| 3035320 | C reactive protein [Mass/volume] in Body fluid | LOINC | TRUE | mg/L | 0.899 | 3,540,080 |
| 43055531 | CYP3A5 gene c.6986A>G(*3) [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.893 | 0 |
| 42870365 | C reactive protein [Mass/volume] in Blood by High sensitivity method | LOINC | TRUE | mg/L | 0.890 | 2,422,920 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.889 | 0 |
| 1469985 | C reactive protein [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | mg/L | 0.888 | 0 |
| 1091494 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep.computer assisted | LOINC | TRUE |  | 0.887 | 0 |
| 3052060 | C peptide [Moles/volume] in Serum or Plasma --5 minutes pre dose glucose | LOINC | TRUE | nmol/L | 0.887 | 0 |
| 3053233 | C peptide [Moles/volume] in Serum or Plasma --10 minutes post dose glucose | LOINC | TRUE | nmol/L | 0.886 | 0 |
| 3964707 | CYP2C Cluster Allele [Genotype] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.886 | 0 |
| 3041162 | CYP2D6 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.883 | 3,940 |
| 3028766 | C reactive protein [Titer] in Serum or Plasma | LOINC | TRUE | 1 | 0.881 | 59,270 |
| 21491851 | CYP2C8 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.881 | 0 |
| 3001529 | Microscopic observation [Identifier] in Cervix by Gram stain | LOINC | TRUE |  | 0.881 | 179,440 |
| 3018559 | Microscopic observation [Identifier] in Buccal smear by Cyto stain | LOINC | TRUE |  | 0.880 | 0 |
| 1001906 | CYP4F2 gene c.1297G>A [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.876 | 0 |
| 43534058 | CYP1A2 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.872 | 0 |
| 3000965 | C reactive protein [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.870 | 131,460 |
| 40760251 | CYP2C19 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.868 | 2,750 |
| 21493567 | CYP2C9 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.861 | 0 |
| 40759285 | CYP2C9 gene allele 2 [Identifier] in Blood by Molecular genetics method Nominal | LOINC | TRUE |  | 0.859 | 2,230 |
| 43055138 | CYP2B6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.847 | 0 |
| 3964652 | VKORC1 gene allele [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.829 | 0 |
| 1988606 | C reactive protein [Units/volume] in Body fluid | LOINC | TRUE | [arb'U]/L | 0.822 | 0 |
| 3044417 | C reactive protein [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | mg/L | 0.815 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 994 | -cyp2b6 |  |  | 3130 | 3025 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | CYP2B6 gene allele [Genotype] in Blood or Tissue by Molecular genetics method |
| 995 | -cyp2c9 |  |  | 3130 | 3025 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | CYP2C9 gene allele [Genotype] in Blood or Tissue by Molecular genetics method |
| 996 | -cyp3a5 |  |  | 3130 | 3025 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | CYP3A5 gene allele [Genotype] in Blood or Tissue by Molecular genetics method |
| 997 | -cyp4f2 |  |  | 3121 | 3016 | 100% | name+values | 46.78 | [11, 11, 11, 11, 11, 11, 13, 13, 13] |  | N[1450] |  |  |  |  |  | CYP4F2 gene allele [Genotype] in Blood or Tissue by Molecular genetics method |
| 998 | b-crp-0 | mg/l | mg/l | 280 | 137 | 64% | name+unit+values | 0 | [6, 8, 10, 13, 19, 26, 38, 55, 95] | AF[,10] | N[86];H[194] |  |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 999 | b-crp-0 |  |  | 159 | 92 | 36% | name | 100 |  | AF[,10] | N[150] | BELOW 95% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 1000 | b-crp-os |  |  | 722 | 395 | 100% | name+values | 36.01 | [8, 12, 17, 22, 29, 39, 58, 72, 103] |  |  | ABOVE 2%, BELOW 33% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 1001 | b-crp-ospkl |  |  | 718 | 401 | 100% | name+values | 33.29 | [7, 10, 13, 20, 29, 42, 58, 85, 116] |  |  | ABOVE 3%, BELOW 29% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 1002 | b-crp-poc | mg/l | mg/l | 3324 | 1408 | 66% | name+unit+values | 0.15 | [6, 9, 12, 16, 21, 29, 40, 56, 85] |  |  |  |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 1003 | b-crp-poc |  |  | 1709 | 1044 | 34% | name | 98.89 |  |  |  | ABOVE 2%, BELOW 93% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 1004 | b-crp-pt | mg/l | mg/l | 479 | 383 | 35% | name+unit+values | 0 | [7, 9, 13, 18, 26, 36, 49, 69, 108] | AF[0,9] AM[0,10] | N[68];A[372] |  |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 1005 | b-crp-pt |  |  | 895 | 696 | 65% | name+values | 71.06 | [7, 10, 13, 18, 26, 38, 55, 87, 119] | AF[0,10] AM[0,10] | N[447];A[94] | ABOVE 1%, BELOW 67% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 1006 | b-crp-v | mg/l | mg/l | 1836 | 881 | 66% | name+unit+values | 0 | [4.8, 9.5, 12, 17, 23, 35, 49, 68, 107] | AF[0,10] AM[0,10] | A[1326] |  |  |  | Blood | Free or unconjugated | C reactive protein [Mass/volume] in Blood |
| 1007 | b-crp-v |  |  | 961 | 617 | 34% | name+values | 78.88 | [1.3, 1.6, 2.1, 2.7, 3.3, 4.1, 5.2, 6.1, 7.9] | AF[0,10] AM[0,10] |  | ABOVE 3%, BELOW 75% |  |  | Blood | Free or unconjugated | C reactive protein [Mass/volume] in Blood |
| 1008 | b-crpp | mg/l | mg/l | 6755 | 4559 | 55% | name+unit+values | 0.03 | [6, 7, 9, 12, 16, 22, 31, 46, 76] | AF[,10] AM[,10] MF[,10] | N[51];H[4418] |  |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 1009 | b-crpp |  |  | 5630 | 4184 | 45% | name | 100 |  | AF[,10] AM[,10] MF[,10] MM[,10] | N[104];H[23] | ABOVE 2%, BELOW 98% |  |  | Blood |  | C reactive protein [Mass/volume] in Blood |
| 1010 | cb-crp(qr) | mg/l | mg/l | 3605 | 1138 | 64% | name+unit+values | 0.08 | [6, 8, 10, 14, 19, 25, 35, 50, 81] | AF[0,10] | N[1087];A[2518] |  |  |  | Capillary blood |  | C reactive protein [Mass/volume] in Capillary blood |
| 1011 | cb-crp(qr) |  |  | 2040 | 923 | 36% | name | 100 |  | AF[0,10] | N[2011];A[29] | ABOVE 2%, BELOW 97% |  |  | Capillary blood |  | C reactive protein [Mass/volume] in Capillary blood |
| 1012 | crp-p | mg/l | mg/l | 1050 | 388 | 74% | name+unit+values | 0 | [7, 11, 15, 21, 28, 36, 49, 68, 105] | AF[0,10] AM[0,10] | N[205];A[845] |  |  | Metakoliinialtistuskoe, keuhkoputket |  | Upright (standing) | C reactive protein [Mass/volume] in Blood |
| 1013 | crp-p |  |  | 364 | 251 | 26% | name | 100 |  | AF[0,10] AM[0,10] | N[350];A[14] | ABOVE 4%, BELOW 93% |  | Metakoliinialtistuskoe, keuhkoputket |  | Upright (standing) | C reactive protein [Mass/volume] in Blood |
| 1014 | fs-jc-pept | nmol/l | nmol/l | 166 | 166 | 100% | name+unit+values | 0 | [0.37, 0.52, 0.64, 0.74, 0.85, 0.98, 1.16, 1.38, 1.8] |  | A[66] |  |  |  | Fasting serum |  | C peptide [Moles/volume] in Serum or Plasma --fasting |
| 1015 | j-papa |  |  | 185 | 138 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 1016 | p-c-pept-120min |  |  | 128 | 121 | 100% | name+values | 0 | [0.44, 0.7, 0.86, 1.1, 1.3, 1.6, 2, 2.3, 2.7] |  |  |  |  |  | Plasma |  | C peptide [Moles/volume] in Serum or Plasma --2 hours post dose glucose |
| 1017 | p-c-peptidi | nmol/l | nmol/l | 232 | 169 | 86% | name+unit+values | 0 | [0.45, 0.61, 0.81, 1, 1.2, 1.5, 1.8, 2.4, 3] |  | N[52] |  |  |  | Plasma |  | C peptide [Moles/volume] in Serum or Plasma |
| 1018 | p-crp-hoi | mg/l | mg/l | 1174 | 336 | 75% | name+unit+values | 0 | [5, 7, 9.1, 14, 20, 30, 44, 66, 106] |  | A[533] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1019 | p-crp-hoi |  |  | 391 | 199 | 25% | name | 100 |  |  |  | BELOW 89% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1020 | p-crp-hy | mg/l | mg/l | 9241 | 5378 | 57% | name+unit+values | 0 | [7, 9, 12, 16, 21, 30, 42, 60, 94] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | A[3456];H[2217] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1021 | p-crp-hy |  |  | 6857 | 4518 | 43% | name | 100 |  | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | A[116];H[8] | ABOVE 2%, BELOW 95% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1022 | p-crp-oma | mg/l | mg/l | 1613 | 702 | 55% | name+unit+values | 0 | [6, 8, 11, 15, 20, 26, 35, 52, 83] | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[301];H[1169] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1023 | p-crp-oma |  |  | 1306 | 763 | 45% | name | 100 |  | AF[0,10] AM[0,10] MF[0,10] MM[0,10] | N[578];H[22] | ABOVE 1%, BELOW 97% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1024 | p-crp-p | mg/l | mg/l | 197 | 133 | 16% | name+unit+values | 0 | [1.2, 2.5, 4.6, 8.6, 15, 21, 30, 45, 70] | AF[,10] AM[,10] | A[107] |  |  |  | Plasma | Upright (standing) | C reactive protein [Mass/volume] in Serum or Plasma |
| 1025 | p-crp-p |  |  | 1066 | 588 | 84% | name+values | 29.27 | [4.3, 6, 9, 13, 18, 26, 37, 54, 89] | AF[,10] AM[,10] | A[489] | ABOVE <1%, BELOW 28% |  |  | Plasma | Upright (standing) | C reactive protein [Mass/volume] in Serum or Plasma |
| 1026 | p-crp-poc | mg/l | mg/l | 281 | 142 | 52% | name+unit+values | 0 | [4.4, 8, 12, 17, 24, 35, 50, 70, 100] |  | A[45] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1027 | p-crp-poc |  |  | 257 | 150 | 48% | name+values | 46.3 | [1.3, 2.3, 3.8, 6, 9.4, 14, 27, 42, 79] |  |  | BELOW 45% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1028 | p-crp-päi | mg/l | mg/l | 122 | 92 | 95% | name+unit+values | 0 | [0, 0, 1, 1, 3, 6, 12, 24, 44] |  | A[38] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1029 | p-crp. | mg/l | mg/l | 761 | 332 | 73% | name+unit+values | 0 | [2, 4, 9, 13, 19, 27, 40, 62, 106] | AF[,10] | A[502] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1030 | p-crp. |  |  | 275 | 214 | 27% | name | 100 |  | AF[,10] AM[,10] |  |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1031 | p-crphoi | mg/l | mg/l | 6246 | 3193 | 57% | name+unit+values | 0 | [6, 8, 12, 16, 22, 31, 45, 63, 97] | AF[,8] AM[,8] MF[,8] MM[,8] | A[4021];H[27] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1032 | p-crphoi |  |  | 4708 | 2741 | 43% | name+values | 95.92 | [9, 12, 16, 21, 28, 32, 40, 59, 91] | AF[,8] AM[,8] MF[,8] MM[,8] | N[14] | ABOVE 2%, BELOW 93% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1033 | p-crpos | mg/l | mg/l | 385 | 230 | 60% | name+unit+values | 1.56 | [7, 9, 12, 15, 21, 29, 37, 57, 81] |  | A[280] |  |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1034 | p-crpos |  |  | 259 | 180 | 40% | name | 100 |  |  |  | BELOW 97% |  |  | Plasma |  | C reactive protein [Mass/volume] in Serum or Plasma |
| 1035 | s-c-pep-a | nmol/l | nmol/l | 3004 | 2351 | 84% | name+unit+values | 0.03 | [0.3, 0.49, 0.68, 0.85, 1.03, 1.295, 1.58, 1.96, 2.5] | AF[0.7,1.6] AM[0.7,1.6] MM[0.7,1.6] | N[415];A[415];L[698];H[645] |  |  |  | Serum |  | C peptide [Moles/volume] in Serum or Plasma |
| 1036 | s-c-pep-a |  |  | 558 | 429 | 16% | name+values | 39.96 | [0.3, 0.52, 0.704, 0.88, 1.05, 1.304, 1.51, 1.88, 2.37] | AF[0.7,1.6] AM[0.7,1.6] | N[95];A[66];L[99];H[73] | BELOW 9% |  |  | Serum |  | C peptide [Moles/volume] in Serum or Plasma |
| 1037 | s-c-pept | nmol/l | nmol/l | 1585 | 1171 | 84% | name+unit+values | 0 | [0.25, 0.44, 0.63, 0.79, 0.94, 1.13, 1.38, 1.73, 2.34] | AF[0.25,0.7] AM[0.25,0.7] | N[34];A[62] |  | S -C-peptidi |  | Serum |  | C peptide [Moles/volume] in Serum or Plasma |
| 1038 | s-c-pept |  |  | 300 | 264 | 16% | name+values | 48.67 | [0.29, 0.48, 0.65, 0.85, 0.99, 1.21, 1.51, 1.93, 2.61] |  | N[46];A[47] | BELOW 23% | S -C-peptidi |  | Serum |  | C peptide [Moles/volume] in Serum or Plasma |

