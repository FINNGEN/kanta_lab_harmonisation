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
Here is group 278.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3035795 | FMR1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 20,110 |
| 3044643 | HFE gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 54,790 |
| 3044589 | NPHS1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 0 |
| 3049939 | SERPINA1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 1,820 |
| 40763542 | NPHS2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.988 | 3,440 |
| 3047555 | MLH1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.967 | 1,350 |
| 3037320 | Microscopic observation [Identifier] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.949 | 8,890 |
| 40763631 | SERPINE1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.933 | 0 |
| 40760871 | Heparin induced platelet Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.926 | 7,950 |
| 43533842 | Heparin induced platelet IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.917 | 3,710 |
| 3052805 | MSH2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.916 | 0 |
| 3042350 | MSH6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.916 | 0 |
| 43534045 | MCM6 gene c.-13910C>T and -13915T>G [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.915 | 0 |
| 36659930 | SERPINA1 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.914 | 0 |
| 21491194 | MLH1+MSH2+MSH6+PMS2 gene deletion+duplication and full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.913 | 39,790 |
| 3044596 | NPHS1 gene targeted mutation analysis in Body fluid by Molecular genetics method | LOINC | TRUE |  | 0.911 | 0 |
| 21494429 | FMR1 gene CGG repeat analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.910 | 0 |
| 21494571 | CNBP gene CCTG repeat analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.902 | 0 |
| 46235504 | MSH2 gene+MLH1 gene+MSH6 gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.901 | 0 |
| 3029869 | HBB gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.896 | 3,560 |
| 36660223 | HLA-DQA1 and HLA-DQB1 typing panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.896 | 0 |
| 3043058 | FMR1 gene targeted mutation analysis in Amniotic fluid by Molecular genetics method | LOINC | TRUE |  | 0.890 | 0 |
| 3019707 | SERPINA1 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.888 | 5,160 |
| 3021269 | Microscopic observation [Identifier] in Tissue by Other stain | LOINC | TRUE |  | 0.887 | 0 |
| 40763541 | NPHP1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.884 | 0 |
| 1617723 | MLH1 gene methylation analysis in Blood by Molecular genetics method | LOINC | TRUE |  | 0.884 | 0 |
| 3024198 | Microscopic observation [Identifier] in Tissue by Giemsa stain | LOINC | TRUE |  | 0.883 | 0 |
| 37019979 | MLH1 gene deletion+duplication and full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.883 | 0 |
| 3021339 | Microscopic observation [Identifier] in Tissue by Wright Giemsa stain | LOINC | TRUE |  | 0.881 | 0 |
| 3014155 | Microscopic observation [Identifier] in Tissue by Quinacrine fluorescent stain | LOINC | TRUE |  | 0.879 | 0 |
| 3026439 | Microscopic observation [Identifier] in Tissue by Cyto stain | LOINC | TRUE |  | 0.878 | 0 |
| 40763594 | HBA2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.877 | 0 |
| 3031465 | APOE gene allele 1 [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.877 | 0 |
| 43533841 | Heparin induced platelet IgG Ab in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.877 | 11,420 |
| 40769162 | HBA1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.876 | 0 |
| 3043870 | Heparin induced platelet Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.875 | 3,280 |
| 3006864 | Microscopic observation [Identifier] in Tissue by Tetrachrome stain | LOINC | TRUE |  | 0.874 | 0 |
| 3034581 | FMR1 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.873 | 1,670 |
| 46234901 | SERPING1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.873 | 0 |
| 36660277 | F2 gene.c.20210G>A and c.1691G>A panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.871 | 0 |
| 3032444 | FH gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.871 | 0 |
| 3015816 | F5 gene p.Arg506Gln [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.871 | 21,070 |
| 3038834 | MUTYH gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.871 | 0 |
| 3032354 | APOE gene allele 2 [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.870 | 0 |
| 3019634 | Microscopic observation [Identifier] in Tissue by Wright stain | LOINC | TRUE |  | 0.870 | 0 |
| 3004240 | Microscopic observation [Identifier] in Tissue by Supravital stain | LOINC | TRUE |  | 0.870 | 0 |
| 42528660 | NBN gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.869 | 3,510 |
| 3027955 | HFE gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.869 | 77,230 |
| 3032948 | Heparin induced platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.869 | 189,970 |
| 3036910 | Microscopic observation [Identifier] in Tissue by Trichrome stain | LOINC | TRUE |  | 0.868 | 0 |
| 3025008 | F2 gene c.20210G>A [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.867 | 41,860 |
| 21491431 | HLA-B*58:01 [Presence] in Blood or Tissue | LOINC | TRUE |  | 0.866 | 2,850 |
| 3016717 | Microscopic observation [Identifier] in Tissue by Steiner stain | LOINC | TRUE |  | 0.864 | 0 |
| 3011173 | Microscopic observation [Identifier] in Tissue by Hematoxylin and eosin stain | LOINC | TRUE |  | 0.864 | 49,040 |
| 1092160 | HBG2 gene mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.864 | 0 |
| 3004053 | ERBB2 gene duplication [Presence] in Tissue by FISH | LOINC | TRUE |  | 0.863 | 7,920 |
| 40771486 | SERPINA10 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.862 | 0 |
| 40762140 | F5 gene p.His1299Arg [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.861 | 0 |
| 3029275 | FBN1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.861 | 0 |
| 3035518 | FXN gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.859 | 0 |
| 3029984 | BRCA1+BRCA2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.859 | 3,380 |
| 3005656 | Microscopic observation [Identifier] in Tissue by Rhodamine-auramine fluorochrome stain | LOINC | TRUE |  | 0.859 | 0 |
| 3047756 | MTHFR gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.859 | 5,260 |
| 3026898 | HFE gene.p.Cys282Tyr [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.858 | 26,220 |
| 3053334 | CYBA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.857 | 0 |
| 1616577 | CFTR and FMR1 (CGG repeat) and SMN1 gene mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.857 | 0 |
| 1092152 | HBG1 gene mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.857 | 0 |
| 1617309 | MLH1 gene methylation analysis in Tumor by Molecular genetics method | LOINC | TRUE |  | 0.855 | 0 |
| 21494296 | CNGB3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.851 | 0 |
| 40769528 | FMR1 gene activation in Blood by Molecular genetics method | LOINC | TRUE | % | 0.851 | 0 |
| 1259562 | CYP3A4 gene c.6C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.851 | 0 |
| 3036708 | FSHD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.850 | 0 |
| 3038534 | MT-ND6 gene m.14484T>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.850 | 0 |
| 3014979 | Microscopic observation [Identifier] in Tissue by Wet preparation | LOINC | TRUE |  | 0.849 | 0 |
| 3017281 | Microscopic observation [Identifier] in Tissue by Electron microscopy thin sectiion | LOINC | TRUE |  | 0.849 | 0 |
| 3042569 | HPS1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.849 | 0 |
| 3052594 | NCF2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.849 | 0 |
| 3040600 | MT-TL1 gene m.3256C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.846 | 0 |
| 3030784 | F13A1 gene p.Val34Leu [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.844 | 0 |
| 3042587 | MT-TK gene m.8356T>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.844 | 0 |
| 37173660 | Vitamin K mass concentration in serum | SNOMED | TRUE |  | 0.843 | 0 |
| 3039275 | MT-TL1 gene m.3291T>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.840 | 0 |
| 3040668 | CNBP gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.840 | 0 |
| 3041626 | MT-TL1 gene m.3271T>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.839 | 0 |
| 3042593 | MT-TL1 gene m.3252T>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.838 | 0 |
| 3003648 | SERPINA1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.838 | 17,300 |
| 36305996 | KIT gene c.2447A>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.837 | 0 |
| 649102 | HLA-B27 [Measurement] in Blood or Tissue | LOINC | FALSE |  | 0.837 | 0 |
| 3001453 | SERPINA1 gene p.Glu342Lys [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.836 | 1,720 |
| 42868527 | FSHB gene c.-211G>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.836 | 0 |
| 37170938 | Vitamin K mass concentration in plasma | SNOMED | TRUE |  | 0.836 | 0 |
| 3044197 | NEB gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.835 | 3,990 |
| 46235518 | HTR2C gene c.-759C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.834 | 0 |
| 3049444 | CNR1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.834 | 0 |
| 3038994 | MT-ATP6 gene m.8993T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.833 | 0 |
| 3016220 | Menadione [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.833 | 5,480 |
| 46236841 | SERPINF1 gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.833 | 0 |
| 3026139 | F2 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.832 | 7,300 |
| 3029139 | APOE gene alleles e2 and e3 and e4 [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.831 | 21,810 |
| 3050601 | C10orf2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.831 | 0 |
| 3966642 | COL4A3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.831 | 0 |
| 3030483 | Platelet factor 4 Ag [Presence] in Platelet poor plasma by Immunoassay | LOINC | TRUE |  | 0.830 | 0 |
| 3044353 | GPC3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.830 | 0 |
| 3002431 | Phytonadione [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.830 | 35,820 |
| 3048224 | HFE gene c.187G>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.829 | 0 |
| 3031806 | HLA-B*57:01 [Presence] in Specimen | LOINC | TRUE |  | 0.829 | 13,290 |
| 3038623 | PHEX gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.828 | 0 |
| 3011836 | F2 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.828 | 66,780 |
| 3035453 | Microscopic observation [Identifier] in Kidney fine needle aspirate by Cyto stain | LOINC | TRUE |  | 0.827 | 0 |
| 3041464 | NPHS1 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.827 | 0 |
| 36660327 | Microscopic observation [Identifier] in Skin by Acid fast stain | LOINC | TRUE |  | 0.827 | 0 |
| 21491432 | HLA-A*31:01 [Presence] in Blood or Tissue | LOINC | TRUE |  | 0.825 | 0 |
| 3050631 | PLOD1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.824 | 0 |
| 3052047 | Heparin IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.824 | 0 |
| 3002554 | SERPINA1 gene p.Glu264Val [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.822 | 0 |
| 3052400 | PABPN1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.822 | 0 |
| 3038521 | CBS gene c.833T>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.818 | 0 |
| 3046251 | Low molecular weight heparin induced platelet Ab [Presence] in Serum | LOINC | TRUE |  | 0.816 | 4,820 |
| 3029589 | HLA-B*57:01 [Presence] | LOINC | TRUE |  | 0.815 | 12,380 |
| 3026719 | Microscopic observation [Identifier] in Skin by Tzanck smear | LOINC | TRUE |  | 0.813 | 1,020 |
| 1176003 | Microscopic observation [Identifier] in Skin by Gram stain | LOINC | TRUE |  | 0.812 | 0 |
| 3004519 | Platelet factor 4 Ag [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE |  | 0.811 | 0 |
| 3040391 | Heparin Ab [Presence] in Platelet poor plasma by Platelet aggregation | LOINC | TRUE |  | 0.809 | 52,500 |
| 3024856 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 10*3.[arb'U]/L | 0.807 | 149,080 |
| 37171143 | Vitamin K1 epoxide mass concentration in plasma | SNOMED | TRUE |  | 0.805 | 0 |
| 1259758 | HLA-B gene.g.31431780T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.805 | 0 |
| 3011498 | APOE gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.805 | 20,750 |
| 3024782 | Heparin cofactor II Ag [Mass/volume] in Platelet poor plasma by Immunoassay | LOINC | TRUE | mg/L | 0.804 | 0 |
| 44816752 | ERBB2 gene copy number/nucleus in Tissue by FISH | LOINC | TRUE | 1 | 0.803 | 2,080 |
| 3022001 | Microscopic observation [Identifier] in Skin by KOH preparation | LOINC | TRUE |  | 0.802 | 3,220 |
| 3025684 | Heparin unfractionated [Units/volume] in Platelet poor plasma by Chromogenic method | LOINC | TRUE | 10*3.[arb'U]/L | 0.802 | 759,030 |
| 3966697 | HLA-DQA1 SSO panel - Blood or Tissue by NAA with probe detection | LOINC | TRUE |  | 0.801 | 0 |
| 3045683 | HLA typing for celiac disease panel - Blood or Tissue | LOINC | TRUE |  | 0.801 | 32,760 |
| 36303820 | Platelet glycoprotein IV Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.794 | 0 |
| 3024865 | Alpha tocopherol [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.794 | 107,400 |
| 3036779 | HLA-B27 [Presence] by NAA with probe detection | LOINC | TRUE |  | 0.788 | 147,360 |
| 1617486 | ERBB2 gene duplication in Tumor by FISH | LOINC | TRUE |  | 0.785 | 0 |
| 37160530 | Human epidermal growth factor receptor 2 gene amplification detected | SNOMED | TRUE |  | 0.783 | 0 |
| 35976975 | ERBB2 gene amplification measurement | OMOP Genomic | FALSE |  | 0.783 | 0 |
| 3002252 | Warfarin [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.782 | 7,750 |
| 3033347 | HLA-B27 [Presence] by Flow cytometry (FC) | LOINC | TRUE |  | 0.781 | 94,310 |
| 40761887 | Phytonadione [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.781 | 1,110 |
| 3046082 | Antithrombin Ag [Presence] in Platelet poor plasma by Immunoassay | LOINC | TRUE |  | 0.780 | 1,190 |
| 3049793 | Tocopherols [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.778 | 3,200 |
| 4133684 | Apolipoprotein E genotype determination | SNOMED | TRUE |  | 0.773 | 0 |
| 37473907 | Vitamin K molar concentration in plasma | SNOMED | FALSE |  | 0.772 | 0 |
| 44816777 | ERBB2 gene (HER2) duplication associated observations panel - Tissue by FISH | LOINC | TRUE |  | 0.767 | 0 |
| 3007561 | Coenzyme Q10 [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.764 | 41,120 |
| 3032386 | ERBB2 gene copy number/Chromosome 17 copy number in Tissue by FISH | LOINC | TRUE |  | 0.762 | 5,900 |
| 36032421 | HLA-DP and DQ and DR (class II) typing panel - Blood or Tissue by High resolution | LOINC | TRUE |  | 0.762 | 0 |
| 36660558 | Celiac disease IgA and HLA typing and serology panel - Blood or Tissue | LOINC | TRUE |  | 0.761 | 0 |
| 43055014 | HER2 [Presence] in Tissue by Immunoassay | LOINC | TRUE |  | 0.759 | 0 |
| 1259917 | HLA-DPB1+DPA1 Typing panel - Blood or Tissue | LOINC | TRUE |  | 0.756 | 0 |
| 36032166 | Retinol and Alpha tocopherol panel - Serum or Plasma | LOINC | TRUE |  | 0.755 | 0 |
| 3038224 | Microscopic observation [Identifier] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.755 | 15,257,480 |
| 36660354 | APOA2 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.754 | 0 |
| 35953767 | APOE (apolipoprotein E) gene variant measurement | OMOP Genomic | FALSE |  | 0.753 | 0 |
| 42537964 | HLA-B*57:01 detected | SNOMED | TRUE |  | 0.752 | 0 |
| 3008898 | HLA-B27 [Presence] | LOINC | TRUE |  | 0.751 | 218,980 |
| 3965730 | MYC gene amplification in Tissue by FISH | LOINC | TRUE |  | 0.751 | 0 |
| 3042800 | 7-Dehydrocholesterol [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.750 | 0 |
| 3008996 | Microscopic observation [Identifier] in Tissue by Reticulin stain | LOINC | TRUE |  | 0.750 | 1,070 |
| 36032108 | HLA-DP and DQ and DR (class II) typing panel - Blood or Tissue by Low resolution | LOINC | TRUE |  | 0.750 | 0 |
| 3040040 | HTT gene mutation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.750 | 0 |
| 3036613 | Microscopic observation [Identifier] in Tissue by Calcofluor white | LOINC | TRUE |  | 0.749 | 0 |
| 3026450 | Microscopic observation [Identifier] in Tissue by Methenamine silver nitrate stain | LOINC | TRUE |  | 0.749 | 0 |
| 1002353 | APOA1 gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.749 | 0 |
| 4306238 | Serum vitamin K measurement | SNOMED | TRUE |  | 0.747 | 0 |
| 3025027 | Microscopic observation [Identifier] in Tissue by Gimenez stain | LOINC | TRUE |  | 0.745 | 0 |
| 3040097 | APTX gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.744 | 0 |
| 3051704 | Genechip kit panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.744 | 0 |
| 46234911 | APP gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.743 | 0 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.742 | 0 |
| 3000593 | Cobalamin (Vitamin B12) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.741 | 25,971,160 |
| 3024120 | Thiamine [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.741 | 103,840 |
| 3021679 | MT-TL1 gene m.3243A>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.740 | 0 |
| 37019633 | U Ag inferred phenotype [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.737 | 0 |
| 46235496 | HTR2A gene c.-1438G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.737 | 0 |
| 19643239 | ERBB3 gene amplification measurement | OMOP Genomic | FALSE |  | 0.735 | 0 |
| 4020127 | Vitamin K measurement | SNOMED | TRUE |  | 0.734 | 149,060 |
| 37021404 | S Ag inferred phenotype [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.733 | 0 |
| 3032978 | Calcidiol and Calciferol panel - Serum or Plasma | LOINC | TRUE |  | 0.733 | 10,110 |
| 40763334 | IL28B gene associated variant rs12979860 [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.733 | 8,270 |
| 3006615 | Calciferol (Vit D2) [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.732 | 1,995,740 |
| 44816941 | Coenzyme Q10 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.729 | 0 |
| 3037334 | Vitamin D+Metabolites [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.726 | 1,559,310 |
| 40758283 | Biotinidase panel - Serum or Plasma | LOINC | TRUE |  | 0.718 | 0 |
| 21494138 | Phytanate and pristanate panel - Serum or Plasma | LOINC | TRUE |  | 0.712 | 0 |
| 36660707 | Vitamin B6 and metabolites panel - Serum or Plasma | LOINC | TRUE |  | 0.710 | 0 |
| 3015620 | Creatine kinase panel - Serum or Plasma | LOINC | TRUE |  | 0.707 | 136,230 |
| 36303616 | 1,25-Dihydroxyvitamin D and 1,25-Dihydroxyvitamin D2 and 1,25-Dihydroxyvitamin D3 panel - Serum or Plasma | LOINC | TRUE |  | 0.700 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11976 | b-apoe-d |  |  | 213 | 199 | 100% | name | 100 |  |  | N[44] |  | B -Apolipoproteiini E, DNA-tutkimus |  | Blood | DNA test | APOE gene genotype in Blood or Tissue by Molecular genetics method |
| 11977 | b-atrytyd |  |  | 299 | 292 | 98% | name | 100 |  |  | N[48] |  | B -Alfa-1-antitrypsiinin genotyypitys, DNA-tutkimus |  | Blood |  | SERPINA1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11978 | b-dm2alld |  |  | 158 | 157 | 89% | name | 100 |  |  | A[13] |  | B -Dystrofia myotonica tyyppi 2 (DM2), ZNF9-geenin toistojakson alleelikokojen DNA-tutkimus |  | Blood |  | CNBP gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11979 | b-fii-d | form | form | 138 | 135 | 2% | name+unit | 100 |  |  |  |  | B -Protrombiinigeeni, DNA-tutkimus |  | Blood | DNA test | F2 gene c.*97G>A [Presence] in Blood or Tissue by Molecular genetics method |
| 11980 | b-fii-d |  |  | 8081 | 7264 | 98% | name | 100 |  |  | N[1797] | NEG <1% | B -Protrombiinigeeni, DNA-tutkimus |  | Blood | DNA test | F2 gene c.*97G>A [Presence] in Blood or Tissue by Molecular genetics method |
| 11981 | b-frax-d |  |  | 366 | 358 | 100% | name | 100 |  |  | N[67] |  | B -Fragiili-X,-FMR1-geenin DNA-tutkimus |  | Blood | DNA test | FMR1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11982 | b-hemok-d |  |  | 684 | 658 | 91% | name | 100 |  |  | N[31] | POS 7%, NEG 10% | B -Hemokromatoosi, DNA-tutkimus |  | Blood | DNA test | HFE gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11983 | b-hepartp | u/ml | u/ml | 128 | 113 | 23% | name+unit+values | 3.12 | [0, 0, 0.02, 0.03, 0.04, 0.06, 0.1, 0.23, 0.87] |  | N[54] |  | B -Hepariinitrombosytopeniatutkimus |  | Blood |  | Heparin-platelet factor 4 Ab [Units/volume] in Serum or Plasma by Immunoassay |
| 11984 | b-hepartp |  |  | 407 | 339 | 72% | name | 97.54 |  |  | N[89] | POS 11%, NEG 47% | B -Hepariinitrombosytopeniatutkimus |  | Blood |  | Heparin-platelet factor 4 Ab [Presence] in Serum or Plasma by Immunoassay |
| 11985 | b-hfe-d |  |  | 789 | 768 | 100% | name | 100 |  |  | N[155] | NEG 1% | B -Periytyvään hemokromatoosiin liittyvien HFE-geenin valtamutaatioiden tutkimus |  | Blood | DNA test | HFE gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11986 | b-hlaabac |  |  | 122 | 120 | 100% | name | 100 |  |  | N[20] |  | B -Abacavir-yliherkkyys, HLA-assosiaatio, DNA-tutkimus |  | Blood |  | HLA-B*57:01 [Presence] in Blood or Tissue by Molecular genetics method |
| 11987 | b-hlakeli |  |  | 3115 | 3043 | 100% | name | 100 |  |  | N[119];A[316] | POS 15%, NEG 16% | B -Keliakia, HLA-tautiassosiaatio, DNA-tutkimus |  | Blood |  | HLA-DQ2 and HLA-DQ8 panel - Blood or Tissue by Molecular genetics method |
| 11988 | b-hnpcy-d |  |  | 186 | 180 | 100% | name | 100 |  |  | N[45] |  | B -Periytyvä ei-polypoottinen paksusuolisyöpä (HNPCC), MLH1-, MSH2- tai MSH6-geenin yksittäisen mutaation DNA-tutkimus |  | Blood | DNA test | MLH1+MSH2+MSH6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11989 | b-lakt-d |  |  | 29057 | 27273 | 100% | name | 100 |  |  | N[5072];A[106] |  | B -Laktoosi-intoleranssi, DNA-tutkimus |  | Blood | DNA test | MCM6 gene c.-13910C>T [Presence] in Blood or Tissue by Molecular genetics method |
| 11990 | b-laktoosi-intoleranssi,dna-tutkimus |  |  | 646 | 565 | 100% | name | 100 |  |  | N[53] |  |  |  | Blood |  | MCM6 gene c.-13910C>T [Presence] in Blood or Tissue by Molecular genetics method |
| 11991 | b-nphs1-d |  |  | 272 | 263 | 100% | name | 100 |  |  | N[6] |  | B -Kongenitaali nefroosi (CNF), kahden NPHS1-geenin valtamutaation DNA-tutkimus |  | Blood | DNA test | NPHS1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11992 | b-protrombiinigeeni,dna-tutkimus |  |  | 203 | 183 | 100% | name | 100 |  |  | N[12] |  |  |  | Blood |  | F2 gene c.*97G>A [Presence] in Blood or Tissue by Molecular genetics method |
| 11993 | immunohistokemiallinentutkimus |  |  | 199 | 143 | 100% | name | 100 |  |  | A[30] |  |  |  |  |  | Microscopic observation [Identifier] in Tissue by Immune stain |
| 11994 | k-vitamiinitk1jak2,pakettitutkimus |  |  | 211 | 174 | 100% | name | 100 |  |  |  |  |  |  |  |  | Vitamin K1 and Vitamin K2 panel - Serum or Plasma |
| 11995 | k1-vitamiini(fyllokinoni)osatutkimus | ug/l | ug/l | 195 | 162 | 95% | name+unit+values | 0 | [0.15, 0.22, 0.28, 0.36, 0.44, 0.52, 0.7, 0.88, 1.49] |  | N[162] |  |  |  |  |  | Vitamin K1 [Mass/volume] in Serum or Plasma |
| 11996 | k2-vitamiini,menakinoni-4(mk4)osatutkimus | ug/l | ug/l | 203 | 165 | 94% | name+unit+values | 0 | [0.14, 0.16, 0.2, 0.23, 0.26, 0.3, 0.34, 0.44, 0.57] |  | N[194] |  |  |  |  |  | Menaquinone-4 [Mass/volume] in Serum or Plasma |
| 11997 | k2-vitamiini,menakinoni-7(mk7)osatutkimus | ug/l | ug/l | 185 | 151 | 85% | name+unit+values | 0 | [0.13, 0.16, 0.2, 0.24, 0.32, 0.41, 0.73, 1.37, 2.69] |  | N[133] |  |  |  |  |  | Menaquinone-7 [Mass/volume] in Serum or Plasma |
| 11998 | ki-pad-if |  |  | 877 | 777 | 100% | name | 100 |  |  | N[26] |  | Ki-Munuainen, immunofluorenssitutkimus |  | Kidney | Immunofluorescence | Microscopic observation [Identifier] in Kidney by Immunofluorescence |
| 11999 | kudosantigeenib27,dna-tutkimus |  |  | 119 | 115 | 100% | name | 100 |  |  | A[17] | POS 24%, NEG 76% |  |  |  |  | HLA-B27 [Presence] in Blood or Tissue by Molecular genetics method |
| 12000 | kudosnäyte,immunohistokemiallinentutkimus |  |  | 1436 | 1062 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Tissue by Immune stain |
| 12001 | laktoosi-intoleranssi,dna-tutkimus |  |  | 194 | 184 | 100% | name | 100 |  |  | N[37] |  |  |  |  |  | MCM6 gene c.-13910C>T [Presence] in Blood or Tissue by Molecular genetics method |
| 12002 | laktoosi-intoleranssi,dna-tutkimus,verestä |  |  | 211 | 190 | 100% | name | 100 |  |  |  |  |  |  |  |  | MCM6 gene c.-13910C>T [Presence] in Blood by Molecular genetics method |
| 12003 | protrombiinigeeni,dna-tutkimus |  |  | 118 | 87 | 100% | name | 100 |  |  |  |  |  |  |  |  | F2 gene c.*97G>A [Presence] in Blood or Tissue by Molecular genetics method |
| 12004 | sk-iho,immunofluoresenssitutkimus |  |  | 228 | 195 | 100% | name | 100 |  |  |  |  |  |  | Skin |  | Microscopic observation [Identifier] in Skin by Immunofluorescence |
| 12005 | sk-pad-if |  |  | 4781 | 4152 | 100% | name | 100 |  |  | N[627] |  | Sk-Iho, immunofluoresenssitutkimus |  | Skin | Immunofluorescence | Microscopic observation [Identifier] in Skin by Immunofluorescence |
| 12006 | ts-her2ish |  |  | 2114 | 1896 | 100% | name | 100 |  |  | N[419];A[34];AA[200] |  | Ts-HER-2, onkogeeni, ISH-tutkimus |  | Tissue |  | ERBB2 gene amplification [Presence] in Tissue by ISH |
| 12007 | ts-kudosnäyte,immunohistokemiallinentutkimus |  |  | 452 | 372 | 100% | name | 100 |  |  | N[30];A[90] |  |  |  | Tissue |  | Microscopic observation [Identifier] in Tissue by Immune stain |
| 12008 | ts-pad-if |  |  | 311 | 285 | 100% | name | 100 |  |  | N[9] |  | Ts-Kudosnäyte, immunofluoresenssitutkimus |  | Tissue | Immunofluorescence | Microscopic observation [Identifier] in Tissue by Immunofluorescence |
| 12009 | ts-pad-ih |  |  | 55374 | 38080 | 100% | name | 100 |  |  | N[3111];A[672];AA[2933] |  | Ts-Kudosnäyte, immunohistokemiallinen tutkimus |  | Tissue | Immunohistochemical | Microscopic observation [Identifier] in Tissue by Immune stain |

