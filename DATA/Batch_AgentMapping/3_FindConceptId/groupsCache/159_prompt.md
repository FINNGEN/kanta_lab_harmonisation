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
Here is group 159.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3033060 | Aspergillus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 11,700 |
| 1092116 | Bacteria DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3966163 | Shigella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1469649 | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1617136 | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 36031318 | Borrelia sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,410 |
| 648686 | Borrelia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 1.000 | 0 |
| 1092359 | Campylobacter sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1091162 | Fungus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3053301 | Helicobacter pylori DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 6,860 |
| 3966625 | Legionella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3964758 | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3032674 | Salmonella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,540 |
| 1616933 | Salmonella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3016894 | Varicella zoster virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 6,000 |
| 40764132 | Vibrio cholerae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 78,290 |
| 1617673 | Vibrio cholerae DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3031357 | Vibrio parahaemolyticus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1617314 | Vibrio vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3965975 | Dermatophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.992 | 0 |
| 3020565 | Legionella pneumophila DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.981 | 214,260 |
| 21493354 | Varicella zoster virus DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.976 | 8,850 |
| 3028372 | Borrelia burgdorferi DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 12,120 |
| 1091135 | Borreliella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 37020818 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.972 | 10,630 |
| 3044820 | Borrelia burgdorferi DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.970 | 9,770 |
| 42870368 | Campylobacter sp DNA.diarrheagenic [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.970 | 88,320 |
| 21493469 | Vibrio cholerae DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.968 | 69,620 |
| 3966289 | Campylobacter jejuni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.967 | 0 |
| 40765215 | Aspergillus fumigatus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 1091300 | Yersinia enterocolitica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.964 | 0 |
| 40764131 | Salmonella enterica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 48,390 |
| 3965358 | Campylobacter coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 40764129 | Campylobacter jejuni DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 1,550 |
| 1091614 | Aspergillus clavatus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 1761538 | Legionella spp [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 40770181 | Legionella micdadei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3966224 | Campylobacter upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 1092255 | Campylobacter sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3048762 | Shigella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 87,540 |
| 1469633 | Shigella species+EIEC DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 3050126 | Yersinia sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 87,540 |
| 1469833 | Legionella pneumophila DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3033068 | Legionella sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 2,010 |
| 1761619 | Aspergillus sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 21493470 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.939 | 69,620 |
| 37021202 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 1176020 | Aspergillus sp DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 1091413 | Aspergillus flavus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 3029221 | Campylobacter sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 28,400 |
| 1176455 | Aspergillus sp DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 36303340 | Legionella pneumophila DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 1616367 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 36304546 | Varicella zoster virus DNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 37020902 | Legionella pneumophila DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 1,350 |
| 40765216 | Aspergillus terreus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 5,850 |
| 646396 | Aspergillus sp DNA [#/volume] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.930 | 0 |
| 1091454 | Yersinia pseudotuberculosis complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3030429 | Borrelia sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 1,670 |
| 3965492 | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 21493468 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.929 | 69,620 |
| 37019632 | Legionella pneumophila DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.926 | 7,490 |
| 42868767 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.924 | 80,210 |
| 21493467 | Salmonella enterica+bongori DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.924 | 75,190 |
| 21492661 | Salmonella sp rpoD gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.921 | 3,320 |
| 3000384 | Varicella zoster virus DNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.919 | 1,190 |
| 1091349 | Aspergillus niger DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.919 | 0 |
| 1176156 | Helicobacter pylori DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.919 | 0 |
| 3965762 | Borrelia miyamotoi DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 3005197 | Varicella zoster virus DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.918 | 2,340 |
| 1259858 | Legionella pneumophila DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 3965727 | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 1175949 | Helicobacter pylori DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 36204312 | Varicella zoster virus DNA [Presence] in Amniotic fluid by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 645848 | Vibrio sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.915 | 0 |
| 3965321 | Trichophyton mentagrophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 1761458 | Varicella zoster virus DNA [Log #/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.914 | 0 |
| 36305298 | Varicella zoster virus DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 3052840 | Varicella zoster virus DNA [#/volume] (viral load) in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.914 | 4,880 |
| 3964938 | Trichophyton interdigitale DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 21493362 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.913 | 69,640 |
| 21493559 | Salmonella sp invA+fliC genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3007217 | Salmonella pullorum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3012202 | Varicella zoster virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 16,430 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 3965193 | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 1001596 | Salmonella sp DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.908 | 0 |
| 1259506 | Borrelia recurrentis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 21493883 | Salmonella sp spaO gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.908 | 53,660 |
| 1091428 | Vibrio cholerae DNA [Presence] in Specimen | LOINC | TRUE |  | 0.908 | 0 |
| 3965981 | Microsporum ferrugineum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 1091951 | Staphylococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 1176317 | Borrelia sp DNA [Presence] in Tick by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 46234881 | Bacterial 16S rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.906 | 10,260 |
| 1469822 | Escherichia coli shiga-like toxin DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.905 | 0 |
| 21493561 | Vibrio cholerae toxin ctxA gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.905 | 6,000 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 21492663 | Yersinia enterocolitica recN gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.904 | 54,340 |
| 3966223 | Trichophyton eriotrephon DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 3015220 | Salmonella gallinarum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.904 | 0 |
| 3029438 | Yersinia pestis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 3005261 | Borrelia burgdorferi DNA [Presence] in Blood by Probe with amplification | LOINC | TRUE |  | 0.900 | 1,210 |
| 40764159 | Escherichia coli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.899 | 231,800 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 3037610 | Borrelia burgdorferi DNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.898 | 3,090 |
| 40764165 | Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.897 | 28,060 |
| 21493466 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.897 | 69,620 |
| 3966334 | Trichophyton quinckeanum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 1259546 | Borrelia recurrentis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 36305477 | Microsporidia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 1988730 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.896 | 0 |
| 3029521 | Vibrio sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 78,350 |
| 3040015 | Vibrio cholerae toxin ctx gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 1,410 |
| 3966496 | Trichophyton concentricum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 36032369 | Salmonella sp DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.892 | 5,950 |
| 1469493 | Salmonella sp DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 1259661 | Salmonella paratyphi DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 1988643 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 1091817 | Yersinia enterocolitica DNA [Presence] in Specimen | LOINC | TRUE |  | 0.888 | 0 |
| 1260098 | Salmonella typhi DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 3035492 | Borrelia burgdorferi DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 1092209 | Streptococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 1988894 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 1175636 | Fungal 18s rRNA gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.885 | 0 |
| 3035833 | XXX microorganism DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.884 | 765,270 |
| 3001391 | Mycobacterium sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 37020937 | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 3028815 | Burkholderia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 3027858 | Mycobacterium tuberculosis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.881 | 1,540 |
| 1091141 | Micrococcus luteus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.881 | 0 |
| 40764162 | Pseudomonas aeruginosa DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.880 | 17,060 |
| 1175392 | Giardia sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 1988744 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 3964675 | Candida albicans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 1988899 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 21492668 | Gastrointestinal pathogens identified in Stool by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 36305992 | Strongyloides stercoralis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.876 | 0 |
| 40766195 | Brucella sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 21492662 | Vibrio cholerae+parahaemolyticus rfbL+trkH+tnaA genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.875 | 53,660 |
| 3031996 | Naegleria fowleri DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 1989596 | Streptococcus pyogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 37020300 | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.874 | 0 |
| 1616599 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.874 | 0 |
| 1616308 | Escherichia coli enteropathogenic DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.874 | 0 |
| 1175462 | Candida sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.873 | 2,710 |
| 1092052 | Cladosporium sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.873 | 0 |
| 3966738 | Aeromonas hydrophila DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 3965696 | Yersinia enterocolitica DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.868 | 0 |
| 42868763 | Blastocystis hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.868 | 0 |
| 36305771 | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.865 | 3,220 |
| 21493476 | Giardia lamblia DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.864 | 69,620 |
| 1259863 | Entamoeba hartmanni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 3033218 | Yersinia pestis DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.861 | 0 |
| 3965391 | Trichophyton erinacei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.852 | 0 |
| 3965159 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.850 | 0 |
| 3965977 | Trichophyton equinum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.845 | 0 |
| 1091779 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Specimen | LOINC | TRUE |  | 0.843 | 0 |
| 3001849 | Virus identified in Stool by Culture | LOINC | TRUE |  | 0.842 | 2,040 |
| 36304443 | Parechovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.835 | 0 |
| 36304745 | Adenovirus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.834 | 3,220 |
| 1091590 | Haemophilus haemolyticus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.832 | 0 |
| 42870504 | Mycoplasma hominis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.830 | 60,580 |
| 36303493 | Brachyspira pilosicoli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.826 | 0 |
| 21493556 | Rotavirus A VP6 gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.824 | 0 |
| 3008909 | Norovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.824 | 87,530 |
| 36303358 | Gastrointestinal pathogens identified in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.823 | 0 |
| 3965131 | Sapovirus genogroup V RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.822 | 0 |
| 1175359 | Enterovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.820 | 0 |
| 40760148 | Fetal chromosome 13+18+21+X+Y aneuploidy in Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.810 | 0 |
| 40760156 | Chromosome 13+18+21+X+Y aneuploidy in Amniotic fluid by Molecular genetics method Nominal | LOINC | TRUE |  | 0.804 | 0 |
| 46235712 | Fetal Chromosome 13+18+21 trisomy [Presence] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.772 | 16,960 |
| 3031418 | Chromosome 12p tetrasomy [Presence] in Fixed tissue by Molecular genetics method | LOINC | TRUE |  | 0.762 | 0 |
| 46236727 | Fetal Chromosome 13 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.759 | 0 |
| 46234951 | Bacterial 16S rRNA [#/volume] in XXX.body fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.753 | 0 |
| 40766805 | Cells counted [#] in Chorionic villus sample by Molecular genetics method | LOINC | TRUE | 1 | 0.750 | 8,910 |
| 1091892 | Aggregatibacter aphrophilus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.750 | 0 |
| 1091056 | Aggregatibacter actinomycetemcomitans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.750 | 0 |
| 46236725 | Fetal Chromosome 21 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.749 | 0 |
| 40766802 | Cells analyzed [#] in Chorionic villus sample by Molecular genetics method | LOINC | TRUE | 1 | 0.748 | 0 |
| 46236282 | Fetal chromosome 13+18+21+Y aneuploidy [Presence] based on dosage of chromosome-specific cell-free DNA from Maternal plasma | LOINC | TRUE |  | 0.748 | 0 |
| 3025864 | Chromosome 21 trisomy [Presence] in Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.747 | 6,060 |
| 1092003 | Prevotella buccae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.744 | 0 |
| 46236726 | Fetal Chromosome 18 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.741 | 0 |
| 42527802 | Chromosome 21 aneuploidy [Presence] in Amniotic fluid or Chorionic villus sample by FISH | LOINC | TRUE |  | 0.738 | 0 |
| 46235499 | Fetal Chromosome 13 trisomy [Presence] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.737 | 52,120 |
| 40760149 | Chromosome 13+18+21+X+Y aneuploidy in Blood by Molecular genetics method Nominal | LOINC | TRUE |  | 0.733 | 0 |
| 46235498 | Fetal Chromosome 13+18+21+X+Y aneuploidy [Presence] based on Plasma cell-free DNA by Dosage of chromosome-specific cfDNA | LOINC | TRUE |  | 0.732 | 66,720 |
| 44816565 | Atopobium vaginae DNA [Log #/volume] in Vaginal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.729 | 158,660 |
| 1092133 | Prevotella intermedia DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.726 | 0 |
| 21494426 | Chromosome 15 and 16 and 22 aneuploidy in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.723 | 0 |
| 46234891 | Bacterial 16S rRNA [#/mass] in XXX.tissue by NAA with probe detection | LOINC | TRUE | /g | 0.721 | 0 |
| 44816566 | Gardnerella vaginalis DNA [Log #/volume] in Vaginal fluid by NAA with probe detection | LOINC | TRUE | 10*3/L | 0.717 | 161,600 |
| 647662 | Neisseria gonorrhoeae DNA [Presence] in Mouth by NAA with probe detection | LOINC | FALSE |  | 0.716 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7060 | -aspenho |  |  | 699 | 594 | 100% | name | 100 |  |  | N[18];A[9] | POS 4%, NEG 71% | -Aspergillus, nukleiinihappo (kval) |  |  |  | Aspergillus sp DNA [Presence] in Specimen by NAA with probe detection |
| 7061 | -bakteeri,nukleiinihappo(kval) |  |  | 121 | 81 | 100% | name | 100 |  |  | A[40] |  |  |  |  |  | Bacteria DNA [Presence] in Specimen by NAA with probe detection |
| 7062 | -bakteeri,nukleiinihappo-osoitus |  |  | 215 | 119 | 100% | name | 100 |  |  | A[34] |  |  |  |  |  | Bacteria DNA [Presence] in Specimen by NAA with probe detection |
| 7063 | -baktnho |  |  | 16157 | 9729 | 100% | name | 100 |  |  | N[3939];A[2355];AA[24] | POS 8%, NEG 18% | -Bakteeri, nukleiinihappo (kval) |  |  |  | Bacteria DNA [Presence] in Specimen by NAA with probe detection |
| 7064 | -borrnho |  |  | 1871 | 1732 | 100% | name | 100 |  |  | N[207];A[39];AA[7] | POS 3%, NEG 64% | -Borrelia, nukleiinihappo (kval) |  |  |  | Borrelia sp DNA [Presence] in Specimen by NAA with probe detection |
| 7065 | -dermnho |  |  | 4346 | 3363 | 100% | name | 100 |  |  | N[664];A[306] | POS 8%, NEG 11% | -Dermatofyytit, nukleiinihappo, kval |  |  |  | Dermatophyte DNA [Presence] in Specimen by NAA with probe detection |
| 7066 | -hepynho |  |  | 2762 | 2537 | 100% | name | 100 |  |  | N[1262];A[114] | POS <1%, NEG 8% | -Helicobacter pylori, nukleiinihappo (kval) |  |  |  | Helicobacter pylori DNA [Presence] in Specimen by NAA with probe detection |
| 7067 | -leginho |  |  | 451 | 407 | 100% | name | 100 |  |  | N[164];A[19] | NEG 4% | -Legionella, nukleiinihappo (kval) |  |  |  | Legionella sp DNA [Presence] in Specimen by NAA with probe detection |
| 7068 | -legionella,nukleiinihappo(kval) |  |  | 118 | 111 | 100% | name | 100 |  |  |  |  |  |  |  |  | Legionella sp DNA [Presence] in Specimen by NAA with probe detection |
| 7069 | -sieni,nukleiinihappo(kval) |  |  | 114 | 104 | 100% | name | 100 |  |  | A[8] |  |  |  |  |  | Fungus DNA [Presence] in Specimen by NAA with probe detection |
| 7070 | -sieninukleiinihappo |  |  | 203 | 192 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fungus DNA [Presence] in Specimen by NAA with probe detection |
| 7071 | -siennho |  |  | 2465 | 1725 | 100% | name | 100 |  |  | N[535];A[115] | NEG <1% | -Sieni, nukleiinihappo (kval) |  |  |  | Fungus DNA [Presence] in Specimen by NAA with probe detection |
| 7072 | am-trinho |  |  | 535 | 494 | 95% | name | 100 |  |  | N[139] |  | Am-Trisomia, nukleiinihappo (kval) |  | Amniotic fluid |  | Trisomy 13 and 18 and 21 [Presence] in Amniotic fluid by Molecular genetics method |
| 7073 | b-borrnho |  |  | 103 | 100 | 100% | name | 100 |  |  | N[28] | NEG 74% | B -Borrelia, nukleiinihappo (kval) |  | Blood |  | Borrelia sp DNA [Presence] in Blood by NAA with probe detection |
| 7074 | bakteeri,nukleiinihappo(kval) |  |  | 160 | 110 | 100% | name | 100 |  |  | A[13] | NEG 26% |  |  |  |  | Bacteria DNA [Presence] in Specimen by NAA with probe detection |
| 7075 | bakteerit,nukleiinihappo(kva |  |  | 687 | 506 | 100% | name | 100 |  |  |  | POS 3%, NEG 77% |  |  |  |  | Bacteria DNA [Presence] in Specimen by NAA with probe detection |
| 7076 | baktnho |  |  | 328 | 260 | 100% | name | 100 |  |  | A[25] | POS 22%, NEG 66% |  | -Bakteeri, nukleiinihappo (kval); Bakteeri, nukleiinihappo (kval) |  |  | Bacteria DNA [Presence] in Specimen by NAA with probe detection |
| 7077 | campnho |  |  | 8483 | 5994 | 100% | name | 100 |  |  | N[233];A[104] | POS 4%, NEG 96% |  | Campylobacter, nukleiinihappo (kval) |  |  | Campylobacter sp DNA [Presence] in Specimen by NAA with probe detection |
| 7078 | cv-trinho |  |  | 286 | 258 | 95% | name | 100 |  |  | N[56] |  | Cv-Trisomia, nukleiinihappo (kval) |  | Chorionic villus |  | Trisomy 13 and 18 and 21 [Presence] in Chorionic villus sample by Molecular genetics method |
| 7079 | dermatofyytit,nukleiinihappo |  |  | 383 | 314 | 100% | name | 100 |  |  |  |  |  |  |  |  | Dermatophyte DNA [Presence] in Specimen by NAA with probe detection |
| 7080 | dermatofyytit,nukleiinihappo(kval) |  |  | 290 | 234 | 100% | name | 100 |  |  | N[12] |  |  |  |  |  | Dermatophyte DNA [Presence] in Specimen by NAA with probe detection |
| 7081 | f-baktnho |  |  | 19535 | 15006 | 100% | name | 100 |  |  | N[1161];A[367] | POS <1%, NEG 15% |  | -Bakteeri, nukleiinihappo (kval); Bakteeri, nukleiinihappo (kval) | Feces |  | Bacteria DNA [Presence] in Stool by NAA with probe detection |
| 7082 | f-campnho |  |  | 4121 | 3237 | 100% | name | 100 |  |  | N[138];A[63] | POS 3%, NEG 95% | F -Campylobacter, nukleiinihappo (kval) |  | Feces |  | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection |
| 7083 | f-campylobacter,nukleiinihappo(kval) |  |  | 152 | 117 | 100% | name | 100 |  |  | N[6];A[6] | NEG 92% |  |  | Feces |  | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection |
| 7084 | f-paranho |  |  | 15618 | 11872 | 100% | name | 100 |  |  | N[3482];A[668] | POS <1%, NEG 10% | F -Parasiitit, nukleiinihappo (kval) |  | Feces |  | Parasite DNA [Presence] in Stool by NAA with probe detection |
| 7085 | f-salmnho |  |  | 4247 | 3320 | 100% | name | 100 |  |  | N[231];A[8] | POS <1%, NEG 96% | F -Salmonella, nukleiinihappo (kval) |  | Feces |  | Salmonella sp DNA [Presence] in Stool by NAA with probe detection |
| 7086 | f-salmonella,nukleiinihappo(kval) |  |  | 150 | 117 | 100% | name | 100 |  |  | N[8] |  |  |  | Feces |  | Salmonella sp DNA [Presence] in Stool by NAA with probe detection |
| 7087 | f-shigella,nukleiinihappo(kval) |  |  | 150 | 117 | 100% | name | 100 |  |  | N[8] |  |  |  | Feces |  | Shigella sp DNA [Presence] in Stool by NAA with probe detection |
| 7088 | f-shignho |  |  | 3191 | 2380 | 100% | name | 100 |  |  | N[177];A[6] | NEG 98% | F -Shigella, nukleiinihappo (kval) |  | Feces |  | Shigella sp DNA [Presence] in Stool by NAA with probe detection |
| 7089 | f-vibrioparahaemolyticus,nukleiinihappo(kval) |  |  | 1056 | 751 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Feces |  | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection |
| 7090 | f-vibrioparahaemolyticusnukleiinihappo(kval) |  |  | 101 | 76 | 100% | name | 100 |  |  | N[20] | NEG 100% |  |  | Feces |  | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection |
| 7091 | f-vibriovulnificus,nukleiinihappo(kval) |  |  | 1056 | 751 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Feces |  | Vibrio vulnificus DNA [Presence] in Stool by NAA with probe detection |
| 7092 | f-vibriovulnificusnukleiinihappo(kval) |  |  | 101 | 76 | 100% | name | 100 |  |  | N[20] | NEG 100% |  |  | Feces |  | Vibrio vulnificus DNA [Presence] in Stool by NAA with probe detection |
| 7093 | f-vichnho |  |  | 1722 | 1235 | 100% | name | 100 |  |  | N[65] | NEG 99% | F -Vibrio cholerae, nukleiinihappo (kval) |  | Feces |  | Vibrio cholerae DNA [Presence] in Stool by NAA with probe detection |
| 7094 | f-viruspatogeenit,nukleiinihappo(kval) |  |  | 805 | 592 | 100% | name | 100 |  |  | N[6];A[125] | POS 15%, NEG 3% |  |  | Feces |  | Virus identified in Stool by NAA with probe detection |
| 7095 | f-yersinia,nukleiinihappo(kval) |  |  | 150 | 117 | 100% | name | 100 |  |  | N[8] |  |  |  | Feces |  | Yersinia sp DNA [Presence] in Stool by NAA with probe detection |
| 7096 | f-yersnho |  |  | 3959 | 3106 | 100% | name | 100 |  |  | N[128];A[37] | POS <1%, NEG 97% | F -Yersinia, nukleiinihappo (kval) |  | Feces |  | Yersinia sp DNA [Presence] in Stool by NAA with probe detection |
| 7097 | hepynho |  |  | 179 | 167 | 100% | name | 100 |  |  |  |  |  | -Helicobacter pylori, nukleiinihappo (kval) |  |  | Helicobacter pylori DNA [Presence] in Specimen by NAA with probe detection |
| 7098 | li-baktnho |  |  | 291 | 272 | 100% | name | 100 |  |  | N[87];A[10] |  | Li-Bakteeri, nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Bacteria DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7099 | li-varicella-zostervirus,nukleiinihappo(kval) |  |  | 175 | 153 | 100% | name | 100 |  |  | N[27] |  |  |  | Cerebrospinal fluid |  | Varicella zoster virus DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 7100 | microsporumcanis,nukleiinihappo(kval) |  |  | 149 | 140 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection |
| 7101 | pp-baktnh |  |  | 482 | 421 | 100% | name | 100 |  |  | N[76];A[128] |  | Pp-Bakteeri, nukleiinihappo (kvant), ientasku |  | Periodontal pocket |  | Bacteria DNA [#/volume] in Periodontal pocket by NAA with probe detection |
| 7102 | salmnho |  |  | 8334 | 5876 | 100% | name | 100 |  |  | N[245];A[27] | POS <1%, NEG 99% |  | Salmonella, nukleiinihappo (kval) |  |  | Salmonella sp DNA [Presence] in Specimen by NAA with probe detection |
| 7103 | siennho |  |  | 220 | 195 | 100% | name | 100 |  |  |  |  |  | -Sieni, nukleiinihappo (kval) |  |  | Fungus DNA [Presence] in Specimen by NAA with probe detection |
| 7104 | ts-trinho |  |  | 207 | 199 | 92% | name | 100 |  |  | N[71] |  |  | Trisomia, nukleiinihappo (kval) | Tissue |  | Trisomy 13 and 18 and 21 [Presence] in Tissue by Molecular genetics method |
| 7105 | vibriocholeraenukleiinihappo(kval) |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Vibrio cholerae DNA [Presence] in Specimen by NAA with probe detection |
| 7106 | vibrioparahaemolyticusnukleiinihappo(kval) |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Vibrio parahaemolyticus DNA [Presence] in Specimen by NAA with probe detection |
| 7107 | vibriovulnificusnukleiinihappo(kval) |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Vibrio vulnificus DNA [Presence] in Specimen by NAA with probe detection |
| 7108 | yersnho |  |  | 7803 | 5508 | 100% | name | 100 |  |  | N[248];A[38] | POS <1%, NEG 99% |  | Yersinia, nukleiinihappo (kval) |  |  | Yersinia sp DNA [Presence] in Specimen by NAA with probe detection |

