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
Here is group 1033.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3037875 | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 49,960 |
| 3006093 | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,446,550 |
| 3024950 | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 1.000 | 730,630 |
| 3031478 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 170,410 |
| 3966351 | Clostridioides difficile DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 40764128 | Clostridioides difficile DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 13,720 |
| 42868766 | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,340 |
| 37020300 | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3965492 | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1988720 | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 40764127 | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,140 |
| 3044938 | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 704,380 |
| 3038288 | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 706,020 |
| 3964758 | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1988730 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3044254 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 666,060 |
| 42868427 | Trichomonas vaginalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 144,770 |
| 1617314 | Vibrio vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1175462 | Candida sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 2,710 |
| 1988643 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 42870504 | Mycoplasma hominis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 60,580 |
| 40764165 | Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 28,060 |
| 42868423 | Ureaplasma parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 11,210 |
| 40764141 | Human papilloma virus 45 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.992 | 0 |
| 40764134 | Human papilloma virus 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.992 | 331,840 |
| 40764133 | Human papilloma virus 16 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.992 | 332,100 |
| 3051552 | Clostridioides difficile toxin genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.989 | 5,518,630 |
| 3024270 | Haemophilus influenzae A DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.988 | 1,110 |
| 3005156 | Respiratory syncytial virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.984 | 59,790 |
| 648164 | Haemophilus influenzae E DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.982 | 0 |
| 649183 | Haemophilus influenzae F DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 645732 | Haemophilus influenzae D DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 646127 | Influenza virus B RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 1469897 | Bordetella parapertussis DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.977 | 0 |
| 37020466 | Trichomonas vaginalis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.976 | 0 |
| 3964675 | Candida albicans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 21493351 | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.975 | 14,420 |
| 21493348 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.975 | 8,850 |
| 37019810 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 1988089 | Influenza virus A N1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 0 |
| 21493349 | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.974 | 14,420 |
| 40765199 | Influenza virus A+B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 54,600 |
| 646649 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.973 | 0 |
| 1091951 | Staphylococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 1091113 | Influenza virus B RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 0 |
| 21493475 | Entamoeba histolytica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.971 | 69,620 |
| 1092096 | Chlamydia trachomatis L1 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.971 | 0 |
| 648689 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.970 | 0 |
| 3024794 | Haemophilus influenzae B DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.970 | 13,600 |
| 647158 | Influenza virus A RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.970 | 0 |
| 37020268 | Mycoplasma hominis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.969 | 5,030 |
| 3024421 | Chlamydia trachomatis DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.967 | 70,120 |
| 37020511 | Human papilloma virus 18 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 37021152 | Respiratory syncytial virus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 1,529,540 |
| 46236265 | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.965 | 0 |
| 37021540 | Ureaplasma parvum DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.964 | 0 |
| 3012477 | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.964 | 171,820 |
| 37020661 | Human papilloma virus 16 DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 3000108 | Respiratory syncytial virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 59,780 |
| 1469830 | Clostridioides difficile toxin A DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 42870505 | Ureaplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 46,570 |
| 44816714 | Clostridioides difficile toxin B tcdB gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.963 | 303,690 |
| 42868547 | Human papilloma virus 16 and 18 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 5,960 |
| 3039962 | Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 78,520 |
| 1469884 | Haemophilus influenzae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 1091042 | Respiratory syncytial virus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 36203323 | Respiratory syncytial virus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 263,600 |
| 37020392 | Chlamydophila pneumoniae DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 16,990 |
| 3030120 | Influenza virus A H1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 96,550 |
| 37021252 | Influenza virus B RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 10,706,190 |
| 1469781 | Clostridioides difficile toxin B DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 42868508 | Klebsiella oxytoca DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.958 | 17,460 |
| 42868424 | Ureaplasma urealyticum+Ureaplasma parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 1091948 | Chlamydia trachomatis L3 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 1469864 | Clostridioides difficile toxin A+B DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 36203322 | Influenza virus B RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 181,810 |
| 37019602 | Bordetella parapertussis DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 1,450 |
| 3020115 | Chlamydia trachomatis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.957 | 28,050 |
| 37020101 | Chlamydophila pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 1176171 | Respiratory syncytial virus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 3051893 | Chlamydia trachomatis L2 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 40761091 | Influenza virus A H2 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 648705 | Haemophilus influenzae C DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.956 | 0 |
| 21493566 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 36306047 | Chlamydophila pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 1259863 | Entamoeba hartmanni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 37021179 | Bordetella parapertussis DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 1091344 | Haemophilus parainfluenzae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 3030560 | Chlamydia sp DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.953 | 367,850 |
| 1091443 | Influenza virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 36203321 | Influenza virus A RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 191,140 |
| 3034972 | Bordetella parapertussis DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.951 | 996,720 |
| 3036107 | Influenza virus A H5 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 42868635 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3965992 | Candida parapsilosis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 1091626 | Ureaplasma parvum DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 3047713 | Influenza virus A cDNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.949 | 102,220 |
| 36031312 | Human papilloma virus 45 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 36660466 | Haemophilus influenzae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3965617 | Respiratory syncytial virus A RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 40765198 | Trichomonas vaginalis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.947 | 188,060 |
| 3030134 | Influenza virus B RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.947 | 392,430 |
| 3034878 | Chlamydia sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 14,480 |
| 1091764 | Bordetella parapertussis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 1091234 | Mycoplasma hominis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 1617136 | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 1091048 | Respiratory syncytial virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 36304919 | Influenza virus B RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3004275 | Chlamydia trachomatis DNA [Presence] in Conjunctival specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 1259851 | Entamoeba coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3036500 | Entamoeba histolytica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 57,840 |
| 37019511 | Chlamydophila pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.943 | 180,020 |
| 37021002 | Bordetella parapertussis DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 3029511 | Human papilloma virus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.942 | 170,440 |
| 1002284 | Klebsiella pneumoniae DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.942 | 3,840 |
| 1175825 | Sexually transmitted pathogens panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.942 | 7,900 |
| 36304484 | Chlamydophila pneumoniae DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.942 | 0 |
| 1469600 | Bordetella pertussis DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 3966151 | Candida krusei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 1175408 | Cryptococcus sp rRNA gene [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 46236100 | Human papilloma virus 16 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.940 | 1,887,370 |
| 1091702 | Ureaplasma parvum DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.940 | 0 |
| 37021202 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 36303621 | Chlamydophila pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.939 | 314,180 |
| 46236101 | Human papilloma virus 18 DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.938 | 1,887,060 |
| 3965007 | Candida tropicalis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 3045281 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.937 | 48,860 |
| 37020981 | Trichomonas vaginalis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.937 | 3,310 |
| 1091288 | Mycoplasma hominis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 40766162 | Bordetella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 6,000 |
| 3034672 | Mycoplasma hominis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.937 | 34,810 |
| 1091221 | Influenza virus B RNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 40764157 | Human papilloma virus 56 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 46235759 | Influenza virus B RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.936 | 205,840 |
| 40764140 | Human papilloma virus 44 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 3965660 | Candida lusitaniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 40764160 | Klebsiella pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 17,210 |
| 3964610 | Candida guilliermondii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 40764135 | Human papilloma virus 26 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 37020575 | Ureaplasma urealyticum DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 40764156 | Human papilloma virus 42 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 36031325 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 1469541 | Mycoplasma hominis DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 3020200 | Chlamydia trachomatis DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.931 | 206,130 |
| 1761788 | Trichomonas vaginalis DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.931 | 0 |
| 1989313 | Klebsiella pneumoniae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 40764166 | Staphylococcus epidermidis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3965975 | Dermatophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 36204250 | Human papilloma virus 16 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3964667 | Candida glabrata DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 645339 | Human papilloma virus 16 E6+E7 mRNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.929 | 0 |
| 21493563 | Entamoeba histolytica 18S rRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.929 | 28,780 |
| 36204423 | Klebsiella pneumoniae DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.929 | 8,060 |
| 1988916 | Cryptococcus gattii+neoformans DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 36204252 | Human papilloma virus 18 DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 21493465 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.929 | 41,580 |
| 3049703 | Chlamydia trachomatis DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.928 | 2,700 |
| 3042515 | Neisseria meningitidis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.928 | 6,820 |
| 37020464 | Mycoplasma hominis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 1175208 | Trichomonas vaginalis DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 3031356 | Chlamydia trachomatis rRNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.927 | 304,060 |
| 1617673 | Vibrio cholerae DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.926 | 0 |
| 21493468 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.925 | 69,620 |
| 1091545 | Mycoplasma hominis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 3036736 | Chlamydia trachomatis+Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.925 | 32,420 |
| 3966113 | Candida dubliniensis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 1092337 | Mycoplasma hominis DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 40765197 | Candida sp DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.923 | 202,810 |
| 36304170 | Clostridioides difficile BI-NAP1-027 strain DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.922 | 154,290 |
| 3030388 | Neisseria meningitidis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 4,010 |
| 1091672 | Ureaplasma parvum DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 1469597 | Chlamydophila pneumoniae DNA [Presence] in Sputum by NAA with non-probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 1092379 | Ureaplasma urealyticum DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 40764147 | Human papilloma virus 66 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 3966166 | Staphylococcus aureus DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 37020039 | Entamoeba histolytica DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 40764145 | Human papilloma virus 58 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.919 | 0 |
| 645620 | Chlamydophila pneumoniae DNA [Presence] in Bronchoalveolar aspirate by NAA with non-probe detection | LOINC | FALSE |  | 0.918 | 0 |
| 3045342 | Trichomonas vaginalis rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 1,468,660 |
| 1989131 | Staphylococcus aureus DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 3966223 | Trichophyton eriotrephon DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 1469742 | Trichomonas vaginalis DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 37021472 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis DNA panel - Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 645848 | Vibrio sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.915 | 0 |
| 37019579 | Human papilloma virus DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.915 | 0 |
| 42868636 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Urethra by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 40764143 | Human papilloma virus 52 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 40764142 | Human papilloma virus 51 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 46235542 | Methicillin susceptible Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 63,560 |
| 40764136 | Human papilloma virus 31 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.913 | 0 |
| 40764138 | Human papilloma virus 35 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.912 | 0 |
| 3033989 | Chlamydia sp DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 37021170 | Staphylococcus aureus DNA [Presence] in Nose by NAA with probe detection | LOINC | TRUE |  | 0.911 | 3,190 |
| 3027467 | Mycoplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 43,790 |
| 3965193 | Microsporum audouinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 3966568 | Human papilloma virus 18 DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.909 | 0 |
| 3964818 | Klebsiella pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.909 | 0 |
| 37020591 | Staphylococcus aureus DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.909 | 1,280 |
| 1259931 | Blastomyces sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 1469846 | Klebsiella pneumoniae DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 3964938 | Trichophyton interdigitale DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 3965321 | Trichophyton mentagrophytes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 1259979 | Histoplasma sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.908 | 0 |
| 3965981 | Microsporum ferrugineum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 1259632 | Coccidioides sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 36659962 | Klebsiella pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 3043533 | Chlamydia trachomatis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.905 | 148,510 |
| 36659989 | Staphylococcus aureus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.905 | 0 |
| 1092209 | Streptococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.905 | 0 |
| 645864 | Human papilloma virus 18+45 E6+E7 mRNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.904 | 0 |
| 3965727 | Trichophyton rubrum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 1002168 | Neisseria meningitidis DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.903 | 0 |
| 3965648 | Trichophyton tonsurans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.902 | 0 |
| 1001702 | Klebsiella oxytoca DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.902 | 2,500 |
| 40764144 | Human papilloma virus 53 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.901 | 0 |
| 1092427 | Trichomonas vaginalis DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 1470026 | Neisseria meningitidis DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 1988421 | Klebsiella aerogenes DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 21493469 | Vibrio cholerae DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.899 | 69,620 |
| 3965777 | Cryptococcus neoformans DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 1091209 | Haemophilus influenzae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 3964624 | Trichophyton schoenleinii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 3966334 | Trichophyton quinckeanum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.898 | 0 |
| 3039777 | Haemophilus influenzae B DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 3001391 | Mycobacterium sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.897 | 0 |
| 21493347 | Cryptococcus gattii+neoformans DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.896 | 14,420 |
| 42868637 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Cervix by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 40766734 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.895 | 354,370 |
| 37020653 | Trichomonas vaginalis DNA [Presence] in Vaginal fluid by Probe | LOINC | TRUE |  | 0.895 | 0 |
| 1988899 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.895 | 0 |
| 3965357 | Trichophyton bullosum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 3031996 | Naegleria fowleri DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 42868638 | Chlamydia trachomatis and Neisseria gonorrhoeae rRNA panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 1616586 | Haemophilus influenzae DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 1988744 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 1617620 | Staphylococcus aureus DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 37020949 | Neisseria meningitidis DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.891 | 0 |
| 3053312 | Staphylococcus aureus Panton-Valentine leukocidin gene [Presence] in Isolate or Specimen by Molecular genetics method | LOINC | TRUE |  | 0.889 | 0 |
| 1092180 | Entamoeba histolytica DNA [Presence] in Stool | LOINC | TRUE |  | 0.889 | 0 |
| 1617148 | Escherichia coli DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 1988894 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 1616730 | Entamoeba moshkovskii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.887 | 0 |
| 1469787 | Haemophilus influenzae DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.886 | 0 |
| 36203226 | Neisseria meningitidis DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.885 | 18,730 |
| 1091501 | Haemophilus influenzae DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 42868763 | Blastocystis hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 44817210 | Neisseria meningitidis serogroup C DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 1616993 | Bacteroides fragilis DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 1092454 | Clostridium perfringens DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.880 | 0 |
| 3027858 | Mycobacterium tuberculosis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.878 | 1,540 |
| 1989638 | Mycoplasma pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.877 | 0 |
| 37020459 | Cryptococcus neoformans DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.876 | 1,150 |
| 3966170 | Clostridioides difficile toxin A+B DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 1617258 | Pseudomonas aeruginosa DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.874 | 0 |
| 3031357 | Vibrio parahaemolyticus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.873 | 0 |
| 36305080 | Acanthamoeba sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.871 | 0 |
| 1616482 | Peptostreptococcus anaerobius DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.871 | 0 |
| 1617029 | Streptococcus sp DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 3966738 | Aeromonas hydrophila DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 21493350 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.869 | 14,420 |
| 3044874 | Borrelia burgdorferi DNA [Presence] in Synovial fluid by NAA with probe detection | LOINC | TRUE |  | 0.867 | 0 |
| 21493352 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.865 | 14,420 |
| 40764146 | Human papilloma virus 59 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.863 | 0 |
| 1616471 | Proteus sp DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.863 | 0 |
| 36305477 | Microsporidia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.858 | 0 |
| 1616546 | Streptococcus agalactiae DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.856 | 0 |
| 1617213 | Serratia marcescens DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.856 | 0 |
| 3965391 | Trichophyton erinacei DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.852 | 0 |
| 1989596 | Streptococcus pyogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.850 | 0 |
| 37020937 | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.850 | 0 |
| 21493353 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.849 | 14,420 |
| 1175392 | Giardia sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.848 | 0 |
| 3965977 | Trichophyton equinum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.845 | 0 |
| 1616599 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.837 | 0 |
| 1989494 | Urinary tract pathogens panel - Urine by NAA with probe detection | LOINC | TRUE |  | 0.834 | 0 |
| 46234883 | Staphylococcus aureus sau3AI gene [Presence] in Swab specimen by NAA with probe detection | LOINC | TRUE |  | 0.825 | 0 |
| 42869541 | Staphylococcus aureus exfoliative toxin A eta gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.819 | 0 |
| 3047049 | Staphylococcus aureus toxic shock syndrome toxin gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.817 | 0 |
| 46234878 | Streptococcus pneumoniae nanA gene [Presence] in Swab specimen by NAA with probe detection | LOINC | TRUE |  | 0.806 | 0 |
| 3032699 | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.796 | 3,640 |
| 3965719 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.793 | 0 |
| 37019758 | Vaginal pathogens panel - Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.782 | 0 |
| 36031817 | Treponema pallidum and Haemophilus ducreyi and Herpes simplex virus DNA panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.778 | 0 |
| 1091701 | Chlamydia trachomatis and Neisseria gonorrhoeae and Trichomonas vaginalis rRNA panel - Vagina by NAA with probe detection | LOINC | TRUE |  | 0.767 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1443 | -bparnho |  |  | 314 | 276 | 100% | name | 100 |  |  | N[13] | NEG 98% |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 1444 | -canho |  |  | 202 | 190 | 100% | name | 100 |  |  |  | NEG 73% |  |  |  |  | Candida sp DNA [Presence] in Specimen by NAA with probe detection |
| 1445 | -chpnnh |  |  | 162 | 108 | 100% | name | 100 |  |  |  | NEG 100% |  |  |  |  | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 1446 | -ctjtnho |  |  | 337 | 194 | 100% | name | 100 |  |  | N[115] |  |  |  |  |  | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection |
| 1447 | -ctnho |  |  | 128 | 124 | 100% | name | 100 |  |  |  |  |  |  |  |  | Chlamydia trachomatis DNA [Presence] in Specimen by NAA with probe detection |
| 1448 | -epflnho |  |  | 487 | 473 | 100% | name | 100 |  |  | N[8] |  |  |  |  |  | Epidermophyton floccosum DNA [Presence] in Specimen by NAA with probe detection |
| 1449 | -hinfnho |  |  | 311 | 274 | 100% | name | 100 |  |  | N[11] | POS 5%, NEG 93% |  |  |  |  | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection |
| 1450 | -hr16nho |  |  | 259 | 170 | 100% | name | 100 |  |  | N[11];A[7] | NEG 92% |  |  |  |  | Human papillomavirus 16 DNA [Presence] in Specimen by NAA with probe detection |
| 1451 | -hr18nho |  |  | 260 | 171 | 100% | name | 100 |  |  | N[11] |  |  |  |  |  | Human papillomavirus 18 DNA [Presence] in Specimen by NAA with probe detection |
| 1452 | -hr45nho |  |  | 242 | 206 | 100% | name | 100 |  |  |  | POS 6%, NEG 94% |  |  |  |  | Human papillomavirus 45 DNA [Presence] in Specimen by NAA with probe detection |
| 1453 | -hranho |  |  | 242 | 206 | 100% | name | 100 |  |  |  | POS 19%, NEG 81% |  |  |  |  | Human papillomavirus high risk group A DNA [Presence] in Specimen by NAA with probe detection |
| 1454 | -hrbnho |  |  | 242 | 206 | 100% | name | 100 |  |  |  | POS 15%, NEG 85% |  |  |  |  | Human papillomavirus high risk group B DNA [Presence] in Specimen by NAA with probe detection |
| 1455 | -hrnho |  |  | 191 | 130 | 100% | name | 100 |  |  | N[9];A[11] | NEG 77% |  |  |  |  | Human papillomavirus high risk DNA [Presence] in Specimen by NAA with probe detection |
| 1456 | -inanho |  |  | 356 | 325 | 100% | name | 100 |  |  |  | NEG 88% |  |  |  |  | Influenza virus A RNA [Presence] in Specimen by NAA with probe detection |
| 1457 | -inbnho |  |  | 356 | 325 | 100% | name | 100 |  |  | A[7] | NEG 97% |  |  |  |  | Influenza virus B RNA [Presence] in Specimen by NAA with probe detection |
| 1458 | -micanho |  |  | 498 | 485 | 100% | name | 100 |  |  | N[7] |  |  |  |  |  | Microsporum canis DNA [Presence] in Specimen by NAA with probe detection |
| 1459 | -myhonho |  |  | 496 | 386 | 100% | name | 100 |  |  | N[12];A[13] | POS 11%, NEG 76% |  |  |  |  | Mycoplasma hominis DNA [Presence] in Specimen by NAA with probe detection |
| 1460 | -nivenho |  |  | 138 | 127 | 100% | name | 100 |  |  | N[16];A[31] |  |  |  |  |  | Bacteria DNA [Presence] in Synovial fluid by NAA with probe detection |
| 1461 | -pvlnho |  |  | 140 | 87 | 100% | name | 100 |  |  | N[31] |  |  |  |  |  | Staphylococcus aureus Panton-Valentine leukocidin gene [Presence] in Specimen by NAA with probe detection |
| 1462 | -rsnho |  |  | 304 | 275 | 100% | name | 100 |  |  |  | NEG 29% |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 1463 | -staunho |  |  | 183 | 176 | 100% | name | 100 |  |  | A[33] |  |  |  |  |  | Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection |
| 1464 | -stinho |  |  | 348 | 279 | 100% | name | 100 |  |  |  |  |  |  |  |  | Sexually transmitted organism panel - Specimen by NAA with probe detection |
| 1465 | -urpanho |  |  | 496 | 386 | 100% | name | 100 |  |  | N[12];A[32] | POS 30%, NEG 57% |  |  |  |  | Ureaplasma parvum DNA [Presence] in Specimen by NAA with probe detection |
| 1466 | b-kpnenho |  |  | 129 | 109 | 100% | name | 100 |  |  | A[6] | NEG 94% |  |  | Blood |  | Klebsiella pneumoniae DNA [Presence] in Blood by NAA with probe detection |
| 1467 | cldinho |  |  | 111 | 87 | 100% | name | 100 |  |  |  |  |  |  |  |  | Clostridioides difficile DNA [Presence] in Specimen by NAA with probe detection |
| 1468 | f-cdltnho |  |  | 434 | 295 | 100% | name | 100 |  |  | N[423] | NEG 5% |  |  | Feces |  | Clostridioides difficile toxin gene [Presence] in Stool by NAA with probe detection |
| 1469 | f-cidtnho |  |  | 122 | 87 | 100% | name | 100 |  |  |  | POS 10%, NEG 90% |  |  | Feces |  | Clostridioides difficile toxin gene [Presence] in Stool by NAA with probe detection |
| 1470 | f-cldnhok |  |  | 207 | 157 | 100% | name | 100 |  |  |  | NEG 85% |  |  | Feces |  | Clostridioides difficile DNA [Presence] in Stool by NAA with probe detection |
| 1471 | f-dienho |  |  | 246 | 222 | 100% | name | 100 |  |  |  | NEG 85% |  |  | Feces |  | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection |
| 1472 | f-difrnho |  |  | 431 | 371 | 100% | name | 100 |  |  | N[14];A[23];AA[13] | POS 12%, NEG 85% |  |  | Feces |  | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection |
| 1473 | f-entanho |  |  | 259 | 235 | 100% | name | 100 |  |  | N[8] |  |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 1474 | f-vvulho |  |  | 118 | 82 | 100% | name | 100 |  |  |  |  |  |  | Feces |  | Vibrio vulnificus DNA [Presence] in Stool by NAA with probe detection |
| 1475 | f-vvulnho |  |  | 435 | 364 | 100% | name | 100 |  |  | N[6] | NEG 98% |  |  | Feces |  | Vibrio vulnificus DNA [Presence] in Stool by NAA with probe detection |
| 1476 | li-crypnho |  |  | 358 | 327 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Cryptococcus sp DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 1477 | li-eck1nho |  |  | 229 | 215 | 100% | name | 100 |  |  |  | NEG 95% |  |  | Cerebrospinal fluid |  | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 1478 | li-hainnho |  |  | 228 | 214 | 100% | name | 100 |  |  |  | NEG 95% |  |  | Cerebrospinal fluid |  | Haemophilus influenzae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 1479 | li-mennho |  |  | 155 | 138 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Neisseria meningitidis DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 1480 | li-mikrnho |  |  | 269 | 253 | 100% | name | 100 |  |  |  |  |  |  | Cerebrospinal fluid |  | Microorganism DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 1481 | myhonho |  |  | 192 | 175 | 100% | name | 100 |  |  | A[8] | NEG 91% |  |  |  |  | Mycoplasma hominis DNA [Presence] in Specimen by NAA with probe detection |
| 1482 | tricnho |  |  | 192 | 175 | 100% | name | 100 |  |  |  |  |  |  |  |  | Trichomonas vaginalis DNA [Presence] in Specimen by NAA with probe detection |
| 1483 | u-chtrnh |  |  | 113 | 63 | 100% | name | 100 |  |  |  | NEG 92% |  |  | Urine |  | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection |
| 1484 | u-chtrnh-o |  |  | 101 | 64 | 100% | name | 100 |  |  |  |  |  |  | Urine | Qualitative test (also semi-quantitative) | Chlamydia trachomatis DNA [Presence] in Urine by NAA with probe detection |
| 1485 | u-ctngnh0 |  |  | 259 | 185 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Chlamydia trachomatis and Neisseria gonorrhoeae DNA panel - Urine by NAA with probe detection |
| 1486 | u-gensenho |  |  | 124 | 117 | 100% | name | 100 |  |  |  |  |  |  | Urine |  | Sexually transmitted organism panel - Urine by NAA with probe detection |
| 1487 | urpanho |  |  | 192 | 175 | 100% | name | 100 |  |  | A[21] | NEG 68% |  |  |  |  | Ureaplasma parvum DNA [Presence] in Specimen by NAA with probe detection |

