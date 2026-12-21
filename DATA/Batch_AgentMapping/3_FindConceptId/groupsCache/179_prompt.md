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
Here is group 179.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1469649 | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 36305771 | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,220 |
| 1617228 | Escherichia coli enterotoxigenic DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1988643 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1988744 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 37020937 | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1988720 | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 40764127 | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,140 |
| 42868767 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 80,210 |
| 3966163 | Shigella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1616933 | Salmonella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 37020818 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,630 |
| 42868427 | Trichomonas vaginalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 144,770 |
| 3016894 | Varicella zoster virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 6,000 |
| 3024270 | Haemophilus influenzae A DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.988 | 1,110 |
| 648164 | Haemophilus influenzae E DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.982 | 0 |
| 649183 | Haemophilus influenzae F DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 645732 | Haemophilus influenzae D DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 1175392 | Giardia sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.978 | 0 |
| 21493473 | Cryptosporidium sp DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.977 | 69,620 |
| 21493350 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.977 | 14,420 |
| 21493354 | Varicella zoster virus DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.976 | 8,850 |
| 37020466 | Trichomonas vaginalis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.976 | 0 |
| 21493348 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.975 | 8,850 |
| 1761840 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 21493349 | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.974 | 14,420 |
| 36031861 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.971 | 3,940 |
| 21493476 | Giardia lamblia DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.971 | 69,620 |
| 3024794 | Haemophilus influenzae B DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.970 | 13,600 |
| 42870368 | Campylobacter sp DNA.diarrheagenic [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.970 | 88,320 |
| 3966289 | Campylobacter jejuni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.969 | 0 |
| 21493466 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.969 | 69,620 |
| 21493470 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.968 | 69,620 |
| 3025892 | Trichomonas vaginalis Ag [Presence] in Genital specimen | LOINC | TRUE |  | 0.967 | 18,720 |
| 1469884 | Haemophilus influenzae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 36661384 | Influenza virus A and B and SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.961 | 1,380 |
| 3965358 | Campylobacter coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 36661376 | Influenza virus A and B and SARS-CoV-2 (COVID-19) RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 2,160 |
| 648705 | Haemophilus influenzae C DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.956 | 0 |
| 1616308 | Escherichia coli enteropathogenic DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 1091344 | Haemophilus parainfluenzae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 40763598 | Giardia lamblia DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 87,490 |
| 1616367 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3966224 | Campylobacter upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 37020278 | Cryptosporidium parvum+hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 36660466 | Haemophilus influenzae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 1092255 | Campylobacter sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 40765198 | Trichomonas vaginalis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.947 | 188,060 |
| 3048762 | Shigella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 87,540 |
| 1469633 | Shigella species+EIEC DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 40763599 | Cryptosporidium sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 87,490 |
| 1617150 | Escherichia coli O157 DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 1091300 | Yersinia enterocolitica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 1092359 | Campylobacter sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 37020981 | Trichomonas vaginalis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.937 | 3,310 |
| 40764159 | Escherichia coli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 231,800 |
| 21493564 | Giardia lamblia 18S rRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.936 | 28,780 |
| 36304546 | Varicella zoster virus DNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 3032246 | Trichomonas vaginalis Ag [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.934 | 11,020 |
| 1616645 | Escherichia coli enteroaggregative DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 3029123 | Cryptosporidium parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 1,890 |
| 3040868 | Escherichia coli O157:H7 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 87,480 |
| 3032674 | Salmonella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 87,540 |
| 3966743 | Escherichia coli enteroinvasive DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 1091847 | Trichomonas vaginalis [Presence] in Specimen | LOINC | TRUE |  | 0.931 | 0 |
| 1761788 | Trichomonas vaginalis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.931 | 0 |
| 1469822 | Escherichia coli shiga-like toxin DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 21493362 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 69,640 |
| 1175208 | Trichomonas vaginalis DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 648704 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection | LOINC | FALSE |  | 0.926 | 0 |
| 21493558 | Escherichia coli enterotoxigenic eltA+estB genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.925 | 22,580 |
| 21493467 | Salmonella enterica+bongori DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.924 | 75,190 |
| 21492663 | Yersinia enterocolitica recN gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.922 | 54,340 |
| 21492661 | Salmonella sp rpoD gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.921 | 3,320 |
| 649062 | Plesiomonas shigelloides and aeromonas sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.920 | 0 |
| 3000384 | Varicella zoster virus DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.919 | 1,190 |
| 3005197 | Varicella zoster virus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.918 | 2,340 |
| 40764129 | Campylobacter jejuni DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 1,550 |
| 3045342 | Trichomonas vaginalis rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 1,468,660 |
| 1469742 | Trichomonas vaginalis DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 36204312 | Varicella zoster virus DNA [Presence] in Amniotic fluid by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 1091690 | Plesiomonas shigelloides DNA [Presence] in Specimen | LOINC | TRUE |  | 0.915 | 0 |
| 1761458 | Varicella zoster virus DNA [Log #/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.914 | 0 |
| 36305298 | Varicella zoster virus DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 3052840 | Varicella zoster virus DNA [#/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.914 | 4,880 |
| 36305591 | Cryptosporidium sp DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 21493472 | Escherichia coli O157 DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.912 | 39,620 |
| 21493559 | Salmonella sp invA+fliC genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 1616599 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3012202 | Varicella zoster virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 16,430 |
| 21493565 | Campylobacter coli+jejuni+lari 16S rRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 21492660 | Campylobacter coli+jejuni+lari fusA gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.910 | 3,520 |
| 36203320 | Influenza virus A and B and Respiratory syncytial virus RNA panel - Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 13,580 |
| 3004998 | Trichomonas vaginalis Ag [Presence] in Genital specimen by Immunoassay | LOINC | TRUE |  | 0.909 | 2,270 |
| 21493883 | Salmonella sp spaO gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.908 | 53,660 |
| 1091403 | Cryptosporidium sp DNA [Presence] in Stool | LOINC | TRUE |  | 0.904 | 0 |
| 36303825 | Escherichia coli eaeA gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 21492842 | Escherichia coli enteropathogenic eae gene [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.903 | 72,300 |
| 1617136 | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.902 | 0 |
| 40764131 | Salmonella enterica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 48,390 |
| 1092427 | Trichomonas vaginalis DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 3034322 | Cryptosporidium hominis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 36303809 | Escherichia coli enterotoxigenic heat-labile toxin DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 1091209 | Haemophilus influenzae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 3039777 | Haemophilus influenzae B DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 1092029 | Giardia lamblia DNA [Presence] in Stool | LOINC | TRUE |  | 0.897 | 0 |
| 706169 | SARS-CoV-2 (COVID-19) RNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 224,890 |
| 37020653 | Trichomonas vaginalis DNA [Presence] in Vaginal fluid by Probe | LOINC | TRUE |  | 0.895 | 0 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 40764130 | Listeria monocytogenes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 17,860 |
| 21493474 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.894 | 69,620 |
| 1616586 | Haemophilus influenzae DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 37019786 | Giardia sp DNA [Presence] in Duodenal fluid by NAA with probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 21492845 | Escherichia coli enterotoxigenic ltA+st1a+st1b genes [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.892 | 69,620 |
| 1988894 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 3007473 | Trichomonas vaginalis Ag [Presence] in Genital specimen by Immunofluorescence | LOINC | TRUE |  | 0.891 | 0 |
| 36661375 | Influenza virus A and B and SARS-CoV-2 (COVID-19) identified in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 36305353 | Listeria monocytogenes DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 1091454 | Yersinia pseudotuberculosis complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 1091287 | Listeria sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 1469787 | Haemophilus influenzae DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 36033643 | Influenza virus A and B and SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.885 | 0 |
| 1091501 | Haemophilus influenzae DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 36032352 | SARS-CoV-2 (COVID-19) and SARS-related CoV RNA panel - Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 3966738 | Aeromonas hydrophila DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 1988730 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 3966221 | Escherichia coli enterotoxigenic DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 40766154 | Escherichia coli eaeA gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 3050126 | Yersinia sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 87,540 |
| 3031357 | Vibrio parahaemolyticus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 3043572 | Escherichia coli O157:H7 DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.878 | 3,220 |
| 3965696 | Yersinia enterocolitica DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 3028897 | Trichomonas sp [Presence] in Urine by Light microscopy | LOINC | TRUE |  | 0.875 | 2,941,920 |
| 3046567 | Escherichia coli O157:H7 Ag [Presence] in Stool | LOINC | TRUE |  | 0.872 | 0 |
| 37020933 | Listeria monocytogenes DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.871 | 2,190 |
| 21493352 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.870 | 14,420 |
| 36305146 | Escherichia coli enterotoxigenic gene panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.870 | 0 |
| 1988899 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.870 | 0 |
| 42868763 | Blastocystis hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.866 | 0 |
| 3044398 | Haemophilus influenzae B Ag [Presence] in Serum | LOINC | TRUE |  | 0.863 | 4,010 |
| 649150 | Giardia sp [Presence] in Stool by Light microscopy | LOINC | FALSE |  | 0.856 | 0 |
| 21493351 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.856 | 14,420 |
| 40764162 | Pseudomonas aeruginosa DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.856 | 17,060 |
| 3025226 | Haemophilus influenzae A Ag [Presence] in Specimen | LOINC | TRUE |  | 0.853 | 29,760 |
| 37020440 | Trichomonas vaginalis [Presence] in Genital specimen by Light microscopy | LOINC | TRUE |  | 0.853 | 0 |
| 21493694 | Trichomonas sp [Presence] in Semen by Light microscopy | LOINC | TRUE |  | 0.852 | 0 |
| 1989596 | Streptococcus pyogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.850 | 0 |
| 3024576 | Haemophilus influenzae B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.849 | 2,150 |
| 21493353 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.849 | 14,420 |
| 1176102 | Trichomonas vaginalis [Presence] in Vaginal fluid by Light microscopy | LOINC | TRUE |  | 0.848 | 0 |
| 3039249 | Haemophilus influenzae Ag [Presence] in Urine | LOINC | TRUE |  | 0.848 | 0 |
| 646199 | Trichomonas vaginalis Ag [Measurement] in Genital specimen | LOINC | FALSE |  | 0.846 | 0 |
| 3025178 | Haemophilus influenzae E Ag [Presence] in Specimen | LOINC | TRUE |  | 0.846 | 0 |
| 3047204 | Trichomonas vaginalis [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.845 | 81,010 |
| 36031949 | Influenza virus A and B and SARS-CoV+SARS-CoV-2 (COVID-19) Ag panel - Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.844 | 0 |
| 3031088 | Haemophilus influenzae B Ag [Presence] in Body fluid | LOINC | TRUE |  | 0.843 | 0 |
| 3002253 | Trichomonas vaginalis [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.841 | 3,991,070 |
| 46235279 | Trichomonas vaginalis [Presence] in Specimen by Gram stain | LOINC | TRUE |  | 0.841 | 0 |
| 42529410 | Plesiomonas shigelloides [Presence] in Stool by Culture | LOINC | TRUE |  | 0.841 | 0 |
| 3002727 | Haemophilus influenzae B Ag [Presence] in Urine | LOINC | TRUE |  | 0.841 | 0 |
| 3009848 | Haemophilus influenzae A Ag [Presence] in Urine | LOINC | TRUE |  | 0.840 | 0 |
| 3014506 | Trichomonas vaginalis [Presence] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.837 | 5,610 |
| 3026840 | Haemophilus influenzae F Ag [Presence] in Specimen | LOINC | TRUE |  | 0.837 | 0 |
| 3006574 | Escherichia coli verotoxin 1 [Presence] in Stool | LOINC | TRUE |  | 0.836 | 0 |
| 1091271 | Trichomonas vaginalis rRNA [Presence] in Specimen | LOINC | TRUE |  | 0.835 | 0 |
| 3025564 | Escherichia coli verotoxin 2 [Presence] in Stool | LOINC | TRUE |  | 0.828 | 0 |
| 1175326 | Trichomonas vaginalis [Presence] in Cervix by Light microscopy | LOINC | TRUE |  | 0.828 | 0 |
| 3037523 | Haemophilus influenzae Ag [Presence] in Cerebral spinal fluid | LOINC | TRUE |  | 0.827 | 5,280 |
| 43055242 | Trichomonas vaginalis [Presence] in Prostatic fluid by Light microscopy | LOINC | TRUE |  | 0.817 | 0 |
| 42529409 | Escherichia coli O157 [Presence] in Stool by Culture | LOINC | TRUE |  | 0.815 | 0 |
| 3041798 | Escherichia coli shiga-like toxin 1 [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.806 | 18,200 |
| 1091794 | Escherichia coli Stx1 and Stx2 toxin stx1+stx2 genes [Presence] in Stool | LOINC | TRUE |  | 0.804 | 0 |
| 3023207 | Escherichia coli O157:H7 [Presence] in Stool by Organism specific culture | LOINC | TRUE |  | 0.802 | 29,610 |
| 3040222 | Escherichia coli shiga-like toxin 2 [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.801 | 18,200 |
| 3038330 | Escherichia coli enteroinvasive [Presence] in Isolate | LOINC | TRUE |  | 0.799 | 6,570 |
| 3020489 | Escherichia coli shiga-like toxin [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.799 | 567,380 |
| 646531 | Influenza virus A and Influenza virus B and SARS coronavirus 2 and Respiratory syncytial virus Ag panel - Nose by Rapid immunoassay | LOINC | FALSE |  | 0.797 | 0 |
| 1259712 | Giardia lamblia trophozoites [Presence] in Stool by Microscopy | LOINC | TRUE |  | 0.795 | 0 |
| 3014908 | Yeast [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.785 | 0 |
| 3022184 | Cyclospora cayetanensis [Presence] in Specimen | LOINC | TRUE |  | 0.784 | 3,540 |
| 3051608 | Shigella sp [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.764 | 0 |
| 36203576 | Escherichia coli DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.763 | 9,250 |
| 3042736 | Bacteria [Presence] in Specimen | LOINC | TRUE |  | 0.762 | 0 |
| 37021285 | Candida sp and Gardnerella vaginalis and Trichomonas vaginalis DNA panel - Vaginal fluid by Probe | LOINC | TRUE |  | 0.761 | 0 |
| 1001636 | Escherichia coli DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.757 | 0 |
| 1176352 | Trichomonas vaginalis [Presence] in Vaginal fluid by Organism specific culture | LOINC | TRUE |  | 0.756 | 0 |
| 3047108 | Escherichia coli K1 Ag [Presence] in Serum | LOINC | TRUE |  | 0.752 | 0 |
| 3050675 | Wet mount panel - Vaginal fluid | LOINC | TRUE |  | 0.748 | 4,990 |
| 1469798 | Fungus identified in Vaginal fluid by Culture | LOINC | TRUE |  | 0.743 | 0 |
| 3035363 | Trichomonas vaginalis [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.741 | 61,170 |
| 1091817 | Yersinia enterocolitica DNA [Presence] in Specimen | LOINC | TRUE |  | 0.740 | 0 |
| 3032857 | Shigella dysenteriae Ag [Presence] in Isolate | LOINC | TRUE |  | 0.740 | 0 |
| 3047320 | Escherichia coli O157 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.739 | 0 |
| 3009949 | Aeromonas salmonicida [Presence] in Specimen | LOINC | TRUE |  | 0.737 | 0 |
| 1091428 | Vibrio cholerae DNA [Presence] in Specimen | LOINC | TRUE |  | 0.736 | 0 |
| 3012394 | Escherichia coli verotoxin [Presence] in Specimen | LOINC | TRUE |  | 0.735 | 0 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.734 | 15,520 |
| 37019758 | Vaginal pathogens panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.730 | 0 |
| 4045337 | Trichomonas culture | SNOMED | TRUE |  | 0.727 | 10,010 |
| 1761571 | Yeast and Candida sp identification panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.723 | 0 |
| 3046814 | Escherichia coli K1 Ag [Presence] in Urine | LOINC | TRUE |  | 0.722 | 0 |
| 3020915 | Virus identified in Vaginal fluid by Culture | LOINC | TRUE |  | 0.706 | 0 |
| 3051969 | Bacterial vaginosis and vaginitis rRNA panel - Vaginal fluid by Probe | LOINC | TRUE |  | 0.706 | 8,170 |
| 43055108 | Candida sp 6 panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.701 | 0 |
| 37019610 | Trichomonas vaginalis [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.701 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7744 | -trvaag |  |  | 774 | 696 | 100% | name | 100 |  |  | N[134];A[10] | POS 2%, NEG 92% | -Trichomonas vaginalis, antigeeni |  |  |  | Trichomonas vaginalis Ag [Presence] in Specimen |
| 7745 | -trvanho |  |  | 960 | 817 | 100% | name | 100 |  |  | N[225] | NEG 93% | -Trichomonas vaginalis, nukleiinihappo (kval) |  |  |  | Trichomonas vaginalis DNA [Presence] in Specimen by NAA with probe detection |
| 7746 | b-escherichiacoli |  |  | 380 | 312 | 100% | name | 100 |  |  | A[104] | POS 27%, NEG 71% |  |  | Blood |  | Escherichia coli [Presence] in Blood |
| 7747 | b-haemophilusinfluenzae |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Haemophilus influenzae [Presence] in Blood |
| 7748 | campylobacternukl.haponos.,osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection |
| 7749 | cryptosporidiumspp.nukl.haponos.osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection |
| 7750 | ehecnho |  |  | 8367 | 5896 | 100% | name | 100 |  |  | N[202];A[36] | POS <1%, NEG 99% |  | Escherichia coli, enterohemorrhaginen, nukleiinihappo (kval) |  |  | Escherichia coli enterohemorrhagic DNA [Presence] in Specimen by NAA with probe detection |
| 7751 | etecnho |  |  | 8400 | 5927 | 100% | name | 100 |  |  | N[243];A[15] | POS <1%, NEG 99% |  | Escherichia coli, enterotoksigeeninen, nukleiinihappo (kval) |  |  | Escherichia coli enterotoxigenic DNA [Presence] in Specimen by NAA with probe detection |
| 7752 | f-campylobacterspp.(jejuni&coli)nukl.haponos |  |  | 607 | 473 | 100% | name | 100 |  |  |  | NEG 96% |  |  | Feces |  | Campylobacter jejuni and Campylobacter coli DNA [Presence] in Stool by NAA with probe detection |
| 7753 | f-ehec |  |  | 134 | 126 | 100% | name | 100 |  | AF[0,0] | N[16] | NEG 43% | F -Escherichia coli, enterohemorrhaginen |  | Feces |  | Escherichia coli enterohemorrhagic [Presence] in Stool |
| 7754 | f-ehecnho |  |  | 4162 | 3255 | 100% | name | 100 |  |  | N[219];A[19] | POS <1%, NEG 98% | F -Escherichia coli, enterohemorrhaginen, nukleiinihappo (kval) |  | Feces |  | Escherichia coli enterohemorrhagic DNA [Presence] in Stool by NAA with probe detection |
| 7755 | f-escherichiacoli,enterohemorrhaginen,nukleiinihappo(kval) |  |  | 150 | 114 | 100% | name | 100 |  |  | N[7] | NEG 91% |  |  | Feces |  | Escherichia coli enterohemorrhagic DNA [Presence] in Stool by NAA with probe detection |
| 7756 | f-escherichiacoli,enterotoksigeeninen,nukleiinihappo(kval) |  |  | 148 | 114 | 100% | name | 100 |  |  | N[7] |  |  |  | Feces |  | Escherichia coli enterotoxigenic DNA [Presence] in Stool by NAA with probe detection |
| 7757 | f-etecnho |  |  | 4370 | 3399 | 100% | name | 100 |  |  | N[183];A[28] | POS <1%, NEG 97% | F -Escherichia coli, enterotoksigeeninen, nukleiinihappo (kval) |  | Feces |  | Escherichia coli enterotoxigenic DNA [Presence] in Stool by NAA with probe detection |
| 7758 | f-plesiomonasshigelloides,nukleiinihappo(kval) |  |  | 140 | 112 | 100% | name | 100 |  |  | N[8] |  |  |  | Feces |  | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection |
| 7759 | f-plesiomonasshigelloidesnukl.haponos. |  |  | 607 | 473 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Feces |  | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection |
| 7760 | f-plesnho |  |  | 3800 | 2908 | 100% | name | 100 |  |  | N[179];A[6] | NEG 98% | F -Plesiomonas shigelloides, nukleiinihappo (kval) |  | Feces |  | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection |
| 7761 | f-salmonellaspp.nukl.haponos |  |  | 607 | 473 | 100% | name | 100 |  |  |  | NEG 97% |  |  | Feces |  | Salmonella sp DNA [Presence] in Stool by NAA with probe detection |
| 7762 | f-tricna |  |  | 552 | 464 | 100% | name | 100 |  |  | N[256] | NEG 98% | F -Trichomonas, natiivivalmiste |  | Feces |  | Trichomonas sp [Presence] in Stool by Light microscopy |
| 7763 | f-yersiniaenterocoliticanukl.haponos. |  |  | 607 | 473 | 100% | name | 100 |  |  |  | NEG 96% |  |  | Feces |  | Yersinia enterocolitica DNA [Presence] in Stool by NAA with probe detection |
| 7764 | fl-trihina |  |  | 1691 | 1161 | 100% | name | 98.58 |  |  | N[998];A[37] |  | Fl-Trichomonas ja hiiva, natiivivalmiste |  | Vaginal discharge |  | Trichomonas vaginalis and Yeast panel - Vaginal fluid by Light microscopy |
| 7765 | fl-trihivi |  |  | 325 | 195 | 100% | name | 100 |  |  | N[293] |  | Fl-Trichomonas ja hiiva, viljely |  | Vaginal discharge |  | Trichomonas vaginalis and Yeast panel - Vaginal fluid by Culture |
| 7766 | giardialamblianukl.haponos.osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection |
| 7767 | haemophilusinfluenzae,nukleiinihappo(kval) |  |  | 534 | 467 | 100% | name | 100 |  |  | N[30];A[40] | NEG 90% |  |  |  |  | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection |
| 7768 | haemophilusinfluenzaenukleii |  |  | 516 | 416 | 100% | name | 100 |  |  |  | POS 11%, NEG 83% |  |  |  |  | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection |
| 7769 | haemophilusinfluenzaenukleiinihappo(kval) |  |  | 363 | 327 | 100% | name | 100 |  |  | N[44];A[17] | POS 9%, NEG 74% |  |  |  |  | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection |
| 7770 | haemophilusinfluezae,nukleiinihappo(kval),likvori |  |  | 102 | 95 | 100% | name | 100 |  |  |  | NEG 23% |  |  |  |  | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7771 | li-escherichiacolik1nukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Cerebrospinal fluid |  | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7772 | li-haemophilusinfluenzaenukl.haponos. |  |  | 162 | 137 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Cerebrospinal fluid |  | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7773 | li-l.monocytogenesnukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  | NEG 100% |  |  | Cerebrospinal fluid |  | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7774 | li-varicella-zosternukl.haponos. |  |  | 174 | 147 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Varicella zoster virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7775 | plesiomonasshigelloides |  |  | 1909 | 1542 | 100% | name | 100 |  |  | N[432] | NEG 99% |  |  |  |  | Plesiomonas shigelloides [Presence] in Specimen |
| 7776 | plesiomonasshigelloidesnukl.haponos.,osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection |
| 7777 | plesnho |  |  | 7819 | 5522 | 100% | name | 100 |  |  | N[248];A[6] | POS <1%, NEG 99% |  | Plesiomonas shigelloides, nukleiinihappo (kval) |  |  | Plesiomonas shigelloides DNA [Presence] in Specimen by NAA with probe detection |
| 7778 | salmonellaspp.nukl.haponos.osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Salmonella sp DNA [Presence] in Stool by NAA with probe detection |
| 7779 | sars-cov-2,influenssaa,bja |  |  | 231 | 209 | 100% | name | 100 |  |  |  |  |  |  |  |  | Influenza virus A and B and SARS-CoV-2 (COVID-19) panel - Specimen |
| 7780 | sars-cov-2,influenssaa,bjarsv,nukleiinihappo(kval) |  |  | 1517 | 1143 | 100% | name | 100 |  |  |  | NEG 16% |  |  |  |  | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection |
| 7781 | sars-cov-2influenssaa,bjarsvnukleiinihappo(kval) |  |  | 819 | 641 | 100% | name | 100 |  |  |  | NEG 10% |  |  |  |  | Influenza virus A and B and SARS-CoV-2 (COVID-19) and Respiratory syncytial virus RNA panel - Specimen by NAA with probe detection |
| 7782 | shigellanukl.haponos.,osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Shigella sp DNA [Presence] in Stool by NAA with probe detection |
| 7783 | trichomonasvaginalis,nukleiinihappo(kval) |  |  | 127 | 109 | 100% | name | 100 |  |  | N[19] | NEG 91% |  |  |  |  | Trichomonas vaginalis DNA [Presence] in Specimen by NAA with probe detection |
| 7784 | yersinia(lajitenterocolitica,pseudotuberculosis,pestis)nho,ulosteesta |  |  | 607 | 495 | 100% | name | 100 |  |  | A[12] | NEG 98% |  |  |  |  | Yersinia sp DNA [Presence] in Stool by NAA with probe detection |
| 7785 | yersiniaenterocoliticanukl.haponos.osatutk8905 |  |  | 128 | 84 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Yersinia enterocolitica DNA [Presence] in Stool by NAA with probe detection |

