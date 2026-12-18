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
Here is group 66.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 36304745 | Adenovirus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,220 |
| 37020445 | Astrovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,360 |
| 647461 | Rotavirus RNA [Presence] in Stool by NAA with probe detection | LOINC | FALSE |  | 1.000 | 0 |
| 3036500 | Entamoeba histolytica DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 57,840 |
| 3029077 | Cyclospora cayetanensis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 78,300 |
| 40763598 | Giardia lamblia DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,490 |
| 37020300 | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3037875 | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 49,960 |
| 3012477 | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 171,820 |
| 1092359 | Campylobacter sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1469649 | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3966351 | Clostridioides difficile DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 40763599 | Cryptosporidium sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 87,490 |
| 36305771 | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,220 |
| 1616599 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 37020937 | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 40764127 | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 10,140 |
| 3053301 | Helicobacter pylori DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 6,860 |
| 40765161 | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 59,790 |
| 3041642 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 714,800 |
| 40765160 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 720,310 |
| 3040359 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 720,260 |
| 3038546 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 714,730 |
| 3014162 | Mycobacterium tuberculosis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 32,500 |
| 42868425 | Mycoplasma genitalium DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 320,080 |
| 3002482 | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 170,740 |
| 3009595 | Pneumocystis jirovecii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 53,860 |
| 3044254 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 666,060 |
| 3040684 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 721,700 |
| 706170 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 4,132,310 |
| 1988894 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3048882 | Streptococcus agalactiae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 313,510 |
| 1175573 | Streptococcus agalactiae DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 3032699 | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 3,640 |
| 40763543 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 1.000 | 1,129,550 |
| 3039962 | Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 78,520 |
| 1617673 | Vibrio cholerae DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1617136 | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 1617314 | Vibrio vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 1.000 | 0 |
| 37020007 | Mycoplasma genitalium DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.995 | 2,260 |
| 3024270 | Haemophilus influenzae A DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.988 | 1,110 |
| 37020058 | Rotavirus A RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.987 | 0 |
| 3005156 | Respiratory syncytial virus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.984 | 59,790 |
| 646724 | Human coronavirus 229E RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.983 | 0 |
| 3029123 | Cryptosporidium parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.983 | 1,890 |
| 648164 | Haemophilus influenzae E DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.982 | 0 |
| 649183 | Haemophilus influenzae F DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 645732 | Haemophilus influenzae D DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 645449 | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.980 | 0 |
| 1175392 | Giardia sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.978 | 0 |
| 42870505 | Ureaplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.978 | 46,570 |
| 646769 | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.977 | 0 |
| 21493473 | Cryptosporidium sp DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.977 | 69,620 |
| 1469897 | Bordetella parapertussis DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.977 | 0 |
| 21493474 | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.976 | 69,620 |
| 649026 | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.976 | 0 |
| 3964796 | Streptococcus pyogenes DNA [Presence] in Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.975 | 0 |
| 1469600 | Bordetella pertussis DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.974 | 0 |
| 3009161 | Rotavirus dsRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.973 | 75,520 |
| 21493352 | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.973 | 14,420 |
| 3048086 | Mycobacterium tuberculosis complex DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 38,380 |
| 647393 | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.972 | 0 |
| 645895 | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.972 | 0 |
| 21493475 | Entamoeba histolytica DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.971 | 69,620 |
| 3966123 | Rotavirus B RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.971 | 0 |
| 21493476 | Giardia lamblia DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.971 | 69,620 |
| 648689 | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.970 | 0 |
| 3024794 | Haemophilus influenzae B DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.970 | 13,600 |
| 42870368 | Campylobacter sp DNA.diarrheagenic [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.970 | 88,320 |
| 37020575 | Ureaplasma urealyticum DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.969 | 0 |
| 21493469 | Vibrio cholerae DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.968 | 69,620 |
| 37019683 | Rhinovirus+Enterovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.968 | 0 |
| 1469765 | Mycoplasma pneumoniae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.967 | 0 |
| 3966289 | Campylobacter jejuni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.967 | 0 |
| 42868424 | Ureaplasma urealyticum+Ureaplasma parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 1617228 | Escherichia coli enterotoxigenic DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.966 | 0 |
| 37021152 | Respiratory syncytial virus RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.966 | 1,529,540 |
| 37020939 | Streptococcus agalactiae DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.964 | 0 |
| 36305676 | Human coronavirus HKU1 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 308,090 |
| 3000108 | Respiratory syncytial virus B RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 59,780 |
| 3965728 | Rotavirus C RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 1469830 | Clostridioides difficile toxin A DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.963 | 0 |
| 42868423 | Ureaplasma parvum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.963 | 11,210 |
| 1469884 | Haemophilus influenzae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 36304464 | Human coronavirus OC43 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 343,340 |
| 1091042 | Respiratory syncytial virus RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 36203323 | Respiratory syncytial virus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 263,600 |
| 649402 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.962 | 0 |
| 1091709 | Human coronavirus NL63 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.962 | 0 |
| 1092421 | Human coronavirus OC43 RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.961 | 0 |
| 42868763 | Blastocystis hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 37019690 | Mycoplasma pneumoniae DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.960 | 16,980 |
| 3965358 | Campylobacter coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.960 | 0 |
| 21493480 | Rotavirus A RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.959 | 159,770 |
| 36304237 | Mycoplasma pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 1469781 | Clostridioides difficile toxin B DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.959 | 0 |
| 40764129 | Campylobacter jejuni DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 1,550 |
| 3028048 | Mycobacterium tuberculosis DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.959 | 1,200 |
| 36304601 | Human coronavirus 229E RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 21,030 |
| 1469864 | Clostridioides difficile toxin A+B DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.958 | 0 |
| 37019602 | Bordetella parapertussis DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.958 | 1,450 |
| 1176171 | Respiratory syncytial virus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 37020998 | Streptococcus pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 0 |
| 36304548 | Human coronavirus NL63 RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.957 | 316,240 |
| 3965970 | Human coronavirus 229E RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 1470022 | Streptococcus pneumoniae DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.956 | 0 |
| 648705 | Haemophilus influenzae C DNA [Presence] in Specimen by NAA with probe detection | LOINC | FALSE |  | 0.956 | 0 |
| 37019853 | Mycoplasma pneumoniae DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.955 | 89,710 |
| 1091334 | Ureaplasma urealyticum DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.955 | 0 |
| 37021247 | Adenovirus 40+41 DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.955 | 10,430 |
| 1259863 | Entamoeba hartmanni DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 40764128 | Clostridioides difficile DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 13,720 |
| 37021179 | Bordetella parapertussis DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 1091344 | Haemophilus parainfluenzae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.954 | 0 |
| 3027813 | Mycobacterium tuberculosis DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.953 | 6,650 |
| 3964787 | Human coronavirus HKU1 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 0 |
| 3027467 | Mycoplasma sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 43,790 |
| 42869862 | Sapovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.953 | 87,490 |
| 1092379 | Ureaplasma urealyticum DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 37020862 | Bordetella pertussis DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 1,440 |
| 3034012 | Cyclospora papionis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 40766162 | Bordetella sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 6,000 |
| 3966673 | Human coronavirus OC43 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.952 | 0 |
| 36659904 | Streptococcus pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 0 |
| 42868766 | Dientamoeba fragilis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.951 | 1,340 |
| 3034972 | Bordetella parapertussis DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.951 | 996,720 |
| 37020160 | Bordetella pertussis DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.951 | 0 |
| 36305655 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 19,790 |
| 42868428 | Astrovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 87,490 |
| 3966224 | Campylobacter upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3034348 | Cyclospora carcopitheci DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.950 | 0 |
| 3965131 | Sapovirus genogroup V RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 37020188 | Mycoplasma genitalium DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.949 | 0 |
| 3034322 | Cryptosporidium hominis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 37020278 | Cryptosporidium parvum+hominis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 36660466 | Haemophilus influenzae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3965617 | Respiratory syncytial virus A RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 1092255 | Campylobacter sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 40762897 | Mycoplasma sp+Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 3965395 | Human coronavirus NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.948 | 0 |
| 37021065 | Mycobacterium tuberculosis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 36306032 | Mycoplasma genitalium DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.947 | 20,340 |
| 1091933 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.947 | 0 |
| 36305656 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 647485 | Pneumocystis jirovecii DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | FALSE |  | 0.946 | 0 |
| 1091866 | Human coronavirus NL63 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.946 | 0 |
| 1091764 | Bordetella parapertussis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 36304562 | Pneumocystis jirovecii DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.945 | 0 |
| 36304330 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 2,720 |
| 1091048 | Respiratory syncytial virus A RNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3035296 | Cyclospora colobi DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 36659767 | Bordetella pertussis DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 1617150 | Escherichia coli O157 DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 1259851 | Entamoeba coli DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.944 | 0 |
| 3035109 | Mycobacterium sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 7,670 |
| 40765591 | Rotavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.944 | 88,320 |
| 36305349 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 2,720 |
| 1616605 | Rhinovirus+Enterovirus A+B+C RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 37021540 | Ureaplasma parvum DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 37021002 | Bordetella parapertussis DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.943 | 0 |
| 36304423 | Rhinovirus+Enterovirus RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.943 | 14,450 |
| 3047117 | Bordetella pertussis DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.942 | 691,100 |
| 37020896 | Mycoplasma pneumoniae DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.942 | 180,010 |
| 36204249 | Human bocavirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 36304961 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.941 | 2,720 |
| 36660329 | Human coronavirus NL63 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 1091342 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 36032393 | Pneumocystis jirovecii DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.941 | 0 |
| 40764159 | Escherichia coli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.940 | 231,800 |
| 36660364 | Human coronavirus OC43 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.940 | 3,100 |
| 36660491 | Human coronavirus 229E RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 40764132 | Vibrio cholerae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.939 | 78,290 |
| 37021202 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.939 | 0 |
| 37020168 | Bordetella pertussis DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.938 | 0 |
| 3025023 | Rhinovirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.938 | 139,720 |
| 3029221 | Campylobacter sp DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.937 | 28,400 |
| 36305584 | Mycoplasma pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.937 | 314,170 |
| 42869457 | Rotavirus RNA [Identifier] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.937 | 3,530 |
| 1091444 | Human coronavirus 229E RNA [Presence] in Specimen | LOINC | TRUE |  | 0.937 | 0 |
| 1469496 | Human bocavirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.937 | 0 |
| 1616308 | Escherichia coli enteropathogenic DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1259587 | Human bocavirus DNA [Presence] in Upper respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1092055 | Human bocavirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 706163 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.936 | 16,821,960 |
| 36304050 | Mycoplasma genitalium DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 21493564 | Giardia lamblia 18S rRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.936 | 28,780 |
| 1176131 | Pneumocystis jirovecii DNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.936 | 0 |
| 1091702 | Ureaplasma parvum DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 37020039 | Entamoeba histolytica DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 1616367 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.935 | 0 |
| 1761869 | Mycoplasma genitalium rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 21493148 | Human coronavirus OC43 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 110,260 |
| 37020792 | Rhinovirus+Enterovirus RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 10,940 |
| 36303776 | Human bocavirus DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 37020146 | Rhinovirus+Enterovirus RNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 1091086 | Streptococcus pneumoniae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 1469822 | Escherichia coli shiga-like toxin DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36305615 | Human coronavirus NL63 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3038874 | Streptococcus pneumoniae DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.934 | 17,690 |
| 3031357 | Vibrio parahaemolyticus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 36659667 | Human coronavirus HKU1 RNA [Presence] in Lower respiratory specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.934 | 0 |
| 3031852 | SARS coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.933 | 109,410 |
| 1470006 | Mycoplasma genitalium DNA [Presence] in Anal by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 36303607 | Human coronavirus 229E RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.933 | 0 |
| 37021476 | Mycobacterium tuberculosis DNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 1260031 | Streptococcus pyogenes DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.932 | 0 |
| 36306023 | Mycoplasma genitalium DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.932 | 5,030 |
| 3040868 | Escherichia coli O157:H7 DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 87,480 |
| 3042596 | Human coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 1,730 |
| 1616730 | Entamoeba moshkovskii DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.931 | 0 |
| 21493477 | Adenovirus 40+41 DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.930 | 69,620 |
| 648190 | Mycobacterium tuberculosis DNA [Presence] in Tissue by NAA with probe detection | LOINC | FALSE |  | 0.930 | 0 |
| 37019817 | Streptococcus agalactiae DNA [Presence] in Vag+Rectum by NAA with probe detection | LOINC | TRUE |  | 0.930 | 8,060 |
| 37020776 | Human coronavirus 229E+NL63 RNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3964934 | Sapovirus genogroups I+II+IV RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 36204411 | Rotavirus A RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.929 | 10,360 |
| 1091533 | Mycoplasma genitalium DNA [Presence] in Semen by NAA with probe detection | LOINC | TRUE |  | 0.929 | 0 |
| 21493468 | Vibrio cholerae+parahaemolyticus+vulnificus DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.929 | 69,620 |
| 21493563 | Entamoeba histolytica 18S rRNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.929 | 28,780 |
| 3051552 | Clostridioides difficile toxin genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.929 | 5,518,630 |
| 36305386 | Human coronavirus HKU1 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 3015081 | Mycobacterium tuberculosis DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 36304729 | Human coronavirus OC43 RNA [Presence] in Aspirate by NAA with probe detection | LOINC | TRUE |  | 0.928 | 0 |
| 21493147 | Human coronavirus 229E RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 388,100 |
| 21493331 | Human coronavirus NL63 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.928 | 110,260 |
| 3026478 | Mycobacterium tuberculosis DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.927 | 0 |
| 586526 | SARS-CoV-2 (COVID-19) RNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.926 | 134,970 |
| 40763328 | Rotavirus RNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.925 | 1,370 |
| 1616645 | Escherichia coli enteroaggregative DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.925 | 0 |
| 1091130 | Pneumocystis murina DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 21493341 | Rhinovirus+Enterovirus RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.924 | 228,640 |
| 37020957 | Sapovirus genogroups I+II+IV+V RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.923 | 0 |
| 37021509 | Streptococcus agalactiae DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.922 | 2,410 |
| 37019507 | Mycoplasma genitalium DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.922 | 0 |
| 36304170 | Clostridioides difficile BI-NAP1-027 strain DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.922 | 154,290 |
| 36659688 | Streptococcus agalactiae DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 0 |
| 1092209 | Streptococcus sp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 1988536 | Streptococcus agalactiae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 21493330 | Human coronavirus HKU1 RNA [Presence] in Nasopharynx by NAA with non-probe detection | LOINC | TRUE |  | 0.920 | 110,260 |
| 3023352 | Astrovirus RNA [Presence] in Serum by NAA with probe detection | LOINC | TRUE |  | 0.920 | 0 |
| 1176156 | Helicobacter pylori DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.919 | 0 |
| 706175 | SARS-CoV-2 (COVID-19) N gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 10,470 |
| 3041623 | Adenovirus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.918 | 722,170 |
| 36305591 | Cryptosporidium sp DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 706173 | SARS-CoV-2 (COVID-19) RdRp gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 1989596 | Streptococcus pyogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.917 | 0 |
| 1092311 | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen | LOINC | TRUE |  | 0.916 | 0 |
| 21493472 | Escherichia coli O157 DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.916 | 39,620 |
| 36031238 | SARS-CoV-2 (COVID-19) RNA [Presence] in Respiratory system specimen by NAA with non-probe detection | LOINC | TRUE |  | 0.916 | 127,870 |
| 3031478 | Chlamydophila pneumoniae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 170,410 |
| 723472 | SARS-related coronavirus RNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 1175949 | Helicobacter pylori DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 37019747 | Rhinovirus RNA [Presence] in Upper respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.916 | 0 |
| 645848 | Vibrio sp DNA [Identifier] in Stool by NAA with probe detection | LOINC | FALSE |  | 0.915 | 0 |
| 44816714 | Clostridioides difficile toxin B tcdB gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.915 | 303,690 |
| 3966743 | Escherichia coli enteroinvasive DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.914 | 0 |
| 21493362 | Campylobacter coli+jejuni+upsaliensis DNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.913 | 69,640 |
| 37020488 | Streptococcus pneumoniae DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.912 | 2,590 |
| 1091185 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchial specimen by NAA with probe detection | LOINC | TRUE |  | 0.911 | 0 |
| 3033136 | Entamoeba dispar DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 21493555 | Adenovirus 40+41 fiber protein gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 21493481 | Sapovirus genogroups I+II+IV+V RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.910 | 69,620 |
| 1091854 | Cyclospora cayetanensis DNA [Presence] in Stool | LOINC | TRUE |  | 0.910 | 0 |
| 36203756 | Adenovirus DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 1092348 | Streptococcus pneumoniae DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 37021321 | Human bocavirus 1+2+3 DNA [Presence] in Respiratory system specimen by NAA with probe detection | LOINC | TRUE |  | 0.910 | 0 |
| 1988899 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.909 | 0 |
| 1091604 | Streptococcus agalactiae DNA [Presence] in Specimen by Molecular genetics method | LOINC | TRUE |  | 0.909 | 0 |
| 3002281 | Mycoplasma agalactiae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.907 | 0 |
| 36203570 | Streptococcus agalactiae DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.907 | 9,240 |
| 21493566 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.906 | 0 |
| 21493561 | Vibrio cholerae toxin ctxA gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.905 | 6,000 |
| 1091403 | Cryptosporidium sp DNA [Presence] in Stool | LOINC | TRUE |  | 0.904 | 0 |
| 36303825 | Escherichia coli eaeA gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.903 | 0 |
| 3008909 | Norovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.902 | 87,530 |
| 42868767 | Plesiomonas shigelloides DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.901 | 80,210 |
| 46235749 | Adenovirus DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.901 | 33,360 |
| 36660467 | Streptococcus pyogenes DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 645310 | Adenovirus DNA [Presence] in Specimen by NAA with non-probe detection | LOINC | FALSE |  | 0.900 | 0 |
| 3966418 | Streptococcus pyogenes DNA [Presence] in Wound by NAA with probe detection | LOINC | TRUE |  | 0.900 | 0 |
| 21493478 | Astrovirus subtypes 1-8 RNA [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.900 | 69,620 |
| 42868764 | Entamoeba histolytica+Entamoeba dispar+Entamoeba ecuadoriensis+Entamoeba nuttalli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 36203754 | Adenovirus DNA [Presence] in Tissue by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 3036452 | Chlamydia sp DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 3966671 | Aeromonas sp DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.899 | 0 |
| 1092029 | Giardia lamblia DNA [Presence] in Stool | LOINC | TRUE |  | 0.897 | 0 |
| 21493558 | Escherichia coli enterotoxigenic eltA+estB genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.896 | 22,580 |
| 1092159 | Adenovirus DNA [Presence] in Sputum by NAA with probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 1469780 | Streptococcus agalactiae DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.894 | 0 |
| 37019786 | Giardia sp DNA [Presence] in Duodenal fluid by NAA with probe detection | LOINC | TRUE |  | 0.893 | 0 |
| 21492842 | Escherichia coli enteropathogenic eae gene [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.892 | 72,300 |
| 1469570 | Streptococcus pyogenes DNA [Presence] in Body fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.892 | 0 |
| 1988744 | Listeria monocytogenes DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 36304443 | Parechovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.890 | 0 |
| 1092180 | Entamoeba histolytica DNA [Presence] in Stool | LOINC | TRUE |  | 0.889 | 0 |
| 37020473 | Streptococcus pyogenes DNA [Presence] by NAA with probe detection in Positive blood culture | LOINC | TRUE |  | 0.888 | 2,340 |
| 3964996 | Streptococcus dysgalactiae subspecies equisimilis DNA [Presence] in Throat by NAA with non-probe detection | LOINC | TRUE |  | 0.888 | 0 |
| 36303893 | Neisseria gonorrhoeae DNA [Presence] in Throat by NAA with probe detection | LOINC | TRUE |  | 0.886 | 3,490 |
| 1988643 | Escherichia coli K1 DNA [Presence] in Cerebral spinal fluid by NAA with probe detection | LOINC | TRUE |  | 0.885 | 0 |
| 21493353 | Streptococcus pneumoniae DNA [Presence] in Cerebral spinal fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.885 | 14,420 |
| 36305477 | Microsporidia DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.883 | 0 |
| 1092273 | Streptococcus salivarius DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 1616616 | Entamoeba bangladeshi DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.882 | 0 |
| 42868504 | Streptococcus sp DNA [Presence] in Blood by NAA with probe detection | LOINC | TRUE |  | 0.882 | 17,280 |
| 21493465 | Clostridioides difficile toxin A+B tcdA+tcdB genes [Presence] in Stool by NAA with non-probe detection | LOINC | TRUE |  | 0.880 | 41,580 |
| 1469941 | Gardnerella vaginalis DNA [Presence] in Vaginal fluid by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 1616546 | Streptococcus agalactiae DNA [Presence] in Synovial fluid by NAA with non-probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 1175348 | Hepatitis A virus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.879 | 0 |
| 21492668 | Gastrointestinal pathogens identified in Stool by NAA with probe detection | LOINC | TRUE |  | 0.878 | 0 |
| 3043572 | Escherichia coli O157:H7 DNA [Identifier] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.877 | 3,220 |
| 1092075 | Human bocavirus 1+2+3+4 DNA [Presence] in Bronchoalveolar lavage by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 21492662 | Vibrio cholerae+parahaemolyticus rfbL+trkH+tnaA genes [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.875 | 53,660 |
| 40766154 | Escherichia coli eaeA gene [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.875 | 0 |
| 36203572 | Streptococcus pyogenes DNA [Presence] by NAA with non-probe detection in Positive blood culture | LOINC | TRUE |  | 0.872 | 17,260 |
| 1175359 | Enterovirus RNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.871 | 0 |
| 3966738 | Aeromonas hydrophila DNA [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.869 | 0 |
| 21492665 | Escherichia coli Stx2 toxin stx2 gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.868 | 54,680 |
| 1259554 | Enterobacter spp DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.865 | 0 |
| 36303809 | Escherichia coli enterotoxigenic heat-labile toxin DNA [Presence] in Isolate by NAA with probe detection | LOINC | TRUE |  | 0.860 | 0 |
| 37020294 | Giardia sp DNA [Presence] in Lower respiratory specimen by NAA with probe detection | LOINC | TRUE |  | 0.860 | 0 |
| 36305146 | Escherichia coli enterotoxigenic gene panel - Specimen by NAA with probe detection | LOINC | TRUE |  | 0.856 | 0 |
| 1092116 | Bacteria DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.853 | 0 |
| 3001849 | Virus identified in Stool by Culture | LOINC | TRUE |  | 0.842 | 2,040 |
| 1091590 | Haemophilus haemolyticus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.832 | 0 |
| 42870504 | Mycoplasma hominis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.830 | 60,580 |
| 3028787 | Enterocytozoon bieneusi DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.829 | 0 |
| 40764165 | Staphylococcus aureus DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.829 | 28,060 |
| 36303493 | Brachyspira pilosicoli DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.826 | 0 |
| 1091512 | Bacteroides fragilis DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.825 | 0 |
| 21493556 | Rotavirus A VP6 gene [Presence] in Stool by NAA with probe detection | LOINC | TRUE |  | 0.824 | 0 |
| 36303358 | Gastrointestinal pathogens identified in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.823 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3057 | -bocavirus,nukleenihappo |  |  | 1143 | 837 | 100% | name | 100 |  |  | N[14] | NEG 99% |  |  |  |  | Human bocavirus DNA [Presence] in Specimen by NAA with probe detection |
| 3058 | -bopenho |  |  | 13165 | 9384 | 100% | name | 100 |  |  | N[194];A[36] | POS <1%, NEG 80% | -Bordetella pertussis, nukleiinihappo (kval) |  |  |  | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection |
| 3059 | -bordetellaparapertussis,nukleiinihappo |  |  | 785 | 596 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 3060 | -hepynho |  |  | 2762 | 2537 | 100% | name | 100 |  |  | N[1262];A[114] | POS <1%, NEG 8% | -Helicobacter pylori, nukleiinihappo (kval) |  |  |  | Helicobacter pylori DNA [Presence] in Specimen by NAA with probe detection |
| 3061 | -koronavirus229e,nukleiinihappo |  |  | 812 | 614 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Human coronavirus 229E RNA [Presence] in Specimen by NAA with probe detection |
| 3062 | -koronavirushku1,nukleiinihappo |  |  | 921 | 737 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Human coronavirus HKU1 RNA [Presence] in Specimen by NAA with probe detection |
| 3063 | -koronavirusnl63,nukleiinihappo |  |  | 812 | 614 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Human coronavirus NL63 RNA [Presence] in Specimen by NAA with probe detection |
| 3064 | -koronavirusoc43,nukleiinihappo |  |  | 812 | 614 | 100% | name | 100 |  |  | A[14] | NEG 98% |  |  |  |  | Human coronavirus OC43 RNA [Presence] in Specimen by NAA with probe detection |
| 3065 | -mycoplasmapneumoniae,nukleiinihappo(kval) |  |  | 519 | 444 | 100% | name | 100 |  |  | N[9];A[12] | POS 2%, NEG 95% |  |  |  |  | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3066 | -mygenho |  |  | 1878 | 1533 | 100% | name | 100 |  |  | N[363];A[59] | POS 6%, NEG 87% | -Mycoplasma genitalium, nukleiinihappo (kval) |  |  |  | Mycoplasma genitalium DNA [Presence] in Specimen by NAA with probe detection |
| 3067 | -mypnnho |  |  | 16479 | 11451 | 100% | name | 100 |  |  | N[855];A[142] | POS 2%, NEG 89% | -Mycoplasma pneumoniae, nukleiinihappo (kval) |  |  |  | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3068 | -pnjinho |  |  | 4510 | 2719 | 100% | name | 100 |  |  | N[783];A[370] | POS 6%, NEG 22% | -Pneumocystis jirovecii, nukleiinihappo (kval) |  |  |  | Pneumocystis jirovecii DNA [Presence] in Specimen by NAA with probe detection |
| 3069 | -rino/enterovirus,nukleiinihappo |  |  | 919 | 735 | 100% | name | 100 |  |  | A[53] | NEG 94% |  |  |  |  | Rhinovirus+Enterovirus RNA [Presence] in Specimen by NAA with probe detection |
| 3070 | -stpnnho |  |  | 3971 | 2737 | 100% | name | 100 |  |  | N[25] | POS 4%, NEG 67% |  |  |  |  | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3071 | -strbnho |  |  | 667 | 598 | 100% | name | 100 |  |  |  | POS 22%, NEG 78% |  |  |  |  | Streptococcus agalactiae DNA [Presence] in Specimen by NAA with probe detection |
| 3072 | -tbnho |  |  | 14239 | 9290 | 100% | name | 100 |  |  | N[2571];A[58] | POS <1%, NEG 56% | -Mycobacterium tuberculosis, nukleiinihappo (kval) |  |  |  | Mycobacterium tuberculosis DNA [Presence] in Specimen by NAA with probe detection |
| 3073 | -ururnho |  |  | 602 | 478 | 100% | name | 100 |  |  | N[52];A[32] | POS 11%, NEG 74% | -Ureaplasma urealyticum, nukleiinihappo (kval) |  |  |  | Ureaplasma urealyticum DNA [Presence] in Specimen by NAA with probe detection |
| 3074 | blastocystishominis,nukleiinihappo |  |  | 508 | 448 | 100% | name | 100 |  |  | N[241];A[63] | POS 11%, NEG 78% |  |  |  |  | Blastocystis hominis DNA [Presence] in Specimen by NAA with probe detection |
| 3075 | bopenho |  |  | 608 | 495 | 100% | name | 100 |  |  |  |  |  | -Bordetella pertussis, nukleiinihappo (kval) |  |  | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection |
| 3076 | bordetellaparapertussis,nukleiinihappo(kval) |  |  | 549 | 462 | 100% | name | 100 |  |  | N[42] | NEG 98% |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 3077 | bordetellaparapertussis,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 3078 | bordetellaparapertussisnukle |  |  | 652 | 519 | 100% | name | 100 |  |  |  | NEG 74% |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 3079 | bordetellaparapertussisnukleiinihappo(kval) |  |  | 617 | 481 | 100% | name | 100 |  |  |  | NEG 35% |  |  |  |  | Bordetella parapertussis DNA [Presence] in Specimen by NAA with probe detection |
| 3080 | bordetellapertussis,nukleiinihappoosoitus |  |  | 781 | 528 | 100% | name | 100 |  |  |  |  |  |  |  |  | Bordetella pertussis DNA [Presence] in Specimen by NAA with probe detection |
| 3081 | campnho |  |  | 8483 | 5994 | 100% | name | 100 |  |  | N[233];A[104] | POS 4%, NEG 96% |  | Campylobacter, nukleiinihappo (kval) |  |  | Campylobacter sp DNA [Presence] in Specimen by NAA with probe detection |
| 3082 | covid-19,nukleiinihappo |  |  | 2865 | 2181 | 100% | name | 100 |  |  |  | POS 8%, NEG 81% |  |  |  |  | SARS-CoV-2 (COVID-19) RNA [Presence] in Specimen by NAA with probe detection |
| 3083 | cryptosporidiumspp.nukleiinihappo |  |  | 508 | 448 | 100% | name | 100 |  |  | N[299] | NEG 98% |  |  |  |  | Cryptosporidium sp DNA [Presence] in Specimen by NAA with probe detection |
| 3084 | cyclosporacayetanensis,nukleiinihappo |  |  | 508 | 448 | 100% | name | 100 |  |  | N[304] |  |  |  |  |  | Cyclospora cayetanensis DNA [Presence] in Specimen by NAA with probe detection |
| 3085 | dientamoebafragilis,nukleiinihappo |  |  | 508 | 448 | 100% | name | 100 |  |  | N[264];A[40] | POS 7%, NEG 85% |  |  |  |  | Dientamoeba fragilis DNA [Presence] in Specimen by NAA with probe detection |
| 3086 | ehecnho |  |  | 8367 | 5896 | 100% | name | 100 |  |  | N[202];A[36] | POS <1%, NEG 99% |  | Escherichia coli, enterohemorrhaginen, nukleiinihappo (kval) |  |  | Enterohemorrhagic Escherichia coli DNA [Presence] in Specimen by NAA with probe detection |
| 3087 | entamoebahistolytica,nukleiinihappo |  |  | 508 | 448 | 100% | name | 100 |  |  | N[304] |  |  |  |  |  | Entamoeba histolytica DNA [Presence] in Specimen by NAA with probe detection |
| 3088 | etecnho |  |  | 8400 | 5927 | 100% | name | 100 |  |  | N[243];A[15] | POS <1%, NEG 99% |  | Escherichia coli, enterotoksigeeninen, nukleiinihappo (kval) |  |  | Enterotoxigenic Escherichia coli DNA [Presence] in Specimen by NAA with probe detection |
| 3089 | f-campnho |  |  | 4121 | 3237 | 100% | name | 100 |  |  | N[138];A[63] | POS 3%, NEG 95% | F -Campylobacter, nukleiinihappo (kval) |  | Feces |  | Campylobacter sp DNA [Presence] in Stool by NAA with probe detection |
| 3090 | f-clostridioidesdifficile,nukleiinihappo(kval) |  |  | 868 | 649 | 100% | name | 100 |  |  | A[121] | POS 3%, NEG 85% |  |  | Feces |  | Clostridioides difficile DNA [Presence] in Stool by NAA with probe detection |
| 3091 | f-cryptosporidiumspp.,nukleiinihappo(kval) |  |  | 1042 | 742 | 100% | name | 100 |  |  | N[23];A[14] | POS 1%, NEG 97% |  |  | Feces |  | Cryptosporidium sp DNA [Presence] in Stool by NAA with probe detection |
| 3092 | f-cyclosporacayetanensis,nukleiinihappo(kval) |  |  | 1187 | 852 | 100% | name | 100 |  |  | N[45] | NEG 98% |  |  | Feces |  | Cyclospora cayetanensis DNA [Presence] in Stool by NAA with probe detection |
| 3093 | f-ehecnho |  |  | 4162 | 3255 | 100% | name | 100 |  |  | N[219];A[19] | POS <1%, NEG 98% | F -Escherichia coli, enterohemorrhaginen, nukleiinihappo (kval) |  | Feces |  | Enterohemorrhagic Escherichia coli DNA [Presence] in Stool by NAA with probe detection |
| 3094 | f-entamoebahistolytica,nukleiinihappo(kval) |  |  | 1027 | 732 | 100% | name | 100 |  |  | N[20] | NEG 99% |  |  | Feces |  | Entamoeba histolytica DNA [Presence] in Stool by NAA with probe detection |
| 3095 | f-etecnho |  |  | 4370 | 3399 | 100% | name | 100 |  |  | N[183];A[28] | POS <1%, NEG 97% | F -Escherichia coli, enterotoksigeeninen, nukleiinihappo (kval) |  | Feces |  | Enterotoxigenic Escherichia coli DNA [Presence] in Stool by NAA with probe detection |
| 3096 | f-giardialamblia,nukleiinihappo(kval) |  |  | 1069 | 765 | 100% | name | 100 |  |  | N[64] | NEG 99% |  |  | Feces |  | Giardia lamblia DNA [Presence] in Stool by NAA with probe detection |
| 3097 | f-rotavirus,nukleiinihappo |  |  | 859 | 687 | 100% | name | 100 |  |  | N[267] | NEG 99% |  |  | Feces |  | Rotavirus RNA [Presence] in Stool by NAA with probe detection |
| 3098 | f-vibrioparahaemolyticus,nukleiinihappo(kval) |  |  | 1056 | 751 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Feces |  | Vibrio parahaemolyticus DNA [Presence] in Stool by NAA with probe detection |
| 3099 | f-vibriovulnificus,nukleiinihappo(kval) |  |  | 1056 | 751 | 100% | name | 100 |  |  |  | NEG 98% |  |  | Feces |  | Vibrio vulnificus DNA [Presence] in Stool by NAA with probe detection |
| 3100 | f-vichnho |  |  | 1722 | 1235 | 100% | name | 100 |  |  | N[65] | NEG 99% | F -Vibrio cholerae, nukleiinihappo (kval) |  | Feces |  | Vibrio cholerae DNA [Presence] in Stool by NAA with probe detection |
| 3101 | f-viruspatogeenit,nukleiinihappo(kval) |  |  | 805 | 592 | 100% | name | 100 |  |  | N[6];A[125] | POS 15%, NEG 3% |  |  | Feces |  | Virus identified in Stool by NAA with probe detection |
| 3102 | fl-strbnho |  |  | 11655 | 9101 | 100% | name | 100 |  |  | N[5609];A[776] | POS 17%, NEG 80% | Fl-Streptococcus agalactiae (B), nukleiinihappo (kval) |  | Vaginal discharge |  | Streptococcus agalactiae DNA [Presence] in Vaginal fluid by NAA with probe detection |
| 3103 | giardialamblia,nukleiinihappo |  |  | 507 | 447 | 100% | name | 100 |  |  | N[299] | NEG 99% |  |  |  |  | Giardia lamblia DNA [Presence] in Specimen by NAA with probe detection |
| 3104 | haemophilusinfluenzae,nukleiinihappo(kval) |  |  | 534 | 467 | 100% | name | 100 |  |  | N[30];A[40] | NEG 90% |  |  |  |  | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection |
| 3105 | haemophilusinfluenzaenukleii |  |  | 516 | 416 | 100% | name | 100 |  |  |  | POS 11%, NEG 83% |  |  |  |  | Haemophilus influenzae DNA [Presence] in Specimen by NAA with probe detection |
| 3106 | li-strbnho |  |  | 923 | 809 | 100% | name | 100 |  |  |  | NEG 98% | Li-Streptococcus agalactiae (B), nukleiinihappo (kval) |  | Cerebrospinal fluid |  | Streptococcus agalactiae DNA [Presence] in Cerebral spinal fluid by NAA with probe detection |
| 3107 | mycoplasmapneumoniae,nukleiinihappo(kval) |  |  | 753 | 636 | 100% | name | 100 |  |  | A[8] | POS <1%, NEG 70% |  |  |  |  | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3108 | mypnnho |  |  | 651 | 538 | 100% | name | 100 |  |  |  | NEG 98% |  | -Mycoplasma pneumoniae, nukleiinihappo (kval) |  |  | Mycoplasma pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3109 | ps-stranho |  |  | 676 | 593 | 100% | name | 100 |  |  | N[30];A[52] | POS 12%, NEG 83% | Ps-Streptococcus pyogenes (A), nukleiinihappo (kval) |  | Pharyngeal secretion |  | Streptococcus pyogenes DNA [Presence] in Throat by NAA with probe detection |
| 3110 | ps-strnho |  |  | 1018 | 812 | 100% | name | 100 |  |  | N[136];A[178] | POS <1%, NEG 4% | Ps-Streptococcus, nukleiinihappo (kval) |  | Pharyngeal secretion |  | Streptococcus sp DNA [Presence] in Throat by NAA with probe detection |
| 3111 | rs-virus,nukleiinihappo |  |  | 2846 | 2175 | 100% | name | 100 |  |  |  | POS <1%, NEG 2% |  |  |  |  | Respiratory syncytial virus RNA [Presence] in Specimen by NAA with probe detection |
| 3112 | stpnnho |  |  | 752 | 647 | 100% | name | 100 |  |  | A[6] | NEG 97% |  | Streptococcus pneumoniae, nukleiinihappo (kval) |  |  | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3113 | streptococcuspneumoniae,nukleiinihappo(kval) |  |  | 569 | 481 | 100% | name | 100 |  |  | N[64];A[18] | POS 4%, NEG 96% |  |  |  |  | Streptococcus pneumoniae DNA [Presence] in Specimen by NAA with probe detection |
| 3114 | ulosteenadenovirus,nukleiinihappo |  |  | 924 | 741 | 100% | name | 100 |  |  | N[291] |  |  |  |  |  | Adenovirus DNA [Presence] in Stool by NAA with probe detection |
| 3115 | ulosteenastrovirus,nukleiinihappo |  |  | 924 | 741 | 100% | name | 100 |  |  | N[290] | NEG 98% |  |  |  |  | Astrovirus RNA [Presence] in Stool by NAA with probe detection |
| 3116 | ulosteensapovirus,nukleiinihappo |  |  | 911 | 730 | 100% | name | 100 |  |  | N[279] | NEG 98% |  |  |  |  | Sapovirus RNA [Presence] in Stool by NAA with probe detection |

