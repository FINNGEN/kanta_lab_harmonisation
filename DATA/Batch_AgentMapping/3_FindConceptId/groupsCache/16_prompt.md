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
Here is group 16.

## Candidate OMOP concepts for this group

| omop_concept_id | omop_concept_name | vocabulary_id | in_target | target_unit | score | record_count |
|---|---|---|---|---|---|---|
| 3002173 | Hemoglobin [Mass/volume] in Arterial blood | LOINC | TRUE | g/L | 1.000 | 10,283,980 |
| 3000963 | Hemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 1.000 | 404,041,080 |
| 3004119 | Hemoglobin [Mass/volume] in Venous blood | LOINC | TRUE | g/L | 1.000 | 622,250 |
| 40771025 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 1.000 | 340,880 |
| 3027923 | C peptide [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 1.000 | 25,620 |
| 3038026 | Centromere Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 1.000 | 105,230 |
| 40759853 | Centromere protein B Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 1.000 | 0 |
| 1001873 | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 1.000 | 0 |
| 3025156 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain | LOINC | TRUE |  | 1.000 | 17,230 |
| 3029187 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 1.000 | 2,860,760 |
| 3011371 | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 1.000 | 565,760 |
| 3015736 | pH of Urine | LOINC | TRUE | [pH] | 1.000 | 15,315,560 |
| 3021584 | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma | LOINC | TRUE | 10*3.[iU]/L | 1.000 | 14,170 |
| 3044613 | Salmonella typhi H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 1.000 | 0 |
| 3038085 | Salmonella paratyphi A H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 1.000 | 0 |
| 3021820 | Salmonella paratyphi B H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 1.000 | 0 |
| 3044621 | Salmonella typhi O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 1.000 | 0 |
| 4147583 | Specific gravity of urine | SNOMED | TRUE |  | 1.000 | 0 |
| 3000330 | Specific gravity of Urine by Test strip | LOINC | TRUE | 1 | 1.000 | 125,271,600 |
| 3052884 | Salmonella typhi H D Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.980 | 0 |
| 3030938 | Salmonella paratyphi A O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.976 | 0 |
| 3011418 | Salmonella paratyphi B O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.974 | 0 |
| 3050361 | Neisseria gonorrhoeae DNA [Presence] in Genital specimen by NAA with probe detection | LOINC | TRUE |  | 0.972 | 50,650 |
| 3004652 | Salmonella typhi O D Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.971 | 0 |
| 3002522 | Salmonella paratyphi A H Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.968 | 0 |
| 3000250 | Salmonella paratyphi B H Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.966 | 0 |
| 3045198 | Salmonella typhimurium H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.963 | 0 |
| 42868678 | Cholesterol non HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.962 | 483,670 |
| 3029435 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma | LOINC | TRUE | pmol/L | 0.961 | 1,930 |
| 3037960 | Salmonella typhi O Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.959 | 0 |
| 648637 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Immunoassay | LOINC | FALSE |  | 0.957 | 0 |
| 3025991 | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain Narrative | LOINC | TRUE |  | 0.955 | 47,800 |
| 42529224 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | ng/L | 0.955 | 5,650 |
| 3037615 | Salmonella typhi H Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.954 | 13,150 |
| 3025378 | Microscopic observation [Identifier] in Cervix by Cyto stain | LOINC | TRUE |  | 0.952 | 2,280,550 |
| 3000126 | Salmonella paratyphi A Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.951 | 6,060 |
| 3045480 | Salmonella paratyphi C H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.950 | 0 |
| 3021466 | Microscopic observation [Identifier] in Vaginal fluid by Wet preparation | LOINC | TRUE |  | 0.949 | 17,550 |
| 40765040 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.949 | 12,297,920 |
| 3003004 | Salmonella paratyphi B Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.948 | 13,150 |
| 3051741 | Pregnancy associated plasma protein A [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.947 | 77,660 |
| 42870364 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Blood by Immunoassay | LOINC | TRUE | ng/L | 0.944 | 4,964,660 |
| 3051659 | 25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.944 | 0 |
| 3000866 | Neisseria gonorrhoeae DNA [Presence] in Urethra by NAA with probe detection | LOINC | TRUE |  | 0.944 | 42,370 |
| 3010084 | C peptide [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.944 | 510,920 |
| 3044808 | Salmonella paratyphi A O Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.944 | 0 |
| 3024390 | 25-hydroxyvitamin D3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.943 | 14,300 |
| 3019444 | Salmonella typhimurium Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.942 | 0 |
| 1469712 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum, Plasma or Blood by Rapid immunoassay | LOINC | TRUE | ng/L | 0.941 | 0 |
| 3001190 | Centromere Ab [Units/volume] in Body fluid | LOINC | TRUE | 10*3.[arb'U]/L | 0.941 | 0 |
| 3042239 | Centromere protein B Ab [Presence] in Serum | LOINC | TRUE |  | 0.941 | 6,120 |
| 3008700 | Salmonella typhi H D Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.939 | 0 |
| 40761064 | DPYD2A gene targeted mutation analysis [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.938 | 0 |
| 42529188 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | nmol/L | 0.937 | 0 |
| 3033773 | Salmonella paratyphi A H Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.937 | 0 |
| 3033443 | Salmonella paratyphi B O Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.935 | 0 |
| 649308 | Natriuretic peptide.B prohormone N-Terminal [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.935 | 0 |
| 3003510 | Neisseria gonorrhoeae DNA [Presence] in Urine by NAA with probe detection | LOINC | TRUE |  | 0.933 | 1,186,050 |
| 3006278 | Deoxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.932 | 81,480 |
| 42529225 | Natriuretic peptide.B prohormone N-Terminal [Moles/volume] in Serum or Plasma by Immunoassay | LOINC | TRUE | pmol/L | 0.932 | 0 |
| 3043892 | Salmonella typhi O D Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.931 | 0 |
| 1469740 | 24,25-dihydroxyvitamin D3+24,25-dihydroxyvitamin D2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | nmol/L | 0.931 | 0 |
| 3044332 | Salmonella typhimurium H Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.931 | 0 |
| 3032836 | C peptide [Moles/volume] in Serum or Plasma --fasting | LOINC | TRUE | nmol/L | 0.931 | 0 |
| 3007998 | Deoxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.930 | 0 |
| 3012702 | Salmonella paratyphi B H Ab [Titer] in Serum by Immunofluorescence | LOINC | TRUE | 1 | 0.930 | 0 |
| 40760299 | Neisseria gonorrhoeae DNA [Presence] in Nasopharynx by NAA with probe detection | LOINC | TRUE |  | 0.930 | 0 |
| 3000855 | Microscopic observation [Identifier] in Vaginal fluid by Gram stain | LOINC | TRUE |  | 0.929 | 0 |
| 3004839 | Deoxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.928 | 555,650 |
| 3018006 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep | LOINC | TRUE |  | 0.928 | 2,172,990 |
| 646468 | Centromere Ab [Measurement] in Serum | LOINC | FALSE |  | 0.927 | 0 |
| 3045186 | Salmonella enteritidis H Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.926 | 0 |
| 3033270 | Neisseria gonorrhoeae DNA [Presence] in Specimen from Donor by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 3036119 | Neisseria gonorrhoeae DNA [Presence] in Conjunctival specimen by NAA with probe detection | LOINC | TRUE |  | 0.924 | 0 |
| 36032175 | Neisseria gonorrhoeae DNA [Presence] in Cervix by NAA with probe detection | LOINC | TRUE |  | 0.924 | 165,820 |
| 42529048 | Centromere protein B IgG Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.923 | 2,660 |
| 3042761 | Neisseria gonorrhoeae DNA [Presence] in Specimen by Probe with signal amplification | LOINC | TRUE |  | 0.923 | 44,690 |
| 3026389 | Candida sp identified in Specimen by Organism specific culture | LOINC | TRUE |  | 0.922 | 42,010 |
| 3045028 | Neisseria gonorrhoeae rRNA [Presence] in Specimen by NAA with probe detection | LOINC | TRUE |  | 0.921 | 3,986,310 |
| 3039919 | Specific gravity of Urine by Automated test strip | LOINC | TRUE | 1 | 0.920 | 3,737,220 |
| 3017779 | Centromere IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.919 | 14,500 |
| 1469767 | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Body fluid by Immunoassay | LOINC | TRUE | ng/L | 0.916 | 0 |
| 646074 | 25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Measurement] in Serum or Plasma | LOINC | FALSE |  | 0.915 | 0 |
| 3037978 | Salmonella typhimurium Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.914 | 0 |
| 3035330 | Microscopic observation [Identifier] in Cervix by Other stain | LOINC | TRUE |  | 0.914 | 17,760 |
| 3003007 | Microscopic observation [Identifier] in Vaginal fluid by KOH preparation | LOINC | TRUE |  | 0.914 | 2,520 |
| 3033099 | Centromere Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.910 | 3,300 |
| 3049840 | Microscopic observation [Identifier] in Endocervical brush by Cyto stain | LOINC | TRUE |  | 0.908 | 0 |
| 3030808 | C peptide [Moles/volume] in Serum or Plasma --6th specimen | LOINC | TRUE | nmol/L | 0.907 | 0 |
| 40760849 | Centromere Ab [Presence] in Serum by Immunoblot | LOINC | TRUE |  | 0.907 | 0 |
| 3030298 | C peptide [Moles/volume] in Serum or Plasma --1st specimen | LOINC | TRUE | nmol/L | 0.905 | 0 |
| 21493991 | Centromere protein A Ab [Presence] in Serum by Line blot | LOINC | TRUE |  | 0.904 | 0 |
| 3029605 | C peptide [Moles/volume] in Serum or Plasma --5th specimen | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 3050769 | C peptide [Moles/volume] in Serum or Plasma --pre dose glucose | LOINC | TRUE | nmol/L | 0.904 | 0 |
| 1091321 | Hemoglobin [Mass/volume] in Venous blood by calculation | LOINC | TRUE | g/L | 0.903 | 0 |
| 3030208 | C peptide [Moles/volume] in Serum or Plasma --7th specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 3029593 | C peptide [Moles/volume] in Serum or Plasma --3rd specimen | LOINC | TRUE | nmol/L | 0.902 | 0 |
| 40759040 | C peptide [Moles/volume] in Serum or Plasma --post meal | LOINC | TRUE | nmol/L | 0.901 | 0 |
| 36659909 | DPYD gene full mutation analysis in Blood or Tissue by Sequencing | LOINC | TRUE |  | 0.899 | 0 |
| 1002216 | Hemoglobin [Moles/volume] in Venous blood | LOINC | TRUE | mmol/L | 0.899 | 0 |
| 40762119 | U1 small nuclear ribonucleoprotein 70kD Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.897 | 2,880 |
| 21490721 | Hemoglobin [Moles/volume] in Arterial blood | LOINC | TRUE | mmol/L | 0.896 | 0 |
| 3044323 | Salmonella enteritidis H Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.894 | 0 |
| 1175680 | Candida auris [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.894 | 0 |
| 3039162 | Centromere protein B Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.892 | 340,150 |
| 3029984 | BRCA1+BRCA2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.891 | 3,380 |
| 3049536 | 25-hydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.890 | 446,260 |
| 3006239 | Hemoglobin [Mass/volume] in Arterial blood by Oximetry | LOINC | TRUE | g/L | 0.890 | 934,310 |
| 3022667 | Microscopic observation [Identifier] in Cervix by Wet preparation | LOINC | TRUE |  | 0.889 | 0 |
| 46235392 | Hemoglobin [Mass/volume] in Venous blood by Oximetry | LOINC | TRUE | g/L | 0.889 | 97,550 |
| 3043688 | Hemoglobin [Mass/volume] in Body fluid | LOINC | TRUE | g/L | 0.888 | 10,571,510 |
| 3034773 | Microscopic observation [Identifier] in Vaginal fluid by Non-gynecological cytology method | LOINC | TRUE |  | 0.887 | 0 |
| 3038347 | Centromere protein F Ab [Presence] in Serum by Immunofluorescence | LOINC | TRUE |  | 0.887 | 0 |
| 1091494 | Microscopic observation [Identifier] in Cervix by Cyto stain.thin prep.computer assisted | LOINC | TRUE |  | 0.887 | 0 |
| 3027484 | Hemoglobin [Mass/volume] in Blood by calculation | LOINC | TRUE | g/L | 0.887 | 8,657,930 |
| 3011960 | Natriuretic peptide B [Mass/volume] in Serum or Plasma | LOINC | TRUE | ng/L | 0.885 | 6,007,880 |
| 36659751 | 24,25-dihydroxyvitamin D3+24,25-dihydroxyvitamin D2 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.885 | 0 |
| 3044491 | Cholesterol non HDL [Mass/volume] in Serum or Plasma | LOINC | TRUE | mg/L | 0.885 | 60,248,620 |
| 3020149 | 25-hydroxyvitamin D3 [Mass/volume] in Serum or Plasma | LOINC | TRUE | ug/L | 0.883 | 36,451,450 |
| 42869591 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Venous blood | LOINC | TRUE |  | 0.882 | 12,030 |
| 42869593 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Capillary blood | LOINC | TRUE |  | 0.882 | 0 |
| 40757504 | Cholesterol.non-esterified [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.882 | 0 |
| 3007302 | Hemoglobin [Mass/volume] in Mixed venous blood | LOINC | TRUE | g/L | 0.881 | 156,950 |
| 3001529 | Microscopic observation [Identifier] in Cervix by Gram stain | LOINC | TRUE |  | 0.881 | 179,440 |
| 42869594 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE |  | 0.880 | 5,200 |
| 3018559 | Microscopic observation [Identifier] in Buccal smear by Cyto stain | LOINC | TRUE |  | 0.880 | 0 |
| 3036272 | Microscopic observation [Identifier] in Genital fluid by Gram stain | LOINC | TRUE |  | 0.876 | 0 |
| 3014825 | Centromere Ab [Presence] in Serum | LOINC | TRUE |  | 0.876 | 96,340 |
| 3040595 | Microscopic observation [Identifier] in Vaginal fluid by Cyto stain.thin prep | LOINC | TRUE |  | 0.874 | 0 |
| 3019900 | Cholesterol [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.874 | 3,139,390 |
| 3034171 | Yeast [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.873 | 2,560,900 |
| 3024317 | Carboxyhemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.872 | 4,530 |
| 645703 | Hemoglobin [Measurement] in Arterial blood | LOINC | FALSE |  | 0.871 | 0 |
| 3035294 | Centromere Ab [Titer] in Body fluid | LOINC | TRUE | 1 | 0.870 | 0 |
| 649284 | Hemoglobin [Measurement] in Venous blood | LOINC | FALSE |  | 0.868 | 0 |
| 3024484 | Salmonella typhimurium Ab [Presence] in Serum by Agglutination | LOINC | TRUE |  | 0.868 | 0 |
| 40766048 | U1 small nuclear ribonucleoprotein 70kD Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[arb'U]/L | 0.868 | 0 |
| 3006595 | Microscopic observation [Identifier] in Genital specimen by Wet preparation | LOINC | TRUE |  | 0.867 | 50,450 |
| 3001057 | Microscopic observation [Identifier] in Genital mucus by Gram stain | LOINC | TRUE |  | 0.866 | 0 |
| 1617410 | Deoxyhemoglobin/Hemoglobin.total in Central venous blood | LOINC | TRUE | % | 0.865 | 0 |
| 3044992 | 6-Methylmercaptopurine [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.865 | 0 |
| 648928 | Centromere Ab [Measurement] in Body fluid | LOINC | FALSE |  | 0.865 | 0 |
| 3036071 | Salmonella sp Ab [Titer] in Serum | LOINC | TRUE | 1 | 0.864 | 0 |
| 3022023 | Deoxyhemoglobin/Hemoglobin.total in Mixed venous blood | LOINC | TRUE | % | 0.864 | 0 |
| 42529528 | Centromere protein B Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | [arb'U] | 0.863 | 0 |
| 1259496 | DPYD gene.c.2846A>T [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.863 | 0 |
| 43055283 | Centromere protein A IgG Ab [Presence] in Serum or Plasma by Immunoassay | LOINC | TRUE |  | 0.863 | 0 |
| 37173256 | Pregnancy associated plasma protein A mass concentration in plasma | SNOMED | TRUE |  | 0.863 | 0 |
| 3038738 | Fungus [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.863 | 27,900 |
| 3043838 | 6-Thioguanine [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.863 | 1,970 |
| 37173297 | Pregnancy associated plasma protein A molar concentration in serum | SNOMED | TRUE |  | 0.862 | 0 |
| 40758903 | Hemoglobin [Mass/volume] in Blood by Oximetry | LOINC | TRUE | g/L | 0.861 | 18,540 |
| 42529527 | Centromere protein A Ab [Units/volume] in Serum by Line blot | LOINC | TRUE | 10*3.[arb'U]/L | 0.860 | 3,020 |
| 3022493 | Free Hemoglobin [Mass/volume] in Plasma | LOINC | TRUE | mg/L | 0.859 | 126,150 |
| 3006184 | Hemoglobin [Mass/volume] in Capillary blood | LOINC | TRUE | g/L | 0.858 | 545,330 |
| 3023602 | Cholesterol in HDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.858 | 3,073,020 |
| 36660362 | BRCA1+BRCA2 gene deletion+duplication and full mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.858 | 39,790 |
| 3038248 | Deoxyhemoglobin [Mass/volume] in Blood | LOINC | TRUE | g/L | 0.858 | 100,680 |
| 3000130 | Microscopic observation [Identifier] in Cervix by KOH preparation | LOINC | TRUE |  | 0.856 | 0 |
| 44809312 | 6-thioguanine nucleotide level | SNOMED | TRUE |  | 0.856 | 0 |
| 1091265 | DPYD gene.c.1236G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.855 | 0 |
| 3012167 | Candida sp identified in Stool by Organism specific culture | LOINC | TRUE |  | 0.853 | 0 |
| 1259714 | DPYD gene.c.1679T>G [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.853 | 0 |
| 37173165 | 6-Thioguanine nucleotide mass concentration in plasma | SNOMED | TRUE |  | 0.853 | 0 |
| 1259589 | DPYD gene.c.1905+1G>A [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.853 | 0 |
| 3049410 | CYP2D6 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.853 | 2,060 |
| 3001308 | Cholesterol in LDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.853 | 3,110,520 |
| 3027901 | Hemoglobin [Mass/volume] in Arterial cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3026820 | Hemoglobin [Mass/volume] in Venous cord blood | LOINC | TRUE | g/L | 0.852 | 0 |
| 3006999 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum | LOINC | TRUE | [arb'U] | 0.852 | 548,880 |
| 40766258 | Centromere protein B Ab [Presence] in Body fluid by Immunoassay | LOINC | TRUE |  | 0.852 | 0 |
| 648944 | Centromere protein B Ab [Measurement] in Serum | LOINC | FALSE |  | 0.850 | 0 |
| 3042717 | Mercaptopurine [Presence] in Blood | LOINC | TRUE |  | 0.849 | 0 |
| 21494143 | U1 small nuclear ribonucleoprotein 70kD IgG Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | 10*3.[iU]/L | 0.849 | 2,640 |
| 3010517 | Carboxyhemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.848 | 328,480 |
| 3023334 | Salmonella sp Ab [Titer] in Serum by Latex agglutination | LOINC | TRUE | 1 | 0.847 | 0 |
| 3022487 | Cholesterol in VLDL [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.846 | 28,650 |
| 40762351 | Hemoglobin [Moles/volume] in Blood | LOINC | TRUE | mmol/L | 0.846 | 4,612,970 |
| 3049122 | Sequencing methodology panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.845 | 0 |
| 3014064 | Pregnancy associated plasma protein A [Multiple of the median] in Serum or Plasma | LOINC | TRUE | 1 | 0.844 | 77,850 |
| 3000173 | Oxyhemoglobin/Hemoglobin.total (8 hour minimum) in Arterial blood | LOINC | TRUE |  | 0.844 | 0 |
| 3028653 | Carboxyhemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.842 | 4,826,990 |
| 649272 | U1 small nuclear ribonucleoprotein 70kD Ab [Measurement] in Serum | LOINC | FALSE |  | 0.842 | 0 |
| 3047455 | Cryptococcus neoformans [Presence] in Specimen by Organism specific culture | LOINC | TRUE |  | 0.842 | 0 |
| 3018510 | Ribonucleoprotein extractable nuclear IgG Ab [Units/volume] in Serum | LOINC | TRUE | 10*3.[arb'U]/L | 0.841 | 27,420 |
| 42869592 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Mixed venous blood | LOINC | TRUE |  | 0.840 | 0 |
| 37172591 | 6-Methylmercaptopurine nucleotide mass concentration in plasma | SNOMED | TRUE |  | 0.840 | 0 |
| 3051963 | DYS gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.839 | 0 |
| 3025543 | Methemoglobin/Hemoglobin.total in Capillary blood | LOINC | TRUE | % | 0.837 | 4,740 |
| 44809313 | 6-methylmercaptopurine nucleotide measurement | SNOMED | TRUE |  | 0.837 | 0 |
| 21493179 | Pharmacogenomics result panel | LOINC | TRUE |  | 0.835 | 0 |
| 4248677 | Paroxysmal nocturnal hemoglobinuria cell marker analysis | SNOMED | TRUE |  | 0.835 | 0 |
| 3029661 | DMD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.834 | 0 |
| 3002832 | BRCA1 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.834 | 3,300 |
| 21492350 | BRCA1 gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.833 | 0 |
| 21492686 | Pharmacogenomic analysis basic associated observations panel - Blood or Tissue | LOINC | TRUE |  | 0.833 | 0 |
| 3022621 | pH of Urine by Test strip | LOINC | TRUE | [pH] | 0.833 | 125,016,930 |
| 3038170 | Oxyhemoglobin/Hemoglobin.total (8 hour maximum) in Arterial blood | LOINC | TRUE |  | 0.832 | 110,050 |
| 3049254 | BRCA2 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.832 | 3,420 |
| 3030951 | 6-Thioguanine [Entitic substance] in Red Blood Cells | LOINC | TRUE |  | 0.832 | 39,640 |
| 3038792 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum by Immunoassay | LOINC | TRUE | [arb'U] | 0.831 | 12,900 |
| 21492351 | BRCA2 gene mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.831 | 0 |
| 3029161 | 6-Methylmercaptopurine [Entitic substance] in Red Blood Cells | LOINC | TRUE |  | 0.830 | 14,820 |
| 46235831 | Pregnancy associated plasma protein A [Multiple of the median] adjusted in Serum or Plasma | LOINC | TRUE | 1 | 0.830 | 35,050 |
| 3005561 | Cholesterol in HDL 3 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.829 | 0 |
| 3011689 | Deoxyhemoglobin/Hemoglobin.total in Blood | LOINC | TRUE | % | 0.829 | 336,840 |
| 40762134 | BRCA1+BRCA2 gene mutations tested for in Blood or Tissue by Molecular genetics method Nominal | LOINC | TRUE |  | 0.828 | 3,200 |
| 1616323 | Hereditary breast and gynecologic cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.827 | 0 |
| 42869609 | Deoxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Arterial blood | LOINC | TRUE |  | 0.827 | 0 |
| 3025633 | Candida sp identified in Saliva (oral fluid) by Organism specific culture | LOINC | TRUE |  | 0.826 | 0 |
| 3006217 | Methemoglobin/Hemoglobin.total in Arterial blood | LOINC | TRUE | % | 0.826 | 4,375,210 |
| 3034456 | Yeast [Presence] in Genital specimen by Organism specific culture | LOINC | TRUE |  | 0.824 | 14,660 |
| 1616537 | Hereditary cancer multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.824 | 0 |
| 3034076 | Specific gravity of 24 hour Urine | LOINC | TRUE |  | 0.823 | 8,130 |
| 44812020 | Red blood cell 6-thioguanine nucleotides measurement | SNOMED | TRUE |  | 0.823 | 0 |
| 3041131 | U1 small nuclear ribonucleoprotein 70kD Ab [Presence] in Serum | LOINC | TRUE |  | 0.822 | 0 |
| 44812021 | Red blood cell 6-methylmercaptopurine measurement | SNOMED | TRUE |  | 0.821 | 0 |
| 3024889 | Methemoglobin/Hemoglobin.total in Venous blood | LOINC | TRUE | % | 0.821 | 331,590 |
| 3039049 | Pharmacogenetic DNA analysis panel | LOINC | TRUE |  | 0.821 | 1,650 |
| 35609595 | Urine specific gravity | SNOMED | TRUE |  | 0.820 | 0 |
| 1633488 | Minimal residual disease | Cancer Modifier | TRUE |  | 0.819 | 0 |
| 3018114 | Ribonucleoprotein extractable nuclear Ab [Units/volume] in Serum by Immunofluorescence | LOINC | TRUE | [arb'U] | 0.819 | 28,760 |
| 3019150 | Specific gravity of Urine by Refractometry | LOINC | TRUE | 1 | 0.819 | 3,768,370 |
| 3029461 | Hemoglobin [Mass/volume] in Arterial cord blood by calculation | LOINC | TRUE | g/L | 0.818 | 5,240 |
| 3042331 | Ribonucleoprotein extractable nuclear Ab [Mass/volume] in Serum | LOINC | TRUE |  | 0.818 | 0 |
| 3020189 | Cholesterol in HDL 2 [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.818 | 9,530 |
| 3044607 | Salmonella paratyphi C O Ab [Titer] in Serum by Agglutination | LOINC | TRUE | 1 | 0.817 | 0 |
| 40758961 | Cholesterol esters [Moles/volume] in Serum or Plasma | LOINC | TRUE | mmol/L | 0.817 | 0 |
| 1469687 | pH of Urine by pH-metry | LOINC | TRUE | [pH] | 0.817 | 0 |
| 37393172 | Paroxysmal nocturnal haemoglobinuria cell marker analysis | SNOMED | TRUE |  | 0.816 | 0 |
| 3033543 | Specific gravity of Urine | LOINC | TRUE | 1 | 0.815 | 92,125,400 |
| 1761571 | Yeast and Candida sp identification panel - Specimen by Organism specific culture | LOINC | TRUE |  | 0.815 | 0 |
| 3049172 | Sequence variation panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.815 | 0 |
| 42869595 | Oxyhemoglobin/Hemoglobin.total [Pure mass fraction] in Blood | LOINC | TRUE |  | 0.814 | 149,840 |
| 46284961 | Serum pregnancy associated plasma protein A concentration measurement | SNOMED | TRUE |  | 0.812 | 0 |
| 1617684 | Cryptococcus sp [Presence] in Isolate by Organism specific culture | LOINC | TRUE |  | 0.811 | 0 |
| 3042955 | 6-Methylmercaptopurine metabolite [Presence] in Red Blood Cells | LOINC | TRUE |  | 0.810 | 3,510 |
| 4020554 | Oxyhemoglobin, total measurement | SNOMED | TRUE |  | 0.806 | 1,080 |
| 3040042 | pH of 4 hour Urine | LOINC | TRUE | [pH] | 0.804 | 0 |
| 3014714 | Pregnancy specific protein 1 [Mass/volume] in Serum | LOINC | TRUE | ug/L | 0.801 | 0 |
| 4232703 | Measurement of pregnancy associated plasma protein A concentration | SNOMED | TRUE |  | 0.801 | 0 |
| 4175470 | Specific gravity | SNOMED | TRUE |  | 0.801 | 108,390 |
| 3000360 | BRCA1 gene c.5382insC [Presence] in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.796 | 0 |
| 3029305 | pH of Urine by Automated test strip | LOINC | TRUE | [pH] | 0.796 | 4,841,100 |
| 37172964 | 6-TGN (thioguanine nucleotide) molar concentration in red blood cells | SNOMED | TRUE |  | 0.796 | 0 |
| 44812018 | Red blood cell 6-mercaptopurine measurement | SNOMED | TRUE |  | 0.795 | 0 |
| 1616317 | Hemoglobin [Mass/volume] in Capillary blood by Oximetry | LOINC | TRUE | g/L | 0.794 | 0 |
| 44804921 | Thioguanine measurement | SNOMED | TRUE |  | 0.793 | 0 |
| 4006020 | Mercaptopurine measurement | SNOMED | TRUE |  | 0.786 | 0 |
| 3043812 | Specific gravity of 24 hour Urine by Refractometry | LOINC | TRUE |  | 0.786 | 0 |
| 3015501 | pH of 24 hour Urine | LOINC | TRUE | [pH] | 0.786 | 81,270 |
| 37474014 | 6-methylmercaptopurine molar concentration in red blood cell | SNOMED | FALSE |  | 0.785 | 0 |
| 40761501 | Specimen pH acceptable of Urine | LOINC | TRUE |  | 0.780 | 150,700 |
| 42529315 | 6-Thioguanine and 6-methylmercaptopurine panel - Red Blood Cells | LOINC | TRUE |  | 0.776 | 0 |
| 3024629 | Glucose [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.775 | 130,388,900 |
| 3040007 | pH of 2 hour Urine | LOINC | TRUE | [pH] | 0.775 | 0 |
| 3046619 | Specific gravity of Specimen | LOINC | TRUE |  | 0.771 | 396,160 |
| 3031015 | pH of 24 hour Urine by Test strip | LOINC | TRUE | [pH] | 0.769 | 2,700 |
| 36203729 | Whole genome sequence analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.765 | 0 |
| 3037850 | Specific gravity of Body fluid | LOINC | TRUE |  | 0.763 | 217,740 |
| 44806471 | Paroxysmal nocturnal haemoglobinuria glycosyl-PI measurement | SNOMED | TRUE |  | 0.762 | 0 |
| 40758294 | Paroxysmal nocturnal panel - Blood | LOINC | TRUE |  | 0.762 | 2,160 |
| 3051704 | Genechip kit panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.761 | 0 |
| 40758364 | Abnormal hemoglobin gene panel - Blood by Molecular genetics method | LOINC | TRUE |  | 0.758 | 0 |
| 40758363 | Alpha thalassemia gene panel - Blood by Molecular genetics method | LOINC | TRUE |  | 0.758 | 0 |
| 44807245 | Pregnancy associated plasma protein A multiple of median measurement | SNOMED | TRUE |  | 0.756 | 0 |
| 1091656 | Hereditary multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.754 | 0 |
| 46236023 | DNA analysis discrete sequence variation basic associated observations panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.753 | 0 |
| 3029991 | Specific gravity of Urine by Refractometry automated | LOINC | TRUE | 1 | 0.750 | 1,672,410 |
| 647789 | Hematologic malignancy gene fusion panel - Specimen by Molecular genetics method | LOINC | FALSE |  | 0.749 | 0 |
| 43534060 | CYP2D6 gene and CYP2C19 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.747 | 0 |
| 1175525 | PNH GPI-Linked WBC and RBC Ag Panel - Blood | LOINC | TRUE |  | 0.747 | 0 |
| 4055298 | Urine pH test | SNOMED | TRUE |  | 0.742 | 6,066,250 |
| 37170240 | Thioguanine mass concentration in plasma | SNOMED | TRUE |  | 0.742 | 0 |
| 1001555 | Platelet surface glycoprotein disorders panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.741 | 0 |
| 40758358 | Immune stain study | LOINC | TRUE |  | 0.740 | 0 |
| 40768797 | Stomach Pathology biopsy report | LOINC | TRUE |  | 0.739 | 0 |
| 3008770 | Glucose [Moles/volume] in Urine by Test strip | LOINC | TRUE | mmol/L | 0.738 | 4,910 |
| 3049185 | Hemoglobin [Mass/volume] in Urine by Test strip | LOINC | TRUE | mg/L | 0.736 | 83,500 |
| 3044481 | Immunodeficiency panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.730 | 0 |
| 724600 | Drug metabolism (adverse drug reactions and drug response), genomic analysis panel, variant analysis of 25 genes with reported phenotypes | CPT4 | TRUE |  | 0.730 | 0 |
| 44786698 | BCR-ABL1 p210 Major Molecular Response (MMR) [Presence] in Blood or Tissue by Molecular genetics method --post treatment | LOINC | TRUE |  | 0.727 | 0 |
| 648335 | Histopathological diagnosis Stomach Endoscopy | LOINC | FALSE |  | 0.725 | 0 |
| 646837 | Histopathological diagnosis Colon Endoscopy | LOINC | FALSE |  | 0.721 | 0 |
| 3048474 | Fungus identified in Tissue by Immune stain | LOINC | TRUE |  | 0.719 | 0 |
| 3965536 | Acute myeloid leukemia minimal residual disease in Bone marrow by Flow cytometry (FC) Narrative | LOINC | TRUE |  | 0.719 | 0 |
| 1091032 | Multiple myeloma minimal residual disease analysis [Presence] in Bone marrow by NAA with non-probe detection | LOINC | TRUE |  | 0.718 | 0 |
| 3042108 | Pharmacogenetic analysis report Document | LOINC | TRUE |  | 0.713 | 0 |
| 649098 | B-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.713 | 0 |
| 648479 | CLL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.708 | 0 |
| 3051270 | Natural killer cell panel - Blood by Flow cytometry (FC) | LOINC | TRUE |  | 0.707 | 2,270 |
| 40757581 | CYP2C9 and VKORC1 panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.707 | 0 |
| 36659666 | Hemoglobin panel - Blood by HPLC | LOINC | TRUE |  | 0.705 | 0 |
| 645216 | T-ALL minimal residual disease detection in Bone marrow by Flow cytometry (FC) Narrative | LOINC | FALSE |  | 0.703 | 0 |
| 3036678 | IgG Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.700 | 0 |
| 1469704 | Measurable residual disease analysis in Specimen Qualitative by Sequencing | LOINC | TRUE |  | 0.700 | 0 |
| 3028257 | Colonoscopy study | LOINC | TRUE |  | 0.699 | 219,480 |
| 3037736 | IgM Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.698 | 0 |
| 40763634 | TCRG gene rearrangements [Presence] in Bone marrow by Molecular genetics method | LOINC | TRUE |  | 0.698 | 2,390 |
| 37020002 | Multiple myeloma minimal residual disease panel - Bone marrow by Flow cytometry (FC) | LOINC | TRUE |  | 0.696 | 2,250 |
| 745548 | Drug metabolism, whole blood, pharmacogenomic genotyping of 40 genes and CYP2D6 copy number variant analysis, reported as metabolizer status | CPT4 | TRUE |  | 0.696 | 0 |
| 3030611 | SmIg Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.694 | 0 |
| 1552284 | Drug metabolism (eg, pharmacogenomics) genomic sequence analysis panel, must include testing of at least 6 genes, including CYP2C19, CYP2D6, and CYP2D6 duplication/deletion analysis | CPT4 | TRUE |  | 0.693 | 7,960 |
| 21493868 | CYP3A4 and CYP3A5 gene targeted mutation analysis panel - Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.691 | 0 |
| 36032103 | Hematopoietic progenitor cell product characterization panel - Blood product unit by Flow cytometry (FC) | LOINC | TRUE |  | 0.690 | 0 |
| 3020956 | IgE Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.688 | 0 |
| 3049880 | Plasma cell Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.684 | 0 |
| 3030150 | Neu-N Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.682 | 0 |
| 3053144 | CD4 Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.681 | 0 |
| 3020294 | IgA Ag [Presence] in Tissue by Immune stain | LOINC | TRUE |  | 0.679 | 0 |
| 1092115 | Hereditary thrombosis disorders multigene analysis in Blood by Molecular genetics method | LOINC | TRUE |  | 0.678 | 0 |
| 1616452 | Colonoscopy+US Study | LOINC | TRUE |  | 0.669 | 0 |
| 40768804 | Tissue Pathology biopsy report | LOINC | TRUE |  | 0.669 | 17,650 |
| 3022145 | Colonoscopy Study observation | LOINC | TRUE |  | 0.667 | 0 |
| 3035792 | Gene XXX targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.664 | 5,740 |
| 40769162 | HBA1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.658 | 0 |
| 36031843 | Gene XXX mutation analysis limited to known familial mutations in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.657 | 0 |
| 4233623 | Molecular genetic test | SNOMED | TRUE |  | 0.657 | 337,930 |
| 645944 | Hereditary hemolytic anemia multigene analysis in Blood or Tissue by Molecular genetics method | LOINC | FALSE |  | 0.656 | 0 |
| 3032866 | BBS1 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.652 | 3,480 |
| 3018856 | Colonoscopy.thru stoma Study observation | LOINC | TRUE |  | 0.650 | 0 |
| 42527793 | Cancer pathology panel - Colorectal cancer specimen | LOINC | TRUE |  | 0.649 | 0 |
| 46235747 | MBL2 gene targeted mutation analysis in Blood or Tissue by Molecular genetics method | LOINC | TRUE |  | 0.649 | 0 |
| 3026279 | Fetal Colon Study observation US | LOINC | TRUE |  | 0.645 | 0 |
| 4098214 | Histopathology test | SNOMED | TRUE |  | 0.643 | 2,719,960 |
| 648434 | Endoscopic findings Stomach Endoscopy | LOINC | FALSE |  | 0.637 | 0 |
| 646375 | Histopathological diagnosis Esophagus Endoscopy | LOINC | FALSE |  | 0.629 | 0 |
| 3034079 | Colonoscopy Study observation Narrative | LOINC | TRUE |  | 0.629 | 1,260 |
| 645928 | Diagnosis and macroscopic findings Colon Endoscopy | LOINC | FALSE |  | 0.626 | 0 |
| 649534 | Histopathological diagnosis Duodenum Endoscopy | LOINC | FALSE |  | 0.626 | 0 |
| 3012808 | Fetal Colon Narrative Study observation US | LOINC | TRUE |  | 0.624 | 0 |
| 21492978 | Gastric cancer pathology panel | LOINC | TRUE |  | 0.612 | 0 |
| 3964745 | Pathology report microscopic observation in Specimen | LOINC | TRUE |  | 0.611 | 0 |
| 3028879 | Pathologic findings | LOINC | TRUE |  | 0.608 | 0 |
| 4154953 | Histopathology interpretation | SNOMED | TRUE |  | 0.606 | 0 |
| 647384 | Histopathological diagnosis Small bowel Endoscopy | LOINC | FALSE |  | 0.605 | 0 |
| 42869893 | Pathology report.section heading | LOINC | TRUE |  | 0.601 | 0 |
| 648133 | Diagnosis characterization Stomach Endoscopy | LOINC | FALSE |  | 0.601 | 0 |
| 648237 | Diagnosis Stomach Narrative Endoscopy | LOINC | FALSE |  | 0.596 | 0 |
| 3002256 | Pathology report gross observation | LOINC | TRUE |  | 0.580 | 57,870 |
| 37398966 | Histology laboratory test | SNOMED | TRUE |  | 0.575 | 65,290 |
| 4107184 | Cytopathology interpretation | SNOMED | TRUE |  | 0.574 | 0 |
| 3014845 | Stager.pathology Cancer | LOINC | TRUE |  | 0.571 | 0 |

## The rows

| row_id | TEST_NAME | MEASUREMENT_UNIT | UNIT | n | n_subjects | unit_share | evidence_level | value_missing_p | value_deciles | reference_ranges | test_outcome | pos_neg_p | LongName | analyte_meaning | prefix_meaning | suffix_meaning | loinc_name_guess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 616 | -dpyd |  |  | 3129 | 3024 | 100% | name | 100 |  |  | N[1450] |  |  |  |  |  | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 617 | -gcnho/kau |  |  | 1193 | 776 | 100% | name | 100 |  |  |  | NEG 99% |  |  |  |  | Neisseria gonorrhoeae DNA [Presence] in Specimen by NAA with probe detection |
| 618 | 4043ts-padgast |  |  | 1256 | 992 | 100% | name | 100 |  |  | A[30] |  |  |  |  |  | Pathology study in Stomach |
| 619 | 4044pt-papa-1 |  |  | 1552 | 920 | 100% | name | 100 |  |  |  |  |  |  |  |  | Microscopic observation [Identifier] in Cervical or vaginal smear or scraping by Cyto stain |
| 620 | 4054ts-pad-1 |  |  | 4581 | 2862 | 100% | name | 100 |  |  | A[663] |  |  |  |  |  | Pathology study in Tissue |
| 621 | 4056ts-pad-3 |  |  | 1831 | 1269 | 100% | name | 100 |  |  | A[413] |  |  |  |  |  | Pathology study in Tissue |
| 622 | 4191ts-pad-ih |  |  | 1212 | 851 | 100% | name | 100 |  |  | A[626] |  |  |  |  | Immunohistochemical | Pathology study in Tissue by Immune stain |
| 623 | 4764ts-padcolo |  |  | 1519 | 1161 | 100% | name | 100 |  |  | A[49] |  |  |  |  |  | Pathology study in Colon |
| 624 | ab-chb | g/l | g/l | 1200 | 536 | 98% | name+unit+values | 0 | [109, 118, 121, 127, 130, 136, 140, 146, 152] |  |  |  |  |  | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 625 | ab-o2hb | % | % | 1876 | 624 | 96% | name+unit+values | 3.36 | [88.5, 90.9, 92.3, 93.3, 94, 94.7, 95.5, 96.1, 96.8] | AM[95,100] | A[1151] |  |  |  | Arterial blood |  | Oxyhemoglobin/Hemoglobin.total in Arterial blood |
| 626 | ab-thb | g/l | g/l | 48639 | 10234 | 100% | name+unit+values | 0 | [87, 95, 101, 108, 114, 121, 127, 136, 147] | AF[117,155] AM[134,167] MF[117,155] MM[134,167] | A[25922];L[6534];H[343] |  |  |  | Arterial blood |  | Hemoglobin [Mass/volume] in Arterial blood |
| 627 | b-6-me-mp |  |  | 880 | 594 | 66% | name+values | 12.73 | [109, 227, 358, 566, 868, 1410, 2258, 3820, 7307] |  | N[317] | BELOW 11% |  |  | Blood |  | 6-Methylmercaptopurine in Blood |
| 628 | b-6-tgn |  |  | 967 | 554 | 67% | name+values | 23.68 | [79, 110, 130, 157, 182, 211, 242, 289, 386] |  | N[317] | BELOW 6% |  |  | Blood |  | 6-Thioguanine nucleotides in Blood |
| 629 | b-bo3-d |  |  | 1117 | 1109 | 100% | name | 100 |  |  | N[723] |  |  |  | Blood | DNA test | Molecular genetics study in Blood |
| 630 | b-brcay-d |  |  | 562 | 554 | 100% | name | 100 |  |  | N[97] |  |  |  | Blood | DNA test | BRCA1 and BRCA2 gene panel - Blood or Tissue by Molecular genetics method |
| 631 | b-dpyd-d |  |  | 3117 | 3029 | 94% | name | 100 |  |  | N[804] |  |  |  | Blood | DNA test | DPYD gene targeted mutation analysis in Blood or Tissue by Molecular genetics method |
| 632 | b-farma-d |  |  | 594 | 584 | 100% | name | 100 |  |  |  |  |  |  | Blood | DNA test | Pharmacogenomics panel - Blood |
| 633 | b-pgx-d |  |  | 3310 | 3203 | 100% | name | 100 |  |  | N[1448] |  |  |  | Blood | DNA test | Pharmacogenomics panel - Blood |
| 634 | b-pnh-la |  |  | 566 | 412 | 100% | name | 100 |  |  | N[153] |  |  |  | Blood |  | Paroxysmal nocturnal hemoglobinuria panel - Blood by Flow cytometry |
| 635 | b-sekvy-d |  |  | 1398 | 1383 | 96% | name | 100 |  |  | N[416] |  |  |  | Blood | DNA test | Molecular genetics panel - Blood by Sequencing |
| 636 | b-thb | g/l | g/l | 11963 | 5390 | 98% | name+unit+values | 2.4 | [93, 104, 112, 120, 127, 133, 140, 146, 156] | AF[117,155] AM[134,167] | A[5797] |  |  |  | Blood |  | Hemoglobin [Mass/volume] in Blood |
| 637 | bm-aso2-qd |  |  | 522 | 85 | 100% | name | 100 |  |  | N[89] |  |  |  | Bone marrow |  | Minimal residual disease in Bone marrow by Molecular genetics method |
| 638 | cand-odl. |  |  | 542 | 236 | 100% | name+values | 78.04 | [0, 0, 0, 0, 1, 1, 2, 2, 3] |  | N[542] | POS 22%, NEG 43% |  |  |  |  | Candida sp [Presence] in Specimen by Organism specific culture |
| 639 | cb-o2hb | % | % | 8903 | 4951 | 99% | name+unit+values | 2.22 | [82.6, 86.5, 88.6, 90.1, 91.1, 92.1, 93.1, 94, 95.1] |  |  |  |  |  | Capillary blood |  | Oxyhemoglobin/Hemoglobin.total in Capillary blood |
| 640 | cenp-b-ib |  |  | 575 | 529 | 100% | name | 100 |  |  |  | NEG 93% |  |  |  |  | Centromere protein B Ab [Presence] in Serum by Immunoblot |
| 641 | fl-gyn-hoi |  |  | 722 | 625 | 100% | name | 100 |  |  | N[54] |  |  |  | Vaginal discharge |  | Microscopic observation [Identifier] in Vaginal fluid |
| 642 | p-non-hdl. |  |  | 9467 | 8794 | 100% | name+values | 0.41 | [1.6, 1.8, 2.1, 2.3, 2.6, 2.8, 3.2, 3.5, 4.1] |  |  |  |  |  | Plasma |  | Cholesterol.non HDL [Moles/volume] in Serum or Plasma |
| 643 | p-pbnp-lb | ng/l | ng/l | 1243 | 583 | 88% | name+unit+values | 0 | [112, 182, 286, 449, 697, 1048, 1454, 2139, 3782] | AF[,125] AM[,125] | A[1103] |  |  |  | Plasma |  | Natriuretic peptide.B prohormone N-Terminal [Mass/volume] in Serum or Plasma |
| 644 | s-c-pep-a | nmol/l | nmol/l | 3004 | 2351 | 84% | name+unit+values | 0.03 | [0.3, 0.49, 0.68, 0.85, 1.03, 1.295, 1.58, 1.96, 2.5] | AF[0.7,1.6] AM[0.7,1.6] MM[0.7,1.6] | N[415];A[415];L[698];H[645] |  |  |  | Serum |  | C peptide [Moles/volume] in Serum or Plasma |
| 645 | s-c-pep-a |  |  | 558 | 429 | 16% | name+values | 39.96 | [0.3, 0.52, 0.704, 0.88, 1.05, 1.304, 1.51, 1.88, 2.37] | AF[0.7,1.6] AM[0.7,1.6] | N[95];A[66];L[99];H[73] | BELOW 9% |  |  | Serum |  | C peptide [Moles/volume] in Serum or Plasma |
| 646 | s-cenp-ab |  |  | 3703 | 3075 | 95% | name | 100 |  | AF[,7] | A[78] | ABOVE 2%, BELOW 28% |  |  | Serum | Antibodies | Centromere Ab [Units/volume] in Serum |
| 647 | s-d-25-32 | nmol/l | nmol/l | 1987 | 1223 | 95% | name+unit+values | 0 | [43, 53, 60, 66, 72, 79, 85, 94, 108] | AF[50,] AM[50,] MF[50,] MM[50,] | N[246];A[241];L[24];H[14] |  |  |  | Serum |  | 25-hydroxyvitamin D3+25-hydroxyvitamin D2 [Moles/volume] in Serum or Plasma |
| 648 | s-o4.5.12 |  |  | 1135 | 1070 | 95% | name | 99.38 |  | AF[,160] AM[,160] | N[191] | BELOW 83% |  |  | Serum |  | Salmonella sp O4+O5+O12 Ab [Titer] in Serum by Agglutination |
| 649 | s-papp-a | mu/l | mu/l | 533 | 410 | 61% | name+unit+values | 0 | [221, 356, 456, 566, 707, 898, 1150, 1394, 2162] |  |  |  |  |  | Serum |  | Pregnancy associated plasma protein A [Units/volume] in Serum or Plasma |
| 650 | s-rnp70-ab |  |  | 3626 | 3029 | 93% | name | 100 |  | AF[,7] |  | BELOW 28% |  |  | Serum | Antibodies | Ribonucleoprotein 70kD Ab [Units/volume] in Serum |
| 651 | s-w-h:a |  |  | 1091 | 1021 | 99% | name | 100 |  | AF[,320] AM[,320] | N[207] | BELOW 98% |  |  | Serum |  | Salmonella paratyphi A H Ab [Titer] in Serum by Agglutination |
| 652 | s-w-h:b |  |  | 761 | 726 | 69% | name | 95.8 |  | AF[,320] AM[,320] | N[179];H[14] | BELOW 92% |  |  | Serum |  | Salmonella paratyphi B H Ab [Titer] in Serum by Agglutination |
| 653 | s-w-h:d |  |  | 938 | 891 | 85% | name | 97.76 |  | AF[,320] AM[,320] | N[197];A[6] | BELOW 95% |  |  | Serum |  | Salmonella typhi H Ab [Titer] in Serum by Agglutination |
| 654 | s-w-h:g.m |  |  | 978 | 920 | 89% | name | 98.16 |  | AF[,320] AM[,320] | N[192] | BELOW 96% |  |  | Serum |  | Salmonella enteritidis H:g,m Ab [Titer] in Serum by Agglutination |
| 655 | s-w-h:i |  |  | 856 | 811 | 78% | name | 97.78 |  | AF[,320] AM[,320] | N[177] | BELOW 95% |  |  | Serum |  | Salmonella typhimurium H:i Ab [Titer] in Serum by Agglutination |
| 656 | s-w-o6.7 |  |  | 981 | 921 | 93% | name | 98.47 |  | AF[,160] AM[,160] | N[195] | BELOW 97% |  |  | Serum |  | Salmonella sp O6+O7 Ab [Titer] in Serum by Agglutination |
| 657 | s-w-o9.12 |  |  | 886 | 843 | 84% | name | 97.18 |  | AF[,160] AM[,160] | N[178] | BELOW 96% |  |  | Serum |  | Salmonella typhi O Ab [Titer] in Serum by Agglutination |
| 658 | u-om.p. |  |  | 864 | 435 | 100% | name+values | 9.72 | [1.01, 1.01, 1.015, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  |  | ABOVE 2%, BELOW <1% |  |  | Urine |  | Specific gravity of Urine |
| 659 | u-om.p.-o |  |  | 4377 | 3367 | 100% | name+values | 95.8 | [1.01, 1.01, 1.01, 1.015, 1.015, 1.02, 1.02, 1.02, 1.025] |  | N[60] |  |  |  | Urine | Qualitative test (also semi-quantitative) | Specific gravity of Urine by Test strip |
| 660 | u-ph-0 |  |  | 1802 | 446 | 100% | name+values | 4.94 | [5, 5.5, 5.5, 5.5, 6, 6, 6.5, 7, 7] | AF[5,7] AM[5,7] | N[1719];A[74] |  |  |  | Urine |  | pH of Urine |
| 661 | u-ph-huu |  |  | 13759 | 5238 | 100% | name+values | 3.15 | [5, 5.5, 6, 6, 6.5, 6.5, 7, 7, 7.5] |  | N[4021] | ABOVE <1% |  |  | Urine |  | pH of Urine |
| 662 | u-ph-hy |  |  | 2442 | 1331 | 100% | name+values | 0.25 | [5.5, 5.5, 5.5, 5.5, 6, 6, 6.5, 7, 7] |  |  |  |  |  | Urine |  | pH of Urine |
| 663 | u-ph. |  |  | 25786 | 11483 | 100% | name+values | 1.59 | [5, 5.5, 5.5, 6, 6, 6.5, 6.5, 7, 7] |  | N[6983] | ABOVE <1% |  |  | Urine |  | pH of Urine |
| 664 | u-phv |  |  | 737 | 515 | 100% | name+values | 0.27 | [5, 5.5, 5.5, 5.5, 6, 6, 6.5, 7, 7] |  |  |  |  |  | Urine |  | pH of Urine |
| 665 | vb-o2hb | % | % | 802 | 114 | 97% | name+unit+values | 2.99 | [54.6, 58.8, 61.4, 64.4, 67.3, 69.6, 71.5, 74.9, 79.4] |  | A[395] |  |  |  | Venous blood |  | Oxyhemoglobin/Hemoglobin.total in Venous blood |
| 666 | vb-thb | g/l | g/l | 31094 | 11283 | 99% | name+unit+values | 0 | [96, 106, 114, 121, 128, 134, 141, 147, 156] | AF[117,155] AM[134,167] MF[117,155] MM[134,167] | A[7234];L[3267];H[369] |  |  |  | Venous blood |  | Hemoglobin [Mass/volume] in Venous blood |

