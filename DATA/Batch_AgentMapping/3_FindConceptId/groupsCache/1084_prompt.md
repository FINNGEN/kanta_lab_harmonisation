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
Here is group 1084.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 1469649 | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3053301 | Helicobacter pylori DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 6,860 |
| 42870504 | Mycoplasma hominis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 60,580 |
| 3020565 | Legionella pneumophila DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 214,260 |
| 3966625 | Legionella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3964758 | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 42868425 | Mycoplasma genitalium DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 320,080 |
| 36306032 | Mycoplasma genitalium DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 1.000 | 20,340 |
| 3002482 | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 170,740 |
| 42868767 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 80,210 |
| 3966163 | Shigella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1617136 | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1616933 | Salmonella sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 42868427 | Trichomonas vaginalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 144,770 |
| 3039962 | Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 78,520 |
| 1617314 | Vibrio vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3031357 | Vibrio parahaemolyticus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 36031318 | Borrelia sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,410 |
| 40764132 | Vibrio cholerae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 78,290 |
| 37020007 | Mycoplasma genitalium DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.995 | 2,260 |
| 42870505 | Ureaplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.978 | 46,570 |
| 37020466 | Trichomonas vaginalis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.976 | 0 |
| 1091162 | Fungus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 647393 | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.972 | 0 |
| 37020818 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.972 | 10,630 |
| 3044820 | Borrelia burgdorferi DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.970 | 9,770 |
| 42870368 | Campylobacter sp DNA.diarrheagenic [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.970 | 88,320 |
| 37020268 | Mycoplasma hominis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.969 | 5,030 |
| 21493466 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.969 | 69,620 |
| 37020575 | Ureaplasma urealyticum DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.969 | 0 |
| 1469765 | Mycoplasma pneumoniae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.967 | 0 |
| 3966289 | Campylobacter jejuni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.967 | 0 |
| 42868424 | Ureaplasma urealyticum+Ureaplasma parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 42868423 | Ureaplasma parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 11,210 |
| 37020188 | Mycoplasma genitalium DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 37019690 | Mycoplasma pneumoniae DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 16,980 |
| 3965358 | Campylobacter coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 36304237 | Mycoplasma pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 1469833 | Legionella pneumophila DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 1761538 | Legionella spp [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 37019853 | Mycoplasma pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 89,710 |
| 1091334 | Ureaplasma urealyticum DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 3027467 | Mycoplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 43,790 |
| 1092379 | Ureaplasma urealyticum DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 40770181 | Legionella micdadei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 3966224 | Campylobacter upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 37020902 | Legionella pneumophila DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 1,350 |
| 36303340 | Legionella pneumophila DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 1092255 | Campylobacter sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 40762897 | Mycoplasma sp+Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 40765198 | Trichomonas vaginalis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.947 | 188,060 |
| 3048762 | Shigella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 87,540 |
| 1469633 | Shigella species+EIEC DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 1091234 | Mycoplasma hominis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 37021540 | Ureaplasma parvum DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 37020896 | Mycoplasma pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.942 | 180,010 |
| 1761645 | Mycoplasma genitalium rRNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.942 | 0 |
| 648686 | Borrelia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.941 | 0 |
| 3033068 | Legionella sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 2,010 |
| 1092359 | Campylobacter sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 21493470 | Yersinia enterocolitica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.939 | 69,620 |
| 1617673 | Vibrio cholerae DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 37021202 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 36305584 | Mycoplasma pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.937 | 314,170 |
| 37020981 | Trichomonas vaginalis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.937 | 3,310 |
| 1091288 | Mycoplasma hominis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 3034672 | Mycoplasma hominis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.937 | 34,810 |
| 36304050 | Mycoplasma genitalium DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1091702 | Ureaplasma parvum DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 1616367 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 1761869 | Mycoplasma genitalium rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 37019632 | Legionella pneumophila DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 7,490 |
| 1470006 | Mycoplasma genitalium DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 36306023 | Mycoplasma genitalium DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.933 | 5,030 |
| 3032674 | Salmonella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 87,540 |
| 1469541 | Mycoplasma hominis DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 1761788 | Trichomonas vaginalis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.931 | 0 |
| 1091533 | Mycoplasma genitalium DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 21493468 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.929 | 69,620 |
| 1259858 | Legionella pneumophila DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 37020464 | Mycoplasma hominis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 1175208 | Trichomonas vaginalis DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 1091545 | Mycoplasma hominis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 36305704 | Legionella pneumophila DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 21493467 | Salmonella enterica+bongori DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.924 | 75,190 |
| 1092337 | Mycoplasma hominis DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 37019507 | Mycoplasma genitalium DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 21492661 | Salmonella sp rpoD gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.921 | 3,320 |
| 649062 | Plesiomonas shigelloides and aeromonas sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.920 | 0 |
| 1176156 | Helicobacter pylori DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.919 | 0 |
| 3965762 | Borrelia miyamotoi DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 1091300 | Yersinia enterocolitica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 0 |
| 646355 | Mycoplasma sp DNA [Presence] in Urine by NAA with probe detection | LOINC | FALSE |  | 0.917 | 0 |
| 3045342 | Trichomonas vaginalis rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 1,468,660 |
| 3031478 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 170,410 |
| 1175949 | Helicobacter pylori DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 1469742 | Trichomonas vaginalis DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 645848 | Vibrio sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.915 | 0 |
| 21493362 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.913 | 69,640 |
| 21493469 | Vibrio cholerae DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.913 | 69,620 |
| 1091135 | Borreliella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 21493559 | Salmonella sp invA+fliC genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3965193 | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 3028372 | Borrelia burgdorferi DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.909 | 12,120 |
| 1259506 | Borrelia recurrentis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 21493883 | Salmonella sp spaO gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.908 | 53,660 |
| 1091428 | Vibrio cholerae DNA [Presence] in Specimen | LOINC | TRUE |  | 0.908 | 0 |
| 3965981 | Microsporum ferrugineum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 40764129 | Campylobacter jejuni DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 1,550 |
| 1176317 | Borrelia sp DNA [Presence] in Tick by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 1469822 | Escherichia coli shiga-like toxin DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.905 | 0 |
| 21492663 | Yersinia enterocolitica recN gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.904 | 54,340 |
| 40764131 | Salmonella enterica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 48,390 |
| 1092427 | Trichomonas vaginalis DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 3005261 | Borrelia burgdorferi DNA [Presence] in Blood by Probe with amplification | LOINC | TRUE |  | 0.900 | 1,210 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 3037610 | Borrelia burgdorferi DNA [Presence] in Body fluid by NAA with probe detection | LOINC | TRUE |  | 0.898 | 3,090 |
| 3029521 | Vibrio sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 78,350 |
| 37020653 | Trichomonas vaginalis DNA [Presence] in Vaginal fluid by Probe | LOINC | TRUE |  | 0.895 | 0 |
| 3040015 | Vibrio cholerae toxin ctx gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 1,410 |
| 1091454 | Yersinia pseudotuberculosis complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 3966738 | Aeromonas hydrophila DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 3050126 | Yersinia sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.879 | 87,540 |
| 3965975 | Dermatophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 1175636 | Fungal 18s rRNA gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 3033060 | Aspergillus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.869 | 11,700 |
| 1176217 | Fungal ITS region [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.865 | 0 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.862 | 0 |
| 3965179 | Scopulariopsis brevicaulis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.861 | 0 |
| 3964675 | Candida albicans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.860 | 0 |
| 1092166 | Saccharomyces sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.860 | 0 |
| 3965777 | Cryptococcus neoformans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.859 | 0 |
| 40765215 | Aspergillus fumigatus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.859 | 0 |
| 1092116 | Bacteria DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.859 | 0 |
| 3965391 | Trichophyton erinacei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.852 | 0 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.851 | 0 |
| 3965159 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.850 | 0 |
| 3965321 | Trichophyton mentagrophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.848 | 0 |
| 3965492 | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.846 | 0 |
| 3965977 | Trichophyton equinum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.845 | 0 |
| 1091779 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Specimen | LOINC | TRUE |  | 0.843 | 0 |
| 1091590 | Haemophilus haemolyticus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.832 | 0 |
| 40764165 | Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.829 | 28,060 |
| 36303493 | Brachyspira pilosicoli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.826 | 0 |
| 1092209 | Streptococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.826 | 0 |
| 3031418 | Chromosome 12p tetrasomy [Presence] in Fixed tissue by Molecular genetics method | LOINC | TRUE |  | 0.809 | 0 |
| 40766805 | Cells counted [#] in Chorionic villus sample by Molecular genetics method | LOINC | TRUE | 1 | 0.796 | 8,910 |
| 40766802 | Cells analyzed [#] in Chorionic villus sample by Molecular genetics method | LOINC | TRUE | 1 | 0.786 | 0 |
| 3025864 | Chromosome 21 trisomy [Presence] in Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.778 | 6,060 |
| 3028368 | Chromosome 9 trisomy [Presence] in Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.770 | 0 |
| 3027237 | Chromosome 7 trisomy [Presence] in Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.760 | 0 |
| 3051038 | Chromosome [Identifier] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.759 | 20,870 |
| 40760148 | Fetal chromosome 13+18+21+X+Y aneuploidy in Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.758 | 0 |
| 3027839 | Chromosome 8 trisomy [Presence] in Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.757 | 0 |
| 3043308 | 1p chromosome deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.756 | 0 |
| 3023305 | Chromosome 12 trisomy [Presence] in Blood or Tissue by Cytogenetics | LOINC | TRUE |  | 0.756 | 0 |
| 3046258 | 19q chromosome deletion [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.749 | 0 |
| 46234915 | Chromosome uniparental disomy [Identifier] in Amniotic fluid or Chorionic villus sample by Molecular genetics method Narrative | LOINC | TRUE |  | 0.739 | 0 |
| 42527802 | Chromosome 21 aneuploidy [Presence] in Amniotic fluid or Chorionic villus sample by FISH | LOINC | TRUE |  | 0.737 | 0 |
| 46236725 | Fetal Chromosome 21 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.737 | 0 |
| 40766803 | ISCN band level [#] in Chorionic villus sample Qualitative by Molecular genetics method | LOINC | TRUE |  | 0.736 | 0 |
| 40766804 | Karyotype [Identifier] in Chorionic villus sample Narrative | LOINC | TRUE |  | 0.736 | 0 |
| 40766801 | Cells karyotyped.total [#] in Chorionic villus sample | LOINC | TRUE | 1 | 0.733 | 0 |
| 42527801 | Chromosome X aneuploidy [Presence] in Amniotic fluid or Chorionic villus sample by FISH | LOINC | TRUE |  | 0.728 | 0 |
| 46236727 | Fetal Chromosome 13 trisomy [Presence] based on Plasma cell-free DNA by Sequencing | LOINC | TRUE |  | 0.726 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3765 | -leginho |  |  | 451 | 407 | 100% | name | 100 |  |  | N[164];A[19] | NEG 4% | -Legionella, nukleiinihappo (kval) |  |  |  | Legionella sp DNA [Presence] in Specimen by NAA with probe detection |
| 3766 | -legionella,nukleiinihappo(kval) |  |  | 118 | 111 | 100% | name | 100 |  |  |  |  |  |  |  |  | Legionella sp DNA [Presence] in Specimen by NAA with probe detection |
| 3767 | -legionellapneumophila,nukleiinihappo(kval) |  |  | 134 | 107 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Legionella pneumophila DNA [Presence] in Specimen by NAA with probe detection |
| 3768 | -sieni,nukleiinihappo(kval) |  |  | 114 | 104 | 100% | name | 100 |  |  | A[8] |  |  |  |  |  | Fungi DNA [Presence] in Specimen by NAA with probe detection |
| 3769 | -sieninukleiinihappo |  |  | 203 | 192 | 100% | name | 100 |  |  |  |  |  |  |  |  | Fungi DNA [Presence] in Specimen by NAA with probe detection |
| 3770 | b-borrnho |  |  | 103 | 100 | 100% | name | 100 |  |  | N[28] | NEG 74% | B -Borrelia, nukleiinihappo (kval) |  | Blood |  | Borrelia sp DNA [Presence] in Blood by NAA with probe detection |
| 3771 | cv-trinho |  |  | 286 | 258 | 95% | name | 100 |  |  | N[56] |  | Cv-Trisomia, nukleiinihappo (kval) |  | Chorionic villus |  | Trisomy [Presence] in Chorionic villus sample by Molecular genetics method |
| 3772 | f-campylobacter,nukleiinihappo(kval) |  |  | 152 | 117 | 100% | name | 100 |  |  | N[6];A[6] | NEG 92% |  |  | Feces |  | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection |
| 3773 | f-plesiomonasshigelloides,nukleiinihappo(kval) |  |  | 140 | 112 | 100% | name | 100 |  |  | N[8] |  |  |  | Feces |  | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection |
| 3774 | f-salmonella,nukleiinihappo(kval) |  |  | 150 | 117 | 100% | name | 100 |  |  | N[8] |  |  |  | Feces |  | Salmonella sp DNA [Presence] in Stool by NAA with probe detection |
| 3775 | f-shigella,nukleiinihappo(kval) |  |  | 150 | 117 | 100% | name | 100 |  |  | N[8] |  |  |  | Feces |  | Shigella sp DNA [Presence] in Stool by NAA with probe detection |
| 3776 | f-vibrioparahaemolyticusnukleiinihappo(kval) |  |  | 101 | 76 | 100% | name | 100 |  |  | N[20] | NEG 100% |  |  | Feces |  | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection |
| 3777 | f-vibriovulnificusnukleiinihappo(kval) |  |  | 101 | 76 | 100% | name | 100 |  |  | N[20] | NEG 100% |  |  | Feces |  | Vibrio vulnificus DNA [Presence] in Stool by NAA with probe detection |
| 3778 | f-yersinia,nukleiinihappo(kval) |  |  | 150 | 117 | 100% | name | 100 |  |  | N[8] |  |  |  | Feces |  | Yersinia sp DNA [Presence] in Stool by NAA with probe detection |
| 3779 | hepynho |  |  | 179 | 167 | 100% | name | 100 |  |  |  |  |  | -Helicobacter pylori, nukleiinihappo (kval) |  |  | Helicobacter pylori DNA [Presence] in Specimen by NAA with probe detection |
| 3780 | legionellapneumoniaenukleiinihappo(kval) |  |  | 414 | 365 | 100% | name | 100 |  |  |  | NEG 77% |  |  |  |  | Legionella pneumophila DNA [Presence] in Specimen by NAA with probe detection |
| 3781 | legionellapneumophila,nukleiinihappo(kval),osatutkimus |  |  | 109 | 91 | 100% | name | 100 |  |  |  |  |  |  |  |  | Legionella pneumophila DNA [Presence] in Specimen by NAA with probe detection |
| 3782 | lepnnho |  |  | 121 | 115 | 100% | name | 100 |  |  |  |  |  | -Legionella pneumophila, nukleiinihappo (kval) |  |  | Legionella pneumophila DNA [Presence] in Specimen by NAA with probe detection |
| 3783 | microsporumcanis,nukleiinihappo(kval) |  |  | 149 | 140 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection |
| 3784 | mycoplasmagenitalium,nukleiinihappo(kval) |  |  | 140 | 90 | 100% | name | 100 |  |  | N[70];A[8] | POS 6%, NEG 63% |  |  |  |  | Mycoplasma genitalium DNA [Presence] in Specimen by NAA with probe detection |
| 3785 | mycoplasmahominis,nukleiinihappo(kval) |  |  | 122 | 106 | 100% | name | 100 |  |  | N[19] | NEG 90% |  |  |  |  | Mycoplasma hominis DNA [Presence] in Specimen by NAA with probe detection |
| 3786 | mycoplasmapneumoniae,nukleiinihaponosoit(kval) |  |  | 407 | 324 | 100% | name | 100 |  |  | A[15] | NEG 35% |  |  |  |  | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3787 | mycoplasmapneumoniae,nukleiinihappo(kval.) |  |  | 116 | 80 | 100% | name | 100 |  |  |  | NEG 93% |  |  |  |  | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3788 | mygenho |  |  | 193 | 176 | 100% | name | 100 |  |  |  | NEG 96% |  | -Mycoplasma genitalium, nukleiinihappo (kval) |  |  | Mycoplasma genitalium DNA [Presence] in Specimen by NAA with probe detection |
| 3789 | siennho |  |  | 220 | 195 | 100% | name | 100 |  |  |  |  |  | -Sieni, nukleiinihappo (kval) |  |  | Fungi DNA [Presence] in Specimen by NAA with probe detection |
| 3790 | trichomonasvaginalis,nukleiinihappo(kval) |  |  | 127 | 109 | 100% | name | 100 |  |  | N[19] | NEG 91% |  |  |  |  | Trichomonas vaginalis DNA [Presence] in Specimen by NAA with probe detection |
| 3791 | ts-trinho |  |  | 207 | 199 | 92% | name | 100 |  |  | N[71] |  |  | Trisomia, nukleiinihappo (kval) | Tissue |  | Trisomy [Presence] in Tissue by Molecular genetics method |
| 3792 | u-mygenho |  |  | 325 | 257 | 100% | name | 100 |  |  | N[128];A[9] | POS 16%, NEG 81% |  | -Mycoplasma genitalium, nukleiinihappo (kval) | Urine |  | Mycoplasma genitalium DNA [Presence] in Urine by NAA with probe detection |
| 3793 | ureaplasmaurealyticum,nukleiinihappo(kval) |  |  | 123 | 106 | 100% | name | 100 |  |  | N[19];A[7] | POS 7%, NEG 88% |  |  |  |  | Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection |
| 3794 | ururnho |  |  | 196 | 178 | 100% | name | 100 |  |  | A[10] | POS 11%, NEG 77% |  | -Ureaplasma urealyticum, nukleiinihappo (kval) |  |  | Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection |
| 3795 | vibriocholeraenukleiinihappo(kval) |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Vibrio cholerae DNA [Presence] in Specimen by NAA with probe detection |
| 3796 | vibrioparahaemolyticusnukleiinihappo(kval) |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Vibrio parahaemolyticus DNA [Presence] in Specimen by NAA with probe detection |
| 3797 | vibriovulnificusnukleiinihappo(kval) |  |  | 128 | 84 | 100% | name | 100 |  |  |  |  |  |  |  |  | Vibrio vulnificus DNA [Presence] in Specimen by NAA with probe detection |

