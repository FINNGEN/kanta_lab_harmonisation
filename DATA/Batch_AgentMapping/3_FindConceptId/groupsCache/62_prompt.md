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
Here is group 62.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3027953 | Aldolase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 427,700 |
| 3016771 | Amylase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 1.000 | 7,957,750 |
| 3027944 | Amphetamines [Presence] in Urine | LOINC | TRUE |  | 1.000 | 9,018,420 |
| 3012133 | Amylase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 1.000 | 141,670 |
| 3017315 | Amylase [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 1.000 | 26,340 |
| 3008691 | Amylase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 1.000 | 110,530 |
| 3015401 | Amylase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 1.000 | 49,570 |
| 40771878 | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting | LOINC | TRUE | U/L | 1.000 | 0 |
| 3011912 | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 1.000 | 42,660 |
| 3013803 | Aspergillus fumigatus IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 1.000 | 5,170 |
| 3031478 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 170,410 |
| 3042194 | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 330,480 |
| 3022217 | INR in Platelet poor plasma by Coagulation assay | LOINC | TRUE | 1 | 1.000 | 72,776,170 |
| 3022948 | Iron [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 1.000 | 324,020 |
| 3045209 | Lutropin/Follitropin [Ratio] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 3022475 | Manganese [Moles/volume] in Blood | LOINC | TRUE | nmol/L | 1.000 | 0 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,420 |
| 42868425 | Mycoplasma genitalium DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 320,080 |
| 3021082 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 1.000 | 20,860 |
| 3018418 | pH of Serum or Plasma | LOINC | TRUE | [pH] | 1.000 | 2,714,570 |
| 3023103 | Potassium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 421,865,550 |
| 3019550 | Sodium [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 1.000 | 410,617,930 |
| 37020007 | Mycoplasma genitalium DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.995 | 2,260 |
| 40770421 | Human metapneumovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.988 | 0 |
| 1617024 | Amyloid beta 42 peptide/Amyloid beta 40 peptide [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.981 | 2,500 |
| 40759301 | Aspergillus fumigatus IgG4 Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.977 | 1,970 |
| 1091281 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.975 | 0 |
| 647029 | Human metapneumovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.974 | 0 |
| 646649 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.973 | 0 |
| 40770422 | Human metapneumovirus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 3042605 | INR in Platelet poor plasma or blood by Coagulation assay | LOINC | TRUE | 1 | 0.970 | 1,518,890 |
| 3046684 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.968 | 6,540 |
| 3028348 | Apolipoprotein A-I/Apolipoprotein B [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.968 | 15,930 |
| 46235078 | Potassium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.966 | 3,040,140 |
| 46236951 | Amylase [Enzymatic activity/volume] in Serum, Plasma or Blood | LOINC | TRUE | U/L | 0.965 | 25,350 |
| 46235784 | Sodium [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.965 | 35,200 |
| 3050655 | Plasmodium sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.965 | 0 |
| 1091049 | Amphetamine [Presence] in Urine | LOINC | TRUE |  | 0.963 | 0 |
| 37020392 | Chlamydophila pneumoniae DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 16,990 |
| 37020808 | Human metapneumovirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 37020101 | Chlamydophila pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 42868730 | Amylase.pancreatic [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.956 | 0 |
| 36306047 | Chlamydophila pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 1091752 | Human metapneumovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 42868742 | Amylase.pancreatic [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.954 | 0 |
| 3053209 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.954 | 651,890 |
| 37020057 | Human metapneumovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 19,790 |
| 3007778 | Kappa light chains/Lambda light chains [Mass Ratio] in Serum | LOINC | TRUE | 1 | 0.953 | 325,930 |
| 3019805 | Aspergillus fumigatus IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.951 | 6,010 |
| 3010521 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.951 | 102,470 |
| 3005685 | Amylase.salivary [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.949 | 6,430 |
| 3035420 | Mycoplasma pneumoniae Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 5,340 |
| 3016357 | Mycoplasma pneumoniae IgA Ab [Presence] in Serum | LOINC | TRUE |  | 0.949 | 0 |
| 37020188 | Mycoplasma genitalium DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 36306032 | Mycoplasma genitalium DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.947 | 20,340 |
| 1091652 | Human metapneumovirus RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 37019511 | Chlamydophila pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.943 | 180,020 |
| 1176113 | Human metapneumovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 36304484 | Chlamydophila pneumoniae DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.942 | 0 |
| 21493215 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Serum by Nephelometry | LOINC | TRUE | 1 | 0.941 | 6,660 |
| 3037884 | Follitropin/Lutropin [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.940 | 0 |
| 40761802 | Mycoplasma pneumoniae IgM Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.939 | 0 |
| 3016417 | Amylase.pancreatic [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.939 | 13,270 |
| 36303621 | Chlamydophila pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.939 | 314,180 |
| 46236734 | Human metapneumovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.938 | 44,490 |
| 3966798 | Plasmodium sp DNA [Presence] in Blood by NAA with non-probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 3002425 | Aspergillus fumigatus IgG4 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.936 | 0 |
| 36304050 | Mycoplasma genitalium DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 3030988 | Plasmodium sp Ag [Presence] in Blood | LOINC | TRUE |  | 0.935 | 0 |
| 3014729 | Amylase.P1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.935 | 0 |
| 3019396 | Amylase.pancreatic [Enzymatic activity/volume] in Urine | LOINC | TRUE | U/L | 0.935 | 0 |
| 1761869 | Mycoplasma genitalium rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3002400 | Iron [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.934 | 16,730,830 |
| 1470006 | Mycoplasma genitalium DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 3016625 | Amylase S1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.933 | 0 |
| 3048601 | Amylase.pancreatic [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.932 | 6,020 |
| 3033115 | Plasmodium malariae DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 36306023 | Mycoplasma genitalium DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.932 | 5,030 |
| 3053248 | Omega 6 fatty acids (w6)/Omega 3 fatty acids (w3) [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.932 | 30,050 |
| 3007771 | Amphetamines [Presence] in Specimen | LOINC | TRUE |  | 0.930 | 51,190 |
| 1091533 | Mycoplasma genitalium DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 3034640 | Plasmodium falciparum DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 3017855 | Kappa light chains/Lambda light chains [Mass Ratio] in Serum by Immunoassay | LOINC | TRUE | 1 | 0.927 | 111,330 |
| 3031544 | Aspergillus fumigatus IgM Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.925 | 0 |
| 3004155 | Amylase S2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.924 | 0 |
| 647450 | Aspergillus fumigatus IgG Ab [Measurement] in Serum | LOINC | FALSE |  | 0.923 | 0 |
| 3045068 | Mycoplasma pneumoniae IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.923 | 4,630 |
| 40765901 | Aspergillus nidulans IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.922 | 0 |
| 40765898 | Aspergillus terreus IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.922 | 0 |
| 37019507 | Mycoplasma genitalium DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 3050694 | Plasmodium sp DNA [Identifier] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 1469597 | Chlamydophila pneumoniae DNA [Presence] in Sputum by NAA with non-probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 3011951 | Aspergillus fumigatus IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.921 | 510,120 |
| 3001415 | Amylase [Enzymatic activity/volume] in 24 hour Urine | LOINC | TRUE | U/L | 0.921 | 0 |
| 645620 | Chlamydophila pneumoniae DNA [Presence] in Bronchoalveolar aspirate by NAA with non-probe detection | LOINC | FALSE |  | 0.918 | 0 |
| 3042151 | Tau protein/Amyloid beta 42 peptide [Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.918 | 1,850 |
| 3038458 | Plasmodium sp [Presence] in Blood by Light microscopy | LOINC | TRUE |  | 0.918 | 0 |
| 3005309 | Salicylates [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.918 | 1,490 |
| 3009039 | Amylase.P2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.916 | 0 |
| 40762473 | Aspergillus versicolor IgG Ab [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.916 | 0 |
| 36304618 | Eicosapentaenoate (C20:5w3)/Arachidonate (C20:4w6) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.915 | 11,660 |
| 649070 | Salicylates [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.915 | 0 |
| 40759157 | Apolipoprotein B/Cholesterol in LDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.914 | 0 |
| 3017558 | Chlamydophila pneumoniae IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.913 | 1,100 |
| 37160008 | Kappa light chain/lambda light chain mass concentration ratio in serum | SNOMED | TRUE |  | 0.912 | 0 |
| 3020923 | Manganese [Mass/volume] in Blood | LOINC | TRUE | ug/L | 0.911 | 3,220 |
| 3023022 | Amphetaminil [Presence] in Urine | LOINC | TRUE |  | 0.911 | 0 |
| 3013437 | Mycoplasma pneumoniae IgA Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.910 | 0 |
| 3033621 | Mycoplasma hominis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.910 | 34,760 |
| 3037597 | Macroamylase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.910 | 1,180 |
| 40762132 | Amylase [Enzymatic activity/volume] in Peritoneal dialysis fluid | LOINC | TRUE | U/L | 0.908 | 0 |
| 3033746 | Plasmodium vivax DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 3040995 | Amylase [Enzymatic activity/volume] in 12 hour Urine | LOINC | TRUE | U/L | 0.904 | 0 |
| 37173033 | Kappa/Lambda free light chain ratio in serum | SNOMED | TRUE |  | 0.904 | 0 |
| 3036705 | Amylase [Enzymatic activity/volume] in 2 hour Urine | LOINC | TRUE | U/L | 0.904 | 0 |
| 3000787 | Salicylates [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.903 | 1,017,310 |
| 3037661 | Plasmodium ovale DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.901 | 0 |
| 37172937 | Free kappa/lambda light chain ratio in serum | SNOMED | TRUE |  | 0.901 | 0 |
| 3013120 | Amphetamines [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.901 | 44,050 |
| 3027545 | Mycoplasma pneumoniae Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.898 | 0 |
| 3965478 | Plasmodium falciparum DNA [Presence] in Blood by NAA with non-probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 3043739 | Amylase [Enzymatic activity/volume] in Pericardial fluid | LOINC | TRUE | U/L | 0.895 | 0 |
| 3044552 | Amphetamine+Methamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.895 | 634,720 |
| 3006363 | Amphetamines [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.894 | 633,900 |
| 3031501 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Urine | LOINC | TRUE |  | 0.894 | 32,790 |
| 3023596 | Amphetamines [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.894 | 8,191,070 |
| 3047175 | Kappa light chains/Lambda light chains [Mass Ratio] in Urine | LOINC | TRUE | 1 | 0.893 | 26,160 |
| 1091621 | Kappa light chains.free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.892 | 0 |
| 3009361 | Monocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.892 | 11,070 |
| 3032449 | Aldolase [Enzymatic activity/volume] in Body fluid | LOINC | TRUE | U/L | 0.891 | 0 |
| 3035653 | Mycoplasma pneumoniae [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.891 | 9,960 |
| 3032461 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in 24 hour Urine | LOINC | TRUE |  | 0.890 | 3,390 |
| 3035048 | Amphetamines [Presence] in Urine by SAMHSA screen method | LOINC | TRUE |  | 0.889 | 0 |
| 3019812 | Kappa light chains [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.889 | 189,920 |
| 3006459 | Amphetamines [Presence] in Stool | LOINC | TRUE |  | 0.887 | 3,250 |
| 3021476 | Amylase [Enzymatic activity/volume] in Duodenal fluid | LOINC | TRUE | U/L | 0.887 | 0 |
| 3009490 | Mononuclear cells/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.887 | 33,060 |
| 3001784 | Prostate Specific Ag Free/Prostate specific Ag.total in Serum or Plasma | LOINC | TRUE | % | 0.886 | 2,174,130 |
| 3005456 | Potassium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.885 | 7,525,580 |
| 3030968 | Amylase [Enzymatic activity/volume] in Urine collected for unspecified duration | LOINC | TRUE | U/L | 0.884 | 0 |
| 645187 | Iron [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.884 | 0 |
| 3021162 | Amylase [Enzymatic activity/volume] in Specimen | LOINC | TRUE | U/L | 0.882 | 11,860 |
| 3048227 | Kappa light chains.free/Lambda light chains.free [Mass Ratio] in Cerebral spinal fluid | LOINC | TRUE |  | 0.881 | 0 |
| 3034860 | Kappa light chains.free [Mass/volume] in Serum | LOINC | TRUE | mg/L | 0.881 | 705,000 |
| 3045368 | Cholesterol in LDL/Apolipoprotein B [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.880 | 0 |
| 42868528 | Mononuclear cells/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.880 | 0 |
| 40759156 | Apolipoprotein A-I/Cholesterol in HDL [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.879 | 0 |
| 3000285 | Sodium [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.878 | 15,852,820 |
| 3024920 | Potassium [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | mmol/L | 0.877 | 0 |
| 46235169 | Amylase [Enzymatic activity/volume] in Blood | LOINC | TRUE | U/L | 0.876 | 59,400 |
| 1450376 | Amylase enzyme activity in urine | SNOMED | TRUE |  | 0.876 | 0 |
| 42869038 | Plasmodium knowlesi DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.876 | 0 |
| 3032987 | Sodium [Moles/volume] corrected for glucose in Serum or Plasma | LOINC | TRUE | mmol/L | 0.875 | 18,220 |
| 3013059 | Manganese [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.874 | 0 |
| 40763950 | INR in Platelet poor plasma from Fetus by Coagulation assay | LOINC | TRUE | 1 | 0.874 | 0 |
| 3017950 | Salicylates [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.873 | 0 |
| 43055511 | Salicylates [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.872 | 0 |
| 3011061 | Mycoplasma sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.871 | 0 |
| 3045996 | Lipase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.871 | 105,730 |
| 42529407 | Salmonella sp [Presence] in Stool by Culture | LOINC | TRUE |  | 0.870 | 11,640 |
| 37170103 | Amylase arbitrary concentration in pleural fluid | SNOMED | TRUE |  | 0.870 | 0 |
| 36305238 | Potassium goal [Moles/volume] Serum or Plasma | LOINC | TRUE |  | 0.870 | 0 |
| 42868555 | Amyloid beta 40 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.869 | 0 |
| 3029878 | Manganese [Moles/volume] in Red Blood Cells | LOINC | TRUE | nmol/L | 0.869 | 0 |
| 4184276 | Amylase measurement, peritoneal fluid | SNOMED | TRUE |  | 0.869 | 0 |
| 3051427 | Turbidity [Presence] of Synovial fluid Qualitative | LOINC | TRUE |  | 0.869 | 8,130 |
| 3043944 | Alkaline phosphatase [Enzymatic activity/volume] in Peritoneal fluid | LOINC | TRUE | U/L | 0.869 | 0 |
| 3013098 | Potassium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.869 | 33,200 |
| 3042810 | Amyloid beta 42 peptide [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ng/L | 0.869 | 0 |
| 3040652 | Amylase [Units/volume] in 24 hour Urine | LOINC | TRUE | [dye'U] | 0.869 | 0 |
| 36303626 | Amylase.pancreatic [Enzymatic activity/volume] in Peritoneal dialysis fluid | LOINC | TRUE | U/L | 0.867 | 0 |
| 3041354 | Potassium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.867 | 4,832,210 |
| 3026681 | Sodium [Moles/volume] in Specimen | LOINC | TRUE | mmol/L | 0.867 | 34,440 |
| 37172997 | Salicylate mass concentration in serum | SNOMED | TRUE |  | 0.865 | 0 |
| 37171037 | Aldolase enzyme activity in serum | SNOMED | TRUE |  | 0.865 | 0 |
| 3018677 | aPTT in Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.865 | 30,113,660 |
| 1617650 | Phosphorylated tau 181/Amyloid beta 42 peptide [Ratio] in Cerebral spinal fluid | LOINC | TRUE | 1 | 0.864 | 0 |
| 3039651 | Potassium [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 0.863 | 5,800 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.863 | 28,650 |
| 3005920 | Turbidity [Presence] of Cerebral spinal fluid Qualitative | LOINC | TRUE |  | 0.863 | 156,630 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.862 | 36,910 |
| 3043024 | Amylase [Presence] in Body fluid | LOINC | TRUE |  | 0.862 | 0 |
| 3018519 | Aldolase [Enzymatic activity/volume] in Red Blood Cells | LOINC | TRUE | 10*3.U/L | 0.862 | 0 |
| 4166837 | Amylase measurement, pleural fluid | SNOMED | TRUE |  | 0.861 | 0 |
| 3046728 | Iron [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.861 | 2,930 |
| 3024380 | Potassium [Moles/volume] in Serum or Plasma --2nd specimen | LOINC | TRUE | mmol/L | 0.860 | 0 |
| 44816883 | Amylase [Enzymatic activity/volume] in Saliva (oral fluid) | LOINC | TRUE | U/L | 0.860 | 0 |
| 3004142 | Amylase [Enzymatic activity/volume] in Synovial fluid | LOINC | TRUE | U/L | 0.860 | 0 |
| 3010424 | Ferritin [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.859 | 132,980 |
| 3048752 | Lipase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.859 | 1,500 |
| 3033383 | Manganese [Moles/volume] in Urine | LOINC | TRUE | nmol/L | 0.858 | 0 |
| 3041473 | Sodium [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.858 | 118,510 |
| 3046505 | Aldolase [Enzymatic activity/volume] in Pleural fluid | LOINC | TRUE | U/L | 0.858 | 0 |
| 3016801 | Amylase [Enzymatic activity/volume] in Gastric fluid | LOINC | TRUE | U/L | 0.858 | 0 |
| 43055410 | Prostate Specific Ag Free/Prostate specific Ag.total [Pure mass fraction] in Serum or Plasma | LOINC | TRUE |  | 0.855 | 0 |
| 3016436 | Lactate dehydrogenase [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 11,396,950 |
| 3966534 | Plasmodium vivax+ovale DNA [Presence] in Blood by NAA with non-probe detection | LOINC | TRUE |  | 0.854 | 0 |
| 3043409 | Potassium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.854 | 4,817,960 |
| 3045800 | Lipoprotein.beta/Lipoprotein.alpha [Mass Ratio] in Serum or Plasma | LOINC | TRUE |  | 0.854 | 13,400 |
| 3000541 | Mononuclear cells [#/volume] in Synovial fluid | LOINC | TRUE | 10*9/L | 0.853 | 6,570 |
| 44816586 | Sodium [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 0.852 | 5,770 |
| 1175503 | Arachidonate (C20:4w6)/Eicosapentaenoate (C20:5w3) [Mass Ratio] in Blood | LOINC | TRUE | 1 | 0.852 | 34,870 |
| 3009214 | Lutropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.851 | 2,042,340 |
| 4019563 | Follitropin/lutropin ratio measurement | SNOMED | TRUE |  | 0.851 | 0 |
| 647582 | Lutropin [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.851 | 0 |
| 3039364 | Plasmodium sp lactate dehydrogenase [Presence] in Blood | LOINC | TRUE |  | 0.849 | 0 |
| 3019732 | Mycoplasma hominis Ab [Presence] in Serum | LOINC | TRUE |  | 0.849 | 0 |
| 3017341 | Amylase [Enzymatic activity/volume] in Amniotic fluid | LOINC | TRUE | U/L | 0.849 | 0 |
| 3044738 | Sodium [Moles/volume] (Maximum value during study) in Serum or Plasma | LOINC | TRUE | mmol/L | 0.848 | 0 |
| 3037605 | Salicylurate [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.848 | 0 |
| 3023765 | Dextroamphetamine/Amphetamines.total in Urine | LOINC | TRUE | % | 0.847 | 0 |
| 3038702 | Sodium [Moles/volume] in Capillary blood | LOINC | TRUE | mmol/L | 0.847 | 544,340 |
| 3044002 | Follitropin and Lutropin panel [Units/volume] - Serum or Plasma | LOINC | TRUE |  | 0.846 | 1,700 |
| 37170468 | Salicylate mass concentration in plasma | SNOMED | TRUE |  | 0.846 | 0 |
| 3021862 | Iron [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.845 | 78,030 |
| 3034549 | Salicylates [Mass/volume] in Serum or Plasma by Screen method | LOINC | TRUE | mg/L | 0.844 | 0 |
| 3043706 | Sodium [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.844 | 2,453,870 |
| 21494218 | Salicylates free [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.844 | 0 |
| 43055312 | Mononuclear cells/Leukocytes [Pure number fraction] in Synovial fluid by Manual count | LOINC | TRUE |  | 0.843 | 0 |
| 3010095 | Monocytes+Macrophages/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.843 | 4,660 |
| 3032491 | Iron [Mass/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | ug/L | 0.842 | 0 |
| 1175184 | Apolipoprotein CIII-0/Apolipoprotein CIII-2 [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.842 | 0 |
| 3047319 | Plasmodium sp Ag [Presence] in Blood by Immunoassay | LOINC | TRUE |  | 0.841 | 0 |
| 3052634 | Cholesterol/Apolipoprotein B [Molar ratio] in Serum or Plasma | LOINC | TRUE |  | 0.840 | 0 |
| 3002903 | Transferrin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.840 | 35,660 |
| 3016009 | Mycoplasma pneumoniae rRNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.839 | 19,710 |
| 1469579 | Amyloid beta 42 peptide/Amyloid beta 40 peptide [Mass Ratio] in Plasma by LC/MS/MS | LOINC | TRUE | 1 | 0.839 | 0 |
| 3013624 | Dextroamphetamine/Levoamphetamine [Mass Ratio] in Urine | LOINC | TRUE |  | 0.839 | 0 |
| 1176197 | Apolipoprotein CIII-1/Apolipoprotein CIII-2 [Mass Ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.839 | 0 |
| 3052662 | Ceruloplasmin [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.839 | 0 |
| 1092200 | Salmonella enterica+bongori DNA [Presence] in Specimen | LOINC | TRUE |  | 0.838 | 0 |
| 1176498 | Omega 6 fatty acids (w6)/Omega 3 fatty acids (w3) [Mass Ratio] in Blood | LOINC | TRUE | 1 | 0.838 | 34,660 |
| 3025856 | Turbidity [Presence] of Body fluid Qualitative | LOINC | TRUE |  | 0.838 | 152,200 |
| 3037666 | Prothrombin time (PT) in Platelet poor plasma by Coagulation 1:1 saline | LOINC | TRUE | s | 0.835 | 3,020 |
| 3032383 | Salmonella enteritidis [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.835 | 0 |
| 3005783 | Lactate dehydrogenase 1 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.835 | 1,060 |
| 3017604 | Mycoplasma capricolum ss capripneumonia Ag [Presence] in Specimen | LOINC | TRUE |  | 0.834 | 0 |
| 3010582 | Lutropin [Mass/volume] in Serum or Plasma --baseline | LOINC | TRUE |  | 0.834 | 0 |
| 3031053 | Iron [Mass/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | ug/L | 0.833 | 0 |
| 3039153 | Plasmodium sp Ag [Identifier] in Blood | LOINC | TRUE |  | 0.833 | 1,200 |
| 3017861 | Lactate dehydrogenase 2 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.832 | 21,760 |
| 42870504 | Mycoplasma hominis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.832 | 60,580 |
| 1092354 | Mycoplasma pneumoniae DNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.831 | 0 |
| 3014791 | Apolipoprotein B [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.831 | 559,670 |
| 3036078 | Lutropin [Moles/volume] in Serum or Plasma | LOINC | TRUE |  | 0.830 | 150,640 |
| 4076931 | Amphetamine in urine | SNOMED | TRUE |  | 0.829 | 0 |
| 3005217 | Dextroamphetamine [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.829 | 0 |
| 3009059 | Enolase [Enzymatic activity/volume] in Serum | LOINC | TRUE | U/L | 0.829 | 0 |
| 37020268 | Mycoplasma hominis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.828 | 5,030 |
| 3005177 | Chlamydophila pneumoniae Ag [Presence] in Specimen | LOINC | TRUE |  | 0.827 | 0 |
| 42529220 | Lutropin [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | [iU]/L | 0.827 | 25,920 |
| 3023323 | Follitropin [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.827 | 2,568,390 |
| 3030992 | aPTT in Pooled Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.826 | 0 |
| 3029810 | Clarity of Cerebral spinal fluid | LOINC | TRUE |  | 0.826 | 84,710 |
| 4236093 | Mycoplasma pneumoniae present | SNOMED | TRUE |  | 0.826 | 0 |
| 3006769 | Lactate dehydrogenase 3 [Enzymatic activity/volume] in Serum or Plasma | LOINC | TRUE | U/L | 0.823 | 0 |
| 3015906 | Levoamphetamine/Amphetamines.total in Urine | LOINC | TRUE | % | 0.823 | 0 |
| 3039326 | INR in Platelet poor plasma by Coagulation assay --post heparin neutralization | LOINC | TRUE | 1 | 0.823 | 0 |
| 3018455 | Mycoplasma gallisepticum Ag [Presence] in Specimen | LOINC | TRUE |  | 0.823 | 0 |
| 4097751 | Turbidity of fluid | SNOMED | TRUE |  | 0.821 | 0 |
| 1092267 | Chlamydophila pneumoniae DNA [Presence] in Specimen | LOINC | TRUE |  | 0.821 | 0 |
| 3004078 | Dimetamphetamine [Presence] in Urine | LOINC | TRUE |  | 0.818 | 0 |
| 3038102 | aPTT in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.818 | 702,620 |
| 3005013 | Prostate Specific Ag Free [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.817 | 1,397,470 |
| 1001596 | Salmonella sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.817 | 0 |
| 36032369 | Salmonella sp DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.816 | 5,950 |
| 37393359 | Renal function tests | SNOMED | TRUE |  | 0.814 | 0 |
| 3001138 | Prostate Specific Ag Free [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.813 | 109,040 |
| 3032674 | Salmonella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.810 | 87,540 |
| 649172 | Prostate Specific Ag Free [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.809 | 0 |
| 3966130 | Salmonella serogroup D1 [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.808 | 0 |
| 44811982 | Serum free:total prostate specific antigen ratio measurement | SNOMED | TRUE |  | 0.808 | 0 |
| 37165161 | Manganese molar concentration in whole blood | SNOMED | TRUE |  | 0.807 | 0 |
| 3019631 | Plasmodium sp identified in Blood by Thick film | LOINC | TRUE |  | 0.806 | 3,400 |
| 3014772 | Manganese [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.805 | 3,430 |
| 3002131 | Prostate specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [iU]/L | 0.805 | 73,930 |
| 3033891 | Prothrombin time (PT) in Control Platelet poor plasma by Coagulation assay | LOINC | TRUE | s | 0.804 | 795,060 |
| 3027753 | Salmonella sp Ab [Presence] in Serum | LOINC | TRUE |  | 0.804 | 0 |
| 3013603 | Prostate specific Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.804 | 64,853,740 |
| 3036717 | Trienoate (C20:3w9)/Arachidonate (C20:4w6) [Molar ratio] in Serum or Plasma | LOINC | TRUE | 1 | 0.804 | 3,620 |
| 3029675 | Manganese [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.803 | 0 |
| 4057437 | CSF (cerebrospinal fluid) appearance turbid | SNOMED | TRUE |  | 0.802 | 0 |
| 3011817 | Manganese [Mass/volume] in Red Blood Cells | LOINC | TRUE | ug/L | 0.800 | 1,240 |
| 3032337 | Omega 6 fatty acids (w6) [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.800 | 3,620 |
| 40762329 | Prostate Specific Ag Free/Prostate specific Ag.total in Body fluid | LOINC | TRUE | % | 0.799 | 3,770 |
| 3004446 | Plasmodium sp identified in Blood by Light microscopy | LOINC | TRUE |  | 0.798 | 6,780 |
| 3016407 | Fibrinogen [Mass/volume] in Platelet poor plasma by Coagulation assay | LOINC | TRUE | mg/L | 0.798 | 7,649,810 |
| 37020464 | Mycoplasma hominis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.795 | 0 |
| 646862 | Prostate specific Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.795 | 0 |
| 3043102 | Amyloid beta 42 peptide [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.795 | 3,850 |
| 3964968 | Salmonella sp Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.794 | 0 |
| 40764131 | Salmonella enterica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.793 | 48,390 |
| 2212096 | Renal function panel This panel must include the following: Albumin (82040) Calcium, total (82310) Carbon dioxide (bicarbonate) (82374) Chloride (82435) Creatinine (82565) Glucose (82947) Phosphorus inorganic (phosphate) (84100) Potassium (84132) Sodiu... | CPT4 | TRUE |  | 0.793 | 34,622,860 |
| 3052233 | Manganese [Moles/volume] in Gastric fluid | LOINC | TRUE | nmol/L | 0.792 | 0 |
| 3031450 | Arachidonate (C20:4w6) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.791 | 4,140 |
| 3002978 | Plasmodium sp identified in Blood by Thin film | LOINC | TRUE |  | 0.790 | 0 |
| 1001880 | Clarity of Body fluid | LOINC | TRUE |  | 0.789 | 0 |
| 3024522 | Salmonella sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.786 | 0 |
| 3033167 | Mycoplasma sp [Presence] in Specimen by Hoechst stain | LOINC | TRUE |  | 0.782 | 0 |
| 42868556 | Amyloid beta 40 peptide [Mass/volume] in Plasma | LOINC | TRUE | ng/L | 0.782 | 3,790 |
| 1091234 | Mycoplasma hominis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.780 | 0 |
| 3965570 | Beta-Amyloid [Ratio] in Plasma by LC/MS/MS | LOINC | FALSE |  | 0.776 | 0 |
| 1091801 | Beta-Amyloid 1-42 and 1-40 panel - Cerebral spinal fluid | LOINC | TRUE |  | 0.776 | 0 |
| 3040389 | Salmonella gallinarum Ab [Presence] in Blood | LOINC | TRUE |  | 0.775 | 0 |
| 1469541 | Mycoplasma hominis DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.775 | 0 |
| 1091288 | Mycoplasma hominis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.774 | 0 |
| 3009949 | Aeromonas salmonicida [Presence] in Specimen | LOINC | TRUE |  | 0.774 | 0 |
| 36304001 | Fatty acid omega-3 and omega-6 panel - Serum or Plasma | LOINC | TRUE |  | 0.771 | 0 |
| 3032660 | Eicosapentaenoate (C20:5w3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.770 | 4,070 |
| 3027190 | Salmonella enteritidis [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.765 | 0 |
| 40767123 | Mycobacterium sp [Presence] in Blood by Organism specific culture | LOINC | TRUE |  | 0.761 | 0 |
| 3023410 | Appearance of Cerebral spinal fluid | LOINC | TRUE |  | 0.760 | 117,320 |
| 36303453 | Omega-3 (EPA+DHA) index in Serum or Plasma | LOINC | TRUE | % | 0.758 | 12,350 |
| 4046244 | Salmonella culture | SNOMED | TRUE |  | 0.754 | 2,560 |
| 3010421 | pH of Blood | LOINC | TRUE | [pH] | 0.754 | 3,403,090 |
| 3032325 | Omega 3 fatty acids (w3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.749 | 20,400 |
| 602912 | Cerebrospinal fluid appearance cloudy | SNOMED | TRUE |  | 0.747 | 0 |
| 36303926 | Turbidity of Water | LOINC | TRUE | 1 | 0.744 | 0 |
| 40282772 | Renal function | SNOMED | TRUE |  | 0.739 | 0 |
| 36303532 | Eicosapentaenoate (C20:5w3)/Fatty acids.C14-C24 in Serum or Plasma | LOINC | TRUE | % | 0.737 | 12,150 |
| 36304949 | Omega-3 (EPA+DHA) index risk in Serum or Plasma | LOINC | TRUE |  | 0.737 | 10,250 |
| 3026433 | Viscosity of Synovial fluid Qualitative | LOINC | TRUE |  | 0.733 | 15,870 |
| 3040556 | Viscosity of Pleural fluid Qualitative | LOINC | TRUE |  | 0.732 | 0 |
| 40491344 | Measurement of pH of serum or plasma of fetal blood specimen | SNOMED | TRUE |  | 0.732 | 0 |
| 36304692 | Arachidonate (C20:4w6)/Fatty acids.C14-C24 in Serum or Plasma | LOINC | TRUE | % | 0.732 | 12,160 |
| 3014891 | Appearance of Pleural fluid | LOINC | TRUE |  | 0.732 | 117,490 |
| 3038908 | pH of Blood product unit | LOINC | TRUE | [pH] | 0.730 | 0 |
| 21491414 | Eicosadienoate (C20:2w6) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.730 | 0 |
| 3009343 | pH of Capillary blood | LOINC | TRUE | [pH] | 0.730 | 682,320 |
| 42596485 | Discoloration of cerebrospinal fluid | SNOMED Veterinary | FALSE |  | 0.729 | 0 |
| 40485069 | Measurement of pH of plasma of arterial blood specimen at 37 degrees Celsius | SNOMED | TRUE |  | 0.728 | 0 |
| 37392178 | Renal profile | SNOMED | TRUE |  | 0.724 | 0 |
| 36305444 | Trichomonas vaginalis and Mycoplasma genitalium DNA panel - Specimen | LOINC | TRUE |  | 0.723 | 0 |
| 3039554 | Mycoplasma sp identified in Specimen | LOINC | TRUE |  | 0.722 | 4,640 |
| 3040480 | Viscosity of Cerebral spinal fluid Qualitative | LOINC | TRUE |  | 0.722 | 0 |
| 3024263 | Appearance of Synovial fluid | LOINC | TRUE |  | 0.722 | 114,780 |
| 4182854 | Kidney panel | SNOMED | TRUE |  | 0.721 | 0 |
| 3018672 | pH of Body fluid | LOINC | TRUE | [pH] | 0.720 | 3,876,790 |
| 3012544 | pH of Venous blood | LOINC | TRUE | [pH] | 0.720 | 1,537,530 |
| 3010437 | Character of Cerebral spinal fluid | LOINC | TRUE |  | 0.715 | 6,990 |
| 3019225 | pH of Specimen | LOINC | TRUE | [pH] | 0.713 | 881,140 |
| 3030171 | Hydrogen ion [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.712 | 0 |
| 1617092 | Icteric interference index of Cerebral spinal fluid | LOINC | TRUE | 1 | 0.711 | 0 |
| 3037616 | Tube number of Pleural fluid | LOINC | TRUE |  | 0.710 | 0 |
| 3038934 | Bilirubin.total [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.708 | 0 |
| 40763954 | Clarity of Pleural fluid from Fetus | LOINC | TRUE |  | 0.706 | 0 |
| 4056999 | Pleural fluid appearance | SNOMED | TRUE |  | 0.706 | 0 |
| 3966144 | Mycoplasma hyopneumoniae [Titer] in Specimen | LOINC | TRUE |  | 0.705 | 0 |
| 36768111 | Atypical/suspicious Pleural Fluid | Cancer Modifier | TRUE |  | 0.705 | 0 |
| 1761645 | Mycoplasma genitalium rRNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.705 | 0 |
| 3016098 | Osmolality of Pleural fluid | LOINC | TRUE | mmol/kg | 0.704 | 0 |
| 3034352 | Tube number of Synovial fluid | LOINC | TRUE |  | 0.704 | 0 |
| 3012430 | Mycoplasma pneumoniae rRNA [Presence] in Sputum by Probe | LOINC | TRUE |  | 0.703 | 0 |
| 3029467 | Turbidity [Presence] of Amniotic fluid Qualitative | LOINC | TRUE |  | 0.698 | 0 |
| 43533387 | Sample icteric [Presence] of Cerebral spinal fluid Qualitative by Spectrophotometry | LOINC | TRUE |  | 0.695 | 0 |
| 3037839 | Renal function 2000 panel - Serum or Plasma | LOINC | TRUE |  | 0.693 | 655,680 |
| 3010190 | Viscosity of Body fluid | LOINC | TRUE | cP | 0.692 | 8,520 |
| 3042004 | Turbidity [Presence] of Serum or Plasma Qualitative | LOINC | TRUE |  | 0.690 | 28,480 |
| 46235778 | Appearance of Cerebral spinal fluid--2nd tube | LOINC | TRUE |  | 0.690 | 0 |
| 3040771 | Viscosity of Synovial fluid | LOINC | TRUE | cP | 0.690 | 4,400 |
| 1989465 | Continuous renal replacement therapy panel | LOINC | TRUE |  | 0.683 | 0 |
| 4056982 | Synovial fluid appearance | SNOMED | TRUE |  | 0.682 | 0 |
| 3044031 | Creatinine 24H renal clearance panel | LOINC | TRUE |  | 0.678 | 3,750 |
| 437992 | Renal function tests outside reference range | SNOMED | TRUE |  | 0.672 | 3,625,900 |
| 3035355 | Turbidity [Presence] of Urine Qualitative | LOINC | TRUE |  | 0.669 | 8,041,250 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2865 | -amyl | u/l | u/l | 4453 | 805 | 92% | name+unit+values | 0.02 | [41, 91, 165, 271, 442, 758, 1320, 2643, 7634] |  | N[1649] |  |  |  |  |  | Amylase [Enzymatic activity/volume] in Body fluid |
| 2866 | -amyl |  |  | 376 | 249 | 8% | name | 100 |  |  | N[189] | BELOW 65% |  |  |  |  | Amylase [Enzymatic activity/volume] in Body fluid |
| 2867 | -mycoplasmagenitalium,nukleiinihappo(kval),refleksinäherkkyysmääritys |  |  | 260 | 181 | 100% | name | 100 |  |  | N[89] |  |  |  |  |  | Mycoplasma genitalium DNA [Presence] in Specimen by NAA with probe detection |
| 2868 | -mygehe |  |  | 279 | 231 | 100% | name | 100 |  |  | N[122] |  | -Mycoplasma genitalium, herkkyysmääritys |  |  |  | Mycoplasma genitalium [Susceptibility] in Specimen |
| 2869 | -mypnhe |  |  | 205 | 184 | 100% | name | 100 |  |  | N[101] |  | -Mycoplasma pneumoniae, herkkyysmääritys |  |  |  | Mycoplasma pneumoniae [Susceptibility] in Specimen |
| 2870 | -sameus |  |  | 1752 | 1263 | 100% | name | 100 |  |  | N[799] |  |  |  |  |  | Turbidity of Body fluid |
| 2871 | aa/epasuhdeluku |  |  | 314 | 253 | 100% | name+values | 0.32 | [1.4, 2.2, 2.6, 3.2, 3.8, 4.4, 5, 6, 7.6] |  | N[314] |  |  |  |  |  | Arachidonate/Eicosapentaenoate [Ratio] in Serum or Plasma |
| 2872 | amylaasi | u/l | u/l | 2491 | 2032 | 99% | name+unit+values | 0 | [30, 38, 43, 49, 56, 62, 70, 80, 97] | AF[25,120] AM[25,120] | N[2259];L[118] |  |  |  |  |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 2873 | as-amyl | u/l | u/l | 293 | 237 | 85% | name+unit+values | 0 | [8, 11, 16, 18, 23, 33, 49, 203, 2228] |  |  |  | As-Amylaasi |  | Ascitic fluid |  | Amylase [Enzymatic activity/volume] in Peritoneal fluid |
| 2874 | b-mn | umol/l | umol/l | 329 | 262 | 84% | name+unit+values | 0 | [0.1, 0.12, 0.13, 0.14, 0.15, 0.17, 0.18, 0.2, 0.23] |  | N[329] |  | B -Mangaani |  | Blood |  | Manganese [Moles/volume] in Blood |
| 2875 | b-plas-p |  |  | 135 | 56 | 100% | name | 100 |  |  |  | NEG 84% |  |  | Blood | Upright (standing) | Plasmodium sp [Presence] in Blood |
| 2876 | b-salmonellasp. |  |  | 370 | 311 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Salmonella sp [Presence] in Blood by Culture |
| 2877 | chlampneum |  |  | 619 | 441 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 2878 | e-plasnho |  |  | 135 | 77 | 100% | name | 100 |  |  | N[93] |  |  |  | Erythrocyte |  | Plasmodium sp DNA [Presence] in Red Blood Cells by NAA with probe detection |
| 2879 | fp-amyl | u/l | u/l | 166 | 120 | 100% | name+unit+values | 0 | [39, 47, 54, 60, 65, 71, 77, 86, 101] |  | A[9] |  |  | Amylaasi | Fasting plasma |  | Amylase [Enzymatic activity/volume] in Serum or Plasma --fasting |
| 2880 | kappa-lambda-suhde,kevytketju | ratio | ratio | 927 | 384 | 100% | name+unit+values | 0 | [0.12, 0.57, 0.7, 0.81, 0.9, 1, 1.2, 1.74, 6.39] | AF[0.31,1.56] AM[0.31,1.56] | N[565];A[170];L[71];H[121] |  |  |  |  |  | Kappa light chains/Lambda light chains [Ratio] in Serum or Plasma |
| 2881 | kappa-lambda-suhde,kevytketjut,vapaat | ratio | ratio | 470 | 274 | 95% | name+unit+values | 0 | [0.2, 0.64, 0.77, 0.88, 0.95, 1.03, 1.14, 1.64, 6.69] | AF[0.31,1.56] AM[0.31,1.56] | N[297];A[10];L[54];H[88] |  |  |  |  |  | Kappa light chains.free/Lambda light chains.free [Ratio] in Serum or Plasma |
| 2882 | kappa/lambda-suhde,kevytketjut,vapaat | ratio | ratio | 208 | 101 | 92% | name+unit+values | 0 | [0.01, 0.65, 0.72, 0.8, 0.85, 0.92, 0.98, 1.1, 1.49] |  | A[45] |  |  |  |  |  | Kappa light chains.free/Lambda light chains.free [Ratio] in Serum or Plasma |
| 2883 | li-bam42/bam40suhdeluku |  |  | 101 | 100 | 100% | name+values | 1.98 | [0.037, 0.041, 0.044, 0.053, 0.06, 0.075, 0.086, 0.091, 0.1] |  | N[44];A[57] |  |  |  | Cerebrospinal fluid |  | Amyloid beta 42 peptide/Amyloid beta 40 peptide [Ratio] in Cerebral spinal fluid |
| 2884 | li-samenat |  |  | 382 | 254 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Turbidity of Cerebral spinal fluid |
| 2885 | li-samesup |  |  | 135 | 112 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Turbidity of Cerebral spinal fluid supernatant |
| 2886 | li-sameus |  |  | 161 | 135 | 100% | name | 81.37 |  |  |  |  |  |  | Cerebrospinal fluid |  | Turbidity of Cerebral spinal fluid |
| 2887 | metapneumo |  |  | 619 | 441 | 100% | name | 100 |  |  |  | POS 1%, NEG 99% |  |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 2888 | mycoplasmahominis |  |  | 167 | 142 | 100% | name | 100 |  |  | N[35] | POS 9%, NEG 91% |  |  |  |  | Mycoplasma hominis [Presence] in Specimen |
| 2889 | mycoppneum |  |  | 619 | 441 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Mycoplasma pneumoniae [Presence] in Specimen |
| 2890 | omega6/omega3suhdeluku |  |  | 330 | 265 | 100% | name+values | 0.3 | [4.1, 4.8, 5.5, 6, 6.5, 7.1, 7.7, 8.3, 9.3] |  |  |  |  |  |  |  | Omega 6 fatty acids/Omega 3 fatty acids [Ratio] in Serum or Plasma |
| 2891 | p-amyl | u/l | u/l | 393532 | 142269 | 98% | name+unit+values | 0.02 | [26, 34, 41, 47, 53, 59, 68, 80, 104] | AF[25,120] AM[25,120] MF[25,120] MM[25,120] | N[59270];A[48781];L[4841];H[6469] |  | P -Amylaasi |  | Plasma |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 2892 | p-amyl |  |  | 6138 | 4243 | 2% | name | 100 |  | AF[25,120] AM[25,120] MF[25,120] MM[25,120] | N[108];A[826];L[792] | ABOVE <1%, BELOW 17% | P -Amylaasi |  | Plasma |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 2893 | p-amylaasi | u/l | u/l | 3263 | 1952 | 98% | name+unit+values | 0.09 | [25, 34, 40, 46, 52, 59, 67, 79, 103] | AF[25,120] AM[25,120] | N[498];A[528] |  |  |  | Plasma |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 2894 | p-haglund |  |  | 220 | 214 | 100% | name | 100 |  |  | N[8] |  |  |  | Plasma |  |  |
| 2895 | p-lh:njafsh:nsuhde |  |  | 139 | 126 | 100% | name+values | 2.16 | [0.6, 0.7, 0.8, 1, 1.1, 1.4, 1.6, 1.9, 2.5] |  | N[35] |  |  |  | Plasma |  | Lutropin/Follitropin [Ratio] in Serum or Plasma |
| 2896 | pa-amyl | u/l | u/l | 189 | 89 | 94% | name+unit+values | 0 | [6, 9, 13, 24, 37, 72, 393, 2039, 15620] |  |  |  | Pa-Amylaasi |  | Pancreatic juice |  | Amylase [Enzymatic activity/volume] in Pancreatic fluid |
| 2897 | pf-amyl | u/l | u/l | 557 | 446 | 69% | name+unit+values | 0 | [12, 16, 20, 24, 28, 33, 39, 48, 64] |  |  |  | Pf-Amylaasi |  | Pleural fluid |  | Amylase [Enzymatic activity/volume] in Pleural fluid |
| 2898 | pf-amyl |  |  | 254 | 222 | 31% | name | 100 |  |  |  | BELOW 6% | Pf-Amylaasi |  | Pleural fluid |  | Amylase [Enzymatic activity/volume] in Pleural fluid |
| 2899 | pf-sameus |  |  | 163 | 119 | 100% | name+values | 28.22 | [1, 1, 1, 1, 2, 2, 3, 3, 3] |  | A[105] |  |  |  | Pleural fluid |  | Turbidity of Pleural fluid |
| 2900 | plasmaninr(k) |  |  | 341 | 66 | 100% | name+values | 0.88 | [1.2, 1.5, 1.8, 2, 2.3, 2.5, 2.8, 3, 3.5] |  | N[138];L[132] |  |  |  |  |  | INR in Platelet poor plasma by Coagulation assay |
| 2901 | plasmankalium(k) | mmol/l | mmol/l | 3107 | 849 | 99% | name+unit+values | 0 | [3.4, 3.6, 3.7, 3.8, 3.9, 4, 4.2, 4.3, 4.5] | AF[3.3,4.9] AM[3.3,4.9] | N[2810];L[180];H[90] |  |  |  |  |  | Potassium [Moles/volume] in Serum or Plasma |
| 2902 | plasmannatrium(k) | mmol/l | mmol/l | 3126 | 849 | 100% | name+unit+values | 0 | [131, 135, 136, 138, 139, 139, 140, 142, 143] | AF[137,145] AM[137,145] | N[1925];L[1123] |  |  |  |  |  | Sodium [Moles/volume] in Serum or Plasma |
| 2903 | plasmanph | 1 | 1 | 146 | 122 | 88% | name+unit+values | 0 | [7.33, 7.35, 7.36, 7.37, 7.38, 7.39, 7.41, 7.42, 7.44] |  |  |  |  |  |  |  | pH of Serum or Plasma |
| 2904 | plasmanrauta | umol/l | umol/l | 421 | 245 | 100% | name+unit+values | 0 | [5.2, 7.6, 8.7, 10.4, 11.7, 13, 14.5, 17.3, 21.2] |  | N[29];A[93];L[46] |  |  |  |  |  | Iron [Moles/volume] in Serum or Plasma |
| 2905 | pt-munfung |  |  | 310 | 218 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Renal function panel |
| 2906 | s-aldol | u/l | u/l | 3521 | 2409 | 85% | name+unit+values | 0.09 | [3, 3.9, 4, 4.9, 5, 6, 6.1, 7, 10] | AF[1.5,7.5] AM[1.5,7.6] | N[752];A[697];H[194] |  | S -Aldolaasi |  | Serum |  | Aldolase [Enzymatic activity/volume] in Serum or Plasma |
| 2907 | s-aldol |  |  | 618 | 526 | 15% | name+values | 76.21 | [2.9, 3.6, 4.1, 4.4, 5.3, 5.7, 6.1, 7.2, 9.7] | AF[,6] AM[,8] | N[22];A[101] | BELOW 57% | S -Aldolaasi |  | Serum |  | Aldolase [Enzymatic activity/volume] in Serum or Plasma |
| 2908 | s-amyl | u/l | u/l | 11796 | 10044 | 99% | name+unit+values | 0.03 | [33, 40, 45, 50, 54, 60, 66, 75, 91] | AF[25,120] AM[25,120] MF[25,120] | N[4376];A[160];L[252];H[313] |  | S -Amylaasi |  | Serum |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 2909 | s-amyl |  |  | 136 | 124 | 1% | name+values | 22.79 | [34, 40, 46, 53, 62, 67, 85, 124, 159] | AF[25,120] | N[49];A[18];L[8] |  | S -Amylaasi |  | Serum |  | Amylase [Enzymatic activity/volume] in Serum or Plasma |
| 2910 | s-apob/a1-suhde |  |  | 841 | 729 | 100% | name+values | 0 | [0.38, 0.43, 0.49, 0.53, 0.58, 0.63, 0.69, 0.77, 0.89] |  | N[180];H[61] |  |  |  | Serum |  | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma |
| 2911 | s-apob/apoa1-suhde |  | ratio | 23390 | 21072 | 100% | name+unit+values | 0.58 | [0.38, 0.43, 0.48, 0.52, 0.57, 0.61, 0.67, 0.74, 0.84] |  | H[2853] |  |  |  | Serum |  | Apolipoprotein B/Apolipoprotein A-I [Mass Ratio] in Serum or Plasma |
| 2912 | s-aspfumg | mg/l | mg/l | 745 | 580 | 89% | name+unit+values | 0 | [8, 12.7, 18.1, 24.7, 32.6, 43.2, 56.7, 78.8, 120] |  | N[151] |  |  |  | Serum |  | Aspergillus fumigatus IgG Ab [Mass/volume] in Serum |
| 2913 | s-haglund |  |  | 223 | 217 | 100% | name | 100 |  |  | N[9] |  |  |  | Serum |  |  |
| 2914 | s-kappa-lambda-suhde,kevytketjut,vapaa | ratio | ratio | 700 | 309 | 94% | name+unit+values | 0 | [0.06, 0.54, 0.72, 0.82, 0.95, 1.12, 1.67, 5.85, 17.11] |  | A[333] |  |  |  | Serum |  | Kappa light chains.free/Lambda light chains.free [Ratio] in Serum or Plasma |
| 2915 | s-mycoplasmapnigm,kval |  |  | 1615 | 1507 | 100% | name | 100 |  |  |  | POS 4%, NEG 96% |  |  | Serum |  | Mycoplasma pneumoniae IgM Ab [Presence] in Serum |
| 2916 | s-salis |  |  | 131 | 113 | 45% | name | 100 |  |  | A[40];L[26] |  | S -Salisylaatit |  | Serum |  | Salicylate in Serum or Plasma |
| 2917 | s-vapaanjakokonais-psa:nsuhde | % | % | 816 | 543 | 25% | name+unit+values | 0 | [12, 15, 17, 19, 22, 24, 28, 31, 37] | AM[15,] | N[646];L[43];H[127] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total [Ratio] in Serum or Plasma |
| 2918 | s-vapaanjakokonais-psa:nsuhde |  |  | 2478 | 1465 | 75% | name | 100 |  |  | N[1808] |  |  |  | Serum |  | Prostate specific Ag.free/Prostate specific Ag.total [Ratio] in Serum or Plasma |
| 2919 | salmonellaspp. |  |  | 1279 | 1026 | 100% | name | 100 |  |  | N[416] | NEG 99% |  |  |  |  | Salmonella sp [Presence] in Specimen |
| 2920 | se-amyl | u/l | u/l | 1785 | 667 | 87% | name+unit+values | 0.78 | [8, 15, 24, 42, 80, 197, 551, 1620, 8901] |  | N[23] |  | Se-Amylaasi |  | Secretion |  | Amylase [Enzymatic activity/volume] in Body fluid |
| 2921 | se-amyl |  |  | 277 | 176 | 13% | name | 100 |  |  | N[16] | ABOVE 20%, BELOW 18% | Se-Amylaasi |  | Secretion |  | Amylase [Enzymatic activity/volume] in Body fluid |
| 2922 | sy-mn |  |  | 117 | 109 | 73% | name+values | 29.06 | [10, 15, 19, 21, 39, 50, 65, 81, 95] |  |  |  |  | Mangaani | Synovial fluid |  | Mononuclear cells/Leukocytes in Synovial fluid |
| 2923 | sy-sameus |  |  | 508 | 309 | 100% | name+values | 28.74 | [1, 1, 1, 2, 2, 2, 3, 3, 3] |  | N[9];A[331] |  |  |  | Synovial fluid |  | Turbidity of Synovial fluid |
| 2924 | u-amf-o |  |  | 107 | 13 | 100% | name | 100 |  |  |  |  |  |  | Urine | Qualitative test (also semi-quantitative) | Amphetamines [Presence] in Urine |
| 2925 | u-amfekir |  |  | 108 | 12 | 100% | name | 100 |  |  |  | NEG 17% |  |  | Urine |  | Amphetamine.dextro and levo [Presence] in Urine |
| 2926 | u-amyl | u/l | u/l | 2813 | 2261 | 94% | name+unit+values | 0.04 | [40, 61, 85, 111, 143, 184, 245, 330, 543] | AF[17,580] AM[17,580] | N[121];A[105];L[40];H[128];HH[34] |  | U -Amylaasi |  | Urine |  | Amylase [Enzymatic activity/volume] in Urine |
| 2927 | u-amyl |  |  | 195 | 182 | 6% | name+values | 50.26 | [46, 104, 137, 162, 206, 272, 358, 598, 1056] | AF[17,580] AM[17,580] | N[11];A[20];H[9] |  | U -Amylaasi |  | Urine |  | Amylase [Enzymatic activity/volume] in Urine |

