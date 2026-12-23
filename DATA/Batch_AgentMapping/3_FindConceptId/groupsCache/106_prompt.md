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
Here is group 106.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3032641 | Amino acids panel - Urine | LOINC | TRUE |  | 1.000 | 0 |
| 3038553 | Body mass index (BMI) [Ratio] | LOINC | TRUE |  | 1.000 | 1,359,599,690 |
| 3041082 | Glomerular basement membrane Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 1.000 | 1,490 |
| 3002482 | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 170,740 |
| 3008838 | Granulocytes/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 1.000 | 88,370 |
| 3026051 | Granulocytes/Leukocytes in Pleural fluid | LOINC | TRUE | % | 1.000 | 48,290 |
| 3006571 | Granulocytes/Leukocytes in Synovial fluid | LOINC | TRUE | % | 1.000 | 8,120 |
| 4147583 | Specific gravity of urine | SNOMED | TRUE |  | 1.000 | 0 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 40761889 | Glomerular basement membrane IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.975 | 0 |
| 3051385 | Mycobacterium tuberculosis complex rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 647393 | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.972 | 0 |
| 1469765 | Mycoplasma pneumoniae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.967 | 0 |
| 37019690 | Mycoplasma pneumoniae DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 16,980 |
| 36304237 | Mycoplasma pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 37019853 | Mycoplasma pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 89,710 |
| 3027467 | Mycoplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 43,790 |
| 3023099 | Granulocytes/Leukocytes in Peritoneal fluid by Manual count | LOINC | TRUE | % | 0.947 | 28,640 |
| 37020896 | Mycoplasma pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.942 | 180,010 |
| 3013509 | Granulocytes/Leukocytes in Synovial fluid by Manual count | LOINC | TRUE | % | 0.940 | 25,690 |
| 36305584 | Mycoplasma pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.937 | 314,170 |
| 3024652 | Mycobacterium tuberculosis rRNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.936 | 0 |
| 3036468 | Granulocytes/Leukocytes in Pleural fluid by Manual count | LOINC | TRUE | % | 0.932 | 19,520 |
| 42868526 | Granulocytes/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.932 | 0 |
| 3026478 | Mycobacterium tuberculosis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.931 | 0 |
| 42868525 | Granulocytes/Leukocytes in Peritoneal fluid by Automated count | LOINC | TRUE | % | 0.931 | 0 |
| 37208852 | Thiopurine methyltransferase enzyme activity in blood | SNOMED | TRUE |  | 0.925 | 0 |
| 42868550 | Granulocytes/Leukocytes in Pleural fluid by Automated count | LOINC | TRUE | % | 0.923 | 0 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 40761895 | Polymorphonuclear cells/100 leukocytes in Peritoneal dialysis fluid | LOINC | FALSE |  | 0.919 | 23,920 |
| 3004995 | Neutrophils/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.918 | 27,380 |
| 3031478 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 170,410 |
| 3036070 | Mycobacterium tuberculosis complex rRNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.915 | 6,710 |
| 3014162 | Mycobacterium tuberculosis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 32,500 |
| 40763307 | MGMT gene methylation [Presence] in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.907 | 0 |
| 3000919 | Neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.906 | 79,580 |
| 3022764 | Mononuclear cells/Leukocytes in Peritoneal fluid | LOINC | TRUE | % | 0.901 | 58,800 |
| 3041655 | Glomerular basement membrane Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.899 | 1,600 |
| 3028941 | Granulocytes/Leukocytes in Pericardial fluid | LOINC | TRUE | % | 0.899 | 3,280 |
| 3013166 | Neutrophils/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.897 | 20,710 |
| 3046812 | Mycobacterium kansasii rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 40761890 | Glomerular basement membrane IgG Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.895 | 0 |
| 3033861 | Mononuclear cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.895 | 28,650 |
| 3046051 | Mycobacterium sp rRNA [Presence] in Specimen by Probe | LOINC | TRUE |  | 0.895 | 4,620 |
| 3015893 | Mycobacterium sp DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 3046673 | Mycobacterium gordonae rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 3025450 | Polymorphonuclear cells/100 leukocytes in Body fluid | LOINC | FALSE |  | 0.890 | 67,960 |
| 44817188 | Amino acids panel [Moles/volume] - Urine | LOINC | TRUE |  | 0.890 | 0 |
| 3031004 | Mononuclear cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.889 | 1,488,010 |
| 3048086 | Mycobacterium tuberculosis complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.889 | 38,380 |
| 40765994 | Glomerular basement membrane Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.887 | 1,540 |
| 36304833 | Body mass index (BMI) [Ratio] Estimated | LOINC | TRUE |  | 0.884 | 6,565,270 |
| 3019798 | Mycobacterium avium complex rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 37021065 | Mycobacterium tuberculosis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 3032035 | Polymorphonuclear cells/100 leukocytes in Blood | LOINC | FALSE |  | 0.882 | 13,205,110 |
| 40760847 | Basement membrane Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.881 | 0 |
| 40759667 | Tubular basement membrane IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.881 | 0 |
| 3022356 | Polymorphonuclear cells/100 leukocytes in Cerebral spinal fluid | LOINC | FALSE |  | 0.879 | 102,610 |
| 3034459 | Mononuclear cells/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.878 | 36,910 |
| 1091464 | Basement membrane IgG Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.876 | 0 |
| 3036402 | Amino acids panel [Moles/time] - 24 hour Urine | LOINC | TRUE |  | 0.876 | 0 |
| 40770974 | Glomerular basement membrane IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.873 | 0 |
| 40760772 | Tubular basement membrane Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.873 | 0 |
| 44816882 | Amino acids panel [Molar ratio] - Urine | LOINC | TRUE |  | 0.871 | 0 |
| 3027813 | Mycobacterium tuberculosis DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.868 | 6,650 |
| 3033306 | Mononuclear cells/Leukocytes in Cerebral spinal fluid | LOINC | TRUE | % | 0.866 | 85,270 |
| 40762024 | Mycobacterium tuberculosis DNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.866 | 0 |
| 3038882 | Thiopurine methyltransferase [Enzymatic activity/volume] in Blood | LOINC | TRUE | 10*3.U/L | 0.866 | 3,230 |
| 3012215 | Mononuclear cells/Leukocytes in Synovial fluid | LOINC | TRUE | % | 0.864 | 8,420 |
| 3015081 | Mycobacterium tuberculosis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 3030924 | Segmented neutrophils/Leukocytes in Pleural fluid | LOINC | TRUE | % | 0.861 | 0 |
| 4309120 | Blood thiopurine methyltransferase level | SNOMED | TRUE |  | 0.859 | 0 |
| 37172897 | Thiopurine methyltransferase arbitrary concentration in blood | SNOMED | TRUE |  | 0.857 | 0 |
| 37171177 | Thiopurine methyltransferase phenotype in whole blood | SNOMED | TRUE |  | 0.857 | 0 |
| 3032376 | Amino acids panel [Moles/volume] - Serum or Plasma | LOINC | TRUE |  | 0.856 | 47,690 |
| 4006683 | Thiopurine methyltransferase measurement | SNOMED | TRUE |  | 0.853 | 8,930 |
| 37021476 | Mycobacterium tuberculosis DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.850 | 0 |
| 42869454 | Mononuclear cells/Leukocytes in Body fluid by Automated count | LOINC | TRUE | % | 0.849 | 1,800 |
| 3020707 | Mononuclear cells/Leukocytes in Body fluid by Manual count | LOINC | TRUE | % | 0.848 | 370,630 |
| 3017165 | Sweet Vernal grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.846 | 66,120 |
| 37397820 | Whole blood thiopurine methyltransferase level | SNOMED | TRUE |  | 0.841 | 0 |
| 40487495 | Measurement of thiopurine methyltransferase in whole blood specimen | SNOMED | TRUE |  | 0.840 | 0 |
| 3013640 | Mononuclear cells/Leukocytes in Semen | LOINC | TRUE | % | 0.838 | 0 |
| 3022675 | Perennial rye grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.836 | 93,370 |
| 646191 | Thiopurine methyltransferase [Measurement] in Red Blood Cells | LOINC | FALSE |  | 0.835 | 0 |
| 3011528 | Phoma herbarum IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.835 | 0 |
| 42868528 | Mononuclear cells/Leukocytes in Synovial fluid by Automated count | LOINC | TRUE | % | 0.833 | 0 |
| 3006420 | Alfalfa Pollen IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.832 | 0 |
| 1616512 | Necrotizing myopathy autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.830 | 0 |
| 44808372 | Thiopurine methyltransferase activity measurement | SNOMED | TRUE |  | 0.828 | 0 |
| 3009208 | Meadow Fescue IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.824 | 24,120 |
| 3034076 | Specific gravity of 24 hour Urine | LOINC | TRUE |  | 0.823 | 8,130 |
| 3008865 | Alfalfa IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.822 | 2,300 |
| 3010301 | Wild rye grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.821 | 0 |
| 3011751 | Canary grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.821 | 0 |
| 3028226 | Brome IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.820 | 5,740 |
| 3017812 | Koehlers grass IgE Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.820 | 0 |
| 35609595 | Urine specific gravity | SNOMED | TRUE |  | 0.820 | 0 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.819 | 3,768,370 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 1092231 | Aminoacylase-1 deficiency panel - Urine | LOINC | TRUE |  | 0.807 | 0 |
| 1761427 | Amino Acids Urea Cycle Panel - Serum or Plasma by LC/MS/MS | LOINC | TRUE |  | 0.806 | 0 |
| 1092400 | Other cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.803 | 0 |
| 21494600 | Amino acid intake panel | LOINC | TRUE |  | 0.802 | 0 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.801 | 125,016,930 |
| 4175470 | Specific gravity | SNOMED | TRUE |  | 0.801 | 108,390 |
| 40483602 | Measurement of amino acid in urine | SNOMED | TRUE |  | 0.793 | 0 |
| 1176291 | B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.788 | 0 |
| 3041543 | Other cells/Leukocytes in Blood by Manual count | LOINC | TRUE | % | 0.787 | 4,215,980 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.786 | 0 |
| 40758562 | Immature cells/Leukocytes in Blood | LOINC | TRUE | % | 0.784 | 7,261,480 |
| 40761510 | Other cells/Leukocytes in Blood by Automated count | LOINC | TRUE | % | 0.783 | 4,060 |
| 40766799 | MGMT gene methylation score in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.782 | 0 |
| 4197593 | Plasma amino acid measurement | SNOMED | TRUE |  | 0.781 | 0 |
| 4260893 | Urine amino acid chromatography | SNOMED | TRUE |  | 0.780 | 0 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.775 | 130,388,900 |
| 3020389 | Ova and parasites identified in Stool by Concentration | LOINC | TRUE |  | 0.775 | 1,962,380 |
| 3031042 | Nucleated cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.773 | 43,730 |
| 3005518 | Ova and parasites identified in Stool by Immune stain | LOINC | TRUE |  | 0.772 | 0 |
| 40762636 | Body mass index (BMI) [Percentile] | LOINC | TRUE |  | 0.771 | 7,757,210 |
| 3046619 | Specific gravity of Specimen | LOINC | TRUE |  | 0.771 | 396,160 |
| 3001298 | Ova and parasites identified in Stool by McMaster concentration | LOINC | TRUE |  | 0.771 | 0 |
| 3002388 | Ova and parasites identified in Stool by Parasite sedimentation | LOINC | TRUE |  | 0.770 | 1,320 |
| 3003327 | Ova and parasites identified in Stool by Light microscopy | LOINC | TRUE |  | 0.769 | 197,340 |
| 3019733 | Toxoplasma gondii [Presence] in Stool | LOINC | TRUE |  | 0.769 | 0 |
| 647280 | Myositis specific Ab panel - Serum or Plasma | LOINC | FALSE |  | 0.769 | 0 |
| 3034065 | Myeloid cells/cells in Blood | LOINC | TRUE | % | 0.767 | 0 |
| 36660106 | Myelopathy autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.766 | 0 |
| 1988361 | Dysautonomia autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.764 | 0 |
| 3005448 | Ova and parasites identified in Stool by Iron hematoxylin stain | LOINC | TRUE |  | 0.764 | 0 |
| 3037850 | Specific gravity of Body fluid | LOINC | TRUE |  | 0.763 | 217,740 |
| 4135539 | Plasma amino acid chromatography | SNOMED | TRUE |  | 0.761 | 0 |
| 3004361 | Ova and parasites identified in Stool by Kinyoun iron hematoxylin stain | LOINC | TRUE |  | 0.759 | 0 |
| 3035477 | Amino acids panel [Moles/volume] - Amniotic fluid | LOINC | TRUE |  | 0.758 | 0 |
| 46235833 | Other cells/Leukocytes in Body fluid | LOINC | TRUE | % | 0.757 | 4,090 |
| 3019383 | Ova and parasites identified in Stool by Baermann concentration | LOINC | TRUE |  | 0.757 | 0 |
| 4245997 | Body mass index | SNOMED | TRUE |  | 0.756 | 10,684,780 |
| 1450894 | Mini-Addenbrooke's Cognitive Examination total score | SNOMED | TRUE |  | 0.756 | 0 |
| 1091149 | Ova and parasites identified in Specimen | LOINC | TRUE |  | 0.756 | 0 |
| 1616798 | Myasthenia gravis and Lambert-Eaton syndrome autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.755 | 0 |
| 3041806 | Other cells [#/volume] in Blood by Manual count | LOINC | TRUE | 10*9/L | 0.751 | 13,490 |
| 3042649 | Unidentified cells/Leukocytes in Blood | LOINC | TRUE | % | 0.751 | 10,500 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 3019198 | Lymphocytes [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.749 | 267,765,170 |
| 36303714 | Connective tissue autoimmune Ab panel - Serum | LOINC | TRUE |  | 0.749 | 0 |
| 3001362 | Plasma cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.749 | 45,610 |
| 3031964 | Paraneoplastic Ab panel - Serum | LOINC | TRUE |  | 0.749 | 1,370 |
| 40761544 | Other cells [#/volume] in Blood by Automated count | LOINC | TRUE | 10*9/L | 0.747 | 8,500 |
| 40761517 | MLH1 gene methylation [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.746 | 0 |
| 3051861 | Differential panel - Bone marrow | LOINC | TRUE |  | 0.746 | 3,040 |
| 3026361 | Erythrocytes [#/volume] in Blood | LOINC | TRUE | 10*12/L | 0.744 | 362,010,460 |
| 3002030 | Lymphocytes/Leukocytes in Blood | LOINC | TRUE | % | 0.744 | 280,827,340 |
| 3040005 | Erythroid cells [#/volume] in Blood or Marrow | LOINC | TRUE | 10*9/L | 0.743 | 0 |
| 40758561 | Immature cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.743 | 9,080 |
| 3023993 | Large unstained cells [#/volume] in Blood | LOINC | TRUE | 10*9/L | 0.741 | 14,851,800 |
| 3010224 | Large unstained cells/Leukocytes in Blood | LOINC | TRUE | % | 0.740 | 14,851,780 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.738 | 4,910 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.736 | 83,500 |
| 36660028 | Movement disorder autoimmune Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.734 | 0 |
| 40762647 | GSTP1 gene+APC gene methylation [Presence] in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.732 | 0 |
| 4216459 | Immunocytochemistry test | SNOMED | TRUE |  | 0.731 | 0 |
| 40762637 | Body mass index (BMI) [Percentile] Per age | LOINC | TRUE |  | 0.729 | 0 |
| 44816438 | MGMT (O-6-methylguanine-DNA methyltransferase) (eg, glioblastoma multiforme) promoter methylation analysis | CPT4 | TRUE |  | 0.727 | 21,580 |
| 40758359 | Immunophenotyping study | LOINC | TRUE |  | 0.726 | 31,640 |
| 4035726 | Immunohistochemistry procedure | SNOMED | TRUE |  | 0.725 | 764,800 |
| 36306118 | Systemic sclerosis panel - Serum by Immunoassay | LOINC | TRUE |  | 0.723 | 0 |
| 649445 | Total score Reported.MNA-SF | LOINC | FALSE |  | 0.719 | 0 |
| 1450896 | Mini-Addenbrooke's Cognitive Examination memory score | SNOMED | TRUE |  | 0.717 | 0 |
| 1175673 | Myeloperoxidase Ab.IgG and Proteinase 3 Ab.IgG Panel - Serum | LOINC | TRUE |  | 0.716 | 0 |
| 44786878 | Immunohistochemical stains in Bone marrow Narrative | LOINC | TRUE |  | 0.711 | 0 |
| 36203127 | Promoter methylation testing method [Type] in Cancer specimen | LOINC | TRUE |  | 0.709 | 0 |
| 1175938 | Lymphocyte subset and B-cell phenotyping panel - Blood | LOINC | TRUE |  | 0.708 | 0 |
| 37160500 | Body mass index prime ratio | SNOMED | TRUE |  | 0.705 | 0 |
| 4214425 | Immunophenotyping | SNOMED | TRUE |  | 0.703 | 0 |
| 4169175 | Mini-mental state examination | SNOMED | TRUE |  | 0.698 | 1,615,960 |
| 40762638 | Body mass index (BMI) [Percentile] Per age and sex | LOINC | TRUE |  | 0.696 | 55,780 |
| 44789053 | Blast cell panel | SNOMED | TRUE |  | 0.696 | 0 |
| 3029944 | CD15 Ag [Presence] in Bone marrow by Immune stain | LOINC | TRUE |  | 0.691 | 0 |
| 44783982 | Measurement of body mass index | SNOMED | TRUE |  | 0.691 | 564,169,340 |
| 36684970 | Memory impairment screen score | SNOMED | TRUE |  | 0.686 | 0 |
| 44786782 | Mesothelin Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.686 | 0 |
| 40758358 | Immune stain study | LOINC | TRUE |  | 0.683 | 0 |
| 1450888 | Addenbrooke's Cognitive Examination-III total score | SNOMED | TRUE |  | 0.682 | 0 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.679 | 2,250 |
| 1988902 | Total score age adjusted | LOINC | TRUE |  | 0.678 | 0 |
| 1450890 | Addenbrooke's Cognitive Examination-III memory score | SNOMED | TRUE |  | 0.678 | 0 |
| 4157409 | Mental test score | SNOMED | TRUE |  | 0.673 | 0 |
| 3029966 | CD117 Ag [Presence] in Bone marrow by Immune stain | LOINC | TRUE |  | 0.673 | 0 |
| 45888155 | Immunofluorescent study, each antibody | CPT4 | FALSE |  | 0.670 | 0 |
| 40768498 | SEPT9 gene methylation [Presence] in Plasma by Molecular genetics method | LOINC | TRUE |  | 0.670 | 137,060 |
| 40758474 | VIM gene methylation [Presence] in Stool by Molecular genetics method | LOINC | TRUE |  | 0.669 | 0 |
| 35947488 | MSLN (mesothelin) gene variant measurement | OMOP Genomic | FALSE |  | 0.667 | 0 |
| 3965290 | Total score (0 to 7) | LOINC | TRUE |  | 0.665 | 0 |
| 19643766 | MGMT protein expression measurement | OMOP Genomic | FALSE |  | 0.658 | 0 |
| 43533733 | Body fat [Mass] Calculated | LOINC | TRUE |  | 0.653 | 709,200 |
| 44806082 | Immunoglobulin heavy chain gene study | SNOMED | TRUE |  | 0.643 | 0 |
| 2213302 | Immunofluorescent study of antibody using indirect method (Deprecated) | CPT4 | TRUE |  | 0.643 | 167,760 |
| 3046857 | Flow cytometry study | LOINC | TRUE |  | 0.641 | 125,960 |
| 44807883 | Baseline body mass index | SNOMED | TRUE |  | 0.639 | 0 |
| 37164895 | Type of antibody used in immunohistochemistry technique | SNOMED | TRUE |  | 0.630 | 0 |
| 3031281 | Soluble mesothelin related proteins [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.627 | 3,990 |
| 40761516 | BRAF gene p.Val600Glu [Presence] in Tissue by Molecular genetics method | LOINC | TRUE |  | 0.616 | 9,250 |
| 36768392 | Lymph nodes | Cancer Modifier | TRUE |  | 0.569 | 0 |
| 3002258 | Mucin-like carcinoma associated Ag [Units/volume] in Pleural fluid | LOINC | TRUE | [arb'U]/L | 0.563 | 0 |
| 36769587 | Epitheliod Mesothelioma | Cancer Modifier | TRUE |  | 0.560 | 0 |
| 3012253 | Mucin-like carcinoma associated Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.528 | 0 |
| 3026979 | Carcinoembryonic Ag [Moles/volume] in Pleural fluid | LOINC | TRUE | umol/L | 0.525 | 0 |
| 3037758 | Squamous cell carcinoma Ag [Moles/volume] in Pleural fluid | LOINC | TRUE | umol/L | 0.522 | 0 |
| 646316 | Squamous cell carcinoma Ag [Measurement] in Pleural fluid | LOINC | FALSE |  | 0.516 | 0 |
| 4039857 | Mesothelial cell count | SNOMED | TRUE |  | 0.514 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4780 | -tpmt |  |  | 3130 | 3025 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | Thiopurine methyltransferase in Blood |
| 4781 | as-pmn | % | % | 152 | 97 | 81% | name+unit+values | 0 | [4, 7, 10, 14, 17, 23, 27, 41, 57] |  |  |  |  |  | Ascitic fluid |  | Polymorphonuclear cells/100 leukocytes in Peritoneal fluid |
| 4782 | b-mxd | % | % | 479 | 189 | 12% | name+unit+values | 0 | [0.077, 0.091, 0.098, 0.106, 0.118, 0.133, 6, 9, 11] |  | N[411] |  |  |  | Blood |  | Mid-range cells/100 leukocytes in Blood |
| 4783 | b-mxd | e9/l | e9/l | 3612 | 938 | 88% | name+unit+values | 0 | [0.5, 0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1, 1.2] |  |  |  |  |  | Blood |  | Mid-range cells [#/volume] in Blood |
| 4784 | b-mxdp | % | % | 183 | 161 | 100% | name+unit+values | 0 | [5, 6, 7, 8, 9, 10, 11, 12, 14] |  | H[45] |  |  |  | Blood |  | Mid-range cells/100 leukocytes in Blood |
| 4785 | bm-mm-ift |  |  | 703 | 572 | 100% | name | 100 |  |  | N[247] |  |  |  | Bone marrow |  | Immunophenotyping panel - Bone marrow |
| 4786 | bmind | kg/m2 | kg/m2 | 2203 | 2104 | 100% | name+unit+values | 0 | [22.3, 23.9, 25.3, 26.7, 28.1, 29.6, 31.3, 33.6, 37.4] | AF[19,25] AM[19,25] | L[13];H[1600] |  |  |  |  |  | Body mass index (BMI) [Ratio] |
| 4787 | f-mm-o |  |  | 138 | 91 | 100% | name | 100 |  |  | N[54] |  |  |  | Feces | Qualitative test (also semi-quantitative) | Ova and parasites [Presence] in Stool |
| 4788 | fp-aminohh |  |  | 127 | 26 | 100% | name | 100 |  |  | N[82] |  |  |  | Fasting plasma |  | Amino acids panel - Plasma --fasting |
| 4789 | immi |  |  | 183 | 156 | 100% | name | 100 |  |  |  |  |  |  |  |  | Immunohistochemistry study |
| 4790 | immii |  |  | 118 | 101 | 100% | name | 100 |  |  |  |  |  |  |  |  | Immunohistochemistry study |
| 4791 | immuno |  |  | 385 | 274 | 100% | name | 100 |  |  |  |  |  |  |  |  | Immunohistochemistry study |
| 4792 | l-mid | % | % | 1929 | 1326 | 100% | name+unit+values | 0 | [4, 5, 5, 6, 6, 7, 8, 9, 11] |  | L[20];H[17] |  |  |  | Leukocyte |  | Mid-range cells/100 leukocytes in Blood |
| 4793 | l-mxd | % | % | 901 | 522 | 59% | name+unit+values | 0 | [5.8, 7, 8, 9, 9.9, 10.7, 11.9, 13.2, 15.2] | AF[1,18] AM[1,18] MF[0,9] MM[0,9] | N[124];H[35] |  |  |  | Leukocyte |  | Mid-range cells/100 leukocytes in Blood |
| 4794 | l-mxd | e9/l | e9/l | 634 | 292 | 41% | name+unit+values | 0 | [0.4, 0.5, 0.5, 0.6, 0.7, 0.7, 0.8, 0.9, 1.1] |  |  |  |  |  | Leukocyte |  | Mid-range cells [#/volume] in Blood |
| 4795 | mes |  |  | 179 | 104 | 100% | name | 100 |  |  |  |  |  |  |  |  | Mesothelin |
| 4796 | mmse |  |  | 524 | 255 | 100% | name | 94.66 |  |  |  |  |  |  |  |  | Total score [MMSE] |
| 4797 | mns | % | % | 204 | 151 | 100% | name+unit+values | 0 | [28, 33, 39, 44, 49, 54, 58, 67, 74] |  |  |  |  |  |  |  | Mononuclear cells/100 leukocytes |
| 4798 | mpd |  |  | 386 | 78 | 100% | name | 100 |  |  |  | NEG 89% |  |  |  |  | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 4799 | mtd |  |  | 218 | 70 | 100% | name | 100 |  |  |  | NEG 82% |  |  |  |  | Mycobacterium tuberculosis rRNA [Presence] in Specimen by NAA with probe detection |
| 4800 | mxd | % | % | 14327 | 2926 | 100% | name+unit+values | 0 | [6.7, 8.1, 9.3, 10.2, 11.1, 12, 13.1, 14.5, 16.7] | AF[1,18] AM[1,18] | N[10056];A[1150] |  |  |  |  |  | Mid-range cells/100 leukocytes in Blood |
| 4801 | p-aminoh |  |  | 534 | 197 | 97% | name | 100 |  |  | N[70] |  | P -Aminohapot |  | Plasma |  | Amino acids panel - Plasma |
| 4802 | pf-pmn | % | % | 562 | 398 | 92% | name+unit+values | 0 | [2, 3, 5, 8, 11, 16, 25, 39, 64] |  |  |  |  |  | Pleural fluid |  | Polymorphonuclear cells/100 leukocytes in Pleural fluid |
| 4803 | pt-bmi | kg/m2 | kg/m2 | 325 | 317 | 100% | name+unit+values | 0 | [22.1, 23.5, 25.5, 26.7, 28.2, 29.7, 31.3, 33.4, 35.9] |  | H[237] |  |  |  | Patient |  | Body mass index (BMI) [Ratio] |
| 4804 | pt-imutieg |  |  | 198 | 133 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | NM Lymphatic system |
| 4805 | pt-miesl |  |  | 890 | 682 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 4806 | pt-miesp |  |  | 260 | 225 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 4807 | pt-miestp |  |  | 153 | 135 | 100% | name | 100 |  |  |  |  |  |  | Patient |  |  |
| 4808 | s-gbmif |  |  | 286 | 247 | 95% | name | 100 |  | AM[,10] | N[31] | BELOW 98% |  |  | Serum |  | Glomerular basement membrane Ab [Titer] in Serum by Immunofluorescence |
| 4809 | s-pmdm-t |  |  | 313 | 297 | 100% | name | 100 |  |  |  | NEG 5% |  |  | Serum |  | Polymyositis and dermatomyositis Ab panel - Serum |
| 4810 | s-timospe | u/ml | u/ml | 739 | 706 | 73% | name+unit+values | 6.36 | [0.02, 0.1, 0.27, 0.6, 1.32, 2.72, 5.11, 9.11, 21.8] |  | A[349] |  |  |  | Serum |  | Phleum pratense IgE Ab [Units/volume] in Serum |
| 4811 | s-timospe |  |  | 273 | 250 | 27% | name+values | 73.99 | [0.12, 0.25, 0.4, 0.89, 1.97, 3.68, 5.18, 8.76, 18.5] |  | A[17] | BELOW 67% |  |  | Serum |  | Phleum pratense IgE Ab [Units/volume] in Serum |
| 4812 | sy-pmn | % | % | 1206 | 793 | 78% | name+unit+values | 0 | [8, 19, 33, 49, 62, 73, 81, 88, 92] |  |  |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 4813 | sy-pmn |  |  | 334 | 302 | 22% | name+values | 75.45 | [5, 19, 36, 50, 61, 79, 82, 86, 93] |  |  |  |  |  | Synovial fluid |  | Polymorphonuclear cells/100 leukocytes in Synovial fluid |
| 4814 | timotei | u/ml | u/ml | 221 | 213 | 28% | name+unit+values | 0 | [0.46, 0.78, 1.2, 2.2, 3.3, 4.7, 7.5, 12, 30] |  | A[212] |  |  |  |  |  | Phleum pratense IgE Ab [Units/volume] in Serum |
| 4815 | timotei |  |  | 541 | 521 | 67% | name+values | 61.74 | [0.46, 0.72, 1.1, 1.8, 3.2, 5.3, 8, 15, 30] | AF[,0.35] AM[,0.35] | N[12];A[204] | ABOVE 2%, BELOW 60% |  |  |  |  | Phleum pratense IgE Ab [Units/volume] in Serum |
| 4816 | toimitusdg |  |  | 194 | 185 | 100% | name | 100 |  |  |  |  |  |  |  |  |  |
| 4817 | ts-mgmtmet |  |  | 297 | 281 | 95% | name | 100 |  |  | N[84] |  |  |  | Tissue |  | MGMT gene promoter methylation [Presence] in Tissue |
| 4818 | u-aminoh |  |  | 109 | 87 | 100% | name | 100 |  |  | N[14] |  | U -Aminohapot |  | Urine |  | Amino acids panel - Urine |
| 4819 | u-huum-10,ominaispaino |  |  | 392 | 13 | 100% | name | 21.68 |  |  |  | BELOW 11% |  |  | Urine |  | Specific gravity of Urine |
| 4820 | u-huum-7,ominaispaino |  |  | 325 | 6 | 100% | name | 20.92 |  |  |  |  |  |  | Urine |  | Specific gravity of Urine |
| 4821 | u-mtd |  |  | 144 | 11 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Urine |  | Mycobacterium tuberculosis rRNA [Presence] in Urine by NAA with probe detection |
| 4822 | u-omin.p- |  |  | 421 | 273 | 100% | name+values | 14.25 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  | ABOVE 2%, BELOW 1% |  |  | Urine |  | Specific gravity of Urine |
| 4823 | u-omin.p-pika |  |  | 247 | 185 | 100% | name+values | 11.74 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  |  |  |  | Urine |  | Specific gravity of Urine by Test strip |
| 4824 | u-ominaisp |  |  | 325 | 234 | 100% | name+values | 8.31 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  |  |  |  | Urine |  | Specific gravity of Urine |
| 4825 | u-ominaispaino |  |  | 50834 | 22254 | 100% | name+values | 82.85 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.025, 1.025] |  | N[10388] | ABOVE 2%, BELOW <1% |  |  | Urine |  | Specific gravity of Urine |
| 4826 | u-ominaispainovv65 |  |  | 122 | 118 | 100% | name+values | 15.57 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  | ABOVE 12% |  |  | Urine |  | Specific gravity of Urine |
| 4827 | u-ominp-h |  |  | 13503 | 5153 | 100% | name+values | 3.5 | [1.005, 1.007, 1.01, 1.012, 1.015, 1.017, 1.02, 1.022, 1.026] |  | N[3961] | ABOVE <1%, BELOW <1% |  |  | Urine |  | Specific gravity of Urine |

