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
Here is group 180.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3013566 | Clostridioides difficile [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 1.000 | 60,350 |
| 3966351 | Clostridioides difficile DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3051552 | Clostridioides difficile toxin genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 5,518,630 |
| 36305771 | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,220 |
| 40763599 | Cryptosporidium sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,490 |
| 3001178 | Cryptosporidium sp [Presence] in Stool by Acid fast stain | LOINC | TRUE |  | 1.000 | 18,380 |
| 3965193 | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3029123 | Cryptosporidium parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.983 | 1,890 |
| 21493473 | Cryptosporidium sp DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.977 | 69,620 |
| 37020278 | Cryptosporidium parvum+hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 1469830 | Clostridioides difficile toxin A DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 3023270 | Clostridioides difficile toxin B [Presence] in Stool | LOINC | TRUE |  | 0.961 | 264,680 |
| 21493566 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 1469781 | Clostridioides difficile toxin B DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 3964758 | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 1469864 | Clostridioides difficile toxin A+B DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 3032068 | Clostridioides difficile toxin A+B [Presence] in Stool | LOINC | TRUE |  | 0.956 | 4,120,010 |
| 40764128 | Clostridioides difficile DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 13,720 |
| 44816714 | Clostridioides difficile toxin B tcdB gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.949 | 303,690 |
| 3034322 | Cryptosporidium hominis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3010991 | Clostridioides difficile [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.945 | 0 |
| 3965981 | Microsporum ferrugineum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 3034361 | Cryptosporidium sp [Presence] in Specimen by Acid fast stain | LOINC | TRUE |  | 0.938 | 0 |
| 21493465 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 41,580 |
| 3006433 | Cryptosporidium sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.934 | 75,450 |
| 3032057 | Clostridioides difficile [Presence] in Stool | LOINC | TRUE |  | 0.925 | 64,100 |
| 36304170 | Clostridioides difficile BI-NAP1-027 strain DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.922 | 154,290 |
| 36305591 | Cryptosporidium sp DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 1091403 | Cryptosporidium sp DNA [Presence] in Stool | LOINC | TRUE |  | 0.915 | 0 |
| 1616599 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3009004 | Clostridioides difficile toxin A [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.898 | 54,420 |
| 21493474 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.894 | 69,620 |
| 3013242 | Cryptosporidium sp Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.893 | 52,660 |
| 3023155 | Clostridioides difficile [Presence] in Stool by Aerobe culture | LOINC | TRUE |  | 0.891 | 29,070 |
| 3044936 | Clostridioides difficile toxin A+B [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.891 | 449,910 |
| 1092158 | Clostridioides difficile toxin genes [Presence] in Stool by Molecular genetics method | LOINC | TRUE |  | 0.891 | 0 |
| 3046198 | Clostridioides difficile toxin B [Presence] in Stool by Cytotoxin tissue culture assay | LOINC | TRUE |  | 0.890 | 34,040 |
| 1091171 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool | LOINC | TRUE |  | 0.882 | 0 |
| 21493562 | Cryptosporidium parvum+hominis oocyst wall protein COWP gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 3025307 | Clostridioides difficile toxin A+B [Presence] in Stool by Cytotoxin tissue culture assay | LOINC | TRUE |  | 0.879 | 17,460 |
| 3029077 | Cyclospora cayetanensis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 78,300 |
| 3001899 | Cryptosporidium sp [Presence] in Large intestine or small intestine Tissue by Acid fast stain | LOINC | TRUE |  | 0.879 | 0 |
| 36303984 | Clostridium botulinum [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.877 | 0 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.876 | 0 |
| 3965975 | Dermatophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.876 | 0 |
| 3040767 | Cryptosporidium sp Ag [Presence] in Stool by Immunofluorescence | LOINC | TRUE |  | 0.873 | 10,390 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 3013754 | Clostridioides difficile [Presence] in Stool by Agglutination | LOINC | TRUE |  | 0.869 | 27,050 |
| 3965492 | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.865 | 0 |
| 3966334 | Trichophyton quinckeanum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.864 | 0 |
| 3966223 | Trichophyton eriotrephon DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.863 | 0 |
| 3966170 | Clostridioides difficile toxin A+B DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 3965727 | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 3028848 | Cryptosporidium parvum Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.858 | 0 |
| 37019641 | Cryptosporidium parvum Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.855 | 0 |
| 3001002 | Cryptosporidium sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.855 | 0 |
| 3052347 | Giardia lamblia+Cryptosporidium sp Ag [Presence] in Stool | LOINC | TRUE |  | 0.852 | 0 |
| 1761492 | Campylobacter sp [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.850 | 0 |
| 3034012 | Cyclospora papionis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.848 | 0 |
| 3965977 | Trichophyton equinum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.846 | 0 |
| 3965391 | Trichophyton erinacei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.843 | 0 |
| 3966760 | Trichophyton verrucosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.841 | 0 |
| 647942 | Cryptosporidium sp Ag [Measurement] in Stool | LOINC | FALSE |  | 0.832 | 0 |
| 36304847 | Helicobacter pylori [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.825 | 0 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.825 | 29,610 |
| 3006578 | Cyclospora sp identified in Stool by Acid fast stain | LOINC | TRUE |  | 0.824 | 9,670 |
| 3038238 | Cryptosporidium parvum identified in Stool | LOINC | TRUE |  | 0.824 | 2,860 |
| 3051730 | Giardia lamblia+Cryptosporidium sp Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.824 | 4,190 |
| 3006284 | Serpulina hyodysenteria [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.820 | 0 |
| 44806940 | Clostridium difficile antigen detection | SNOMED | TRUE |  | 0.814 | 0 |
| 4045646 | Clostridium difficile culture | SNOMED | TRUE |  | 0.806 | 13,360 |
| 36659872 | Clostridioides difficile toxin and BI-NAP1-027 strain DNA panel - Stool by NAA with probe detection | LOINC | TRUE |  | 0.805 | 7,670 |
| 4039363 | Clostridium difficile antigen assay | SNOMED | TRUE |  | 0.801 | 52,980 |
| 21492321 | Clostridioides difficile glutamate dehydrogenase and toxins A+B [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.790 | 25,890 |
| 3005910 | Mycobacterium avium ss paratuberculosis [Presence] in Stool by Acid fast stain.Ziehl-Neelsen | LOINC | TRUE |  | 0.786 | 0 |
| 4327663 | Clostridium difficile toxin assay | SNOMED | TRUE |  | 0.782 | 32,270 |
| 4133765 | Clostridium difficile toxin detection | SNOMED | TRUE |  | 0.774 | 7,340 |
| 1091634 | Fungus [Presence] in Specimen | LOINC | TRUE |  | 0.773 | 0 |
| 4047059 | Clostridium difficile toxin A assay | SNOMED | TRUE |  | 0.765 | 0 |
| 4304972 | Clostridium difficile toxin A AND B assay | SNOMED | TRUE |  | 0.759 | 0 |
| 37171787 | Microsporum species culture qualitative result | SNOMED | TRUE |  | 0.751 | 0 |
| 4005673 | Clostridium difficile toxin B assay | SNOMED | TRUE |  | 0.747 | 0 |
| 1761717 | Basidiobolus sp [Presence] in Specimen | LOINC | TRUE |  | 0.740 | 0 |
| 36306055 | Malassezia sp [Presence] in Ear by Light microscopy | LOINC | TRUE |  | 0.737 | 0 |
| 37172154 | Microsporum species number concentration by culture | SNOMED | TRUE |  | 0.725 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7786 | -microsporumaudouinii,nukleiinihappo |  |  | 128 | 113 | 100% | name | 100 |  |  | N[21] | NEG 100% |  |  |  |  | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection |
| 7787 | -microsporumaudouiniinho |  |  | 697 | 626 | 100% | name | 100 |  |  | N[70] |  |  |  |  |  | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection |
| 7788 | -microsporumcanis |  |  | 200 | 192 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microsporum canis [Presence] in Specimen |
| 7789 | -microsporumcanis/ferrugineum,nukleiinihappo |  |  | 128 | 113 | 100% | name | 100 |  |  | N[21] | NEG 100% |  |  |  |  | Microsporum canis+Microsporum ferrugineum DNA [Presence] in Specimen by NAA with probe detection |
| 7790 | -microsporumcanis/ferrugineumnho |  |  | 692 | 621 | 100% | name | 100 |  |  | N[57] |  |  |  |  |  | Microsporum canis+Microsporum ferrugineum DNA [Presence] in Specimen by NAA with probe detection |
| 7791 | clostridiumdifficile,toksiinigeeni,nukleiinihappo |  |  | 850 | 640 | 100% | name | 100 |  |  | N[16];A[91] | NEG 56% |  |  |  |  | Clostridioides difficile toxin genes [Presence] in Specimen by NAA with probe detection |
| 7792 | clostridiumdifficile,toksiinigeeni,nukleiinihappo(kval) |  |  | 477 | 379 | 100% | name | 100 |  |  | N[25];A[80] | POS 10%, NEG 38% |  |  |  |  | Clostridioides difficile toxin genes [Presence] in Specimen by NAA with probe detection |
| 7793 | clostridiumdifficile,toksiinigeeni,nukleiinihappo(kval),ulosteesta |  |  | 151 | 100 | 100% | name | 100 |  |  | A[13] | NEG 78% |  |  |  |  | Clostridioides difficile toxin genes [Presence] in Stool by NAA with probe detection |
| 7794 | clostridiumdifficile,toksiinigeeni,nukleiinihappo(kval),␤ulosteesta |  |  | 627 | 458 | 100% | name | 100 |  |  | A[65] | POS 10%, NEG 89% |  |  |  |  | Clostridioides difficile toxin genes [Presence] in Stool by NAA with probe detection |
| 7795 | cryptosporidiumspp.,nukleiinihappo-osoitus |  |  | 181 | 166 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cryptosporidium sp DNA [Presence] in Specimen by NAA with probe detection |
| 7796 | cryptosporidiumspp.nukleiinihappo |  |  | 508 | 448 | 100% | name | 100 |  |  | N[299] | NEG 98% |  |  |  |  | Cryptosporidium sp DNA [Presence] in Specimen by NAA with probe detection |
| 7797 | cryptosporidiumspp.nukleiinihappo(kval) |  |  | 129 | 114 | 100% | name | 100 |  |  | N[19] | NEG 82% |  |  |  |  | Cryptosporidium sp DNA [Presence] in Specimen by NAA with probe detection |
| 7798 | f-cldiag |  |  | 444 | 354 | 100% | name | 100 |  |  |  | NEG 85% | F -Clostridium difficile, antigeeni |  | Feces |  | Clostridioides difficile antigen [Presence] in Stool |
| 7799 | f-clditox |  |  | 1085 | 902 | 100% | name | 100 |  |  | N[9];A[29] | NEG 7% | F -Clostridium difficile -toksiini |  | Feces |  | Clostridioides difficile toxin [Presence] in Stool |
| 7800 | f-cldivi |  |  | 1848 | 1539 | 100% | name | 100 |  |  | N[19];A[71] | NEG 9% | F -Clostridium difficile, viljely |  | Feces |  | Clostridioides difficile [Presence] in Stool by Organism specific culture |
| 7801 | f-cldivit |  |  | 992 | 791 | 100% | name | 100 |  |  | N[114];A[68] | NEG 15% | F -Clostridium difficile, viljely ja toksiinin osoittaminen |  | Feces |  | Clostridioides difficile culture and toxin panel - Stool |
| 7802 | f-cldtnho |  |  | 58410 | 34926 | 100% | name | 100 |  |  | N[8027];A[3482] | POS 10%, NEG 78% | F -Clostridium difficile, toksiinigeeni, nukleiinihappo (kval); F -Clostridioides difficile, nukleiinihappo (kval) |  | Feces |  | Clostridioides difficile toxin genes [Presence] in Stool by NAA with probe detection |
| 7803 | f-clostridioidesdifficile,nukleiinihappo(kval) |  |  | 868 | 649 | 100% | name | 100 |  |  | A[121] | POS 3%, NEG 85% |  |  | Feces |  | Clostridioides difficile DNA [Presence] in Stool by NAA with probe detection |
| 7804 | f-clostridiumdifficile,nukleiinihappo(kval),kiireellisenä |  |  | 166 | 145 | 100% | name | 100 |  |  | A[16] | NEG 84% |  |  | Feces |  | Clostridioides difficile DNA [Presence] in Stool by NAA with probe detection |
| 7805 | f-clostridiumdifficile,toksiinigeeni,nu.h(kval |  |  | 406 | 348 | 100% | name | 100 |  |  | A[38] | POS 3%, NEG 84% |  |  | Feces |  | Clostridioides difficile toxin genes [Presence] in Stool by NAA with probe detection |
| 7806 | f-clostridiumdifficile,toksiinigeeni,nukleiinihappo(kval) |  |  | 597 | 499 | 100% | name | 100 |  |  | N[116];A[63] | POS 10%, NEG 77% |  |  | Feces |  | Clostridioides difficile toxin genes [Presence] in Stool by NAA with probe detection |
| 7807 | f-crypag |  |  | 198 | 161 | 100% | name | 100 |  |  | N[8] | NEG 95% | F -Cryptosporidium, antigeeni |  | Feces |  | Cryptosporidium sp antigen [Presence] in Stool |
| 7808 | f-cryptosporidium(c.parvumjac.hominis),nukleiinihappo-osoitus |  |  | 314 | 259 | 100% | name | 100 |  |  | N[52] |  |  |  | Feces |  | Cryptosporidium parvum+Cryptosporidium hominis DNA [Presence] in Stool by NAA with probe detection |
| 7809 | f-cryptosporidiumparvum/c.hominis,nukl.happo |  |  | 379 | 355 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Feces |  | Cryptosporidium parvum+Cryptosporidium hominis DNA [Presence] in Stool by NAA with probe detection |
| 7810 | f-cryptosporidiumspp.(c.parvum/c.hominis)nukl.hapososoitus |  |  | 361 | 312 | 100% | name | 100 |  |  | A[10] | POS 3%, NEG 95% |  |  | Feces |  | Cryptosporidium parvum+Cryptosporidium hominis DNA [Presence] in Stool by NAA with probe detection |
| 7811 | f-cryptosporidiumspp.,nukleiinihappo(kval) |  |  | 1042 | 742 | 100% | name | 100 |  |  | N[23];A[14] | POS 1%, NEG 97% |  |  | Feces |  | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection |
| 7812 | f-cryptosporidiumspp.nukleiinihappo(kval) |  |  | 183 | 159 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Feces |  | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection |
| 7813 | f-crypvr |  |  | 225 | 171 | 100% | name | 100 |  |  | N[17];A[18] | NEG 4% | F -Cryptosporidium, värjäys |  | Feces |  | Cryptosporidium sp [Presence] in Stool by Acid fast stain |
| 7814 | f-gryptosporidium |  |  | 130 | 107 | 100% | name | 100 |  |  | N[130] | NEG 95% |  |  | Feces |  | Cryptosporidium sp [Presence] in Stool |
| 7815 | microsporumspp. |  |  | 493 | 467 | 100% | name | 100 |  |  | N[425] |  |  |  |  |  | Microsporum sp [Presence] in Specimen |

