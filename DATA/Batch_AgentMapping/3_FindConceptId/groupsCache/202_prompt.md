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
Here is group 202.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3035162 | Adenovirus Ag [Presence] in Nasopharynx | LOINC | TRUE |  | 1.000 | 0 |
| 3003330 | Adenovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 0 |
| 3020393 | Adenovirus Ag [Presence] in Stool | LOINC | TRUE |  | 1.000 | 13,390 |
| 3009804 | Carcinoembryonic Ag [Mass/volume] in Pleural fluid | LOINC | TRUE | ug/L | 1.000 | 33,930 |
| 3003785 | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 2,311,620 |
| 1091714 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma | LOINC | TRUE |  | 1.000 | 0 |
| 40758310 | Human epididymis protein 4 [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 52,560 |
| 40763480 | Human metapneumovirus Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 7,830 |
| 3042194 | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 330,480 |
| 3002523 | Influenza virus A Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 48,790 |
| 3003551 | Influenza virus A Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 7,240 |
| 3000251 | Influenza virus B Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 24,580 |
| 3003740 | Influenza virus B Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 165,960 |
| 3046861 | Legionella sp Ag [Presence] in Urine | LOINC | TRUE |  | 1.000 | 125,130 |
| 3003479 | Legionella pneumophila Ag [Presence] in Urine | LOINC | TRUE |  | 1.000 | 44,050 |
| 3010464 | Parainfluenza virus 1 Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 113,860 |
| 3021578 | Parainfluenza virus 2 Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 113,860 |
| 3005880 | Parainfluenza virus 3 Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 113,860 |
| 3001684 | Respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 15,420 |
| 3021508 | Respiratory syncytial virus Ag [Presence] in Throat | LOINC | TRUE |  | 1.000 | 0 |
| 3008284 | Rotavirus Ag [Presence] in Stool | LOINC | TRUE |  | 1.000 | 42,410 |
| 3005411 | Squamous cell carcinoma Ag [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 1.000 | 62,000 |
| 3007246 | Varicella zoster virus Ag [Presence] in Specimen | LOINC | TRUE |  | 1.000 | 0 |
| 40770421 | Human metapneumovirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.988 | 0 |
| 3026601 | HIV 1 p24 Ag [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.986 | 46,850 |
| 3024891 | Influenza virus A+B Ag [Presence] in Specimen | LOINC | TRUE |  | 0.975 | 1,801,930 |
| 3036761 | Dengue virus Ag [Presence] in Serum | LOINC | TRUE |  | 0.975 | 0 |
| 647029 | Human metapneumovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.974 | 0 |
| 40770422 | Human metapneumovirus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 40760007 | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.967 | 6,811,540 |
| 3022193 | Influenza virus A+B Ag [Presence] in Throat | LOINC | TRUE |  | 0.965 | 0 |
| 40757371 | Influenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.965 | 0 |
| 3042525 | HIV 1 p24 Ag [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.963 | 0 |
| 3036072 | Legionella pneumophila 1 Ag [Presence] in Urine | LOINC | TRUE |  | 0.962 | 22,580 |
| 37020808 | Human metapneumovirus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 1091752 | Human metapneumovirus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 3011688 | Influenza virus B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.955 | 34,030 |
| 37020057 | Human metapneumovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 19,790 |
| 3003306 | Rotavirus Ag [Presence] in Stool by Agglutination | LOINC | TRUE |  | 0.952 | 0 |
| 3000425 | Parainfluenza virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.951 | 0 |
| 3019247 | Parainfluenza virus 1 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.951 | 1,100 |
| 3013704 | Influenza virus B Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.949 | 591,390 |
| 3043038 | Influenza virus B Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.948 | 0 |
| 3010845 | Influenza virus B Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.948 | 2,020 |
| 3009449 | Parainfluenza virus 3 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.947 | 0 |
| 3002623 | Legionella pneumophila Ag [Presence] in Urine by Latex agglutination | LOINC | TRUE |  | 0.947 | 0 |
| 36031680 | Human epididymis protein 4 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.947 | 0 |
| 3024400 | Influenza virus A Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.946 | 749,210 |
| 3027146 | Parainfluenza virus 1+2+3 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.946 | 0 |
| 1091652 | Human metapneumovirus RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 3024940 | Influenza virus B Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.945 | 12,680 |
| 3021006 | Varicella zoster virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.945 | 21,530 |
| 42529202 | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.945 | 516,400 |
| 3028459 | Influenza virus A Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.944 | 19,620 |
| 3021514 | Adenovirus Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.944 | 1,360 |
| 1176113 | Human metapneumovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 3021320 | Legionella pneumophila Ag [Presence] in Urine by Immunoassay | LOINC | TRUE |  | 0.943 | 87,590 |
| 3020426 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.942 | 59,180 |
| 3028162 | Influenza virus A Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.942 | 0 |
| 3026121 | Parainfluenza virus 2 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.941 | 0 |
| 3014762 | Squamous cell carcinoma Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.941 | 0 |
| 3026784 | Influenza virus A Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.940 | 14,930 |
| 3023609 | Respiratory syncytial virus Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.940 | 0 |
| 3010385 | Legionella sp Ag [Presence] in Specimen | LOINC | TRUE |  | 0.940 | 6,800 |
| 3023392 | Dengue virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 3003733 | Legionella pneumophila Ag [Presence] in Specimen | LOINC | TRUE |  | 0.939 | 0 |
| 46236734 | Human metapneumovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.938 | 44,490 |
| 3009488 | Squamous cell carcinoma Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.938 | 0 |
| 3038258 | Carcinoembryonic Ag [Mass/volume] in Pericardial fluid | LOINC | TRUE | ug/L | 0.936 | 0 |
| 3005444 | Respiratory syncytial virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.936 | 459,470 |
| 3022655 | HIV 1 p24 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.936 | 0 |
| 3014352 | Rotavirus Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.936 | 29,700 |
| 3011647 | Adenovirus Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.936 | 0 |
| 3019907 | Respiratory syncytial virus Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.935 | 0 |
| 3042038 | Carcinoembryonic Ag [Mass/volume] in Peritoneal fluid | LOINC | TRUE | ug/L | 0.934 | 6,280 |
| 3039848 | Human metapneumovirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.934 | 5,330 |
| 3033152 | Legionella pneumophila 1 Ag [Presence] in Urine by Immunoassay | LOINC | TRUE |  | 0.933 | 16,770 |
| 3013735 | Carcinoembryonic Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.933 | 88,120 |
| 3012107 | Adenovirus Ag [Presence] in Stool by Immunofluorescence | LOINC | TRUE |  | 0.933 | 0 |
| 3043975 | Human coronavirus OC43 Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.933 | 0 |
| 3001533 | Legionella pneumophila Ag [Presence] in Urine by Immunofluorescence | LOINC | TRUE |  | 0.932 | 0 |
| 3047276 | Influenza virus A Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.931 | 0 |
| 3007679 | HIV 1 Ag [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.931 | 0 |
| 21491012 | Adenovirus Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.930 | 0 |
| 3045831 | Influenza virus B Ag [Presence] in Nasopharynx | LOINC | TRUE |  | 0.929 | 572,120 |
| 3011325 | HIV 1+2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.928 | 6,461,530 |
| 648118 | Squamous cell carcinoma Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.927 | 0 |
| 3026979 | Carcinoembryonic Ag [Moles/volume] in Pleural fluid | LOINC | TRUE | umol/L | 0.927 | 0 |
| 3047101 | Adenovirus Ab [Presence] in Specimen | LOINC | TRUE |  | 0.927 | 4,190 |
| 43054917 | Rotavirus Ag [Presence] in Stool by Rapid immunoassay | LOINC | TRUE |  | 0.927 | 0 |
| 3023210 | Influenza virus A+B+C Ag [Presence] in Throat | LOINC | TRUE |  | 0.925 | 0 |
| 3010064 | Influenza virus A+B Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.925 | 18,110 |
| 1091408 | Human coronavirus OC43 RNA [Presence] in Specimen | LOINC | TRUE |  | 0.925 | 0 |
| 3012646 | Influenza virus A+B Ag [Presence] in Specimen by Immunoassay | LOINC | TRUE |  | 0.925 | 3,750 |
| 3023444 | Influenza virus A+B+C Ag [Presence] in Specimen | LOINC | TRUE |  | 0.924 | 0 |
| 3044141 | Influenza virus A Ag [Presence] in Nasopharynx | LOINC | TRUE |  | 0.924 | 403,980 |
| 3044357 | Adenovirus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.924 | 0 |
| 3002930 | Dengue virus Ag [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.923 | 0 |
| 3026753 | Influenza virus A+B Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.923 | 0 |
| 3036587 | Legionella pneumophila Ag [Presence] in Sputum | LOINC | TRUE |  | 0.922 | 0 |
| 3016845 | Adenovirus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.921 | 325,780 |
| 3011852 | Influenza virus A+B Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.921 | 0 |
| 3051215 | Legionella sp Ag [Presence] in Urine by Immunofluorescence | LOINC | TRUE |  | 0.921 | 0 |
| 40763479 | Parainfluenza virus 4 Ag [Presence] in Specimen | LOINC | TRUE |  | 0.921 | 0 |
| 3043318 | Adenovirus Ag [Presence] in Nose | LOINC | TRUE |  | 0.921 | 0 |
| 3005534 | Adenovirus Ag [Presence] in Throat | LOINC | TRUE |  | 0.920 | 0 |
| 3031067 | HIV 1 p24 Ag [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.920 | 0 |
| 646633 | Respiratory syncytial virus Ag [Measurement] in Throat | LOINC | FALSE |  | 0.919 | 0 |
| 3035962 | HIV 1+2 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.918 | 1,444,800 |
| 36304958 | Adenovirus Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.918 | 0 |
| 3042756 | Influenza virus B Ag [Presence] in Bronchial specimen by Immunofluorescence | LOINC | TRUE |  | 0.918 | 0 |
| 3020161 | Adenovirus Ag [Presence] in Conjunctival specimen | LOINC | TRUE |  | 0.918 | 0 |
| 3033106 | HIV 1 p24 Ab [Presence] in Serum | LOINC | TRUE |  | 0.917 | 0 |
| 3046856 | Respiratory syncytial virus Ag [Presence] in Nose | LOINC | TRUE |  | 0.917 | 13,490 |
| 3045609 | Influenza virus A+B Ag [Presence] in Bronchial specimen | LOINC | TRUE |  | 0.916 | 0 |
| 3051094 | Squamous cell carcinoma Ag [Mass/volume] in Body fluid | LOINC | TRUE | ug/L | 0.916 | 0 |
| 3027665 | Carcinoembryonic Ag [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.915 | 0 |
| 3046663 | Adenovirus Ag [Presence] in Genital specimen | LOINC | TRUE |  | 0.915 | 0 |
| 3009274 | Carcinoembryonic Ag [Units/volume] in Pleural fluid | LOINC | TRUE | [iU]/L | 0.914 | 0 |
| 3009677 | Dengue virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.913 | 2,130 |
| 3045856 | Influenza virus B Ag [Presence] in Nose | LOINC | TRUE |  | 0.913 | 79,990 |
| 46236374 | Legionella pneumophila 1 Ag [Presence] in Urine by Rapid immunoassay | LOINC | TRUE |  | 0.912 | 16,320 |
| 40757372 | Influenza virus B Ag [Presence] in Isolate | LOINC | TRUE |  | 0.912 | 0 |
| 648393 | HIV 1+2 Ab+HIV1 p24 Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.912 | 0 |
| 3043891 | Influenza virus A Ag [Presence] in Nose | LOINC | TRUE |  | 0.911 | 55,960 |
| 36305893 | Parainfluenza virus 3 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.911 | 0 |
| 36304216 | Parainfluenza virus 1 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.910 | 0 |
| 3002031 | Adenovirus 40+41 Ag [Presence] in Stool | LOINC | TRUE |  | 0.910 | 75,500 |
| 3008348 | Varicella zoster virus Ag [Presence] in Skin | LOINC | TRUE |  | 0.910 | 0 |
| 645157 | Carcinoembryonic Ag [Measurement] in Pleural fluid | LOINC | FALSE |  | 0.909 | 0 |
| 1091372 | Adenovirus DNA [Presence] in Specimen | LOINC | TRUE |  | 0.909 | 0 |
| 3040890 | HIV 1 p24 Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.909 | 1,020 |
| 37021263 | Human metapneumovirus Ag [Presence] in Upper respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.908 | 0 |
| 1176062 | Dengue virus NS1 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.908 | 0 |
| 36304759 | Respiratory syncytial virus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.908 | 0 |
| 3013444 | Carcinoembryonic Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 0.907 | 37,600 |
| 1092044 | Influenza virus A RNA [Presence] in Specimen | LOINC | TRUE |  | 0.907 | 0 |
| 3009629 | Parainfluenza virus 1 Ag [Presence] in Throat | LOINC | TRUE |  | 0.906 | 0 |
| 3053246 | HIV 1+O+2 Ab [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.905 | 1,447,250 |
| 36304243 | Parainfluenza virus 2 Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.904 | 0 |
| 3002962 | Parainfluenza virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.903 | 1,360 |
| 3034979 | HIV 1+2 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.902 | 0 |
| 1616377 | Carcinoembryonic Ag [Mass/volume] in Aspirate | LOINC | TRUE | ug/L | 0.902 | 0 |
| 3040380 | Adenovirus+Rotavirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.901 | 0 |
| 3022602 | Parainfluenza virus 3 Ag [Presence] in Throat | LOINC | TRUE |  | 0.901 | 0 |
| 3020647 | HIV 1 p24 Ag [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.901 | 110,020 |
| 648260 | Influenza virus B Ag [Measurement] in Throat | LOINC | FALSE |  | 0.900 | 0 |
| 36303582 | Influenza virus B Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.899 | 0 |
| 3016196 | Parainfluenza virus 2 Ag [Presence] in Throat | LOINC | TRUE |  | 0.898 | 0 |
| 3004440 | Adenovirus Ag [Presence] in Urine | LOINC | TRUE |  | 0.898 | 0 |
| 37021514 | Human metapneumovirus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.898 | 0 |
| 40770412 | Parainfluenza virus 3 Ag [Presence] in Isolate by Immunofluorescence | LOINC | TRUE |  | 0.898 | 0 |
| 647668 | Carcinoembryonic Ag [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.897 | 0 |
| 648021 | Adenovirus Ag [Measurement] in Stool | LOINC | FALSE |  | 0.893 | 0 |
| 3013631 | Dengue virus IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.892 | 0 |
| 40770411 | Parainfluenza virus 2 Ag [Presence] in Isolate by Immunofluorescence | LOINC | TRUE |  | 0.890 | 0 |
| 3002361 | Dengue virus Ag [Presence] in Specimen by Immunofluorescence | LOINC | TRUE |  | 0.888 | 0 |
| 40762313 | Squamous cell carcinoma Ag [Mass/volume] in Pleural fluid | LOINC | TRUE | ug/L | 0.887 | 0 |
| 40761994 | HIV 1+2 Ab+HIV1 p24 Ag [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 1 | 0.887 | 62,810 |
| 3023729 | Carcinoembryonic Ag [Mass/volume] in Cerebral spinal fluid | LOINC | TRUE | ug/L | 0.887 | 0 |
| 3020782 | Varicella zoster virus Ag [Presence] in Skin by Immunofluorescence | LOINC | TRUE |  | 0.886 | 0 |
| 647182 | Rotavirus Ag [Presence] in Specimen by Immunoassay | LOINC | FALSE |  | 0.885 | 0 |
| 40771500 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Immunoassay | LOINC | TRUE |  | 0.885 | 1,320 |
| 3022717 | Dengue virus IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.884 | 0 |
| 3004655 | Varicella zoster virus Ab [Presence] in Serum | LOINC | TRUE |  | 0.882 | 131,930 |
| 40770414 | Varicella zoster virus Ag [Presence] in Isolate by Immunofluorescence | LOINC | TRUE |  | 0.881 | 0 |
| 3027721 | Dengue virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.881 | 0 |
| 3023403 | Dengue virus Ab [Presence] in Specimen | LOINC | TRUE |  | 0.881 | 0 |
| 43534059 | Respiratory syncytial virus Ag [Presence] in Nasopharynx by Rapid immunoassay | LOINC | TRUE |  | 0.881 | 1,340 |
| 3013744 | Bovine respiratory syncytial virus Ag [Presence] in Specimen | LOINC | TRUE |  | 0.880 | 0 |
| 648236 | Rotavirus Ag [Measurement] in Stool | LOINC | FALSE |  | 0.878 | 0 |
| 3044265 | Human coronavirus OC43 IgG Ab [Presence] in Serum | LOINC | TRUE |  | 0.877 | 0 |
| 36305650 | Human metapneumovirus Ag [Presence] in Nasopharynx by Immunofluorescence | LOINC | TRUE |  | 0.877 | 0 |
| 645828 | Adenovirus Ag [Measurement] in Nasopharynx | LOINC | FALSE |  | 0.876 | 0 |
| 36203347 | Carbapenem resistance blaOXA-48 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.875 | 11,260 |
| 3002261 | Adenovirus 40+41 Ag [Presence] in Stool by Immunoassay | LOINC | TRUE |  | 0.875 | 2,410 |
| 36204311 | Varicella zoster virus Ag [Presence] in Tissue by Immunofluorescence | LOINC | TRUE |  | 0.875 | 0 |
| 37020762 | Varicella zoster virus Ag [Presence] in Lower respiratory specimen by Immunofluorescence | LOINC | TRUE |  | 0.874 | 0 |
| 44786640 | Carbapenem resistance blaNDM gene [Presence] by Molecular method | LOINC | TRUE |  | 0.873 | 15,590 |
| 36203627 | Carbapenem resistance bla OXA-48-like gene [Presence] by Molecular method | LOINC | TRUE |  | 0.871 | 6,570 |
| 3046184 | Adenovirus Ag [Presence] in Nose by Immunofluorescence | LOINC | TRUE |  | 0.871 | 0 |
| 36203342 | Carbapenem resistance blaIMP gene [Presence] by Molecular method | LOINC | TRUE |  | 0.871 | 11,470 |
| 3000531 | Carcinoembryonic Ag [Mass/volume] in Semen | LOINC | TRUE | ug/L | 0.871 | 0 |
| 3033281 | Carbapenem resistance blaKPC gene [Presence] by Molecular method | LOINC | TRUE |  | 0.870 | 25,160 |
| 3038546 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.870 | 714,730 |
| 3008787 | Adenovirus Ag [Presence] in Throat by Immunofluorescence | LOINC | TRUE |  | 0.869 | 0 |
| 3028734 | HIV 1 p24 Ag [Presence] in Serum | LOINC | TRUE |  | 0.869 | 648,660 |
| 3015977 | Adenovirus Ag [Presence] in Throat by Immunoassay | LOINC | TRUE |  | 0.868 | 0 |
| 3025528 | Legionella longbeachae 1 Ab [Presence] in Serum | LOINC | TRUE |  | 0.866 | 0 |
| 645449 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.865 | 0 |
| 3024874 | Legionella longbeachae 2 Ab [Presence] in Serum | LOINC | TRUE |  | 0.865 | 0 |
| 3016065 | Varicella zoster virus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.865 | 6,460 |
| 648025 | Respiratory syncytial virus Ag [Presence] in Nose by Rapid immunoassay | LOINC | FALSE |  | 0.864 | 0 |
| 3027791 | Respiratory syncytial virus Ag [Presence] in Nose by Immunofluorescence | LOINC | TRUE |  | 0.864 | 1,040 |
| 36305885 | Varicella zoster virus Ag [Presence] in Cerebral spinal fluid by Immunofluorescence | LOINC | TRUE |  | 0.863 | 0 |
| 40762316 | Squamous cell carcinoma Ag [Mass/volume] in Peritoneal fluid | LOINC | TRUE | ug/L | 0.862 | 0 |
| 36203345 | Carbapenem resistance blaVIM gene [Presence] by Molecular method | LOINC | TRUE |  | 0.859 | 18,810 |
| 1092046 | Carbapenem resistance bla OXA-48-like gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.857 | 0 |
| 3010021 | HIV 1 Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.855 | 0 |
| 3015080 | Rotavirus [Presence] in Stool by Electron microscopy | LOINC | TRUE |  | 0.853 | 0 |
| 36203626 | Carbapenem resistance blaOXA-24-like gene [Presence] by Molecular method | LOINC | TRUE |  | 0.853 | 0 |
| 3009134 | Squamous cell carcinoma Ag [Units/volume] in Pleural fluid | LOINC | TRUE | [arb'U]/L | 0.853 | 0 |
| 1617373 | Carbapenem resistance blaOXA-143 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.852 | 0 |
| 3041500 | Human coronavirus OC43 IgG Ab [Presence] in Serum by Immunoassay | LOINC | TRUE |  | 0.852 | 0 |
| 1092085 | Bacterial Carbapenem resistance blaNDM-19 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.851 | 0 |
| 36203628 | Carbapenem resistance blaOXA-58-like gene [Presence] by Molecular method | LOINC | TRUE |  | 0.850 | 0 |
| 1092002 | Bacterial Carbapenem resistance blaKPC-3 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.850 | 0 |
| 1092017 | Rotavirus A RNA [Presence] in Specimen | LOINC | TRUE |  | 0.850 | 0 |
| 1092299 | Bacterial Carbapenem resistance blaKPC-2 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.850 | 0 |
| 3037818 | Astrovirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.850 | 2,560 |
| 36204214 | Carbapenem resistance blaOXA-51-like gene [Presence] by Molecular method | LOINC | TRUE |  | 0.850 | 0 |
| 1092149 | Bacterial Carbapenem resistance blaKPC-18 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.849 | 0 |
| 36203643 | Carbapenem resistance blaOXA gene [Presence] by Molecular method | LOINC | TRUE |  | 0.849 | 0 |
| 1091973 | Bacterial Carbapenem resistance blaNDM-9 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.848 | 0 |
| 1092410 | Bacterial Carbapenem resistance blaNDM-1 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.848 | 0 |
| 1091292 | Bacterial Carbapenem resistance blaNDM-4 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.847 | 0 |
| 3037758 | Squamous cell carcinoma Ag [Moles/volume] in Pleural fluid | LOINC | TRUE | umol/L | 0.847 | 0 |
| 1091818 | Bacterial Carbapenem resistance blaNDM-5 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.847 | 0 |
| 1092203 | Bacterial Carbapenem resistance blaVIM-1 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.847 | 0 |
| 1091865 | Bacterial Carbapenem resistance blaNDM-7 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.846 | 0 |
| 36203625 | Carbapenem resistance blaOXA-23-like gene [Presence] by Molecular method | LOINC | TRUE |  | 0.844 | 0 |
| 1091364 | Bacterial Carbapenem resistance blaOXA 181 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.844 | 0 |
| 36031900 | Carbapenem resistance blaIMP+blaVIM genes [Presence] by Molecular method | LOINC | TRUE |  | 0.843 | 0 |
| 36304464 | Human coronavirus OC43 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.842 | 343,340 |
| 1092421 | Human coronavirus OC43 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.842 | 0 |
| 1092384 | Carbapenem resistance blaVIM gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.841 | 0 |
| 646316 | Squamous cell carcinoma Ag [Measurement] in Pleural fluid | LOINC | FALSE |  | 0.841 | 0 |
| 3021349 | Rotavirus IgM Ab [Presence] in Serum | LOINC | TRUE |  | 0.839 | 0 |
| 1092184 | Bacterial Carbapenem resistance blaVIM-4 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.839 | 0 |
| 1091732 | Bacterial Carbapenem resistance blaVIM-2 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.837 | 0 |
| 3966673 | Human coronavirus OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.834 | 0 |
| 36660364 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.833 | 3,100 |
| 3052592 | Norovirus Ag [Presence] in Stool | LOINC | TRUE |  | 0.832 | 7,250 |
| 42868508 | Klebsiella oxytoca DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.831 | 17,460 |
| 3966624 | Bacterial carbapenem resistance blaIMI gene [Presence] by Molecular method | LOINC | TRUE |  | 0.828 | 0 |
| 1092362 | Bacterial beta-lactam resistance blaKPC gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.826 | 0 |
| 1002284 | Klebsiella pneumoniae DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.816 | 3,840 |
| 1091953 | Bacterial beta-lactam resistance blaIMP gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.810 | 0 |
| 3965284 | Bacterial carbapenem resistance blaIMI+blaNMC genes [Presence] by Molecular method | LOINC | TRUE |  | 0.809 | 0 |
| 36204423 | Klebsiella pneumoniae DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.806 | 8,060 |
| 1091129 | Bacterial beta-lactam resistance blaNDM gene [Cycle Threshold #] in Positive blood culture by NAA with probe detection | LOINC | TRUE | 1 | 0.805 | 0 |
| 3965420 | Bacterial carbapenem resistance blaSIM gene [Presence] by Molecular method | LOINC | TRUE |  | 0.801 | 0 |
| 36203668 | Carbapenem resistance blaGIM gene [Presence] by Molecular method | LOINC | TRUE |  | 0.801 | 0 |
| 40764160 | Klebsiella pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.798 | 17,210 |
| 1001702 | Klebsiella oxytoca DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.796 | 2,500 |
| 42868513 | Candida parapsilosis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.792 | 19,020 |
| 1091900 | Bacterial Carbapenem resistance blaGIM-1 gene [Presence] by Molecular method | LOINC | TRUE |  | 0.792 | 0 |
| 645125 | PCNA extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | FALSE |  | 0.790 | 0 |
| 3008944 | Bovine diarrhea virus Ag [Presence] in Stool | LOINC | TRUE |  | 0.786 | 0 |
| 3041250 | Core respiratory allergens panel - Serum | LOINC | TRUE |  | 0.779 | 0 |
| 3050153 | Food allergen panel - Serum | LOINC | TRUE |  | 0.774 | 31,430 |
| 40766216 | Nut allergen panel - Serum | LOINC | TRUE |  | 0.771 | 0 |
| 36031523 | Indoor respiratory allergen IgE panel - Serum | LOINC | TRUE |  | 0.769 | 0 |
| 3006336 | Allergens tested for in Serum | LOINC | TRUE |  | 0.757 | 10,400 |
| 3021587 | Nuclear Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[iU]/L | 0.749 | 471,230 |
| 4191853 | Allergy screening test | SNOMED | TRUE |  | 0.748 | 20,870 |
| 3050426 | Respiratory allergen panel, US - Southern Florida - Serum | LOINC | TRUE |  | 0.746 | 0 |
| 3049219 | Respiratory allergen panel, US - Central Florida - Serum | LOINC | TRUE |  | 0.743 | 0 |
| 4091130 | Test for allergens | SNOMED | TRUE |  | 0.739 | 34,900 |
| 3017517 | Pancreatic oncofetal Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.739 | 0 |
| 3048273 | Respiratory allergen panel, US - Arid southwest - Serum | LOINC | TRUE |  | 0.738 | 0 |
| 3966100 | ESR1 gene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.735 | 0 |
| 40766172 | Tissue polypeptide Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.734 | 0 |
| 645806 | PCNA extractable nuclear Ab [Measurement] in Serum | LOINC | FALSE |  | 0.732 | 0 |
| 3023535 | Tissue polypeptide specific Ag [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.732 | 8,790 |
| 3018489 | Nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | 10*3.[iU]/L | 0.725 | 82,660 |
| 36660701 | Reaction wheal [Diameter] --1 day post dose control intradermal | LOINC | TRUE | mm | 0.725 | 0 |
| 3000099 | Nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.725 | 148,110 |
| 3001090 | Cancer Ag 549 [Units/volume] in Serum or Plasma | LOINC | TRUE | [arb'U]/L | 0.725 | 0 |
| 36305950 | p53 Ab [Units/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.724 | 0 |
| 3049172 | Sequence variation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.722 | 0 |
| 36660603 | Reaction wheal [Diameter] --2 day post dose control intradermal | LOINC | TRUE | mm | 0.718 | 0 |
| 3019481 | Coccidioides reaction wheal [Diameter] | LOINC | TRUE | mm | 0.714 | 0 |
| 36660157 | Sarcoma targeted gene fusion transcript analysis in Tissue by Sequencing | LOINC | TRUE |  | 0.713 | 0 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.709 | 0 |
| 3027923 | C peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.706 | 25,620 |
| 724549 | Targeted genomic sequence analysis panel, solid organ neoplasm, DNA (523 genes) and RNA (55 genes) by next-generation sequencing, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, microsatellite instability, and... | CPT4 | TRUE |  | 0.706 | 0 |
| 3029400 | C peptide [Moles/volume] in Serum or Plasma --4th specimen | LOINC | TRUE | nmol/L | 0.704 | 0 |
| 3007675 | Apolipoprotein E [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.702 | 0 |
| 40758355 | Pancreatic polypeptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.702 | 0 |
| 3038284 | Candida albicans reaction wheal [Diameter] --1 day post Candida albicans intradermal | LOINC | TRUE | mm | 0.699 | 0 |
| 3965879 | Gastrointestinal stromal tumor multigene mutation panel - Tissue by Molecular genetics method | LOINC | TRUE |  | 0.697 | 0 |
| 3020806 | Estrogen binding protein [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.695 | 0 |
| 40758664 | ePHEDrine [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.693 | 0 |
| 43055059 | 4-Hydroxyphenylpyruvate [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.691 | 0 |
| 1389540 | Targeted genomic sequence analysis panel, solid organ neoplasm, cell-free circulating DNA analysis of 55-74 genes, interrogation for sequence variants, gene copy number amplifications, and gene rearrangements | CPT4 | TRUE |  | 0.690 | 11,470 |
| 3032660 | Eicosapentaenoate (C20:5w3) [Moles/volume] in Serum or Plasma | LOINC | TRUE | umol/L | 0.690 | 4,070 |
| 3040040 | HTT gene mutation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.688 | 0 |
| 927002 | Targeted genomic sequence analysis, solid organ neoplasm, DNA analysis of 324 genes, interrogation for sequence variants, gene copy number amplifications, gene rearrangements, microsatellite instability and tumor mutational burden | CPT4 | TRUE |  | 0.688 | 68,640 |
| 3024770 | Candida albicans reaction wheal [Diameter] --1 day post 50 ug Candida albicans intradermal | LOINC | TRUE | mm | 0.687 | 4,400 |
| 3044233 | Trichophyton reaction wheal [Diameter] --1 day post dose trichophyton intradermal | LOINC | TRUE | mm | 0.686 | 0 |
| 3043630 | Candida albicans reaction wheal [Diameter] --2 days post Candida albicans intradermal | LOINC | TRUE | mm | 0.685 | 0 |
| 3024868 | Candida albicans reaction wheal [Diameter] --2 days post 0.1 mL Candida albicans intradermal | LOINC | TRUE | mm | 0.685 | 0 |
| 3013543 | Candida albicans reaction wheal [Diameter] --2 days post 50 ug Candida albicans intradermal | LOINC | TRUE | mm | 0.681 | 0 |
| 3025997 | Coccidioides reaction wheal [Diameter] --2 days post 0.1 mL coccidioidin intradermal | LOINC | TRUE | mm | 0.680 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 8899 | -adenag |  |  | 1990 | 1678 | 100% | name | 100 |  |  | N[66] | POS 1%, NEG 93% | -Adenovirus, antigeeni |  |  |  | Adenovirus Ag [Presence] in Specimen |
| 8900 | -infaag |  |  | 12118 | 10799 | 100% | name | 100 |  |  | N[58];A[219] | POS 16%, NEG 82% | -Influenssa A -virus, antigeeni |  |  |  | Influenza virus A Ag [Presence] in Specimen |
| 8901 | -infabag |  |  | 16150 | 14119 | 100% | name | 100 |  |  | N[200];A[14] | POS <1%, NEG 3% | -Influenssa A ja B -virus, antigeeni |  |  |  | Influenza virus A and B Ag [Presence] in Specimen |
| 8902 | -infbag |  |  | 12106 | 10792 | 100% | name | 100 |  |  | N[64];A[14] | POS 5%, NEG 93% | -Influenssa B -virus, antigeeni |  |  |  | Influenza virus B Ag [Presence] in Specimen |
| 8903 | -pin1ag |  |  | 1185 | 1031 | 100% | name | 100 |  |  |  | NEG 92% | -Parainfluenssa 1 -virus, antigeeni |  |  |  | Parainfluenza virus 1 Ag [Presence] in Specimen |
| 8904 | -pin2ag |  |  | 1186 | 1033 | 100% | name | 100 |  |  |  | NEG 92% | -Parainfluenssa 2 -virus, antigeeni |  |  |  | Parainfluenza virus 2 Ag [Presence] in Specimen |
| 8905 | -pin3ag |  |  | 1186 | 1032 | 100% | name | 100 |  |  | A[6] | POS <1%, NEG 92% | -Parainfluenssa 3 -virus, antigeeni |  |  |  | Parainfluenza virus 3 Ag [Presence] in Specimen |
| 8906 | -rsvag |  |  | 2706 | 2373 | 100% | name | 100 |  |  | N[56];A[10] | POS 2%, NEG 93% | -RS virus, antigeeni |  |  |  | Respiratory syncytial virus Ag [Presence] in Specimen |
| 8907 | -vzvag |  |  | 1423 | 947 | 100% | name | 100 |  |  | N[11];A[50] | POS 8%, NEG 84% | -Vesirokkovirus, antigeeni |  |  |  | Varicella zoster virus Ag [Presence] in Specimen |
| 8908 | adenovirus,antigeeni |  |  | 265 | 229 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Adenovirus Ag [Presence] in Specimen |
| 8909 | b-imp,karbapenemaasigeeni |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Carbapenemase blaIMP gene [Presence] in Blood by NAA with probe detection |
| 8910 | b-kpc,karbapenemaasigeeni |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Carbapenemase blaKPC gene [Presence] in Blood by NAA with probe detection |
| 8911 | b-ndm,karbapenemaasigeeni |  |  | 370 | 310 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Carbapenemase blaNDM gene [Presence] in Blood by NAA with probe detection |
| 8912 | b-oxa-48,karbapenemaasigeeni |  |  | 370 | 311 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Carbapenemase blaOXA-48 gene [Presence] in Blood by NAA with probe detection |
| 8913 | b-vim,karbapenemaasigeeni |  |  | 370 | 311 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Carbapenemase blaVIM gene [Presence] in Blood by NAA with probe detection |
| 8914 | f-adenag |  |  | 894 | 643 | 100% | name | 100 |  |  | N[161];A[9] | POS 2%, NEG 85% | F -Adenovirus, antigeeni |  | Feces |  | Adenovirus Ag [Presence] in Stool |
| 8915 | f-rotaag |  |  | 915 | 669 | 100% | name | 100 |  |  | N[170];A[11] | POS 3%, NEG 83% | F -Rotavirus, antigeeni |  | Feces |  | Rotavirus Ag [Presence] in Stool |
| 8916 | f-virag |  |  | 517 | 322 | 100% | name | 100 |  |  | N[144] |  |  | -Virus, antigeeni | Feces |  | Virus Ag [Presence] in Stool |
| 8917 | humaanimetapneumovirus,antigeeni |  |  | 262 | 225 | 100% | name | 100 |  |  |  | NEG 94% |  |  |  |  | Human metapneumovirus Ag [Presence] in Specimen |
| 8918 | humaanimetapneumovirus,nukle |  |  | 139 | 127 | 100% | name | 100 |  |  |  | NEG 87% |  |  |  |  | Human metapneumovirus RNA [Presence] in Specimen by NAA with probe detection |
| 8919 | humanimmunodeficiencyvirus,antigeenijavasta- |  |  | 193 | 135 | 100% | name | 100 |  |  | N[29] | NEG 76% |  |  |  |  | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma |
| 8920 | humanimmunodeficiencyvirus,antigeenijavasta-aineet,yhd |  |  | 263 | 228 | 100% | name | 100 |  |  | N[61] | NEG 100% |  |  |  |  | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma |
| 8921 | humanmetapneumovirus,ag |  |  | 121 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human metapneumovirus Ag [Presence] in Specimen |
| 8922 | influenssaavirus,antigeeni |  |  | 292 | 254 | 100% | name | 100 |  |  | N[30];A[6] | POS 3%, NEG 92% |  |  |  |  | Influenza virus A Ag [Presence] in Specimen |
| 8923 | influenssabvirus,antigeeni |  |  | 282 | 244 | 100% | name | 100 |  |  | N[20] | NEG 95% |  |  |  |  | Influenza virus B Ag [Presence] in Specimen |
| 8924 | karsinoembryonaalinenantigeeni | ug/l | ug/l | 730 | 385 | 70% | name+unit+values | 0 | [2, 2.3, 2.6, 3, 3.4, 4.2, 5.4, 8.7, 34.7] |  | N[7];A[258] |  |  |  |  |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 8925 | karsinoembryonaalinenantigeeni |  |  | 312 | 196 | 30% | name | 100 |  |  | N[28] | BELOW 86% |  |  |  |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 8926 | koronavirus,antigeenioc43(eicovid) |  |  | 121 | 118 | 100% | name | 100 |  |  |  |  |  |  |  |  | Human coronavirus OC43 Ag [Presence] in Specimen |
| 8927 | koronavirusoc43,antigeeni |  |  | 261 | 225 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Human coronavirus OC43 Ag [Presence] in Specimen |
| 8928 | p-cea | ug/l | ug/l | 57328 | 13972 | 84% | name+unit+values | 2.65 | [1.6, 2, 2.4, 2.8, 3.4, 4.2, 5.7, 9.3, 30.7] | AF[0,4.7] AM[0,4.7] | N[5605];A[18357];H[2288] |  | P -Karsinoembryonaalinen antigeeni |  | Plasma |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 8929 | p-cea |  |  | 10954 | 4044 | 16% | name | 100 |  | AF[0,4.7] AM[0,4.7] | N[1403] | BELOW 97% | P -Karsinoembryonaalinen antigeeni |  | Plasma |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 8930 | p-he4 | pmol/l | pmol/l | 2658 | 1988 | 100% | name+unit+values | 0.11 | [39, 43, 47, 51, 56, 63, 73, 93, 146] | AF[0,90] | N[184];A[201];H[94] |  | P -Epididymaalinen antigeeni 4 (HE4) |  | Plasma |  | Human epididymis protein 4 [Moles/volume] in Serum or Plasma |
| 8931 | parainfluenssavirus1,antigeeni |  |  | 262 | 225 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Parainfluenza virus 1 Ag [Presence] in Specimen |
| 8932 | parainfluenssavirus2,antigeeni |  |  | 261 | 225 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Parainfluenza virus 2 Ag [Presence] in Specimen |
| 8933 | parainfluenssavirus3,antigeeni |  |  | 261 | 225 | 100% | name | 100 |  |  |  | NEG 95% |  |  |  |  | Parainfluenza virus 3 Ag [Presence] in Specimen |
| 8934 | pf-cea | ug/l | ug/l | 816 | 682 | 52% | name+unit+values | 4.66 | [0.7, 1.1, 1.3, 1.5, 2, 2.5, 4.5, 25, 280] |  | N[43] |  | Pf-Karsinoembryonaalinen antigeeni |  | Pleural fluid |  | Carcinoembryonic Ag [Mass/volume] in Pleural fluid |
| 8935 | pf-cea |  |  | 749 | 594 | 48% | name | 97.06 |  |  | N[43] | BELOW 88% | Pf-Karsinoembryonaalinen antigeeni |  | Pleural fluid |  | Carcinoembryonic Ag [Mass/volume] in Pleural fluid |
| 8936 | ps-adenag |  |  | 2111 | 1943 | 100% | name | 100 |  |  |  | POS 1%, NEG 99% | Ps-Adenovirus, antigeeni (NPS-näyte) |  | Pharyngeal secretion |  | Adenovirus Ag [Presence] in Nasopharynx |
| 8937 | ps-infaag |  |  | 11884 | 9057 | 100% | name | 100 |  |  | N[1067];A[255] | POS 6%, NEG 89% |  | -Influenssa A -virus, antigeeni | Pharyngeal secretion |  | Influenza virus A Ag [Presence] in Throat |
| 8938 | ps-infbag |  |  | 11880 | 9055 | 100% | name | 100 |  |  | N[1080];A[115] | POS 3%, NEG 93% |  | -Influenssa B -virus, antigeeni | Pharyngeal secretion |  | Influenza virus B Ag [Presence] in Throat |
| 8939 | ps-rsvag |  |  | 270 | 186 | 100% | name | 100 |  |  | N[13] | POS 14%, NEG 83% |  | -RS virus, antigeeni | Pharyngeal secretion |  | Respiratory syncytial virus Ag [Presence] in Throat |
| 8940 | pt-iho-r1 | mm | mm | 115 | 38 | 40% | name+unit | 0 |  |  |  |  | Pt-Ihokoe 1, suppea, 1-5 antigeenia |  | Patient |  | Allergen skin test wheal [Length] |
| 8941 | pt-iho-r1 |  |  | 173 | 164 | 60% | name | 100 |  |  | N[92] |  | Pt-Ihokoe 1, suppea, 1-5 antigeenia |  | Patient |  | Allergen skin test panel |
| 8942 | pt-iho-r3 |  |  | 1245 | 1145 | 100% | name | 100 |  |  | N[245] |  | Pt-Ihokoe 3, laaja, 6-20 antigeenia |  | Patient |  | Allergen skin test panel |
| 8943 | s-cea | ug/l | ug/l | 95573 | 24900 | 79% | name+unit+values | 0 | [1.1, 1.4, 1.7, 2, 2.4, 3, 4, 6.2, 16.7] | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[24265];A[18305];H[8101];HH[21] |  | S -Karsinoembryonaalinen antigeeni |  | Serum |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 8944 | s-cea |  |  | 25748 | 9456 | 21% | name | 100 |  | AF[0,5] AM[0,5] MF[0,5] MM[0,5] | N[13499];A[200] | ABOVE <1%, BELOW 96% | S -Karsinoembryonaalinen antigeeni |  | Serum |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 8945 | s-dengag |  |  | 246 | 232 | 100% | name | 100 |  |  | N[22] | NEG 92% | S -Denguevirus, antigeeni |  | Serum |  | Dengue virus Ag [Presence] in Serum or Plasma |
| 8946 | s-he4 | pmol/l | pmol/l | 11330 | 8065 | 96% | name+unit+values | 0 | [32, 37, 42, 47, 53, 61, 73, 98, 180] | AF[,90] | N[1349];A[1193];H[586] |  | S -Epididymaalinen antigeeni 4 (HE4) |  | Serum |  | Human epididymis protein 4 [Moles/volume] in Serum or Plasma |
| 8947 | s-he4 |  |  | 430 | 387 | 4% | name+values | 44.42 | [29, 32, 35, 40, 43, 46, 51, 61, 81] | AF[0,70] | N[6];A[21] | ABOVE 11%, BELOW 8% | S -Epididymaalinen antigeeni 4 (HE4) |  | Serum |  | Human epididymis protein 4 [Moles/volume] in Serum or Plasma |
| 8948 | s-he4,ihmisenepididymaalinenantigeeni4 | pmol/l | pmol/l | 265 | 165 | 100% | name+unit+values | 0 | [42, 48, 55, 61, 71, 81, 104, 133, 291] |  | A[100] |  |  |  | Serum |  | Human epididymis protein 4 [Moles/volume] in Serum or Plasma |
| 8949 | s-hivag |  |  | 188 | 183 | 100% | name+values | 12.23 | [0.174, 0.182, 0.188, 0.193, 0.197, 0.201, 0.207, 0.21, 0.221] |  |  |  | S -HI-virus, antigeeni |  | Serum |  | HIV 1 p24 Ag [Units/volume] in Serum or Plasma |
| 8950 | s-humanimmunodeficiencyvirus,antigeenijavast |  |  | 1823 | 1396 | 100% | name | 100 |  |  |  | NEG 87% |  |  | Serum |  | HIV 1+2 Ab+HIV1 p24 Ag [Presence] in Serum or Plasma |
| 8951 | s-ihmisenepididymaalinenantigeeni4 | pmol/l | pmol/l | 340 | 220 | 100% | name+unit+values | 0 | [41, 46, 50, 54, 58, 66, 83, 116, 205] |  | N[146];A[65];H[21] |  |  |  | Serum |  | Human epididymis protein 4 [Moles/volume] in Serum or Plasma |
| 8952 | s-karsinoembryonaalinenantigeeni | ug/l | ug/l | 1634 | 647 | 72% | name+unit+values | 0 | [1.2, 1.4, 1.7, 2, 2.4, 2.9, 3.7, 6.3, 15.9] | AF[0,5] AM[0,5] | N[88];A[377];H[12] |  |  |  | Serum |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 8953 | s-karsinoembryonaalinenantigeeni |  |  | 624 | 335 | 28% | name | 100 |  | AF[0,5] AM[0,5] | N[16] | BELOW 18% |  |  | Serum |  | Carcinoembryonic Ag [Mass/volume] in Serum or Plasma |
| 8954 | s-pcnaab |  |  | 305 | 292 | 78% | name | 97.38 |  | AF[0,7] AM[,7] | N[48] | BELOW 97% | S -Jakautuvien solujen tuma-antigeeni, |  | Serum |  | Proliferating cell nuclear Ag Ab [Units/volume] in Serum or Plasma |
| 8955 | s-scc-ag | ug/l | ug/l | 1002 | 514 | 67% | name+unit+values | 0 | [0.9, 1, 1.2, 1.4, 1.6, 2, 2.5, 3.6, 6.4] |  | N[242];A[239];H[36] |  | S -Squamous cell carsinoma, antigeeni |  | Serum | Antigen | Squamous cell carcinoma Ag [Mass/volume] in Serum or Plasma |
| 8956 | s-scc-ag |  |  | 497 | 350 | 33% | name | 95.98 |  |  | N[51];A[14] | BELOW 90% | S -Squamous cell carsinoma, antigeeni |  | Serum | Antigen | Squamous cell carcinoma Ag [Mass/volume] in Serum or Plasma |
| 8957 | somaattistenmutaatioidenngs-tuumoripaneeli(32geeniä) |  |  | 146 | 109 | 100% | name | 100 |  |  |  |  |  |  |  |  | Somatic mutation panel - Tissue by Sequencing |
| 8958 | u-legiag |  |  | 311 | 292 | 100% | name | 100 |  |  |  | NEG 10% | U -Legionella, antigeeni |  | Urine |  | Legionella sp Ag [Presence] in Urine |
| 8959 | u-legionella,antigeeni |  |  | 143 | 105 | 100% | name | 100 |  |  |  | NEG 70% |  |  | Urine |  | Legionella sp Ag [Presence] in Urine |
| 8960 | u-leloag |  |  | 354 | 337 | 100% | name | 100 |  |  |  | NEG 98% | U -Legionella longbeachae, antigeeni |  | Urine |  | Legionella longbeachae Ag [Presence] in Urine |
| 8961 | u-lepnag |  |  | 4403 | 3877 | 100% | name | 100 |  |  | N[754];A[21] | POS <1%, NEG 91% | U -Legionella pneumophila, antigeeni |  | Urine |  | Legionella pneumophila Ag [Presence] in Urine |

