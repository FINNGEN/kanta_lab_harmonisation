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
Here is group 213.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 706170 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 4,132,310 |
| 649402 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.962 | 0 |
| 723474 | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.961 | 820,670 |
| 723475 | SARS-CoV-2 (COVID-19) IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.959 | 137,630 |
| 723479 | SARS-CoV-2 (COVID-19) IgG+IgM Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.944 | 44,210 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 16,821,960 |
| 723473 | SARS-CoV-2 (COVID-19) IgA Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.935 | 28,850 |
| 1988202 | SARS-CoV-2 (COVID-19) S protein IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.934 | 0 |
| 3031852 | SARS coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 109,410 |
| 648299 | SARS-CoV-2 (COVID-19) IgA Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.933 | 0 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.931 | 0 |
| 36032419 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Immunoassay | LOINC | TRUE |  | 0.929 | 17,080 |
| 1091424 | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Specimen | LOINC | TRUE |  | 0.929 | 0 |
| 586526 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.926 | 134,970 |
| 36033641 | SARS-CoV-2 (COVID-19) Ag [Presence] in Upper respiratory specimen by Rapid immunoassay | LOINC | TRUE |  | 0.924 | 2,410 |
| 723477 | SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.922 | 3,649,880 |
| 706180 | SARS-CoV-2 (COVID-19) IgM Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.920 | 0 |
| 706175 | SARS-CoV-2 (COVID-19) N gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 10,470 |
| 706173 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.916 | 127,870 |
| 723472 | SARS-related coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 706181 | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.914 | 39,930 |
| 586515 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.910 | 132,670 |
| 757686 | SARS-CoV-2 (COVID-19) IgA+IgM [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.908 | 0 |
| 1988397 | SARS-CoV-2 (COVID-19) N protein IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.903 | 0 |
| 1091110 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen | LOINC | TRUE |  | 0.903 | 0 |
| 645263 | SARS-CoV-2 (COVID-19) IgM Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.903 | 0 |
| 586521 | SARS-CoV-2 (COVID-19) IgA Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.902 | 0 |
| 648157 | SARS-CoV-2 (COVID-19) IgG Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.899 | 0 |
| 36661372 | SARS-CoV-2 (COVID-19) IgA Ab [Titer] in Serum or Plasma by Immunofluorescence | LOINC | TRUE | 1 | 0.899 | 0 |
| 757685 | SARS-CoV+SARS-CoV-2 (COVID-19) Ag [Presence] in Respiratory system specimen by Rapid immunoassay | LOINC | TRUE |  | 0.899 | 52,460 |
| 723459 | SARS-CoV-2 (COVID-19) IgA Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.898 | 49,310 |
| 3033385 | SARS coronavirus [Presence] in Specimen | LOINC | TRUE |  | 0.895 | 15,930 |
| 586522 | SARS-CoV-2 (COVID-19) Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.889 | 231,380 |
| 706179 | SARS-CoV-2 (COVID-19) Ab panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.881 | 0 |
| 3031372 | SARS coronavirus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.880 | 0 |
| 706177 | SARS-CoV-2 (COVID-19) IgG Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.874 | 174,600 |
| 723480 | SARS-CoV-2 (COVID-19) Ab [Interpretation] in Serum or Plasma | LOINC | TRUE |  | 0.874 | 165,250 |
| 3033147 | SARS coronavirus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.870 | 0 |
| 36661369 | SARS-CoV-2 (COVID-19) Ab [Presence] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE |  | 0.865 | 0 |
| 1092298 | SARS-CoV-2 (COVID-19) IgG Ab [Units/volume] in Specimen | LOINC | TRUE | 10*3.[arb'U]/L | 0.863 | 0 |
| 1619029 | SARS-CoV-2 (COVID-19) S protein RBD neutralizing antibody [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.857 | 0 |
| 1259611 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen | LOINC | TRUE |  | 0.856 | 0 |
| 3034613 | SARS coronavirus IgM Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.856 | 0 |
| 706178 | SARS-CoV-2 (COVID-19) IgM Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.853 | 12,150 |
| 36031197 | SARS-CoV-2 (COVID-19) Ab [Presence] in DBS by Immunoassay | LOINC | TRUE |  | 0.844 | 0 |
| 723466 | SARS-CoV-2 (COVID-19) S gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.841 | 0 |
| 586516 | SARS-CoV-2 (COVID-19) [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.837 | 0 |
| 3965594 | SARS-CoV-2 Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.833 | 0 |
| 36033666 | SARS-CoV-2 (COVID-19) IgG Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.824 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9457 | -covid-19-koronavirustauti,antigeeni |  |  | 404 | 317 | 100% | name | 100 |  |  | N[68];A[8] | POS 2%, NEG 86% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen by Immunoassay |
| 9458 | -covid-19-koronavirustauti,antigeeni,vieritutkimus |  |  | 108 | 100 | 100% | name | 100 |  |  |  | NEG 94% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen by Rapid immunoassay |
| 9459 | -covid-19-koronavirustauti,nho(kval) |  |  | 1823 | 1074 | 100% | name | 100 |  |  |  | NEG 89% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 9460 | -covid-19-koronavirustauti,nho-pikatesti(kval) |  |  | 971 | 687 | 100% | name | 100 |  |  | N[11];A[214] | POS 22%, NEG 76% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 9461 | -covid-19-koronavirustauti,nukleiinihappo(kval) |  |  | 6315 | 3978 | 100% | name | 100 |  |  | N[150];A[848] | POS 13%, NEG 83% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 9462 | -covid-19-koronavirustauti,nukleiinihappo(kval). |  |  | 135 | 120 | 100% | name | 100 |  |  | N[13];A[17] | NEG 86% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 9463 | -cv19ag |  |  | 12376 | 8088 | 99% | name | 99.12 |  | AF[4,8.2] | N[104];A[459] | POS 5%, NEG 93% | COVID-19-koronavirustauti, antigeeni |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen by Immunoassay |
| 9464 | -cv19nho |  |  | 900997 | 282535 | 100% | name | 100 |  |  | N[99921];A[36618];AA[9];POS[2245];NEG[4005] | POS 14%, NEG 83% | -COVID-19-koronavirustauti, nukleiinihappo (kval) |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 9465 | -cv19nho-covid-19koronavirustauti,nukleiinihappo(kval) |  |  | 389 | 341 | 100% | name | 100 |  |  | N[389] |  |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 9466 | b-cv19ab-o |  |  | 325 | 321 | 100% | name | 100 |  |  |  |  |  |  | Blood | Qualitative test (also semi-quantitative) | SARS-CoV-2 (COVID-19) Ab [Presence] in Blood |
| 9467 | b-cv19abg |  |  | 231 | 227 | 100% | name | 100 |  |  |  | POS 7%, NEG 88% | B -COVID-19 -koronavirustauti, IgG-vasta-aineet |  | Blood |  | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Blood |
| 9468 | b-cv19abm |  |  | 232 | 228 | 100% | name | 100 |  |  |  | POS 7%, NEG 88% | B -COVID-19 -koronavirustauti, IgM-vasta-aineet |  | Blood |  | SARS-CoV-2 (COVID-19) IgM Ab [Presence] in Blood |
| 9469 | covid-19-koronavirustauti,antigeeni |  |  | 263 | 226 | 100% | name | 100 |  |  | A[6] | POS 2%, NEG 92% |  |  |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen by Immunoassay |
| 9470 | covid-19-koronavirustauti,nhovtm10,vieritutkimus |  |  | 401 | 382 | 100% | name | 100 |  |  | A[17] | NEG 88% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 9471 | covid-19-koronavirustauti,nuk |  |  | 367 | 322 | 100% | name | 100 |  |  |  | POS 9%, NEG 88% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 9472 | covid-19-koronavirustauti,nukleiinihappo |  |  | 1941 | 1470 | 100% | name | 100 |  |  | A[163] | NEG 49% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 9473 | covid-19-koronavirustauti,nukleiinihappo(kval) |  |  | 2530 | 1866 | 100% | name | 100 |  |  | N[109];A[94] | POS 5%, NEG 65% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 9474 | covid-19-koronavirustauti,nukleiinihappo,osatutkimus |  |  | 1271 | 786 | 100% | name | 100 |  |  | A[55] | POS 6%, NEG 64% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 9475 | covid-19-koronavirustauti,poistettukäytöstä1.11.2023 |  |  | 378 | 256 | 100% | name | 100 |  |  | A[18] | NEG 92% |  |  |  |  | SARS-CoV-2 (COVID-19) [Presence] in Specimen |
| 9476 | covid-19koronavirus,2019-ncov,pcr-tutkimus |  |  | 6668 | 4308 | 100% | name | 100 |  |  | N[1391];A[849] | POS 18%, NEG 81% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 9477 | cv19ag |  |  | 984 | 736 | 100% | name | 100 |  |  |  | POS 3%, NEG 96% |  | COVID-19-koronavirustauti, antigeeni |  |  | SARS-CoV-2 (COVID-19) Ag [Presence] in Specimen by Immunoassay |
| 9478 | cv19nho |  |  | 71407 | 36178 | 100% | name | 100 |  |  | N[52];A[2542] | POS 11%, NEG 87% |  | -COVID-19-koronavirustauti, nukleiinihappo (kval) |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 9479 | s-covid-19-koronavirustauti,iga-vasta-aineet |  |  | 2501 | 2213 | 100% | name | 100 |  |  |  | POS 4%, NEG <1% |  |  | Serum |  | SARS-CoV-2 (COVID-19) IgA Ab in Serum or Plasma |
| 9480 | s-covid-19-koronavirustauti,igg-vasta-aineet |  |  | 2515 | 2216 | 100% | name | 100 |  |  |  | POS 6%, NEG 91% |  |  | Serum |  | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Serum or Plasma |
| 9481 | s-covid-19-koronavirustauti,piikkiproteiinivasta-aineet | au/ml | au/ml | 106 | 86 | 91% | name+unit+values | 0 | [210, 720, 2897, 3722, 5074, 9114, 12220, 16780, 24820] | AF[,50] AM[,50] |  |  |  |  | Serum |  | SARS-CoV-2 (COVID-19) S protein Ab [Units/volume] in Serum or Plasma |
| 9482 | s-cv19ab |  |  | 3692 | 3280 | 99% | name | 100 |  |  | N[2828];A[13] | POS 3%, NEG 13% | S -COVID-19 -koronavirustauti, vasta-aineet |  | Serum |  | SARS-CoV-2 (COVID-19) Ab in Serum or Plasma |
| 9483 | s-cv19aba |  |  | 270 | 241 | 100% | name | 100 |  |  | N[231] |  | S -COVID-19 -koronavirustauti, IgA-vasta-aineet |  | Serum |  | SARS-CoV-2 (COVID-19) IgA Ab in Serum or Plasma |
| 9484 | s-cv19abg |  |  | 1278 | 1111 | 100% | name | 100 |  |  | N[311];A[34] | POS 38%, NEG 50% | S -COVID-19 -koronavirustauti, IgG-vasta-aineet |  | Serum |  | SARS-CoV-2 (COVID-19) IgG Ab [Presence] in Serum or Plasma |
| 9485 | s-cv19abm |  |  | 101 | 81 | 100% | name | 100 |  |  | N[20] | NEG 85% | S -COVID-19 -koronavirustauti, IgM- vasta-aineet |  | Serum |  | SARS-CoV-2 (COVID-19) IgM Ab [Presence] in Serum or Plasma |
| 9486 | s-cv19sab | au/ml | au/ml | 149 | 140 | 55% | name+unit+values | 0 | [1.4, 3.8, 73.4, 707.5, 1518, 3628, 5527, 12910, 21130] |  | H[107] |  | S -COVID-19-koronavirustauti, piikkiproteiini, vasta-aineet |  | Serum |  | SARS-CoV-2 (COVID-19) S protein Ab [Units/volume] in Serum or Plasma |
| 9487 | s-cv19sab |  |  | 106 | 102 | 39% | name | 100 |  |  |  | ABOVE 86%, BELOW 8% | S -COVID-19-koronavirustauti, piikkiproteiini, vasta-aineet |  | Serum |  | SARS-CoV-2 (COVID-19) S protein Ab [Units/volume] in Serum or Plasma |

