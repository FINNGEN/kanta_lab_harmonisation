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
Here is group 169.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3020321 | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 1.000 | 216,800 |
| 1988894 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1988899 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3048882 | Streptococcus agalactiae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 313,510 |
| 1175573 | Streptococcus agalactiae DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3007625 | Streptococcus pneumoniae Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 7,690 |
| 3011363 | Streptococcus pneumoniae Ag [Presence] in Urine | LOINC | TRUE |  | 1.000 | 153,240 |
| 3008051 | Streptococcus pyogenes Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 33,370 |
| 3032699 | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,640 |
| 1092202 | Streptococcus pyogenes [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 0 |
| 3033319 | Streptococcus pyogenes Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 993,040 |
| 21491660 | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay | LOINC | TRUE |  | 1.000 | 174,950 |
| 40763543 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,129,550 |
| 1260031 | Streptococcus pyogenes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3964796 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 21493352 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.973 | 14,420 |
| 21493353 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.970 | 14,420 |
| 37020939 | Streptococcus agalactiae DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.964 | 0 |
| 37020998 | Streptococcus pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 1470022 | Streptococcus pneumoniae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 36659904 | Streptococcus pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 0 |
| 3015961 | Cryptococcus neoformans Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.949 | 0 |
| 3039830 | Cryptococcus sp Ag [Titer] in Serum | LOINC | TRUE | 1 | 0.946 | 0 |
| 1988916 | Cryptococcus gattii+neoformans DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 1092209 | Streptococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 3020443 | Cryptococcus neoformans Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.937 | 0 |
| 1091086 | Streptococcus pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3038874 | Streptococcus pneumoniae DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.934 | 17,690 |
| 3017906 | Streptococcus pyogenes Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.932 | 5,070 |
| 3032732 | Streptococcus pyogenes DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 275,510 |
| 37019817 | Streptococcus agalactiae DNA [Presence] in Vag+Rectum by NAA with probe detection | LOINC | TRUE |  | 0.930 | 8,060 |
| 1175408 | Cryptococcus sp rRNA gene [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 36660467 | Streptococcus pyogenes DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 3965777 | Cryptococcus neoformans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 37021509 | Streptococcus agalactiae DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.922 | 2,410 |
| 1989596 | Streptococcus pyogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 36659688 | Streptococcus agalactiae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 1091027 | Streptococcus pyogenes DNA [Presence] in Specimen | LOINC | TRUE |  | 0.921 | 0 |
| 3004484 | Streptococcus pneumoniae Ag [Presence] in Sputum | LOINC | TRUE |  | 0.920 | 0 |
| 1988536 | Streptococcus agalactiae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 3009873 | Streptococcus pneumoniae Ag [Presence] in Specimen by Latex agglutination | LOINC | TRUE |  | 0.917 | 4,590 |
| 3018121 | Streptococcus pyogenes Ag [Presence] in Serum | LOINC | TRUE |  | 0.916 | 0 |
| 3007023 | Streptococcus pneumoniae Ag [Presence] in Serum | LOINC | TRUE |  | 0.915 | 17,890 |
| 37020473 | Streptococcus pyogenes DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.914 | 2,340 |
| 46236341 | Streptococcus pneumoniae Ag [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.913 | 4,040 |
| 3966418 | Streptococcus pyogenes DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.912 | 0 |
| 37020488 | Streptococcus pneumoniae DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.912 | 2,590 |
| 3018201 | Streptococcus pyogenes Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.910 | 73,410 |
| 1092348 | Streptococcus pneumoniae DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 1091604 | Streptococcus agalactiae DNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.909 | 0 |
| 3002281 | Mycoplasma agalactiae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 36203570 | Streptococcus agalactiae DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.907 | 9,240 |
| 21493347 | Cryptococcus gattii+neoformans DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.907 | 14,420 |
| 3034421 | Cryptococcus sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.906 | 1,200 |
| 3010211 | Cryptococcus sp Ag [Titer] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.903 | 3,930 |
| 1259931 | Blastomyces sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 3003736 | Streptococcus agalactiae [Presence] in Cervix by Organism specific culture | LOINC | TRUE |  | 0.902 | 0 |
| 37020459 | Cryptococcus neoformans DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.901 | 1,150 |
| 3015683 | Streptococcus pneumoniae Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.901 | 0 |
| 1259979 | Histoplasma sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 1091240 | Streptococcus dysgalactiae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 3036452 | Chlamydia sp DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 1617553 | Streptococcus pneumoniae DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 3036000 | Streptococcus agalactiae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.898 | 196,250 |
| 3031128 | Streptococcus pneumoniae 12 serotypes IgG panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.897 | 0 |
| 1988730 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 3002638 | Streptococcus agalactiae [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.896 | 182,970 |
| 3029140 | Streptococcus pneumoniae 23 serotypes IgG panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.894 | 0 |
| 1469780 | Streptococcus agalactiae DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 3022008 | Streptococcus agalactiae Ag [Presence] in Specimen | LOINC | TRUE |  | 0.892 | 46,680 |
| 1259632 | Coccidioides sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 1469570 | Streptococcus pyogenes DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 3031278 | Streptococcus pneumoniae 14 serotypes IgG panel A [Mass/volume] - Serum | LOINC | TRUE |  | 0.891 | 0 |
| 3031974 | Streptococcus pneumoniae 14 serotypes IgG panel B [Mass/volume] - Serum | LOINC | TRUE |  | 0.890 | 0 |
| 1988744 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 3014536 | Streptococcus agalactiae Ag [Presence] in Throat | LOINC | TRUE |  | 0.890 | 4,300 |
| 3002949 | Streptococcus pyogenes Ag [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.889 | 0 |
| 3037634 | Streptococcus pneumoniae 6 serotypes IgG panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.889 | 0 |
| 3022562 | Streptococcus pyogenes [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.889 | 96,860 |
| 3027604 | Cryptococcus sp Ag [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.888 | 16,060 |
| 3964996 | Streptococcus dysgalactiae subspecies equisimilis DNA [Presence] in Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 3031967 | Streptococcus pneumoniae 4 serotypes IgG panel [Mass/volume] - Serum | LOINC | TRUE |  | 0.887 | 0 |
| 43055441 | Streptococcus agalactiae [Presence] in Vag+Rectum by Organism specific culture | LOINC | TRUE |  | 0.886 | 195,930 |
| 3017364 | Streptococcus pyogenes Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.886 | 4,280 |
| 36303893 | Neisseria gonorrhoeae DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.886 | 3,490 |
| 1988643 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.885 | 0 |
| 3027446 | Cryptococcus sp Ag [Titer] in Specimen | LOINC | TRUE | 1 | 0.885 | 7,250 |
| 1092273 | Streptococcus salivarius DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 42868504 | Streptococcus sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.882 | 17,280 |
| 646137 | Cryptococcus neoformans Ab [Measurement] in Serum | LOINC | FALSE |  | 0.882 | 0 |
| 3032806 | Streptococcus pneumoniae 7 serotypes IgG panel A [Mass/volume] - Serum | LOINC | TRUE |  | 0.881 | 0 |
| 1469941 | Gardnerella vaginalis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 1616546 | Streptococcus agalactiae DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 647010 | Streptococcus pyogenes Ag [Measurement] in Throat | LOINC | FALSE |  | 0.878 | 0 |
| 3028851 | Streptococcus pneumoniae 7 serotypes IgG panel B [Mass/volume] - Serum | LOINC | TRUE |  | 0.878 | 0 |
| 3026581 | Cryptococcus neoformans Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.873 | 0 |
| 36203572 | Streptococcus pyogenes DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.872 | 17,260 |
| 3042206 | Streptococcus agalactiae Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.871 | 0 |
| 3014286 | Streptococcus pneumoniae Ag [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.864 | 5,680 |
| 648799 | Cryptococcus sp Ag [Measurement] in Serum | LOINC | FALSE |  | 0.862 | 0 |
| 3001391 | Mycobacterium sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.861 | 0 |
| 1259880 | Pneumocystis jirovecii DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.861 | 0 |
| 3012734 | Streptococcus pneumoniae Ag [Presence] in Sputum by Immunofluorescence | LOINC | TRUE |  | 0.854 | 0 |
| 3040544 | Streptococcus agalactiae [Presence] in Anal by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 1176136 | Gardnerella vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.852 | 0 |
| 43533710 | Streptococcus pneumoniae Ag [Presence] in Isolate by Latex agglutination | LOINC | TRUE |  | 0.851 | 0 |
| 3001546 | Streptococcus agalactiae [Presence] in Genital lochia by Organism specific culture | LOINC | TRUE |  | 0.847 | 0 |
| 1092286 | Streptococcus pyogenes exotoxin B speB gene [Presence] in Specimen | LOINC | TRUE |  | 0.845 | 0 |
| 3034309 | Streptococcus agalactiae Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.844 | 0 |
| 36032205 | Cryptococcus gattii+neoformans DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.843 | 4,240 |
| 3036007 | Streptococcus agalactiae [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.837 | 41,320 |
| 3003868 | Streptococcus agalactiae Ag [Presence] in Specimen by Latex agglutination | LOINC | TRUE |  | 0.830 | 3,100 |
| 3000924 | Streptococcus pyogenes [Presence] in Throat by Organism specific culture | LOINC | TRUE |  | 0.828 | 3,361,380 |
| 3051262 | Streptococcus pneumoniae 14 serotypes and Corynebacterium diphtheriae toxin and Clostridium tetani toxin Ab.IgG panel - Serum | LOINC | TRUE |  | 0.827 | 0 |
| 3022380 | Streptococcus agalactiae Ag [Presence] in Urine | LOINC | TRUE |  | 0.826 | 0 |
| 1246792 | Detection of Streptococcus pneumoniae antigen in urine | SNOMED | TRUE |  | 0.826 | 0 |
| 3038101 | Streptococcus agalactiae Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.823 | 1,560 |
| 3012672 | Chlamydia sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.819 | 29,590 |
| 3006358 | Streptococcus pneumoniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.818 | 0 |
| 3011061 | Mycoplasma sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.817 | 0 |
| 3018642 | Streptococcus agalactiae Ag [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.814 | 8,830 |
| 648685 | Streptococcus pneumoniae IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.812 | 0 |
| 3009769 | Streptococcus pyogenes rRNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.812 | 265,980 |
| 37019531 | Cryptococcus gattii DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.809 | 0 |
| 1091255 | Cryptococcus sp Ag [Presence] in Blood by Immunoassay | LOINC | TRUE |  | 0.806 | 0 |
| 1470015 | Cryptococcus gattii+neoformans DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.792 | 0 |
| 36203571 | Streptococcus pneumoniae DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.785 | 9,240 |
| 3023174 | Cryptococcus sp Ag [Presence] in Serum | LOINC | TRUE |  | 0.784 | 28,340 |
| 3026971 | Streptococcus pyogenes enzyme Ab [Presence] in Serum | LOINC | TRUE |  | 0.778 | 8,760 |
| 3033480 | Streptococcus pneumoniae Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.773 | 0 |
| 3007099 | Streptococcus agalactiae Ag [Presence] in Cerebral spinal fluid by Latex agglutination | LOINC | TRUE |  | 0.768 | 1,260 |
| 3023879 | Cryptococcus sp Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.767 | 0 |
| 3024255 | Cryptococcus sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.757 | 5,510 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7408 | -stpnag |  |  | 4316 | 3720 | 100% | name | 100 |  |  | N[116];A[124] | POS 4%, NEG 81% | -Streptococcus pneumoniae, antigeeni |  |  |  | Streptococcus pneumoniae Ag [Presence] in Specimen |
| 7409 | -stpnnho |  |  | 3971 | 2737 | 100% | name | 100 |  |  | N[25] | POS 4%, NEG 67% |  |  |  |  | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 7410 | -strag |  |  | 276 | 233 | 100% | name | 100 |  |  | N[217];A[9] | POS 13%, NEG 75% | -Streptococcus, antigeeni |  |  |  | Streptococcus sp Ag [Presence] in Specimen |
| 7411 | -strbnho |  |  | 667 | 598 | 100% | name | 100 |  |  |  | POS 22%, NEG 78% |  |  |  |  | Streptococcus agalactiae DNA [Presence] in Specimen by NAA with probe detection |
| 7412 | -streptococcusagalactie(str.ryhmäb,gbs),nukleiinihaponosoitus |  |  | 140 | 135 | 100% | name | 100 |  |  |  | POS 20%, NEG 80% |  |  |  |  | Streptococcus agalactiae DNA [Presence] in Specimen by NAA with probe detection |
| 7413 | b-cryptococcusneoformans/gattii |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Cryptococcus neoformans+gattii [Presence] in Blood |
| 7414 | b-streptococcusagalactiae |  |  | 370 | 311 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Blood |  | Streptococcus agalactiae [Presence] in Blood |
| 7415 | b-streptococcuspneumoniae |  |  | 370 | 311 | 100% | name | 100 |  |  | A[10] | NEG 97% |  |  | Blood |  | Streptococcus pneumoniae [Presence] in Blood |
| 7416 | b-streptococcuspyogenes |  |  | 370 | 311 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Blood |  | Streptococcus pyogenes [Presence] in Blood |
| 7417 | cryptococcusneoformans,nukleiinihappo(kval),likvori |  |  | 211 | 194 | 100% | name | 100 |  |  | N[12] | NEG 58% |  |  |  |  | Cryptococcus neoformans DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7418 | fl-strbnho |  |  | 11655 | 9101 | 100% | name | 100 |  |  | N[5609];A[776] | POS 17%, NEG 80% | Fl-Streptococcus agalactiae (B), nukleiinihappo (kval) |  | Vaginal discharge |  | Streptococcus agalactiae DNA [Presence] in Vaginal fluid by NAA with probe detection |
| 7419 | fl-strbvi |  |  | 23255 | 14058 | 100% | name | 100 |  |  | N[184];A[543] | NEG 32% | Fl-Streptococcus agalactiae (B), viljely |  | Vaginal discharge |  | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture |
| 7420 | fl-streptococcusagalactiae(b),viljely |  |  | 556 | 518 | 100% | name | 100 |  |  | N[35];A[10] | NEG 31% |  |  | Vaginal discharge |  | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture |
| 7421 | fl-streptococcusagalactiaeb,viljely,emätinerit |  |  | 330 | 330 | 100% | name | 100 |  |  | A[75] | NEG 16% |  |  | Vaginal discharge |  | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture |
| 7422 | fl-streptococcusagalactie(b),nukleiinihaponosoitus |  |  | 447 | 355 | 100% | name | 100 |  |  | A[9] | POS 2%, NEG 65% |  |  | Vaginal discharge |  | Streptococcus agalactiae DNA [Presence] in Vaginal fluid by NAA with probe detection |
| 7423 | fl-streptococcusagalactie(b)nukleiinihappo |  |  | 137 | 124 | 100% | name | 100 |  |  | A[21] | NEG 83% |  |  | Vaginal discharge |  | Streptococcus agalactiae DNA [Presence] in Vaginal fluid by NAA with probe detection |
| 7424 | li-crnenho |  |  | 229 | 215 | 100% | name | 100 |  |  |  | NEG 94% | Li-Cryptococcus neoformans, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Cryptococcus neoformans DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7425 | li-cryptococcusneoformans,nukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Cerebrospinal fluid |  | Cryptococcus neoformans DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7426 | li-stpnnho |  |  | 238 | 224 | 100% | name | 100 |  |  |  | NEG 94% | Li-Streptococcus pneumoniae, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7427 | li-strbnho |  |  | 923 | 809 | 100% | name | 100 |  |  |  | NEG 98% | Li-Streptococcus agalactiae (B), nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7428 | li-streptococcusagalactiaenukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Cerebrospinal fluid |  | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7429 | li-streptococcuspneumoniaenukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7430 | oma-streptococcus,antigeeni |  |  | 103 | 98 | 100% | name | 100 |  |  |  | NEG 91% |  |  |  |  | Streptococcus sp Ag [Presence] in Specimen |
| 7431 | ps-straag |  |  | 92279 | 60227 | 100% | name | 99.96 |  |  | N[5167];A[1814];POS[11];NEG[30] | POS 11%, NEG 87%, BELOW <1% | Ps-Streptococcus pyogenes (A), antigeeni |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 7432 | ps-stranho |  |  | 676 | 593 | 100% | name | 100 |  |  | N[30];A[52] | POS 12%, NEG 83% | Ps-Streptococcus pyogenes (A), nukleiinihappo (kval) |  | Pharyngeal secretion |  | Streptococcus pyogenes DNA [Presence] in Throat by NAA with probe detection |
| 7433 | ps-streptococcuspyogenes(a),antigeeni |  |  | 958 | 845 | 100% | name | 100 |  |  | N[84];A[106] | POS 12%, NEG 86% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 7434 | ps-streptococcuspyogenes(a),nukleiinihappo(kval) |  |  | 261 | 238 | 100% | name | 100 |  |  | N[9];A[33] | NEG 85% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes DNA [Presence] in Throat by NAA with probe detection |
| 7435 | ps-streptococcuspyogenis(a)antig,vierithoitoy |  |  | 159 | 143 | 100% | name | 100 |  |  | A[30] | NEG 80% |  |  | Pharyngeal secretion |  | Streptococcus pyogenes Ag [Presence] in Throat by Rapid immunoassay |
| 7436 | ps-strnho |  |  | 1018 | 812 | 100% | name | 100 |  |  | N[136];A[178] | POS <1%, NEG 4% | Ps-Streptococcus, nukleiinihappo (kval) |  | Pharyngeal secretion |  | Streptococcus sp DNA [Presence] in Throat by NAA with probe detection |
| 7437 | s-crneag |  |  | 187 | 149 | 100% | name | 100 |  |  | N[71] | BELOW 93% | S -Cryptococcus neoformans, antigeeni |  | Serum |  | Cryptococcus neoformans Ag [Titer] in Serum |
| 7438 | s-spnabnv |  |  | 401 | 219 | 100% | name | 100 |  |  | N[63] |  | S -Streptococcus pneumoniae, (2, 8, 10A, 11A, 12F, 15B, 17F, 20A ja 33F) IgG vasta-aineet |  | Serum |  | Streptococcus pneumoniae serotype IgG Ab panel - Serum |
| 7439 | s-spnabvt |  |  | 1146 | 670 | 100% | name | 100 |  |  | N[175] |  | S -Streptococcus pneumoniae, (1, 4, 5, 6B, 7F, 9V, 14, 18C, 19F ja 23F) IgG vasta-aineet |  | Serum |  | Streptococcus pneumoniae serotype IgG Ab panel - Serum |
| 7440 | steptococcuspneumoniae,nukleiinihappo(kval),likvori |  |  | 102 | 95 | 100% | name | 100 |  |  |  | NEG 23% |  |  |  |  | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7441 | stpnnho |  |  | 752 | 647 | 100% | name | 100 |  |  | A[6] | NEG 97% |  | Streptococcus pneumoniae, nukleiinihappo (kval) |  |  | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 7442 | straag |  |  | 524 | 358 | 100% | name | 100 |  |  |  | NEG 87% |  | Streptococcus pyogenes (A), antigeeni |  |  | Streptococcus pyogenes Ag [Presence] in Specimen |
| 7443 | straag-o |  |  | 628 | 579 | 100% | name | 100 |  |  | A[57] | POS 9%, NEG 89% |  |  |  | Qualitative test (also semi-quantitative) | Streptococcus pyogenes Ag [Presence] in Specimen |
| 7444 | streptococcusagalactiae(b),nukleiinihaponosoitus,fluori,vieritesti |  |  | 410 | 340 | 100% | name | 100 |  |  | A[34] | POS 15%, NEG 85% |  |  |  |  | Streptococcus agalactiae DNA [Presence] in Specimen by NAA with probe detection |
| 7445 | streptococcusagalactiae(b),nukleiinihappo(kval),likvori |  |  | 108 | 98 | 100% | name | 100 |  |  | N[12] | NEG 92% |  |  |  |  | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7446 | streptococcusagalactiae(b),viljelyemätineritteestä |  |  | 117 | 115 | 100% | name | 100 |  |  | A[20] | NEG 32% |  |  |  |  | Streptococcus agalactiae [Presence] in Vaginal fluid by Organism specific culture |
| 7447 | streptococcusagalactiae,nukleiinihappo(kval),likvori |  |  | 102 | 95 | 100% | name | 100 |  |  |  | NEG 23% |  |  |  |  | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7448 | streptococcusagalactie(b),nukleiinihaponosoitus |  |  | 465 | 437 | 100% | name | 100 |  |  |  | NEG 4% |  |  |  |  | Streptococcus agalactiae DNA [Presence] in Specimen by NAA with probe detection |
| 7449 | streptococcuspneumoniae,antigeeni |  |  | 388 | 338 | 100% | name | 100 |  |  |  | POS 3%, NEG 82% |  |  |  |  | Streptococcus pneumoniae Ag [Presence] in Specimen |
| 7450 | streptococcuspneumoniae,nukleiinihappo(kval) |  |  | 569 | 481 | 100% | name | 100 |  |  | N[64];A[18] | POS 4%, NEG 96% |  |  |  |  | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 7451 | streptococcuspneumoniae,nukleiinihappo(kval),likvori |  |  | 108 | 98 | 100% | name | 100 |  |  | N[11] | NEG 91% |  |  |  |  | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7452 | streptococcuspneumoniaenukle |  |  | 515 | 416 | 100% | name | 100 |  |  |  | POS 3%, NEG 91% |  |  |  |  | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 7453 | streptococcuspneumoniaenukleiinihappo(kval) |  |  | 364 | 328 | 100% | name | 100 |  |  | N[43];A[15] | POS 5%, NEG 78% |  |  |  |  | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 7454 | streptococcuspyogenes(a),antigeeni,nielueritteestä |  |  | 135 | 121 | 100% | name | 100 |  |  | A[30] | POS 23%, NEG 73% |  |  |  |  | Streptococcus pyogenes Ag [Presence] in Throat |
| 7455 | streptococcuspyogenes(a),nukleiinihappo(kval) |  |  | 126 | 119 | 100% | name | 100 |  |  |  | NEG 15% |  |  |  |  | Streptococcus pyogenes DNA [Presence] in Specimen by NAA with probe detection |
| 7456 | streptococcuspyogenes(a),nukleiinihappo-osoitus |  |  | 226 | 179 | 100% | name | 100 |  |  | N[8];A[8] | POS 4%, NEG 96% |  |  |  |  | Streptococcus pyogenes DNA [Presence] in Specimen by NAA with probe detection |
| 7457 | streptococcuspyogenes(a),osoituskoe |  |  | 495 | 445 | 100% | name | 100 |  |  | N[333];A[25] | POS 16%, NEG 82% |  |  |  |  | Streptococcus pyogenes [Presence] in Specimen |
| 7458 | u-stpnag |  |  | 2746 | 2562 | 100% | name | 100 |  |  | N[848];A[86] | POS 4%, NEG 88% | U -Streptococcus pneumoniae, antigeeni |  | Urine |  | Streptococcus pneumoniae Ag [Presence] in Urine |

