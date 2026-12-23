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
Here is group 167.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3039355 | Methicillin resistant Staphylococcus aureus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 1.000 | 44,330 |
| 1091581 | Methicillin resistant Staphylococcus aureus [Presence] in Skin by Organism specific culture | LOINC | TRUE |  | 1.000 | 0 |
| 3019902 | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 5,977,360 |
| 1761890 | Staphylococcus aureus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 1.000 | 0 |
| 46235760 | Methicillin resistant Staphylococcus aureus [Presence] in Pharynx by Organism specific culture | LOINC | TRUE |  | 0.959 | 0 |
| 3033966 | Methicillin resistant Staphylococcus aureus (MRSA) DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 13,208,120 |
| 46235542 | Methicillin susceptible Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 63,560 |
| 3050898 | Methicillin resistant Staphylococcus aureus [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.897 | 0 |
| 1175793 | Methicillin resistant Staphylococcus aureus (MRSA) DNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.891 | 28,090 |
| 1091253 | Methicillin resistant Staphylococcus aureus [Presence] in Axilla by Organism specific culture | LOINC | TRUE |  | 0.878 | 0 |
| 42868507 | Staphylococcus haemolyticus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 37020591 | Staphylococcus aureus DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.871 | 1,280 |
| 40764165 | Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.870 | 28,060 |
| 3020889 | Mobiluncus sp rRNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.854 | 55,650 |
| 1091951 | Staphylococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.853 | 0 |
| 3022562 | Streptococcus pyogenes [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.852 | 96,860 |
| 36203568 | Staphylococcus aureus DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.850 | 8,740 |
| 42868505 | Staphylococcus sp.coagulase negative DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.850 | 0 |
| 37021439 | Staphylococcus sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.850 | 2,910 |
| 3028450 | Bacillus anthracis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.838 | 0 |
| 46236183 | Bacillus cereus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.837 | 0 |
| 3036814 | Helicobacter pylori [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.834 | 22,400 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.833 | 3,361,380 |
| 3025722 | Staphylococcus sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.831 | 5,200 |
| 36305005 | Neisseria meningitidis [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.827 | 0 |
| 3029742 | Clostridium botulinum [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.827 | 0 |
| 36303716 | Staphylococcus lugdunensis sodA gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.810 | 6,970 |
| 43534061 | Staphylococcus aureus methicillin resistance SCCmec [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.808 | 51,210 |
| 36032325 | Staphylococcus lugdunensis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.805 | 5,810 |
| 645112 | Stenotrophomonas maltophilia.multidrug resistant [Presence] in Specimen by Organism specific culture | LOINC | FALSE |  | 0.805 | 0 |
| 3023601 | Vancomycin resistant enterococcus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.804 | 68,020 |
| 1761466 | Staph aureus and MRSA screening panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.803 | 0 |
| 37020305 | Staphylococcus lugdunensis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.802 | 1,010 |
| 3036007 | Streptococcus agalactiae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.798 | 41,320 |
| 3001226 | Respiratory syncytial virus [Presence] in Nose by Organism specific culture | LOINC | TRUE |  | 0.791 | 6,820 |
| 36203579 | Proteus sp DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.789 | 10,140 |
| 3020811 | Streptococcus sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.788 | 2,240 |
| 40762244 | Vancomycin resistant enterococcus [Presence] in Urine by Organism specific culture | LOINC | TRUE |  | 0.786 | 0 |
| 37021170 | Staphylococcus aureus DNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.783 | 3,190 |
| 1001521 | Proteus sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.783 | 0 |
| 46236372 | Staphylococcus aureus methicillin resistance SCCmec+orfX junction [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.780 | 1,750 |
| 36031504 | Staphylococcus epidermidis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.779 | 7,160 |
| 4046599 | Methicillin resistant Staphylococcus aureus culture | SNOMED | TRUE |  | 0.776 | 22,040 |
| 36203569 | Streptococcus sp DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.774 | 5,440 |
| 42868504 | Streptococcus sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.774 | 17,280 |
| 37021336 | Staphylococcus epidermidis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.770 | 1,690 |
| 1092202 | Streptococcus pyogenes [Presence] in Specimen | LOINC | TRUE |  | 0.770 | 0 |
| 4261071 | Methicillin resistant Staphylococcus aureus isolated by culture | SNOMED | TRUE |  | 0.769 | 4,550 |
| 3049841 | Bordetella pertussis [Presence] in Nasopharynx by Organism specific culture | LOINC | TRUE |  | 0.762 | 63,730 |
| 1469552 | Staphylococcus lugdunensis DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.759 | 0 |
| 37019710 | Streptococcus sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.759 | 1,870 |
| 36204426 | Staphylococcus sp DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.756 | 20,100 |
| 36305118 | Proteus sp atpD gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.755 | 12,070 |
| 1616413 | Staphylococcus lugdunensis DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.753 | 0 |
| 36305107 | Staphylococcus epidermidis hsp60 gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.747 | 0 |
| 3018121 | Streptococcus pyogenes Ag [Presence] in Serum | LOINC | TRUE |  | 0.746 | 0 |
| 3007023 | Streptococcus pneumoniae Ag [Presence] in Serum | LOINC | TRUE |  | 0.745 | 17,890 |
| 4046149 | Mobiluncus species rRNA assay | SNOMED | TRUE |  | 0.743 | 0 |
| 1091594 | Streptococcus.beta-hemolytic [Presence] in Specimen | LOINC | TRUE |  | 0.739 | 0 |
| 36203944 | Staphylococcus aureus [Presence] in Food by Culture | LOINC | TRUE |  | 0.732 | 0 |
| 36203572 | Streptococcus pyogenes DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.731 | 17,260 |
| 3037237 | Staphylococcus aureus toxic shock syndrome toxin 1 [Presence] in Specimen | LOINC | TRUE |  | 0.731 | 0 |
| 3008051 | Streptococcus pyogenes Ag [Presence] in Specimen | LOINC | TRUE |  | 0.730 | 33,370 |
| 1091847 | Trichomonas vaginalis [Presence] in Specimen | LOINC | TRUE |  | 0.729 | 0 |
| 3002054 | Staphylococcus aureus enterotoxin B [Presence] in Specimen | LOINC | TRUE |  | 0.726 | 0 |
| 3030988 | Plasmodium sp Ag [Presence] in Blood | LOINC | TRUE |  | 0.724 | 0 |
| 1469965 | Proteus sp DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.722 | 0 |
| 36304580 | Staphylococcus sp tuf gene [Presence] by Probe in Positive blood culture | LOINC | TRUE |  | 0.720 | 1,380 |
| 1989040 | Proteus sp DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.715 | 0 |
| 40767123 | Mycobacterium sp [Presence] in Blood by Organism specific culture | LOINC | TRUE |  | 0.714 | 0 |
| 1469910 | Staphylococcus epidermidis DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.703 | 0 |
| 3016322 | Trypanosoma sp Ag [Presence] in Blood | LOINC | TRUE |  | 0.702 | 0 |
| 1091405 | Staphylococcus lugdunensis DNA [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.701 | 0 |
| 40764166 | Staphylococcus epidermidis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.699 | 0 |
| 1002265 | Proteus mirabilis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.698 | 0 |
| 3015400 | Pullularia sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.697 | 0 |
| 3016401 | Ureaplasma urealyticum [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.696 | 29,760 |
| 36660172 | Proteus sp DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.693 | 0 |
| 3033621 | Mycoplasma hominis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.691 | 34,760 |
| 3033167 | Mycoplasma sp [Presence] in Specimen by Hoechst stain | LOINC | TRUE |  | 0.691 | 0 |
| 3047204 | Trichomonas vaginalis [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.685 | 81,010 |
| 3042736 | Bacteria [Presence] in Specimen | LOINC | TRUE |  | 0.684 | 0 |
| 3011061 | Mycoplasma sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.683 | 0 |
| 3039554 | Mycoplasma sp identified in Specimen | LOINC | TRUE |  | 0.680 | 4,640 |
| 1077354 | Staphylococcus haemolyticus or Staphylococcus lugdunensis | SNOMED | TRUE |  | 0.678 | 0 |
| 3000782 | Legionella dumoffii Ab [Presence] in Serum | LOINC | TRUE |  | 0.636 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7369 | -mrsajvi |  |  | 173 | 147 | 100% | name | 100 |  |  | N[30];A[6] |  | -Staphylococcus aureus, metisilliiniresistentti, jatkoviljely |  |  |  | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture |
| 7370 | -mrsavi |  |  | 153003 | 44058 | 100% | name | 100 |  |  | N[7808];A[188] | NEG 65% | -Staphylococcus aureus, metisilliiniresistenssi viljely |  |  |  | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture |
| 7371 | -staphylococcusaureus,metilliiniresist.viljely |  |  | 582 | 176 | 100% | name | 100 |  |  |  | NEG 9% |  |  |  |  | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture |
| 7372 | -staphylococcusaureus,metisilliiniresistentti,v |  |  | 715 | 277 | 100% | name | 100 |  |  | N[48] | NEG 27% |  |  |  |  | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture |
| 7373 | b-mrsanho |  |  | 133 | 113 | 100% | name | 100 |  |  |  | NEG 95% |  | -Staphylococcus aureus, metisilliiniresistentti, nukleiinihappo (kval) | Blood |  | Methicillin resistant Staphylococcus aureus DNA [Presence] in Blood by NAA with probe detection |
| 7374 | b-proteussp. |  |  | 373 | 313 | 100% | name | 100 |  |  | N[7] |  |  |  | Blood |  | Proteus sp [Presence] in Blood |
| 7375 | b-staphylococcusaureus |  |  | 369 | 309 | 100% | name | 100 |  |  | A[53] | NEG 85% |  |  | Blood |  | Staphylococcus aureus [Presence] in Blood |
| 7376 | b-staphylococcusepidermidis |  |  | 368 | 309 | 100% | name | 100 |  |  | A[17] | NEG 95% |  |  | Blood |  | Staphylococcus epidermidis [Presence] in Blood |
| 7377 | b-staphylococcuslugdunensis |  |  | 368 | 309 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Staphylococcus lugdunensis [Presence] in Blood |
| 7378 | b-staphylococcussp. |  |  | 370 | 308 | 100% | name | 100 |  |  | A[10] | POS 2%, NEG 78% |  |  | Blood |  | Staphylococcus sp [Presence] in Blood |
| 7379 | b-streptococcussp. |  |  | 371 | 311 | 100% | name | 100 |  |  | A[41] | POS 11%, NEG 83% |  |  | Blood |  | Streptococcus sp [Presence] in Blood |
| 7380 | mobiuncusspp. |  |  | 131 | 120 | 100% | name | 100 |  |  | N[36];A[86] | POS 72% |  |  |  |  | Mobiluncus sp [Presence] in Specimen |
| 7381 | mrsavi |  |  | 880 | 448 | 100% | name | 100 |  |  | N[27] | NEG 34% |  | -Staphylococcus aureus, metisilliiniresistenssi viljely |  |  | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture |
| 7382 | ns-mrsavi |  |  | 697 | 419 | 100% | name | 100 |  |  |  |  |  | -Staphylococcus aureus, metisilliiniresistenssi viljely | Nasal secretion |  | Methicillin resistant Staphylococcus aureus [Presence] in Nose by Organism specific culture |
| 7383 | ps-mrsavi |  |  | 694 | 419 | 100% | name | 100 |  |  |  |  |  | -Staphylococcus aureus, metisilliiniresistenssi viljely | Pharyngeal secretion |  | Methicillin resistant Staphylococcus aureus [Presence] in Throat by Organism specific culture |
| 7384 | sk-mrsavi |  |  | 165 | 146 | 100% | name | 100 |  |  |  |  |  | -Staphylococcus aureus, metisilliiniresistenssi viljely | Skin |  | Methicillin resistant Staphylococcus aureus [Presence] in Skin by Organism specific culture |
| 7385 | staphylococcusaureus,metisilliiniresistenssiviljely |  |  | 154 | 48 | 100% | name | 100 |  |  |  |  |  |  |  |  | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture |
| 7386 | staphylococcusaureus,metisilliiniresistentti(mrsa),viljely |  |  | 747 | 200 | 100% | name | 100 |  |  |  | NEG 6% |  |  |  |  | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture |
| 7387 | staphylococcusaureus,metisilliiniresistentti,v |  |  | 127 | 34 | 100% | name | 100 |  |  |  | NEG 69% |  |  |  |  | Methicillin resistant Staphylococcus aureus [Presence] in Specimen by Organism specific culture |
| 7388 | staphylococcusaureus,viljely |  |  | 372 | 338 | 100% | name | 100 |  |  |  | NEG 6% |  |  |  |  | Staphylococcus aureus [Presence] in Specimen by Organism specific culture |
| 7389 | staphylococcusaureus-viljely,nenästä |  |  | 170 | 107 | 100% | name | 100 |  |  | A[28] |  |  |  |  |  | Staphylococcus aureus [Presence] in Nose by Organism specific culture |
| 7390 | u-mrsavi |  |  | 3765 | 2170 | 100% | name | 100 |  |  |  | NEG 74% |  | -Staphylococcus aureus, metisilliiniresistenssi viljely | Urine |  | Methicillin resistant Staphylococcus aureus [Presence] in Urine by Organism specific culture |

