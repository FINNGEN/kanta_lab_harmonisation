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
Here is group 60.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 44786774 | Adalimumab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 1.000 | 10,020 |
| 42868511 | Candida albicans DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 1.000 | 17,510 |
| 42868515 | Candida glabrata DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 1.000 | 17,500 |
| 42868514 | Candida krusei DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 1.000 | 19,070 |
| 42868512 | Candida tropicalis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 1.000 | 17,550 |
| 42868513 | Candida parapsilosis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 1.000 | 19,020 |
| 3964675 | Candida albicans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3965992 | Candida parapsilosis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3042602 | Urea [Moles/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 3039815 | Urea [Moles/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mmol/L | 1.000 | 0 |
| 36031488 | Candida auris DNA [Presence] in Blood by NAA with non-probe detection | LOINC | TRUE |  | 0.976 | 0 |
| 1175462 | Candida sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 2,710 |
| 3964641 | Candida albicans and tropicalis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.969 | 0 |
| 3966022 | Candida glabrata+krusei DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.967 | 0 |
| 44786773 | Adalimumab Ab [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.962 | 7,420 |
| 1175440 | Candida parapsilosis DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 37020838 | Candida krusei DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.961 | 0 |
| 1176041 | Candida krusei DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 1176242 | Candida tropicalis DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 37020248 | Candida auris DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.958 | 6,150 |
| 1175633 | Candida glabrata DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 37020785 | Candida parapsilosis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.958 | 0 |
| 1176248 | Candida albicans DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 37020000 | Candida tropicalis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.955 | 1,920 |
| 36031871 | Candida auris DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.955 | 5,810 |
| 37019716 | Candida glabrata DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.953 | 1,920 |
| 1616908 | Candida auris DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 36203583 | Candida krusei DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.949 | 8,970 |
| 36203584 | Candida parapsilosis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.948 | 8,970 |
| 36203585 | Candida tropicalis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.947 | 8,970 |
| 1989156 | Adalimumab and Adalimumab Ab panel - Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.946 | 0 |
| 3965007 | Candida tropicalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 3966151 | Candida krusei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 36303365 | Adalimumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.944 | 0 |
| 36203582 | Candida glabrata DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.943 | 8,680 |
| 3964667 | Candida glabrata DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 3965660 | Candida lusitaniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 36031763 | Candida auris DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 3966398 | Candida parapsilosis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 3964610 | Candida guilliermondii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 1988703 | Candida albicans DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.931 | 0 |
| 37020017 | Candida albicans DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.930 | 1,920 |
| 36304805 | Adalimumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.924 | 0 |
| 36203228 | Candida albicans DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.924 | 9,260 |
| 3034104 | Urea nitrogen [Mass/volume] in Serum or Plasma --post dialysis | LOINC | TRUE | mg/L | 0.923 | 133,530 |
| 43534045 | MCM6 gene c.-13910C>T and -13915T>G [Identifier] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.923 | 0 |
| 3026389 | Candida sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.922 | 42,010 |
| 36032321 | Candida auris DNA [Presence] in Urine by NAA with non-probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 3022164 | Urea nitrogen [Mass/volume] in Serum or Plasma --pre dialysis | LOINC | TRUE | mg/L | 0.918 | 35,780 |
| 1175553 | Vedolizumab and Vedolizumab Ab panel [Mass/volume] - Serum or Plasma | LOINC | TRUE |  | 0.918 | 0 |
| 1469945 | Candida auris DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 36304052 | Adalimumab Ab [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[arb'U]/L | 0.915 | 0 |
| 46236724 | Urea [Molar ratio] in Serum or Plasma --post dialysis/pre dialysis | LOINC | TRUE | 1 | 0.912 | 0 |
| 1617227 | Adalimumab [Mass/volume] in Serum or Plasma --trough | LOINC | TRUE | mg/L | 0.903 | 0 |
| 1175680 | Candida auris [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.894 | 0 |
| 3020779 | Urea [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.893 | 0 |
| 3032008 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Urine | LOINC | TRUE |  | 0.886 | 72,580 |
| 1616911 | Urea [Moles/volume] in Dialysis fluid --1 hour specimen | LOINC | TRUE | mmol/L | 0.874 | 0 |
| 3034171 | Yeast [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.873 | 2,560,900 |
| 3043203 | Urea [Moles/volume] in Dialysis fluid | LOINC | TRUE | mmol/L | 0.869 | 0 |
| 37166968 | Adalimumab mass concentration in serum | SNOMED | TRUE |  | 0.869 | 0 |
| 1259853 | Infliximab and Infliximab Ab Panel - Serum or Plasma | LOINC | TRUE |  | 0.865 | 0 |
| 3038738 | Fungus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.863 | 27,900 |
| 3044105 | Urea [Moles/volume] in Dialysis fluid --2 hour specimen | LOINC | TRUE | mmol/L | 0.863 | 0 |
| 3024641 | Urea nitrogen [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.861 | 1,499,880 |
| 3053158 | Urea [Moles/volume] in Dialysis fluid --overnight | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 46235781 | Urea [Moles/volume] in Serum, Plasma or Blood | LOINC | TRUE | mmol/L | 0.859 | 0 |
| 3012167 | Candida sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 3044688 | Urea [Moles/volume] in Dialysis fluid --4 hour specimen | LOINC | TRUE | mmol/L | 0.853 | 0 |
| 649422 | Adalimumab Ab [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.845 | 0 |
| 3047455 | Cryptococcus neoformans [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.842 | 0 |
| 3032569 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Specimen | LOINC | TRUE |  | 0.841 | 13,510 |
| 3965476 | Ustekinumab and Ustekinumab Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.838 | 0 |
| 1175645 | Adalimumab Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.836 | 2,360 |
| 3045744 | Candida sp identified in Vaginal fluid by Cyto stain | LOINC | TRUE |  | 0.834 | 30,830 |
| 3031215 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Serum or Plasma | LOINC | TRUE |  | 0.833 | 0 |
| 3042299 | inFLIXimab [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.832 | 14,130 |
| 1092063 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Urine by Gas chromatography-mass spectrometry | LOINC | TRUE |  | 0.831 | 0 |
| 40761529 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Urine by Confirmatory method | LOINC | TRUE |  | 0.830 | 127,980 |
| 3025633 | Candida sp identified in Saliva (oral fluid) by Organism specific culture | LOINC | TRUE |  | 0.826 | 0 |
| 3034456 | Yeast [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.824 | 14,660 |
| 1176102 | Trichomonas vaginalis [Presence] in Vaginal fluid by Light microscopy | LOINC | TRUE |  | 0.819 | 0 |
| 37020469 | Candida sp DNA [Presence] in Vaginal fluid by Probe | LOINC | TRUE |  | 0.815 | 0 |
| 1761571 | Yeast and Candida sp identification panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.815 | 0 |
| 1002422 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Urine by Screen method | LOINC | TRUE |  | 0.815 | 0 |
| 3041432 | Yeast [Presence] in Body fluid by Light microscopy | LOINC | TRUE |  | 0.814 | 0 |
| 1091638 | Risankizumab Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.811 | 0 |
| 1617684 | Cryptococcus sp [Presence] in Isolate by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |
| 649380 | Yeast [Presence] in Aspirate by Light microscopy | LOINC | FALSE |  | 0.810 | 0 |
| 3002197 | MTHFR gene c.677C>T [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.808 | 8,660 |
| 3001496 | Yeast [Presence] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.806 | 15,520 |
| 36305882 | Vedolizumab Ab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ug/L | 0.805 | 2,510 |
| 36660503 | MTHFR gene c.677C>T and c.1298A>C [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.805 | 0 |
| 1259562 | CYP3A4 gene c.6C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.804 | 0 |
| 36305075 | Vedolizumab [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | mg/L | 0.802 | 2,500 |
| 3038534 | MT-ND6 gene m.14484T>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.799 | 0 |
| 3053189 | Candida sp rRNA [Presence] in Vaginal fluid by Probe | LOINC | TRUE |  | 0.798 | 548,530 |
| 1091031 | Candida sp rRNA [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.798 | 0 |
| 3024185 | MTHFR gene c.1298A>C [Genotype] in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.798 | 6,100 |
| 648954 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Measurement] in Urine | LOINC | FALSE |  | 0.797 | 0 |
| 1091929 | Candida albicans DNA [Presence] in Vaginal fluid | LOINC | TRUE |  | 0.797 | 0 |
| 3043465 | Lactobacillus sp morphotypes [Presence] in Vaginal fluid by Light microscopy | LOINC | TRUE |  | 0.796 | 0 |
| 37208932 | Kt/V (clearance multiplied by time divided by volume) for haemodialysis | SNOMED | TRUE |  | 0.795 | 0 |
| 3042587 | MT-TK gene m.8356T>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.794 | 0 |
| 40758442 | Yeast [Presence] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.793 | 7,100 |
| 3047178 | Yeast [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.792 | 93,320 |
| 40763838 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Presence] in Gastric fluid | LOINC | TRUE |  | 0.790 | 0 |
| 3039275 | MT-TL1 gene m.3291T>C [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.788 | 0 |
| 3040600 | MT-TL1 gene m.3256C>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.788 | 0 |
| 3038994 | MT-ATP6 gene m.8993T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.785 | 0 |
| 3014908 | Yeast [Presence] in Stool by Light microscopy | LOINC | TRUE |  | 0.784 | 0 |
| 3046121 | Yeast.hyphae [Presence] in Specimen by Wet preparation | LOINC | TRUE |  | 0.783 | 0 |
| 4040062 | Thyroid radioactive iodine measurement | SNOMED | TRUE |  | 0.780 | 0 |
| 648229 | Yeast [Presence] in Pus by Light microscopy | LOINC | FALSE |  | 0.779 | 0 |
| 37208931 | Kt/V (clearance multiplied by time divided by volume) by combined peritoneal dialysate and urine method | SNOMED | TRUE |  | 0.772 | 0 |
| 3025586 | 2-Ethylhydracrylate [Presence] in Urine | LOINC | TRUE |  | 0.772 | 0 |
| 40758437 | Yeast.pseudohyphae [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.772 | 0 |
| 3033741 | Yeast.hyphae [Presence] in Urine sediment by Light microscopy | LOINC | TRUE |  | 0.772 | 19,140 |
| 3031029 | 2-Ethylidene-1,5-Dimethyl-3,3-Diphenylpyrrolidine (EDDP) [Mass/volume] in Urine | LOINC | TRUE | ug/L | 0.771 | 637,030 |
| 42868608 | Yeast.hyphae [Presence] in Specimen by KOH preparation | LOINC | TRUE |  | 0.771 | 0 |
| 1175847 | Vedolizumab [Mass/volume] in Serum or Plasma by LC/MS/MS --trough | LOINC | TRUE | mg/L | 0.766 | 0 |
| 36031370 | Dermatology autoimmune Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.753 | 0 |
| 4089853 | kt/V | SNOMED | TRUE |  | 0.733 | 0 |
| 37163729 | Vedolizamab mass concentration in serum | SNOMED | TRUE |  | 0.722 | 0 |
| 3026787 | Radioactive iodine.thyroid/Radioactive iodine dose [Ratio] | LOINC | TRUE |  | 0.716 | 0 |
| 43534082 | Drug induced platelet Ab panel - Serum or Plasma | LOINC | TRUE |  | 0.707 | 0 |
| 4092506 | kt/V - log ratio | SNOMED | TRUE |  | 0.689 | 0 |
| 4090318 | kt/V - iteration | SNOMED | TRUE |  | 0.617 | 0 |
| 4271754 | Measure of dialysis | SNOMED | TRUE |  | 0.600 | 0 |
| 4166597 | Renal index | SNOMED | TRUE |  | 0.591 | 0 |
| 36304044 | Isotopic Tubular extraction rate/1.73 sq M [Volume Rate/Area] in Serum or Blood | LOINC | TRUE | mL/min | 0.591 | 0 |
| 40757510 | Cystatin C/Creatinine [Ratio] in Urine | LOINC | TRUE | g/mol | 0.584 | 0 |
| 3022673 | Creatinine [Mass/volume] in Dialysis fluid | LOINC | TRUE | mg/L | 0.584 | 20,650 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2813 | -candidaalbicansnho |  |  | 706 | 628 | 100% | name | 100 |  |  | N[70] | NEG 97% |  |  |  |  | Candida albicans DNA [Presence] in Specimen by NAA with probe detection |
| 2814 | -candidaparapsilosisnho |  |  | 504 | 459 | 100% | name | 100 |  |  | N[32] |  |  |  |  |  | Candida parapsilosis DNA [Presence] in Specimen by NAA with probe detection |
| 2815 | -dialyysinjälkeen,p-urea | mmol/l | mmol/l | 236 | 74 | 100% | name+unit+values | 0 | [3.1, 3.7, 4.2, 4.5, 5.1, 5.6, 6.3, 7.3, 8.9] |  | N[51] |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 2816 | -ennendialyysiä,p-urea | mmol/l | mmol/l | 271 | 74 | 100% | name+unit+values | 0 | [12, 14.4, 16, 17.4, 18.1, 19.3, 20.7, 22.7, 25.5] |  | N[60] |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 2817 | b-candidaalbicans |  |  | 375 | 313 | 100% | name | 100 |  |  | N[9] |  |  |  | Blood |  | Candida albicans DNA [Presence] in Blood by NAA with probe detection |
| 2818 | b-candidaauris |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Candida auris DNA [Presence] in Blood by NAA with probe detection |
| 2819 | b-candidaglabrata |  |  | 373 | 312 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | Candida glabrata DNA [Presence] in Blood by NAA with probe detection |
| 2820 | b-candidakrusei |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Candida krusei DNA [Presence] in Blood by NAA with probe detection |
| 2821 | b-candidaparapsilosis |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Candida parapsilosis DNA [Presence] in Blood by NAA with probe detection |
| 2822 | b-candidatropicalis |  |  | 374 | 313 | 100% | name | 100 |  |  | N[8] |  |  |  | Blood |  | Candida tropicalis DNA [Presence] in Blood by NAA with probe detection |
| 2823 | b-laktoosimalabsorptioonliityvägeenimuutos,dna |  |  | 279 | 224 | 100% | name | 100 |  |  |  |  |  |  | Blood |  | MCM6 gene c.-13910C>T [Genotype] in Blood or Tissue by Molecular genetics method |
| 2824 | cand-odl. |  |  | 542 | 236 | 100% | name+values | 78.04 | [0, 0, 0, 0, 1, 1, 2, 2, 3] |  | N[542] | POS 22%, NEG 43% |  |  |  |  | Candida sp [Presence] in Specimen by Organism specific culture |
| 2825 | cand.nativ |  |  | 286 | 139 | 100% | name | 100 |  |  | N[286] | POS 9%, NEG 86% |  |  |  |  | Candida sp [Presence] in Specimen by Light microscopy |
| 2826 | dialysointiteho |  |  | 1069 | 82 | 100% | name+values | 7.48 | [1.2, 1.3, 1.4, 1.4, 1.4, 1.4, 1.5, 1.5, 1.5] |  | A[382] |  |  |  |  |  | Kt/V [Ratio] |
| 2827 | dialyysiaedeltäväp-urea | mmol/l | mmol/l | 798 | 43 | 97% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 2828 | dialyysinjälkeinenp-urea | mmol/l | mmol/l | 768 | 43 | 92% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 2829 | dialyysinriittävyydensuhdeluku |  |  | 117 | 22 | 100% | name | 0 |  |  |  |  |  |  |  |  | Kt/V [Ratio] |
| 2830 | fl-candidanatiivi(kval) |  |  | 256 | 224 | 100% | name | 100 |  |  | N[208];A[48] | POS 16%, NEG 80% |  |  | Vaginal discharge |  | Candida sp [Presence] in Vaginal fluid by Light microscopy |
| 2831 | p-urea,10mindialyysinjälkeen | mmol/l | mmol/l | 214 | 35 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --10 minutes post dialysis |
| 2832 | p-urea,dialyysinjälkeen | mmol/l | mmol/l | 104 | 13 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 2833 | p-urea,ennendialyysiä | mmol/l | mmol/l | 224 | 35 | 100% | name+unit | 0 |  |  |  |  |  |  | Plasma |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 2834 | pt-radjodh |  |  | 272 | 261 | 100% | name | 100 |  |  |  |  |  |  | Patient |  | Thyroid radioactive iodine therapy |
| 2835 | s-adalimu | mg/l | mg/l | 2062 | 983 | 88% | name+unit+values | 0 | [3.5, 5.36, 6.88, 8.1, 9.3, 10.64, 12.08, 14, 16.96] |  | N[474];A[316] |  |  |  | Serum |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 2836 | s-adalimu |  |  | 272 | 214 | 12% | name+values | 52.21 | [2.1, 3.5, 4.8, 6, 6.8, 7.7, 8.4, 9, 10] | AF[5,8] AM[5,8] | N[30];A[126] | ABOVE 8%, BELOW 28% |  |  | Serum |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 2837 | s-adalip |  |  | 311 | 190 | 100% | name | 100 |  |  | N[191] |  |  |  | Serum |  | Adalimumab [Mass/volume] in Serum or Plasma |
| 2838 | s-adalipa |  |  | 1304 | 760 | 100% | name | 100 |  |  |  |  |  |  | Serum |  | Adalimumab and Adalimumab Ab panel - Serum or Plasma |
| 2839 | s-vedolpa |  |  | 1670 | 541 | 100% | name | 100 |  |  | N[677] |  |  |  | Serum |  | Vedolizumab and Vedolizumab Ab panel - Serum or Plasma |
| 2840 | u-eddp-o |  |  | 265 | 52 | 100% | name | 100 |  |  | N[127] |  |  |  | Urine | Qualitative test (also semi-quantitative) | 2-Ethylidene-1,5-dimethyl-3,3-diphenylpyrrolidine [Presence] in Urine |
| 2841 | urea,dialyysinjälkee | mmol/l | mmol/l | 234 | 37 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 2842 | urea,dialyysinjälkeen,plasmasta | mmol/l | mmol/l | 128 | 22 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --post dialysis |
| 2843 | urea,ennendialyysia,plasmasta | mmol/l | mmol/l | 163 | 25 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |
| 2844 | urea,ennendialyysiä | mmol/l | mmol/l | 247 | 37 | 100% | name+unit | 0 |  |  |  |  |  |  |  |  | Urea [Moles/volume] in Serum or Plasma --pre dialysis |

