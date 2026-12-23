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
Here is group 277.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 43055138 | CYP2B6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 0 |
| 3049410 | CYP2D6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 2,060 |
| 21493567 | CYP2C9 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 0 |
| 40769150 | CYP2C19 gene targeted mutation analysis in Blood by Molecular genetics method | LOINC | TRUE |  | 1.000 | 2,450 |
| 1001873 | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 0 |
| 1001710 | SLCO1B1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 0 |
| 3037060 | TPMT gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 9,200 |
| 43055139 | VKORC1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 0 |
| 21494702 | CYP3A4 and CYP3A5 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.973 | 0 |
| 3048870 | JAK2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.967 | 82,490 |
| 1259576 | SLCO1B1 gene.c.521T>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.966 | 0 |
| 44786665 | CYP3A4 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.965 | 3,940 |
| 1002341 | TPMT gene and NUDT15 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.955 | 0 |
| 3039156 | BRAF gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.955 | 5,490 |
| 40758430 | JAK2 gene exon 13 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.945 | 11,900 |
| 37020147 | CYP3A7 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.944 | 0 |
| 40758429 | JAK2 gene exon 12 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.943 | 21,690 |
| 40761064 | DPYD2A gene targeted mutation analysis [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.938 | 0 |
| 21494670 | JAK2 gene exon 14 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.938 | 0 |
| 21494669 | JAK2 gene exon 12 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.932 | 18,000 |
| 43534060 | CYP2D6 gene and CYP2C19 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.932 | 0 |
| 21493661 | CYP1A2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.930 | 0 |
| 21493868 | CYP3A4 and CYP3A5 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.927 | 0 |
| 3029003 | ABCB4 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.924 | 0 |
| 3051709 | JAK3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.923 | 0 |
| 21494671 | JAK2 gene exon 14 targeted mutation analysis in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.920 | 0 |
| 37020770 | ABCB1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.904 | 0 |
| 40763551 | SLC22A5 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.902 | 3,480 |
| 36659909 | DPYD gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.899 | 0 |
| 40757581 | CYP2C9 and VKORC1 panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.897 | 0 |
| 3038996 | ABCC8 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.897 | 0 |
| 3044604 | SLC22A18 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.889 | 0 |
| 21494297 | SLC37A4 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.888 | 3,480 |
| 3050324 | ABCA3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.888 | 0 |
| 3038894 | ABCD1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.886 | 0 |
| 40766184 | TPMT gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.881 | 0 |
| 42870546 | LDLR gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.881 | 0 |
| 3965408 | SLC35A3 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.879 | 0 |
| 40763868 | SLC25A13 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.873 | 0 |
| 3035792 | Gene XXX targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.870 | 5,740 |
| 3964870 | SLC1A4 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.868 | 0 |
| 3051222 | SLC25A4 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.867 | 0 |
| 21494293 | SLC12A6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.865 | 3,480 |
| 1259496 | DPYD gene.c.2846A>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.863 | 0 |
| 21494281 | TPP1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.861 | 3,480 |
| 1002327 | Warfarin response genotype panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.860 | 0 |
| 3032512 | TPMT gene c.460G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.856 | 0 |
| 3044283 | MT-TK gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.855 | 0 |
| 1091265 | DPYD gene.c.1236G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.855 | 0 |
| 1259714 | DPYD gene.c.1679T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.853 | 0 |
| 1259589 | DPYD gene.c.1905+1G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.853 | 0 |
| 43055134 | VKORC1 gene c.1173C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.852 | 0 |
| 40758330 | KIT gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.851 | 1,340 |
| 1176451 | LDLR gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.850 | 0 |
| 3966043 | MTTP gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.850 | 0 |
| 3037063 | GBA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.850 | 0 |
| 21494286 | MPI gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.849 | 0 |
| 3966317 | NAT2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.849 | 0 |
| 3036128 | AR gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.849 | 0 |
| 3053234 | MVK gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.848 | 0 |
| 3029869 | HBB gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.846 | 3,560 |
| 3038346 | JAK2 gene.p.Val617Phe mutant/Normal in Blood or Tissue by Molecular genetics method | LOINC | TRUE | % | 0.844 | 9,670 |
| 3033015 | TPMT gene c.238G>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.844 | 0 |
| 3042486 | TH gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.843 | 0 |
| 3044197 | NEB gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.842 | 3,990 |
| 3030719 | HTT gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.841 | 0 |
| 3051963 | DYS gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.839 | 0 |
| 3030112 | TPMT gene c.719A>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.838 | 0 |
| 1259735 | BRAF gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.836 | 0 |
| 3028789 | VWF gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.836 | 0 |
| 3029661 | DMD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.834 | 0 |
| 3032949 | MTM1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.834 | 0 |
| 3966791 | NDUFAF5 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.834 | 0 |
| 1988773 | JAK2 gene exon 14 full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.833 | 0 |
| 1988162 | JAK2 gene exon 12 full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.832 | 1,750 |
| 3038834 | MUTYH gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.831 | 0 |
| 1259562 | CYP3A4 gene c.6C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.830 | 0 |
| 42528660 | NBN gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.830 | 3,510 |
| 1002050 | NUDT15 gene mutations found [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.829 | 3,000 |
| 3014444 | EGFR gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.828 | 25,540 |
| 21492686 | Pharmacogenomic analysis basic associated observations panel - Blood or Tissue | LOINC | TRUE |  | 0.828 | 0 |
| 3045231 | UGT1A1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.828 | 2,320 |
| 3051704 | Genechip kit panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.826 | 0 |
| 40761516 | BRAF gene p.Val600Glu [Presence] in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.826 | 9,250 |
| 1176428 | BRAF gene p.Val600Lys [Presence] in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.820 | 0 |
| 3032740 | LMNA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.820 | 0 |
| 3047756 | MTHFR gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.820 | 5,260 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.818 | 0 |
| 3050276 | COL5A1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.817 | 0 |
| 46235490 | CYP1A2 gene c.5090C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.814 | 0 |
| 46235538 | CYP1A2 gene c.125C>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.813 | 0 |
| 42870547 | LDLR gene deletion and duplication mutation analysis in Blood or Tissue by MLPA | LOINC | TRUE |  | 0.812 | 0 |
| 43055133 | ABCB1 gene c.3435C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.812 | 0 |
| 1616707 | BRAF gene V600 mutations [Identifier] in Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.810 | 0 |
| 3048514 | TGFBR1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.810 | 0 |
| 40758366 | HBA2 gene c.427T>C [Presence] in Blood by Molecular genetics method | LOINC | TRUE |  | 0.808 | 0 |
| 45770651 | BRAF targeted genetic test | SNOMED | TRUE |  | 0.808 | 0 |
| 21492308 | CES1 gene c.428G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.808 | 0 |
| 40763545 | LCA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.807 | 0 |
| 3048498 | TGFBR2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.807 | 0 |
| 40769402 | CYP2C19 gene c.806C>T(*17) [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.805 | 0 |
| 36659869 | Psychotropic medication pharmacogenomic analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.803 | 0 |
| 3050912 | CILD2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.803 | 0 |
| 645775 | Hypercholesterolemia multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.802 | 0 |
| 46235711 | KRAS gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.802 | 0 |
| 46235495 | CYP1A2 gene c.-729C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.799 | 0 |
| 40758885 | EGFR gene exon 19 deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.799 | 2,430 |
| 46234730 | CYP1A2 gene c.2499A>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.798 | 0 |
| 3039049 | Pharmacogenetic DNA analysis panel | LOINC | TRUE |  | 0.798 | 1,650 |
| 3049172 | Sequence variation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.798 | 0 |
| 3044610 | GLA gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.797 | 0 |
| 36032206 | TERT gene promotor region targeted mutation analysis in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.796 | 0 |
| 36306064 | KIT gene exon 17 targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.796 | 0 |
| 3040040 | HTT gene mutation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.792 | 0 |
| 21494283 | HSD17B4 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.791 | 3,480 |
| 40763549 | MAP2K1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.790 | 0 |
| 3047891 | FGFR2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.789 | 0 |
| 40758891 | EGFR gene exon 20 insertion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.787 | 2,430 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.784 | 0 |
| 40757582 | CYP2C9 and VKORC1 [Interpretation] in Blood or Tissue by Molecular genetics method Narrative | LOINC | TRUE |  | 0.783 | 0 |
| 21493179 | Pharmacogenomics result panel | LOINC | TRUE |  | 0.780 | 0 |
| 46284061 | Warfarin sensitivity genotyping test | SNOMED | TRUE |  | 0.766 | 1,460 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11939 | -cyp2c19 |  |  | 3138 | 3025 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | CYP2C19 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11940 | -cyp2d6 |  |  | 3122 | 3017 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | CYP2D6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11941 | -slco1b1 |  |  | 3129 | 3024 | 100% | name+values | 70.5 | [11, 11, 11, 11, 114, 137, 515, 1420, 1520] |  | N[1450] |  |  |  |  |  | SLCO1B1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11942 | -tunnetundna-variantintutkimusverestä |  |  | 170 | 169 | 100% | name | 100 |  |  | N[10] |  |  |  |  |  | Targeted mutation analysis in Blood by Molecular genetics method |
| 11943 | abcg2-geeninnukleotidivariaatiot,dna-tutkimus |  |  | 925 | 861 | 100% | name | 100 |  |  | N[74] |  |  |  |  |  | ABCG2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11944 | b-cyp2c19 |  |  | 860 | 815 | 100% | name | 100 |  |  | N[256] |  | B -Sytokromi P450 2C19, CYP2C19-geenin alleelit *2 ja *17, DNA-tutkimus verestä |  | Blood |  | CYP2C19 gene targeted mutation analysis in Blood by Molecular genetics method |
| 11945 | b-cyp2d6 |  |  | 967 | 918 | 100% | name | 100 |  |  | N[281] |  | B -Sytokromi P450 2D6, CYP2D6-geenin variaatiot, DNA-tutkimus verestä |  | Blood |  | CYP2D6 gene targeted mutation analysis in Blood by Molecular genetics method |
| 11946 | b-dpyd-geeninvarianttientutkimus |  |  | 132 | 126 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | DPYD gene targeted mutation analysis in Blood by Molecular genetics method |
| 11947 | b-farmakogeneettinenlaajatestipaneeli,dna-tutkimus,verestä |  |  | 117 | 107 | 100% | name | 100 |  |  | N[21] |  |  |  | Blood |  | Pharmacogenomics panel - Blood by Molecular genetics method |
| 11948 | b-jak2-d | form | form | 139 | 138 | 2% | name+unit | 100 |  |  |  |  | B -JAK2-geenin mutaatio, DNA-tutkimus |  | Blood | DNA test | JAK2 gene targeted mutation analysis in Blood by Molecular genetics method |
| 11949 | b-jak2-d |  |  | 5978 | 5608 | 98% | name | 100 |  |  | N[809];A[7] | POS 2%, NEG 12% | B -JAK2-geenin mutaatio, DNA-tutkimus |  | Blood | DNA test | JAK2 gene targeted mutation analysis in Blood by Molecular genetics method |
| 11950 | b-jak2-geeninmutaatio,dna-tutkimus |  |  | 269 | 222 | 100% | name | 100 |  |  |  | NEG 3% |  |  | Blood |  | JAK2 gene targeted mutation analysis in Blood by Molecular genetics method |
| 11951 | b-jak2-geeninmutaatioanalyysi |  |  | 135 | 121 | 100% | name | 100 |  |  |  | POS 4%, NEG 54% |  |  | Blood |  | JAK2 gene targeted mutation analysis in Blood by Molecular genetics method |
| 11952 | b-ldlre-d |  |  | 1183 | 1141 | 100% | name | 100 |  |  | N[209];A[27] | POS 2%, NEG 47% | B -LDL-reseptorigeenin mutaatio, DNA-tutkimus |  | Blood | DNA test | LDLR gene targeted mutation analysis in Blood by Molecular genetics method |
| 11953 | b-slco1b1 |  |  | 1016 | 966 | 100% | name | 100 |  |  | N[268] |  | B -SLCO1B1-geenin c.521T>C variaatio, DNA-tutkimus |  | Blood |  | SLCO1B1 gene c.521T>C [Presence] in Blood by Molecular genetics method |
| 11954 | b-varfa-d |  |  | 884 | 837 | 100% | name | 100 |  |  | N[261] |  | B -Varfariinin yksilölliseen annostukseen liittyvät VKORC1- ja CYP2C9-geenivariaatiot, DNA-tutkimus verestä |  | Blood | DNA test | Warfarin sensitivity CYP2C9 and VKORC1 panel - Blood by Molecular genetics method |
| 11955 | cyp2b6-geeninnukleotidivariaatiot,dna-tutkimus |  |  | 951 | 875 | 100% | name | 100 |  |  | N[75] |  |  |  |  |  | CYP2B6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11956 | cyp2c19-geeninnukleotidivariaatiot,dna-tutkimus |  |  | 941 | 877 | 100% | name | 100 |  |  | N[75] |  |  |  |  |  | CYP2C19 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11957 | cyp2c9-geeninnukleotidivariaatiot,dna-tutkimus |  |  | 939 | 875 | 100% | name | 100 |  |  | N[75] |  |  |  |  |  | CYP2C9 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11958 | cyp2d6-geeninvariaatiot,dna-tutkimus |  |  | 915 | 858 | 100% | name | 100 |  |  | N[74] |  |  |  |  |  | CYP2D6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11959 | cyp3a5-geeninnukleotidivariaatiot,dna-tutkimus |  |  | 929 | 866 | 100% | name | 100 |  |  | N[75] |  |  |  |  |  | CYP3A5 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11960 | cyp4f2-geeninnukleotidivariaatiot,dna-tutkimus |  |  | 939 | 875 | 100% | name+values | 20.45 | [11, 11, 11, 11, 11, 11, 13, 13, 13] |  | N[75] |  |  |  |  |  | CYP4F2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11961 | dpyd-geeninnukleotidivariaatiot,dna-tutkimus |  |  | 407 | 375 | 100% | name | 100 |  |  |  |  |  |  |  |  | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11962 | dpyd-geeninnuleotidivariaatiot,dna-tutkimus |  |  | 534 | 502 | 100% | name | 100 |  |  | N[75] |  |  |  |  |  | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11963 | dpyd-geeninvarianttientutkimus |  |  | 211 | 171 | 100% | name | 100 |  |  |  |  |  |  |  |  | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11964 | dpyd-geeninvarianttientutkimusverestä |  |  | 555 | 529 | 100% | name | 100 |  |  | N[60] |  |  |  |  |  | DPYD gene targeted mutation analysis in Blood by Molecular genetics method |
| 11965 | farmakogeneettinenlaajatestipaneeli |  |  | 167 | 167 | 100% | name | 100 |  |  | N[104] |  |  |  |  |  | Pharmacogenomics panel - Blood or Tissue by Molecular genetics method |
| 11966 | farmakogeneettinenlaajatestipaneeli,dna-tutkimusverestä |  |  | 265 | 207 | 100% | name | 100 |  |  | N[59] |  |  |  |  |  | Pharmacogenomics panel - Blood by Molecular genetics method |
| 11967 | farmakogeneettinenpaneeli,dna-tutkimusverestä |  |  | 481 | 465 | 100% | name | 100 |  |  |  |  |  |  |  |  | Pharmacogenomics panel - Blood by Molecular genetics method |
| 11968 | farmakogeneettinenpaneelitutkimus |  |  | 366 | 361 | 100% | name | 100 |  |  | N[69] |  |  |  |  |  | Pharmacogenomics panel - Blood or Tissue by Molecular genetics method |
| 11969 | jak2-geeninmutaatioanalyysi,verestä |  |  | 121 | 110 | 100% | name | 100 |  |  | N[13] | NEG 14% |  |  |  |  | JAK2 gene targeted mutation analysis in Blood by Molecular genetics method |
| 11970 | nudt15-geeninnukleotidivariaatiot,dna-tutkimus |  |  | 941 | 877 | 100% | name | 97.34 |  |  | N[75] |  |  |  |  |  | NUDT15 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11971 | slco1b1-geeninnukleotidivariaatiot,dna-tutkimus |  |  | 941 | 877 | 100% | name | 97.56 |  |  | N[75] |  |  |  |  |  | SLCO1B1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11972 | tpmt-geeninnukleotidivariaatiot,dna-tutkimus |  |  | 939 | 875 | 100% | name | 100 |  |  | N[75] |  |  |  |  |  | TPMT gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 11973 | ts-braf-d |  |  | 230 | 221 | 100% | name | 100 |  |  |  |  | Ts-BRAF-geenin mutaatiotutkimus |  | Tissue | DNA test | BRAF gene targeted mutation analysis in Tissue by Molecular genetics method |
| 11974 | ts-egfr-d |  |  | 329 | 311 | 100% | name | 100 |  |  |  |  | Ts-EGFR-geenin mutaatiotutkimus |  | Tissue | DNA test | EGFR gene targeted mutation analysis in Tissue by Molecular genetics method |
| 11975 | vkorc1-geeninnukleotidivariaatiot,dna-tutkimus |  |  | 941 | 877 | 100% | name | 100 |  |  | N[75] |  |  |  |  |  | VKORC1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |

